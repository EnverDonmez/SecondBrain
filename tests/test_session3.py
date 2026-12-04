import json

import pytest
from fastapi.testclient import TestClient

from second_brain.api import create_app
from second_brain.maintenance import rotate_owner
from second_brain.models import OWNER, EventInput, Principal
from second_brain.policy_review import inventory
from second_brain.receipts import Receipts
from second_brain.reliability import Check, Rule, Task
from second_brain.reliability.models import ScriptedAdapter
from second_brain.reliability.policies import Policies
from second_brain.security import Denied, create_token
from second_brain.service import service_lock


def test_rotation_lock_recovery_and_stale_rollback(tmp_path):
    root = tmp_path / "brain"
    create_app(root, run_worker=False)
    original = (root / "owner.token").read_bytes()
    with service_lock(root), pytest.raises(RuntimeError):
        rotate_owner(root)
    assert (root / "owner.token").read_bytes() == original
    result = rotate_owner(root)
    current = (root / "owner.token").read_bytes()
    assert current != original and len(current) == 64
    encrypted = next((root / "upgrade-backups").glob("*.enc")).read_bytes()
    assert original not in encrypted and current not in encrypted
    rotate_owner(root, result["rotation_id"])
    assert (root / "owner.token").read_bytes() == original
    with pytest.raises(ValueError, match="changed since"):
        rotate_owner(root, result["rotation_id"])
    with pytest.raises(ValueError, match="Invalid rotation"):
        rotate_owner(root, "../escape")


def test_rotation_revokes_owner_sessions_preserves_restricted_tokens(tmp_path):
    root = tmp_path / "brain"
    first = create_app(root, run_worker=False)
    old = (root / "owner.token").read_text().strip()
    principal = Principal(
        id="scoped", role="agent", scopes=["demo"], permissions=["read", "capture", "propose"], clearance=1
    )
    issued = create_token(first.state.brain.db, OWNER, "test", principal)
    with TestClient(first) as client:
        assert client.post("/api/login", json={"token": old}).status_code == 200
        cookie = client.cookies.get("brain_session")
    rotate_owner(root)
    second = create_app(root, run_worker=False)
    with TestClient(second) as client:
        client.cookies.set("brain_session", cookie)
        assert client.get("/api/runtime").status_code == 403
        assert client.get("/api/runtime", headers={"Authorization": "Bearer " + old}).status_code == 403
        assert (
            client.get("/api/runtime", headers={"Authorization": "Bearer " + issued["token"]}).status_code
            == 200
        )
        assert (
            client.get(
                "/api/runtime", headers={"Authorization": "Bearer " + (root / "owner.token").read_text()}
            ).status_code
            == 200
        )


def test_policy_review_scope_clearance_and_no_implicit_approval(brain):
    for scope, sensitivity in [("demo", 1), ("other", 1), ("demo", 3)]:
        source = brain.events.ingest(
            EventInput(
                source="synthetic",
                source_id=scope + str(sensitivity),
                actor="user",
                text="Tests must run",
                scope=scope,
                sensitivity=sensitivity,
            ),
            OWNER,
        )
        Policies(brain).propose(
            Rule(id="tests" + str(sensitivity), required_steps=["targeted_tests", "full_suite"]),
            [source["id"]],
            OWNER,
            scope,
            sensitivity=sensitivity,
        )
    agent = Principal(id="scoped", role="agent", scopes=["demo"], permissions=["read"], clearance=1)
    review = inventory(brain, agent, "demo", details=True)
    assert review["pending_policy_count"] == 1 and review["active_policy_count"] == 0
    assert review["candidates"][0]["issues"] == ["trusted_workflow_processors_required"]
    assert review["approval_performed"] is False
    assert inventory(brain, agent)["pending_policy_count"] == 1
    with pytest.raises(Denied):
        inventory(brain, agent, "other")
    with pytest.raises(Denied):
        brain.memory.commit(review["candidates"][0]["id"], agent)


def test_receipt_visibility_does_not_count_fake_events_or_claim_enforcement(brain):
    receipt = Receipts(brain)
    receipt.record(
        OWNER,
        scope="demo",
        session="demo",
        task="task",
        client="codex",
        trigger="Stop",
        event_id="1",
        observation={
            "entrypoint": "lifecycle",
            "validator_ran": True,
            "validation_result": "FAIL",
            "context_returned": True,
        },
    )
    brain.events.ingest(
        EventInput(
            source="fake",
            source_id="1",
            actor="system",
            scope="demo",
            event_type="task.observation",
            payload={"delivery_blocked": True},
        ),
        OWNER,
    )
    result = receipt.status(OWNER, "demo")
    assert result["external_violations_observed"] == 1
    assert result["controlled_responses_withheld"] == 0
    assert result["last_validator"]["result"] == "FAIL"
    assert result["desktop_execution_verified"] is False
    assert result["connected_client_count"] is None


def test_synthetic_acceptance_valid_invalid_receipt_and_policy_rollback(tmp_path):
    app = create_app(tmp_path / "acceptance", run_worker=False)
    brain = app.state.brain
    source = brain.events.ingest(
        EventInput(
            source="synthetic",
            source_id="approved-test-rule",
            actor="user",
            text="Synthetic result must equal ok",
            scope="demo",
        ),
        OWNER,
    )
    candidate = Policies(brain).propose(
        Rule(
            id="acceptance",
            checks=[
                Check(
                    id="result",
                    validator="json_field_equals",
                    parameters={"field": "result", "expected": "ok"},
                )
            ],
        ),
        [source["id"]],
        OWNER,
        "demo",
    )
    brain.memory.commit(candidate["id"], OWNER)
    owner = {"Authorization": "Bearer " + (brain.db.root / "owner.token").read_text()}
    with TestClient(app) as client:
        for value, delivered in [("ok", True), ("wrong", False)]:
            result = client.post(
                "/api/reliability/validate",
                headers=owner,
                json={
                    "task": {"id": value, "query": "synthetic", "scope": "demo"},
                    "output": json.dumps({"result": value}),
                },
            ).json()
            assert result["result"]["delivered"] is delivered
            assert bool(result["result"]["output"]) is delivered
            assert receipt_exists(brain, result["receipt"]["observation_id"])
        assert (
            client.get("/api/receipts?scope=demo", headers=owner).json()["controlled_responses_withheld"] == 1
        )
        assert client.get("/api/policies/review?scope=demo", headers=owner).json()["active_policy_count"] == 1
    brain.memory.hide(candidate["id"], OWNER)
    assert inventory(brain, OWNER, "demo")["active_policy_count"] == 0
    result = brain.reliability.run(
        Task(id="after-rollback", query="test", scope="demo", level="A"), OWNER, ScriptedAdapter(["anything"])
    )
    assert result.delivered


def receipt_exists(brain, identity):
    return bool(brain.db.one("SELECT 1 FROM audit WHERE action='receipt.recorded' AND target=?", (identity,)))
