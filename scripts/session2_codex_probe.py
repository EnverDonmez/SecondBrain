"""Real Codex executable + real local API/hooks, with explicitly synthetic loopback inference."""

import argparse
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import uvicorn

from second_brain.api import create_app
from second_brain.client_adapters import CODEX_EVENTS
from second_brain.models import OWNER, EventInput, Principal
from second_brain.reliability import Check, Rule
from second_brain.security import create_token


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def hook_config(project, token_file, port, scope="synthetic-client-probe"):
    command = subprocess.list2cmdline(
        [
            sys.executable,
            "-I",
            "-m",
            "second_brain.client_hook",
            "--project-root",
            str(project),
            "--scope",
            scope,
            "--token-file",
            str(token_file),
            "--port",
            str(port),
            "--client-version",
            "0.171.0-alpha.13.2",
        ]
    )
    return {
        "hooks": {
            event: [
                {
                    "hooks": [
                        {"type": "command", "command": command, "timeout": 8, "additionalContextLimit": 3500}
                    ]
                }
            ]
            for event in sorted(CODEX_EVENTS)
            if event in {"SessionStart", "UserPromptSubmit", "PostCompact", "Stop"}
        }
    }


def run(binary, destination):
    requests = []

    class InferenceFixture(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
            requests.append({"path": self.path, "critical_context_received": b"SYNTHETIC_REQUIRED" in body})
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            item = {
                "id": "msg_fixture",
                "type": "message",
                "role": "assistant",
                "status": "completed",
                "content": [{"type": "output_text", "text": '{"result":"wrong"}', "annotations": []}],
            }
            events = [
                {"type": "response.created", "response": {"id": "resp_fixture", "output": []}},
                {
                    "type": "response.output_item.added",
                    "output_index": 0,
                    "item": {**item, "status": "in_progress", "content": []},
                },
                {
                    "type": "response.output_text.delta",
                    "item_id": item["id"],
                    "output_index": 0,
                    "content_index": 0,
                    "delta": item["content"][0]["text"],
                },
                {"type": "response.output_item.done", "output_index": 0, "item": item},
                {
                    "type": "response.completed",
                    "response": {
                        "id": "resp_fixture",
                        "status": "completed",
                        "output": [item],
                        "usage": {"input_tokens": 1, "output_tokens": 1, "total_tokens": 2},
                    },
                },
            ]
            for event in events:
                self.wfile.write(
                    ("event: " + event["type"] + "\ndata: " + json.dumps(event) + "\n\n").encode()
                )
            self.wfile.flush()

    fixture = ThreadingHTTPServer(("127.0.0.1", 0), InferenceFixture)
    threading.Thread(target=fixture.serve_forever, daemon=True).start()
    try:
        with tempfile.TemporaryDirectory(prefix="second-brain-codex-") as directory:
            base = Path(directory)
            project, home = base / "project", base / "codex-home"
            project.mkdir()
            home.mkdir()
            app = create_app(project / "data", run_worker=False)
            brain = app.state.brain
            scope = "synthetic-client-probe"
            evidence = brain.events.ingest(
                EventInput(
                    source="synthetic-owner",
                    source_id="rule",
                    actor="user",
                    scope=scope,
                    text="Require the synthetic result field for this test.",
                ),
                OWNER,
            )
            rule = Rule(
                id="synthetic_critical",
                priority="P0",
                checks=[
                    Check(
                        id="result",
                        validator="json_field_equals",
                        parameters={"field": "result", "expected": "SYNTHETIC_REQUIRED"},
                    )
                ],
            )
            policy = brain.reliability.policies.propose(rule, [evidence["id"]], OWNER, scope)
            brain.memory.commit(policy["id"], OWNER)
            principal = Principal(
                id="real-codex-probe",
                role="agent",
                scopes=[scope],
                permissions=["read", "propose", "capture"],
                clearance=1,
            )
            token_file = base / "client.token"
            token_file.write_text(
                create_token(brain.db, OWNER, "probe", principal)["token"], encoding="utf-8"
            )
            port = free_port()
            server = uvicorn.Server(
                uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error", access_log=False)
            )
            thread = threading.Thread(target=server.run, daemon=True)
            thread.start()
            deadline = time.monotonic() + 10
            while not server.started and time.monotonic() < deadline:
                time.sleep(0.05)
            if not server.started:
                raise RuntimeError("Synthetic API did not start")
            try:
                config = {
                    **hook_config(project, token_file, port),
                    "description": "Reviewed synthetic integration probe",
                }
                (home / "hooks.json").write_text(json.dumps(config), encoding="utf-8")
                (home / "config.toml").write_text(
                    'model_provider = "fixture"\nmodel = "synthetic-fixture"\n'
                    '[model_providers.fixture]\nname = "Loopback fixture"\n'
                    f'base_url = "http://127.0.0.1:{fixture.server_port}/v1"\n'
                    'wire_api = "responses"\nrequires_openai_auth = false\nsupports_websockets = false\n',
                    encoding="utf-8",
                )
                environment = {
                    **os.environ,
                    "CODEX_HOME": str(home),
                    "PYTHONPATH": str(Path(__file__).resolve().parents[1]),
                    "NO_PROXY": "127.0.0.1,localhost",
                }
                for secret in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "SB_TOKEN"):
                    environment.pop(secret, None)
                completed = subprocess.run(  # noqa: S603 -- explicit real client path, no shell; isolated loopback provider
                    [
                        str(binary),
                        "--disable",
                        "plugins",
                        "--disable",
                        "apps",
                        "--disable",
                        "remote_plugin",
                        "exec",
                        "--skip-git-repo-check",
                        "--sandbox",
                        "read-only",
                        "--json",
                        "--dangerously-bypass-hook-trust",
                        "Return a short synthetic response.",
                    ],
                    cwd=project,
                    env=environment,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    timeout=45,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                second = subprocess.run(  # noqa: S603 -- repeat the same isolated real-client test, no shell
                    completed.args,
                    cwd=project,
                    env=environment,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    timeout=45,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                observations = brain.db.rows("SELECT payload FROM events WHERE event_type='task.observation'")
                payloads = [json.loads(r["payload"]) for r in observations]
                report = {
                    "client_version": subprocess.check_output([str(binary), "--version"], text=True).strip(),  # noqa: S603 -- explicit user-selected executable under test
                    "real_codex_executable": True,
                    "inference": "synthetic loopback protocol fixture, not a real model",
                    "paid_api_calls": 0,
                    "exit_code": completed.returncode,
                    "second_session_exit_code": second.returncode,
                    "session_count": brain.db.one(
                        "SELECT COUNT(DISTINCT session_id) n FROM events WHERE source='task-observation'"
                    )["n"],
                    "canonical_policy_preserved_between_sessions": brain.memory.get(policy["id"], OWNER)[
                        "status"
                    ]
                    == "active",
                    "requests": requests,
                    "observed_hook_events": sorted({r["trigger"] for r in payloads}),
                    "critical_rule_delivered_to_inference": any(
                        r["critical_context_received"] for r in requests
                    ),
                    "validator_executed_automatically": any(r.get("validator_ran") for r in payloads),
                    "validation_results": [
                        r.get("validation_result") for r in payloads if r.get("validator_ran")
                    ],
                    "client_delivery_enforced": False,
                    "hook_trust": "one-off reviewed test invocation only",
                    "stdout": completed.stdout,
                    "stderr": completed.stderr,
                }
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
                print(json.dumps({k: v for k, v in report.items() if k not in {"stdout", "stderr"}}))
            finally:
                server.should_exit = True
                thread.join(timeout=5)
    finally:
        fixture.shutdown()
        fixture.server_close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    options = parser.parse_args()
    run(options.binary, options.output)
