from hashlib import sha256

import pytest

from second_brain.models import OWNER, EventInput, MemoryInput, Principal
from second_brain.security import Denied

READER = Principal(id="recall", role="reader", permissions=["read"], scopes=["fixture"], clearance=1)


def seed(
    brain,
    subject,
    predicate,
    value,
    *,
    kind="USER_ASSERTED_FACT",
    prior=None,
    valid="2025-01-01",
    scope="fixture",
    sensitivity=1,
    actor="user",
    commit=True,
):
    event = brain.events.ingest(
        EventInput(
            source="test-recall",
            source_id=sha256(f"{subject}:{predicate}:{value}:{kind}:{scope}:{valid}".encode()).hexdigest(),
            actor=actor,
            text=value,
            scope=scope,
            sensitivity=sensitivity,
            occurred_at=valid,
        ),
        OWNER,
    )
    record = brain.memory.propose(
        MemoryInput(
            memory_type=kind,
            subject=subject,
            predicate=predicate,
            value=value,
            scope=scope,
            sensitivity=sensitivity,
            valid_from=valid,
            supersedes=prior,
            source_event_ids=[event["id"]],
        ),
        OWNER,
    )
    return (brain.memory.commit(record["id"], OWNER) if commit else record), event["id"]


def recall(brain, subject="Turna", predicate="kod", **kwargs):
    return brain.dispatch(
        "brain.prepare_context",
        {"scope": "fixture", "exact_fact": {"subject": subject, "predicate": predicate}, **kwargs},
        READER,
    )


def test_exact_fact_is_sourced_and_ignores_unrelated_hits(brain):
    _, eid = seed(brain, "Turna", "kod", "mavi-201")
    seed(brain, "Turna", "etiket", "kirmizi-383")
    assert recall(brain, "  Turna  ") == {
        "answer": "mavi-201",
        "abstain": False,
        "reason": None,
        "sources": [eid],
    }
    assert recall(brain, predicate="telefon")["reason"] == "no_matching_evidence"


def test_temporal_recall_respects_valid_time_and_known_time(brain):
    old, first = seed(brain, "Turna", "kod", "mavi-201")
    pivot = brain.db.one("SELECT known_from FROM memories WHERE id=?", (old["id"],))["known_from"]
    _, latest = seed(brain, "Turna", "kod", "yeni-489", prior=old["id"], valid="2025-06-01")
    assert recall(brain)["sources"] == [latest]
    assert recall(brain, valid_at="2025-04-01")["sources"] == [first]
    assert recall(brain, valid_at="2025-07-01", known_at=pivot)["sources"] == [first]


def test_conflicting_values_abstain_without_revealing_disputed_value(brain):
    seed(brain, "Turna", "kod", "mavi-201")
    disputed, _ = seed(brain, "Turna", "kod", "yesil-229", kind="PROJECT_STATE")
    assert disputed["status"] == "disputed"
    result = recall(brain)
    assert result["reason"] == "conflicting_evidence"
    assert result["answer"] is None and result["sources"] == []
    assert "yesil-229" not in str(result)


def test_conflict_outside_clearance_is_not_disclosed(brain):
    _, source = seed(brain, "Turna", "kod", "mavi-201")
    seed(brain, "Turna", "kod", "yesil-229", kind="PROJECT_STATE", sensitivity=2)
    assert recall(brain)["sources"] == [source]


def test_missing_hidden_inferred_and_pending_are_not_answers(brain):
    seed(brain, "Other", "kod", "other-secret", scope="other")
    seed(brain, "High", "kod", "high-secret", sensitivity=2)
    seed(brain, "Inference", "kod", "model-guess", kind="MODEL_INFERENCE", actor="assistant")
    seed(brain, "Pending", "kod", "unapproved", commit=False)
    seed(brain, "Turna", "not", "related")
    for subject in ["Other", "High", "Inference", "Pending", "Turna", "Absent"]:
        result = recall(brain, subject)
        assert result["abstain"] and result["reason"] == "no_matching_evidence"
        assert result["answer"] is None and not result["sources"]
    with pytest.raises(Denied):
        recall(brain, "Other", scope="other")


@pytest.mark.parametrize(
    "args",
    [
        {"scope": None},
        {"scope": " "},
        {"since": "2025-01-01"},
        {"known_state": "not-used"},
        {"exact_fact": {"subject": " ", "predicate": "kod"}},
    ],
)
def test_exact_fact_rejects_ambiguous_packet_parameters(brain, args):
    with pytest.raises(ValueError):
        recall(brain, **args)


def test_long_value_not_silently_truncated(brain):
    seed(brain, "Turna", "kod", "x" * 800)
    assert recall(brain, budget=512)["reason"] == "evidence_over_budget"
    assert recall(brain, budget=3000)["answer"] == "x" * 800


def test_walk_from_natural_spelling_to_canonical_keys_without_guessing(brain):
    _, event = seed(brain, "Sazlık", "teslim kodu", "fixture-741")
    seed(brain, "Sazlık", "takip kodu", "unrelated-decoy", scope="other")
    assert recall(brain, "sazlik", "teslim_kodu")["abstain"]

    context = brain.dispatch(
        "brain.prepare_context",
        {"scope": "fixture", "query": "sazlik projesinin teslim kodu"},
        READER,
    )
    record = next(row for row in context["records"] if event in row["source_event_ids"])
    answer = recall(brain, record["subject"], record["predicate"])
    assert (answer["answer"], answer["sources"]) == ("fixture-741", [event])
    assert recall(brain, record["subject"], "takip kodu")["abstain"]
