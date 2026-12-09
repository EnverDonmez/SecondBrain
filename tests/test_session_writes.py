import json

from fastapi.testclient import TestClient

from second_brain.api import create_app
from second_brain.models import OWNER, EventInput, MemoryInput, Principal
from second_brain.security import create_token
from second_brain.session_writes import session_writes


def organize(brain, *, session="sample", scope="demo", sensitivity=1, target=None, suffix="one"):
    if target is None:
        evidence = brain.events.ingest(
            EventInput(
                source="fixture",
                source_id=f"evidence-{suffix}",
                scope=scope,
                text="SYNTHETIC_SECRET_VALUE",
                actor="user",
                sensitivity=sensitivity,
            ),
            OWNER,
        )
        target = brain.memory.commit(
            brain.memory.propose(
                MemoryInput(
                    scope=scope,
                    memory_type="USER_ASSERTED_FACT",
                    sensitivity=sensitivity,
                    subject=f"synthetic-{suffix}",
                    predicate="choice",
                    value="SYNTHETIC_SECRET_VALUE",
                    source_event_ids=[evidence["id"]],
                ),
                OWNER,
            )["id"],
            OWNER,
        )["id"]
    source = f"Organizing synthetic metadata {suffix}."
    brain.dispatch(
        "brain.remember",
        {
            "source": "fixture-conversation",
            "source_text": source,
            "actor": "assistant",
            "conversation_id": session,
            "scope": scope,
            "sensitivity": sensitivity,
            "facts": [],
            "change": {
                "operation": "organize",
                "id": target,
                "instruction": source,
                "topics": [f"fixture-{suffix}"],
            },
        },
        OWNER,
    )
    return target


def test_session_only_attributes_audited_writes_and_flags_later_changes(brain):
    target = organize(brain)
    organize(brain, session="neighbor", target=target, suffix="later")
    report = session_writes(brain, OWNER, "demo", "sample")
    assert len(report["writes"]) == 1
    row = report["writes"][0]
    assert row["memory_id"] == target and row["changed_fields"] == ["topics"]
    assert row["rollback_preview"] == "later_change_review_latest"
    assert "SYNTHETIC_SECRET_VALUE" not in json.dumps(report)
    assert "fixture-one" not in json.dumps(report)
    assert report["applied"] is False
    assert session_writes(brain, OWNER, "demo", "unknown")["writes"] == []


def test_preview_uses_one_scope_applies_no_writes_and_reports_limit(brain):
    organize(brain)
    organize(brain, scope="private", suffix="other")
    target = organize(brain, suffix="newest")

    def counts():
        return brain.db.one("SELECT COUNT(*) AS n FROM audit")["n"]

    before = counts()
    results = session_writes(brain, OWNER, "demo", "sample", 1)
    assert len(results["writes"]) == 1 and results["truncated"]
    assert results["writes"][0]["memory_id"] == target
    assert results["writes"][0]["rollback_preview"] == "review_previous_metadata"
    assert counts() == before


def test_session_preview_respects_source_and_target_clearance(brain):
    organize(brain, suffix="higher", sensitivity=2)
    low = OWNER.model_copy(update={"clearance": 1})
    assert session_writes(brain, low, "demo", "sample")["writes"] == []


def test_session_preview_http_is_owner_only_and_get_only(tmp_path):
    app = create_app(tmp_path / "preview-db", run_worker=False)
    brain = app.state.brain
    target = organize(brain)
    token = create_token(
        brain.db,
        OWNER,
        "preview-reader",
        Principal(id="reader", role="reader", scopes=["demo"], permissions=["read"], clearance=3),
    )["token"]
    owner_key = (tmp_path / "preview-db" / "owner.token").read_text().strip()
    headers = {"Authorization": "Bearer " + owner_key}
    url = "/api/session-writes"
    params = {"scope": "demo", "session_id": "sample"}
    with TestClient(app) as client:
        assert client.get(url, params=params).status_code == 403
        assert client.get(url, params=params, headers={"Authorization": "Bearer " + token}).status_code == 403
        reply = client.get(url, params=params, headers=headers)
        assert reply.status_code == 200
        assert reply.json()["writes"][0]["memory_id"] == target
        assert client.post(url, params=params, headers=headers).status_code == 405
        assert client.get(url, params={**params, "limit": 101}, headers=headers).status_code == 422
