from second_brain.models import OWNER


def remember(brain, text, source_id, scope="atlas", sensitivity=1, occurred_at=None):
    result = brain.dispatch(
        "brain.remember",
        {
            "source": "fixture",
            "source_text": text,
            "source_id": source_id,
            "actor": "user",
            "scope": scope,
            "sensitivity": sensitivity,
            "occurred_at": occurred_at,
            "facts": [
                {
                    "assertion": "direct_user",
                    "memory_type": "PROJECT_STATE",
                    "subject": "Düzen",
                    "predicate": "veritabanı motoru",
                    "value": text,
                }
            ],
        },
        OWNER,
    )
    row = brain.memory.get(result["candidates"][0]["id"], OWNER)
    if result["review"]:
        row["review_reason"] = result["review"][0]["reason"]
    return row, result["source_event_id"]


def test_three_month_reaffirmation_links_evidence_and_preserves_a_b_a(brain):
    x, e1 = remember(brain, "SQLite kullanıyoruz.", "source-first", occurred_at="2026-09-09T12:00:00Z")
    y, e2 = remember(brain, "Bu projede veritabanı olarak SQLite kullanmaktayız.", "source-second")
    assert y["id"] == x["id"]
    query = {"scope": "atlas", "exact_fact": {"subject": "Düzen", "predicate": "veritabanı motoru"}}
    before = brain.dispatch("brain.prepare_context", query, OWNER)
    assert before["answer"] == "SQLite kullanıyoruz." and set(before["sources"]) == {e1, e2}
    changed, _ = remember(brain, "PostgreSQL kullanıyoruz.", "source-third")
    returned, _ = remember(brain, "Bu projede veritabanı olarak SQLite kullanıyoruz.", "source-fourth")
    assert changed["id"] != x["id"] and returned["id"] not in {changed["id"], x["id"]}
    assert returned["logical_id"] == x["logical_id"]
    retried, _ = remember(brain, "Bu projede veritabanı olarak SQLite kullanmaktayız.", "source-second")
    assert retried["id"] == x["id"]
    assert brain.memory.get(returned["id"], OWNER)["known_to"] is None
    historical = brain.dispatch(
        "brain.prepare_context",
        {**query, "valid_at": x["valid_from"], "known_at": returned["known_from"]},
        OWNER,
    )
    assert historical["answer"] == "SQLite kullanıyoruz."
    assert len(brain.db.rows("SELECT * FROM statement_receipts WHERE event_id=?", (e2,))) == 1


def test_same_words_in_different_project_or_privacy_do_not_merge(brain):
    original, _ = remember(brain, "SQLite kullanıyoruz.", "first")
    elsewhere, _ = remember(brain, "SQLite kullanmaktayız.", "different", "different")
    assert elsewhere["id"] != original["id"]
    restricted, _ = remember(brain, "SQLite kullanmaktayız.", "restricted", sensitivity=2)
    assert restricted["review_reason"] == "equivalent_with_new_metadata_requires_review"
    assert brain.memory.get(original["id"], OWNER)["known_to"] is None


def test_negation_not_equivalent_and_new_engine_is_not_a_duplicate(brain):
    first, _ = remember(brain, "SQLite kullanıyoruz.", "first")
    second, _ = remember(brain, "Artık SQLite kullanmıyoruz.", "second")
    assert second["id"] != first["id"] and not second.get("statement_reused")
    assert second["value"] == "Artık SQLite kullanmıyoruz."
