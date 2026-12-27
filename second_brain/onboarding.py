"""First-use invitation; installation and host approval are separate operations."""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import httpx

from .security import require
from .service import ensure_service, validate_service
from .models import Principal

QUESTION = (
    "SecondBrain, bu bilgisayardaki Codex sohbetlerinde her mesajdan önce ilgili genel "
    "tercihlerini otomatik kontrol etsin mi, yoksa yalnız istediğinde mi kullanılsın?"
)
LABEL = "Checking relevant SecondBrain preferences"
KEY = "onboarding.codex_default_offer:"
CHOICES = ["Otomatik kullan", "Yalnız istediğimde kullan"]


def claim_offer(brain, principal):
    """Store that a question was issued, never a choice, permission or approval."""
    require(principal, "read")
    # No user data enters the key; each issued local Codex credential gets one offer.
    identifier = json.dumps([principal.tenant, principal.credential_id or principal.id])
    key = KEY + hashlib.sha256(identifier.encode()).hexdigest()
    with brain.db.transaction() as con:
        added = con.execute(
            "INSERT OR IGNORE INTO settings(key,value) VALUES (?,?)", (key, "offered")
        ).rowcount
    if not added:
        return {"onboarding": None}
    return {
        "onboarding": {
            "type": "ask_user",
            "question": QUESTION,
            "options": CHOICES.copy(),
            "default": "manual",
            "activated": False,
            "assistant_instruction": (
                "Show only the question and options in the current chat; then wait. Do not decide for the "
                "user, enable anything, run setup, or treat any chat response as activation. "
                "If the user chooses automatic, explain owner_steps; the user must perform them."
            ),
            "owner_steps": [
                "Run `second-brain setup-codex-default` yourself from the SecondBrain installation folder on the computer that runs Codex.",
                f"Open `/hooks` in Codex CLI and personally trust `{LABEL}`.",
            ],
            "manual_steps": "Do nothing. If already staged, disable the entry in Codex /hooks.",
        }
    }


def hook_entry(data, token_path, port, *, projects=False):
    command = subprocess.list2cmdline(
        [
            sys.executable,
            "-X",
            "utf8",
            "-I",
            "-m",
            "second_brain.auto_prompt_hook",
            "--data-root",
            str(data),
            "--token-file",
            str(token_path),
            "--port",
            str(port),
            *(["--projects"] if projects else []),
        ]
    )
    label = "Checking SecondBrain preferences and global progress summaries" if projects else LABEL
    return {"type": "command", "command": command, "timeout": 15, "statusMessage": label}


def staged_config(original: bytes, entry: dict) -> bytes:
    obj = json.loads(original.decode("utf-8-sig")) if original else {"hooks": {}}
    hooks = obj.setdefault("hooks", {})
    entries = hooks.setdefault("UserPromptSubmit", [])
    candidates = [
        handler
        for group in entries
        for handler in group.get("hooks", [])
        if "second_brain.auto_prompt_hook" in handler.get("command", "")
    ]
    if candidates:
        if len(candidates) == 1 and entry["command"] == candidates[0]["command"] + " --projects":
            candidates[0].update(entry)
            return (json.dumps(obj, ensure_ascii=False, indent=2) + "\n").encode()
        if len(candidates) != 1 or candidates[0].get("command") != entry["command"]:
            raise ValueError("A different automatic hook is already present; keep the existing configuration")
        return original
    entries.append({"hooks": [entry]})
    return (json.dumps(obj, ensure_ascii=False, indent=2) + "\n").encode()


def setup_codex_default(root, port=8765, *, projects=False):
    """Prepare an unapproved hook. This function has no access to Codex trust state."""
    if os.name != "nt":
        raise ValueError("Automatic Codex setup currently supports Windows; manual use stays available")
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        raise ValueError("Run setup yourself in a local interactive terminal")
    root = Path(root).resolve()
    owner_file = root / "owner.token"
    if not owner_file.is_file():
        raise ValueError("Start your SecondBrain installation before staging the hook")
    codex_home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex").resolve()
    if not codex_home.is_dir():
        raise ValueError("Open Codex once before staging the hook")
    hooks_file = codex_home / "hooks.json"
    original = hooks_file.read_bytes() if hooks_file.is_file() else b""
    token_file = root / "codex-auto-preferences.token"
    entry = hook_entry(root, token_file, port, projects=projects)
    updated = staged_config(original, entry)
    ensure_service(root, port)
    if not token_file.exists():
        with httpx.Client(
            base_url=f"http://127.0.0.1:{port}", trust_env=False, timeout=8, follow_redirects=False
        ) as client:
            health = client.get("/healthz")
            health.raise_for_status()
            validate_service(health.json(), root)
            principal = Principal(
                id="codex-auto-preferences",
                role="reader",
                scopes=["global"],
                permissions=["read"],
                clearance=1,
            )
            owner = owner_file.read_text(encoding="utf-8").strip()
            response = client.post(
                "/api/tokens",
                headers={"Authorization": f"Bearer {owner}"},
                json={
                    "name": "Codex automatic global preferences (read-only)",
                    "principal": principal.model_dump(),
                },
            )
            response.raise_for_status()
            with token_file.open("x", encoding="utf-8") as out:
                out.write(response.json()["token"] + "\n")
    if updated != original:
        if (hooks_file.read_bytes() if hooks_file.exists() else b"") != original:
            raise ValueError("Codex hooks changed while preparing setup; retry without overwriting")
        fd, name = tempfile.mkstemp(dir=codex_home, prefix="secondbrain-hooks-")
        temp = Path(name)
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(updated)
            temp.replace(hooks_file)
        finally:
            temp.unlink(missing_ok=True)
    return {
        "activation": "owner_must_approve_in_codex",
        "hook": entry["statusMessage"],
        "changed": updated != original,
    }
