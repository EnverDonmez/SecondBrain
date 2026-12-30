"""Failures late in brain.remember must leave the previous state intact."""

import sqlite3

import pytest

from second_brain.inbox import capture_clip
from second_brain.models import OWNER, ClipInput
from second_brain.security import Denied


def test_late_link_failure_rolls_back_correction_and_allows_retry(brain, make_memory):
    old = make_memory("Ankara'da yaşıyorum.", predicate="city", valid_from="2024-01-01")
    request = {
        "actor": "user",
        "occurred_at": "2025-01-01",
        "source_text": "Bursa'da yaşıyorum. İşe yürüyerek gidiyorum.",
        "facts": [
            {
                "assertion": "direct_user",
                "memory_type": "USER_ASSERTED_FACT",
                "predicate": "city",
                "value": "Bursa'da yaşıyorum.",
            },
            {
                "predicate": "commute",
                "value": "Yürüyerek",
                "related_memory_ids": [old["id"]],
            },
        ],
    }
    reader = OWNER.model_copy(update={"permissions": ["read"]})
    state = brain.dispatch("brain.prepare_context", {"query": "şehir"}, reader)["state"]
    # Both facts pass preflight. Applying the first retires the target of the second.
    with pytest.raises(Denied, match="current approved version"):
        brain.dispatch("brain.remember", request, OWNER)

    assert brain.memory.get(old["id"], OWNER) == old
    assert brain.db.one("SELECT count(*) n FROM memories")["n"] == 1
    assert brain.db.one("SELECT count(*) n FROM events")["n"] == 1
    assert not brain.db.one("SELECT 1 FROM statement_receipts")
    assert not brain.db.one("SELECT 1 FROM audit WHERE action='memory.user_statement_accepted'")
    previous = brain.dispatch("brain.prepare_context", {"query": "şehir", "known_state": state}, reader)
    assert previous["unchanged"]

    request["facts"][1].pop("related_memory_ids")
    result = brain.dispatch("brain.remember", request, OWNER)
    assert not result["source_duplicate"]
    assert [item["status"] for item in result["candidates"]] == ["active", "candidate"]
    assert brain.memory.get(old["id"], OWNER)["known_to"]
    assert brain.dispatch("brain.remember", request, OWNER)["candidates"] == result["candidates"]


def test_failed_change_does_not_publish_a_conversation_or_checkpoint(brain, make_memory):
    active = make_memory()
    instruction = "Bu kaydı reddet."
    request = {
        "actor": "user",
        "source_text": instruction,
        "checkpoint": "Reddedildi",
        "change": {"operation": "reject", "id": active["id"], "instruction": instruction},
    }
    with pytest.raises(Denied, match="pending records"):
        brain.dispatch("brain.remember", request, OWNER)
    assert not brain.db.one("SELECT 1 FROM events WHERE event_type='conversation.memory_excerpt'")
    assert brain.memory.get(active["id"], OWNER) == active


def test_inbox_receipt_failure_preserves_clip_and_discards_candidate(brain):
    clip = capture_clip(brain, ClipInput(text="Atlas yerel çalışıyor."), OWNER)
    request = {
        "clip_id": clip["id"],
        "source_text": "Atlas yerel çalışıyor.",
        "facts": [{"predicate": "deployment", "value": "Yerel"}],
    }
    with brain.db.transaction() as con:
        con.execute(
            "CREATE TRIGGER fail_receipt BEFORE INSERT ON clip_receipts "
            "BEGIN SELECT RAISE(ABORT, 'receipt unavailable'); END"
        )
    with pytest.raises(sqlite3.IntegrityError, match="receipt unavailable"):
        brain.dispatch("brain.remember", request, OWNER)
    assert not brain.db.one("SELECT 1 FROM memories")
    assert not brain.db.one("SELECT 1 FROM audit WHERE action='memory.proposed'")
    assert brain.dispatch("brain.navigate", {"branch": "inbox"}, OWNER)["cards"][0]["id"] == clip["id"]

    with brain.db.transaction() as con:
        con.execute("DROP TRIGGER fail_receipt")
    assert brain.dispatch("brain.remember", request, OWNER)["clip_processed"]
    assert brain.dispatch("brain.remember", request, OWNER)["clip_duplicate"]
    assert brain.db.one("SELECT count(*) n FROM memories")["n"] == 1
