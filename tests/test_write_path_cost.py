"""Hot write paths avoid whole-index scans and repeated erasure work."""

from contextlib import contextmanager

from second_brain.core import Brain
from second_brain.db import Database
from second_brain.models import OWNER, EventInput, MemoryInput


def traced(monkeypatch):
    statements = []
    original = Database.connect

    @contextmanager
    def connect(self):
        with original(self) as con:
            con.set_trace_callback(statements.append)
            yield con

    monkeypatch.setattr(Database, "connect", connect)
    return statements


def test_ingesting_a_new_event_does_not_scan_the_episode_index(brain, monkeypatch):
    statements = traced(monkeypatch)
    brain.events.ingest(EventInput(source="test", source_id="new", text="Yeni olay"), OWNER)
    assert not [s for s in statements if s.startswith("DELETE FROM episode_fts")]
    assert brain.db.one("SELECT COUNT(*) AS n FROM episode_fts")["n"] == 1


def test_restart_does_not_reapply_completed_erasures(tmp_path, monkeypatch):
    root = tmp_path / "brain"
    brain = Brain(root)
    event = brain.events.ingest(EventInput(source="test", source_id="x", text="Silinecek"), OWNER)
    record = brain.memory.propose(
        MemoryInput(predicate="fact", value="Silinecek", source_event_ids=[event["id"]]), OWNER
    )
    brain.privacy.forget(record["id"], OWNER)
    calls = []
    from second_brain import privacy

    original = privacy.Privacy.apply
    monkeypatch.setattr(
        privacy.Privacy, "apply", lambda self, entry: calls.append(entry) or original(self, entry)
    )
    Brain(root)
    assert calls == []


def test_job_claim_uses_an_index(brain):
    plan = brain.db.rows(
        "EXPLAIN QUERY PLAN SELECT * FROM jobs WHERE (state='pending' AND available_at<=?) "
        "OR (state='running' AND leased_until<?) ORDER BY created_at LIMIT 1",
        ("2026", "2026"),
    )
    assert any("jobs_claim" in row["detail"] for row in plan), plan
