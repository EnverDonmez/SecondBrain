"""Changes and duplicate detection stay inside the caller's scope and clearance."""

import secrets

import pytest

from second_brain.models import OWNER, EventInput, MemoryInput, Principal
from second_brain.security import Denied


def agent(clearance=1):
    return Principal(
        id="synthetic-agent",
        role="agent",
        scopes=["global"],
        permissions=["read", "capture", "propose"],
        clearance=clearance,
    )


def event(brain, text, sensitivity=1, occurred="2026-01-01"):
    return brain.events.ingest(
        EventInput(
            source="test",
            source_id=secrets.token_hex(8),
            actor="user",
            text=text,
            scope="global",
            sensitivity=sensitivity,
            occurred_at=occurred,
        ),
        OWNER,
    )


def committed(brain, value, *, sensitivity=1, valid="2026-01-01", supersedes=None, kind="USER_ASSERTED_FACT"):
    source = event(brain, value, sensitivity, valid)
    row = brain.memory.propose(
        MemoryInput(
            memory_type=kind,
            subject="Atlas",
            predicate="db",
            value=value,
            scope="global",
            sensitivity=sensitivity,
            valid_from=valid,
            supersedes=supersedes,
            source_event_ids=[source["id"]],
        ),
        OWNER,
    )
    return brain.memory.commit(row["id"], OWNER)


def change(row, operation, text, sensitivity=None, **fields):
    return {
        "source": "synthetic-conversation",
        "source_text": text,
        "actor": "user",
        "scope": "global",
        "sensitivity": row["sensitivity"] if sensitivity is None else sensitivity,
        "facts": [],
        "change": {"operation": operation, "id": row["id"], "instruction": text, **fields},
    }


def test_duplicate_detection_does_not_return_a_more_sensitive_record(brain):
    source = event(brain, "Koyu tema")
    fields = dict(
        memory_type="USER_PREFERENCE",
        subject="user",
        predicate="tema",
        value="Koyu tema",
        scope="global",
        valid_from="2026-01-01",
        source_event_ids=[source["id"]],
    )
    high = brain.memory.propose(MemoryInput(sensitivity=3, **fields), OWNER)
    low = brain.memory.propose(MemoryInput(sensitivity=1, **fields), agent())
    assert low["id"] != high["id"] and low["sensitivity"] == 1


def family(brain):
    old = committed(brain, "PostgreSQL")
    new = committed(brain, "SQLite", sensitivity=3, valid="2026-06-01", supersedes=old["id"])
    preserved = brain.db.one(
        "SELECT * FROM memories WHERE logical_id=? AND known_to IS NULL AND sensitivity=1",
        (new["logical_id"],),
    )
    return new, preserved


def test_conversation_hide_cannot_reach_a_more_sensitive_current_version(brain):
    new, preserved = family(brain)
    text = "Bu kaydı kullanımdan kaldır."
    with pytest.raises(Denied):
        brain.dispatch("brain.remember", change(preserved, "hide", text), agent())
    assert brain.db.one("SELECT known_to FROM memories WHERE id=?", (new["id"],))["known_to"] is None


def test_direct_hide_cannot_reach_a_more_sensitive_current_version(brain):
    new, preserved = family(brain)
    deleter = Principal(id="d", role="agent", scopes=["global"], permissions=["read", "delete"], clearance=1)
    with pytest.raises(Denied):
        brain.memory.hide(preserved["id"], deleter)
    assert brain.db.one("SELECT known_to FROM memories WHERE id=?", (new["id"],))["known_to"] is None
    assert brain.memory.hide(preserved["id"], OWNER)["history_retained"]


def test_organize_requires_the_same_sensitivity(brain):
    target = committed(brain, "Yerel yedek")
    text = "Bu kaydın konu bağlantılarını düzenliyorum."
    with pytest.raises(Denied, match="same sensitivity"):
        brain.dispatch(
            "brain.remember",
            change(target, "organize", text, sensitivity=3, topics=["gizli-proje"]),
            agent(clearance=3),
        )
    assert "gizli-proje" not in brain.memory.get(target["id"], OWNER)["topics"]


def test_executable_rule_cannot_be_approved_or_hidden_in_conversation(brain):
    source = event(brain, '{"id":"x"}')
    rule = brain.memory.propose(
        MemoryInput(
            memory_type="POLICY",
            subject="reliability",
            predicate="executable_rule:x",
            value='{"id":"x"}',
            scope="global",
            source_event_ids=[source["id"]],
        ),
        agent(),
    )
    with pytest.raises(Denied, match="owner review"):
        brain.dispatch("brain.remember", change(rule, "approve", "Bu kaydı onayla."), agent())
    active = brain.memory.commit(rule["id"], OWNER)
    with pytest.raises(Denied, match="owner review"):
        brain.dispatch("brain.remember", change(active, "hide", "Bu kaydı kullanımdan kaldır."), agent())
    assert brain.memory.get(rule["id"], OWNER)["status"] == "active"
