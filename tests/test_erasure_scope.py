"""Erasure preview, import refusal and crash recovery follow what forget() actually erases."""

import io
import json
import os
import secrets
import zipfile
from datetime import datetime

import pytest

from second_brain.core import Brain
from second_brain.models import OWNER, EventInput, MemoryInput, now
from second_brain.security import Denied


def export():
    return [
        {
            "id": "conversation",
            "mapping": {
                "msg": {
                    "parent": None,
                    "children": [],
                    "message": {
                        "author": {"role": "user"},
                        "create_time": 1000,
                        "content": {"parts": ["Silinecek kayıt"]},
                    },
                }
            },
        }
    ]


def forget_imported_message(brain):
    brain.importer.submit(json.dumps(export()).encode(), "conversations.json", OWNER)
    assert brain.process_one()
    event = brain.db.one("SELECT id,source,source_id FROM events")
    record = brain.memory.propose(
        MemoryInput(predicate="fact", value="Silinecek kayıt", source_event_ids=[event["id"]]), OWNER
    )
    brain.privacy.forget(record["id"], OWNER)
    return event


def zipped(name, content):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(name, content)
    return buffer.getvalue()


def test_renamed_json_member_cannot_reintroduce_a_forgotten_message(brain):
    forget_imported_message(brain)
    with pytest.raises(Denied, match="previously forgotten"):
        brain.importer.submit(zipped("archive/history.json", json.dumps(export())), "export.zip", OWNER)
    assert brain.db.rows("SELECT * FROM assets") == []


def test_jsonl_with_a_forgotten_source_key_is_refused_before_storage(brain):
    event = forget_imported_message(brain)
    line = json.dumps({"source": event["source"], "source_id": event["source_id"], "text": "geri"})
    with pytest.raises(Denied, match="previously forgotten"):
        brain.importer.submit(line.encode(), "events.jsonl", OWNER)
    with pytest.raises(Denied, match="previously forgotten"):
        brain.importer.submit(zipped("nested/events.jsonl", line), "events.zip", OWNER)
    assert brain.db.rows("SELECT * FROM assets") == []


def test_preview_counts_events_shared_through_a_source_key(brain):
    events = [
        brain.events.ingest(
            EventInput(source="shared", source_id="same-message", text=text, scope=scope), OWNER
        )
        for scope, text in (("alpha", "Birinci kopya"), ("beta", "İkinci kopya"))
    ]
    record = brain.memory.propose(
        MemoryInput(predicate="fact", value="Birinci", scope="alpha", source_event_ids=[events[0]["id"]]),
        OWNER,
    )
    preview = brain.privacy.preview(record["id"], OWNER)
    result = brain.privacy.forget(record["id"], OWNER)
    assert preview["events"] == result["counts"]["events"] == 2
    assert brain.db.one("SELECT COUNT(*) AS n FROM events")["n"] == 0


def test_backups_left_by_an_interrupted_forget_are_removed_on_restart(tmp_path):
    root = tmp_path / "brain"
    brain = Brain(root)
    event = brain.events.ingest(EventInput(source="test", source_id="x", text="Silinecek"), OWNER)
    record = brain.memory.propose(
        MemoryInput(predicate="fact", value="Silinecek", source_event_ids=[event["id"]]), OWNER
    )
    stale = brain.backups.create("synthetic-test-passphrase", OWNER)
    os.utime(brain.backups.path(stale["id"]), (1, 1))
    # The ledger and database delete happened; the process stopped before backups were removed.
    entry = {"id": secrets.token_hex(16), "created_at": now(), **brain.privacy.closure(record["id"], OWNER)}
    with brain.privacy.ledger.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(entry) + "\n")
    brain.privacy.apply(entry)
    fresh = brain.backups.create("synthetic-test-passphrase", OWNER)
    after = datetime.fromisoformat(entry["created_at"]).timestamp() + 60
    os.utime(brain.backups.path(fresh["id"]), (after, after))

    Brain(root)
    assert not brain.backups.path(stale["id"]).exists()
    assert brain.backups.path(fresh["id"]).exists()
