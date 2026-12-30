"""Credentials leave the process only toward this application's own service."""

import httpx
import pytest
from fastapi.testclient import TestClient

from second_brain import connection, service
from second_brain.api import create_app
from second_brain.core import Brain


def test_service_child_is_isolated_from_the_callers_working_directory(tmp_path, monkeypatch):
    captured = {}

    class Started(Exception):
        pass

    def popen(argv, **kwargs):
        captured.update(argv=argv, cwd=kwargs.get("cwd"))
        raise Started

    monkeypatch.setattr(service, "service_health", lambda port: None)
    monkeypatch.setattr(service.subprocess, "Popen", popen)
    monkeypatch.chdir(tmp_path)
    with pytest.raises(Started):
        service.ensure_service(tmp_path / "data", 5199, timeout=1)
    # Without -I a project-local "second_brain" package in the hook's working
    # directory would be imported instead of the installed service.
    assert captured["argv"][1] == "-I"
    assert captured["cwd"] == (tmp_path / "data").resolve()


def test_empty_owner_key_file_is_replaced_and_empty_login_is_rejected(tmp_path):
    root = tmp_path / "data"
    Brain(root)
    (root / "owner.token").write_text("")
    client = TestClient(create_app(root, run_worker=False))
    assert len((root / "owner.token").read_text().strip()) >= 32
    assert client.post("/api/login", json={}, headers={"X-Brain-Request": "1"}).status_code == 422
    denied = client.post("/api/login", json={"token": ""}, headers={"X-Brain-Request": "1"})
    assert denied.status_code == 422


def test_short_owner_key_refuses_to_start(tmp_path):
    root = tmp_path / "data"
    Brain(root)
    (root / "owner.token").write_text("short")
    with pytest.raises(RuntimeError, match="too short"):
        create_app(root, run_worker=False)


def test_activation_does_not_send_owner_key_to_another_service(tmp_path, monkeypatch):
    workspace = tmp_path / "workspace"
    (workspace / "data").mkdir(parents=True)
    (workspace / "data/owner.token").write_text("synthetic-owner-key", encoding="utf-8")
    config = tmp_path / "config.toml"
    config.write_text("", encoding="utf-8")
    sent = []
    original = httpx.Client
    monkeypatch.setattr(
        connection.httpx,
        "Client",
        lambda **kwargs: original(
            **kwargs,
            transport=httpx.MockTransport(lambda request: sent.append(request) or httpx.Response(500)),
        ),
    )
    monkeypatch.setattr(
        connection,
        "service_health",
        lambda port: {"application": "second-brain-os", "instance_id": "other", "version": "0"},
    )
    with pytest.raises(RuntimeError):
        connection.activate(workspace, config)
    assert sent == []
