"""Past-time context packets and exact recall follow valid time and scope rules."""

import json

from second_brain.models import OWNER, EventInput, MemoryInput, Principal

READER = Principal(id="reader", role="reader", permissions=["read"], scopes=["global", "atlas"], clearance=1)


def fact(brain, value, *, scope="global", subject="user", predicate="reply.language", kind="USER_PREFERENCE"):
    event = brain.events.ingest(
        EventInput(
            source="test",
            source_id=f"{scope}:{value}",
            actor="user",
            text=value,
            scope=scope,
            occurred_at="2026-01-01",
        ),
        OWNER,
    )
    row = brain.memory.propose(
        MemoryInput(
            memory_type=kind,
            subject=subject,
            predicate=predicate,
            value=value,
            scope=scope,
            valid_from="2026-01-01",
            source_event_ids=[event["id"]],
        ),
        OWNER,
    )
    return brain.memory.commit(row["id"], OWNER), event["id"]


def recall(brain, scope):
    return brain.dispatch(
        "brain.prepare_context",
        {"scope": scope, "exact_fact": {"subject": "user", "predicate": "reply.language"}},
        READER,
    )


def test_exact_recall_in_a_project_reads_global_preferences(brain):
    _, source = fact(brain, "Türkçe")
    result = recall(brain, "atlas")
    assert result["answer"] == "Türkçe" and result["sources"] == [source]


def test_project_and_global_disagreement_abstains(brain):
    fact(brain, "Türkçe")
    fact(brain, "English", scope="atlas")
    assert recall(brain, "atlas")["reason"] == "conflicting_evidence"
    assert recall(brain, "global")["answer"] == "Türkçe"


def test_past_context_does_not_quote_later_conversations(brain):
    fact(
        brain,
        "PostgreSQL kullanıyoruz",
        subject="Atlas",
        predicate="database",
        kind="PROJECT_STATE",
        scope="atlas",
    )
    later = brain.events.ingest(
        EventInput(
            source="conversation",
            source_id="later",
            actor="user",
            scope="atlas",
            text="Veritabanını SQLite olarak değiştirdik.",
            occurred_at="2026-09-01",
        ),
        OWNER,
    )
    packet = brain.dispatch(
        "brain.prepare_context",
        {"scope": "atlas", "query": "veritabanı SQLite", "valid_at": "2026-03-01"},
        READER,
    )
    assert later["id"] not in json.dumps(packet)
    current = brain.dispatch(
        "brain.prepare_context", {"scope": "atlas", "query": "veritabanı SQLite"}, READER
    )
    assert later["id"] in json.dumps(current)


def test_brain_scan_respects_valid_time(brain):
    old, _ = fact(
        brain, "PostgreSQL", subject="Atlas", predicate="database", kind="PROJECT_STATE", scope="atlas"
    )
    event = brain.events.ingest(
        EventInput(
            source="test",
            source_id="new-db",
            actor="user",
            text="SQLite",
            scope="atlas",
            occurred_at="2026-06-01",
        ),
        OWNER,
    )
    new = brain.memory.propose(
        MemoryInput(
            memory_type="PROJECT_STATE",
            subject="Atlas",
            predicate="database",
            value="SQLite",
            scope="atlas",
            valid_from="2026-06-01",
            supersedes=old["id"],
            source_event_ids=[event["id"]],
        ),
        OWNER,
    )
    brain.memory.commit(new["id"], OWNER)
    packet = brain.dispatch(
        "brain.prepare_context", {"scope": "atlas", "query": "Beynimi tara", "valid_at": "2026-03-01"}, READER
    )
    values = {row["value"] for row in packet["records"]}
    assert "PostgreSQL" in values and "SQLite" not in values
