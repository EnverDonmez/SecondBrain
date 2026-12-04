import sys
import json
import subprocess
import hashlib
from pathlib import Path
from typing import Any
from .assistant_contract import ASSISTANT_INSTRUCTIONS


def install_codex_hooks(workspace, token_path, scope="secondbrain", port=8765, version="unknown"):
    """Stage reviewed project hooks; host hook trust remains a separate user action."""
    workspace, token_path = Path(workspace).resolve(), Path(token_path).resolve()
    destination = workspace / ".codex/hooks.json"
    original = destination.read_bytes() if destination.exists() else b""
    data = json.loads(original) if original else {"hooks": {}}
    hooks = data.setdefault("hooks", {})
    if not isinstance(hooks, dict):
        raise ValueError("Existing hook configuration is invalid; preserved")
    command = subprocess.list2cmdline(
        [
            sys.executable,
            "-I",
            "-m",
            "second_brain.client_hook",
            "--project-root",
            str(workspace),
            "--scope",
            scope,
            "--token-file",
            str(token_path),
            "--port",
            str(port),
            "--client-version",
            version,
        ]
    )
    for entries in hooks.values():
        for group in entries:
            for handler in group.get("hooks", []):
                old = handler.get("command", "")
                if "second_brain.client_hook" in old and old != command:
                    raise ValueError("A different managed hook exists; explicit revision review required")
    for event in ("SessionStart", "UserPromptSubmit", "PreCompact", "PostCompact", "Stop", "SessionEnd"):
        groups = hooks.setdefault(event, [])
        if not isinstance(groups, list):
            raise ValueError("Existing hook event is invalid; preserved")
        existing_handlers = [
            h for group in groups for h in group.get("hooks", []) if h.get("command") == command
        ]
        if existing_handlers:
            for handler in existing_handlers:
                handler["timeout"] = 3 if event == "SessionEnd" else 8
        else:
            # Context limits are only declared for events whose documented output accepts context.
            handler = {"type": "command", "command": command, "timeout": 3 if event == "SessionEnd" else 8}
            if event in {"SessionStart", "UserPromptSubmit", "PostCompact"}:
                handler["additionalContextLimit"] = 3500
            groups.append({"hooks": [handler]})
    updated = (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode()
    if original != updated:
        destination.parent.mkdir(parents=True, exist_ok=True)
        if original:
            backup = destination.with_name(
                "hooks.before-second-brain-" + hashlib.sha256(original).hexdigest()[:12] + ".json"
            )
            backup.write_bytes(original)
        # Refuse concurrent edits instead of overwriting another client.
        if (destination.read_bytes() if destination.exists() else b"") != original:
            raise ValueError("Hook configuration revision changed")
        temporary = destination.with_suffix(".second-brain.tmp")
        temporary.write_bytes(updated)
        temporary.replace(destination)
    return {
        "path": str(destination),
        "changed": original != updated,
        "sha256": hashlib.sha256(updated).hexdigest(),
        "activation": "Host review/trust required; staging is not proof hooks are active",
    }


def generate(client, workspace):
    executable = str(Path(sys.executable).resolve())
    # Generated examples only. Existing host configuration is never overwritten automatically.
    command = '"' + executable + '" -m second_brain hook --client ' + client
    entry = {
        "command": executable,
        "args": ["-m", "second_brain", "mcp"],
        "cwd": str(workspace),
        "env": {"SB_TOKEN": "REPLACE_WITH_RESTRICTED_MODEL_TOKEN"},
    }
    if client == "codex":
        hooks: dict[str, Any] = {
            "hooks": {
                event: [{"hooks": [{"type": "command", "command": command}]}]
                for event in [
                    "SessionStart",
                    "UserPromptSubmit",
                    "PreToolUse",
                    "PostToolUse",
                    "Stop",
                    "SessionEnd",
                ]
            }
        }
        return {
            "mcp_toml": f'[mcp_servers.second-brain]\ncommand = {executable!r}\nargs = ["-m", "second_brain", "mcp"]\nenv_vars = ["SB_TOKEN"]\ncwd = {str(workspace)!r}\n',
            "hooks_json": hooks,
            "continuity_only_hooks_json": {
                "hooks": {
                    "SessionStart": [{"hooks": [{"type": "command", "command": command + " --context-only"}]}]
                }
            },
            "assistant_instructions": ASSISTANT_INSTRUCTIONS,
            "activation": "Merge into a trusted Codex configuration. Hook trust approval is required by the host. Set SB_TOKEN in its environment.",
        }
    if client == "cursor":
        hooks = {
            "version": 1,
            "hooks": {
                event: [{"command": command}]
                for event in [
                    "sessionStart",
                    "beforeSubmitPrompt",
                    "preToolUse",
                    "postToolUse",
                    "afterAgentResponse",
                    "sessionEnd",
                ]
            },
        }
    else:
        events = (
            ["SessionStart", "BeforeAgent", "BeforeTool", "AfterTool", "AfterAgent", "SessionEnd"]
            if client == "gemini-cli"
            else ["SessionStart", "UserPromptSubmit", "PreToolUse", "PostToolUse", "Stop", "SessionEnd"]
        )
        hooks = {"hooks": {event: [{"hooks": [{"type": "command", "command": command}]}] for event in events}}
    return {
        "mcpServers": {"second-brain": entry},
        "hooks": hooks,
        "assistant_instructions": ASSISTANT_INSTRUCTIONS,
        "activation": "Merge with the host's existing configuration, replace the token placeholder, restart and run a live capture smoke test.",
    }
