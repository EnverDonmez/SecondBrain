"""Small correctness fixes: receipts, timeline limits, login throttling, worker resilience."""

import threading

from fastapi.testclient import TestClient

from second_brain import episode_hygiene
from second_brain.api import create_app
from second_brain.core import Brain
from second_brain.models import OWNER, EventInput


def test_negative_timeline_limit_does_not_return_everything(brain):
    for index in range(3):
        brain.events.ingest(EventInput(source="test", source_id=str(index), text=f"olay {index}"), OWNER)
    assert len(brain.dispatch("brain.timeline", {"limit": -1}, OWNER)) == 1


def test_successful_logins_do_not_lock_the_owner_out(tmp_path):
    root = tmp_path / "data"
    Brain(root)
    client = TestClient(create_app(root, run_worker=False))
    key = (root / "owner.token").read_text().strip()
    headers = {"X-Brain-Request": "1"}
    for _ in range(12):
        assert client.post("/api/login", json={"token": key}, headers=headers).status_code == 200
    for _ in range(10):
        assert client.post("/api/login", json={"token": "wrong-key"}, headers=headers).status_code == 403
    assert client.post("/api/login", json={"token": key}, headers=headers).status_code == 403


def test_episode_worker_survives_unexpected_errors(brain, monkeypatch):
    calls = []
    stop = threading.Event()

    def step(db):
        calls.append(1)
        if len(calls) == 1:
            raise KeyError("day")
        stop.set()
        return False, None

    monkeypatch.setattr(episode_hygiene, "_step", step)
    monkeypatch.setattr(stop, "wait", lambda seconds: None)
    episode_hygiene.worker(brain.db, stop)
    assert len(calls) == 2


def test_postcompact_is_not_counted_as_returned_context(brain):
    from second_brain.client_adapters import Lifecycle, lifecycle
    from second_brain.models import Principal
    from second_brain.receipts import Receipts

    agent = Principal(
        id="synthetic-agent", role="agent", scopes=["demo"], permissions=["read", "propose", "capture"]
    )

    def event(name, event_id):
        return Lifecycle(
            session_id="s", task_id="t", event_id=event_id, event=name, scope="demo", query="synthetic task"
        )

    lifecycle(brain, event("SessionStart", "e1"), agent)
    before = Receipts(brain).status(agent, "demo")["automatic_context_requests"]
    lifecycle(brain, event("PostCompact", "e2"), agent)
    assert Receipts(brain).status(agent, "demo")["automatic_context_requests"] == before
