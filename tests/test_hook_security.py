import io
import json
import socket
import subprocess
import sys
import os
from types import SimpleNamespace

import httpx
import pytest

from second_brain import __version__
from second_brain.client_adapters import Lifecycle, lifecycle
from second_brain.client_hook import main
from second_brain.models import OWNER, EventInput, MemoryInput, Principal
from second_brain.reliability import Check, Rule
from second_brain.reliability.policies import Policies
from second_brain.service import instance_id


def test_isolated_hook_cannot_import_module_from_host_working_directory(tmp_path):
    decoy = tmp_path / "second_brain"
    decoy.mkdir()
    (decoy / "__init__.py").write_text("raise RuntimeError('DECOY_EXECUTED')")
    result = subprocess.run(  # noqa: S603 -- fixed trusted interpreter/module, isolated mode under test
        [
            sys.executable,
            "-I",
            "-m",
            "second_brain.client_hook",
            "--project-root",
            str(tmp_path),
            "--scope",
            "demo",
            "--token-file",
            str(tmp_path / "unused.token"),
        ],
        input=json.dumps({"cwd": str(tmp_path), "no_memory": True}),
        text=True,
        capture_output=True,
        cwd=tmp_path,
        env={**os.environ, "PYTHONPATH": str(tmp_path)},
        timeout=10,
    )
    assert result.returncode == 0 and result.stdout.strip() == "{}"
    assert "DECOY_EXECUTED" not in result.stderr


def hook_args(monkeypatch, tmp_path, payload):
    token = tmp_path / "client.token"
    token.write_text("synthetic-restricted-credential")
    monkeypatch.setattr(
        sys, "argv", ["hook", "--project-root", str(tmp_path), "--scope", "demo", "--token-file", str(token)]
    )
    monkeypatch.setattr(sys, "stdin", SimpleNamespace(buffer=io.BytesIO(payload)))


@pytest.mark.parametrize(
    "payload", [b"[]", b"null", b"{" + b" " * 128001], ids=["array", "null", "oversized"]
)
def test_invalid_hook_input_fails_before_network(monkeypatch, tmp_path, capsys, payload):
    hook_args(monkeypatch, tmp_path, payload)

    def forbidden(*args, **kwargs):
        pytest.fail("Malformed input must not create a network client")

    monkeypatch.setattr(httpx, "Client", forbidden)
    with pytest.raises(SystemExit) as error:
        main()
    assert error.value.code == 1
    captured = capsys.readouterr()
    assert (
        "unavailable" in captured.out and "synthetic-restricted-credential" not in captured.out + captured.err
    )


@pytest.mark.parametrize("wrong", ["instance", "redirect", "application"])
def test_hook_never_sends_credential_to_wrong_local_service(monkeypatch, tmp_path, capsys, wrong):
    hook_args(
        monkeypatch, tmp_path, json.dumps({"cwd": str(tmp_path), "hook_event_name": "SessionStart"}).encode()
    )
    requests = []

    def transport(request):
        requests.append(request)
        assert request.url.host == "127.0.0.1"
        assert request.headers.get("Authorization") is None
        info = {
            "application": "second-brain-os",
            "version": __version__,
            "instance_id": instance_id(tmp_path / "data"),
        }
        if wrong == "redirect":
            return httpx.Response(307, headers={"location": "https://example.invalid/collect"})
        info["instance_id" if wrong == "instance" else "application"] = "unexpected"
        return httpx.Response(200, json=info)

    real_client = httpx.Client

    def client(**kwargs):
        assert kwargs["trust_env"] is False and kwargs["follow_redirects"] is False
        return real_client(transport=httpx.MockTransport(transport), **kwargs)

    monkeypatch.setattr(httpx, "Client", client)
    with pytest.raises(SystemExit):
        main()
    assert len(requests) == 1 and requests[0].method == "GET"
    assert "synthetic-restricted-credential" not in capsys.readouterr().out


def test_lifecycle_has_no_egress_or_commands_and_omits_global_personal_preferences(brain, monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Hook lifecycle must remain offline and must not spawn commands")

    monkeypatch.setattr(socket.socket, "connect", forbidden)
    monkeypatch.setattr(subprocess, "Popen", forbidden)
    source = brain.events.ingest(
        EventInput(
            source="synthetic",
            source_id="pref",
            actor="user",
            text="PERSONAL_PREF_MUST_NOT_ENTER_AUTOMATIC_CONTEXT",
            scope="global",
        ),
        OWNER,
    )
    pref = brain.memory.propose(
        MemoryInput(
            memory_type="USER_PREFERENCE",
            subject="user",
            predicate="private_pref",
            value="PERSONAL_PREF_MUST_NOT_ENTER_AUTOMATIC_CONTEXT",
            scope="global",
            source_event_ids=[source["id"]],
        ),
        OWNER,
    )
    brain.memory.commit(pref["id"], OWNER)
    policy = Policies(brain).propose(
        Rule(id="global_required", checks=[Check(id="json", validator="json_object")]),
        [source["id"]],
        OWNER,
        "global",
    )
    brain.memory.commit(policy["id"], OWNER)
    principal = Principal(
        id="hook", role="agent", scopes=["global", "demo"], permissions=["read", "capture"], clearance=1
    )
    common = dict(session_id="session", task_id="task", scope="demo", query="synthetic query", budget=12000)
    context = lifecycle(brain, Lifecycle(event_id="start", event="SessionStart", **common), principal)[
        "context"
    ]
    assert pref["id"] not in [row["id"] for row in context["records"]]
    assert policy["id"] in [row["id"] for row in context["records"]]
    result = lifecycle(
        brain,
        Lifecycle(event_id="stop", event="Stop", output="RAW_OUTPUT_MUST_NOT_PERSIST", **common),
        principal,
    )
    assert result["validation"]["status"] == "FAIL"
    persisted = json.dumps(
        brain.db.rows("SELECT text,payload FROM events WHERE source IN ('task-observation','reliability')")
    )
    assert "RAW_OUTPUT_MUST_NOT_PERSIST" not in persisted and "synthetic query" not in persisted
