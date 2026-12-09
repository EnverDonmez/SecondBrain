import json
from datetime import UTC, datetime

from second_brain.capture import normalize_hook
from second_brain.core import Brain
from second_brain.episode_hygiene import nightly_tick, read_report
from second_brain.models import OWNER


def settled(brain):
    with brain.db.transaction() as con:
        con.execute(
            "UPDATE events SET ingested_at='2026-11-19T00:00:00.000000+00:00' "
            "WHERE ingested_at!='2026-11-19T00:00:00.000000+00:00'"
        )


def add_day(brain, day, n, *, copies=1):
    event = normalize_hook(
        "codex",
        {
            "hook_event_name": "UserPromptSubmit",
            "item_id": f"{day}-{n}",
            "session_id": "review-run",
            "timestamp": f"2026-11-{day:02d}T12:00:00Z",
            "prompt": f"Known fixture for {day}-{n}.",
        },
        "test",
    )
    return [
        brain.events.ingest(event.model_copy(update={"source_id": f"{day}-{n}-{i}"}), OWNER)["id"]
        for i in range(copies)
    ]


def test_catches_missing_days_oldest_first_then_revisits_dirty_day(tmp_path):
    brain = Brain(tmp_path)
    assert nightly_tick(brain.db, datetime(2026, 11, 21, 5, tzinfo=UTC))["day"] == "2026-11-20"
    add_day(brain, 21, "abc")
    add_day(brain, 23, "xyz")
    settled(brain)
    monday = datetime(2026, 11, 24, 6, tzinfo=UTC)
    reports = [nightly_tick(brain.db, monday) for _ in range(3)]
    assert [(r["day"], r["scanned"]) for r in reports] == [
        ("2026-11-21", 1),
        ("2026-11-22", 0),
        ("2026-11-23", 1),
    ]
    more = add_day(brain, 21, "late")[0]
    assert nightly_tick(brain.db, monday) is None
    settled(brain)
    new = nightly_tick(brain.db, monday)
    assert (new["day"], new["scanned"]) == ("2026-11-21", 2)
    assert read_report(tmp_path)["day"] == "2026-11-23"
    assert nightly_tick(brain.db, monday) is None
    brain.privacy.forget(more, OWNER)
    assert nightly_tick(brain.db, monday)["scanned"] == 1


def test_batch_checkpoint_survives_process_restart_and_no_raw_values_are_stored(tmp_path, monkeypatch):
    monkeypatch.setattr("second_brain.episode_hygiene.BATCH_SIZE", 2)
    brain = Brain(tmp_path)
    add_day(brain, 20, "repeat", copies=5)
    settled(brain)
    at = datetime(2026, 11, 21, 4, tzinfo=UTC)
    assert nightly_tick(brain.db, at) is None
    state = brain.db.one("SELECT scanned,done,cursor_id FROM episode_review_day")
    assert state["scanned"] == 2 and state["done"] == 0 and state["cursor_id"]
    scratch = brain.db.rows("SELECT * FROM episode_review_seen")
    assert len(scratch) == 1 and isinstance(scratch[0]["digest"], bytes)
    assert read_report(tmp_path) == {"report": None}
    brain = Brain(tmp_path)
    assert nightly_tick(brain.db, at) is None
    final = nightly_tick(brain.db, at)
    assert final["scanned"] == 5 and final["exact_replay"] == 4 and not final["truncated"]
    assert read_report(tmp_path) == final
    assert brain.db.rows("SELECT * FROM episode_review_seen") == []
    assert brain.db.one("SELECT cursor_id FROM episode_review_day")["cursor_id"] is None
    assert "Known fixture" not in json.dumps(final)


def test_midrun_late_earlier_arrival_invalidates_checkpoint(tmp_path, monkeypatch):
    monkeypatch.setattr("second_brain.episode_hygiene.BATCH_SIZE", 1)
    brain = Brain(tmp_path)
    add_day(brain, 20, "original", copies=2)
    settled(brain)
    at = datetime(2026, 11, 21, 4, tzinfo=UTC)
    assert nightly_tick(brain.db, at) is None
    add_day(brain, 20, "backfill")
    assert not brain.db.rows("SELECT * FROM episode_review_seen")
    settled(brain)
    for _ in range(2):
        assert nightly_tick(brain.db, at) is None
    final = nightly_tick(brain.db, at)
    assert final["scanned"] == 3 and final["exact_replay"] == 1
