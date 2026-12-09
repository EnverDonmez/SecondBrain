import json
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from second_brain.api import create_app
from second_brain.client_adapters import Lifecycle, lifecycle, render_hook_response
from second_brain.models import OWNER, ContextInput, EventInput, Principal
from second_brain.receipts import Receipts
from second_brain.reliability import Check, Rule, Task
from second_brain.reliability.models import ScriptedAdapter
from second_brain.reliability.prevention import Case, Preventions, Proposal
from second_brain.security import Denied, create_token


def agent():
    return Principal(
        id="synthetic-agent",
        role="agent",
        scopes=["demo"],
        permissions=["read", "propose", "capture"],
        clearance=1,
    )


def input_event(event="SessionStart", **values):
    return Lifecycle(
        session_id="test-session",
        task_id="test-task",
        event_id="test-event",
        event=event,
        scope="demo",
        query="synthetic task",
        **values,
    )


def create_error(brain):
    # A recorded failed validation, not a fabricated model claim.
    from tests.test_reliability import add_rule

    if not brain.db.one("SELECT 1 FROM memories WHERE memory_type='POLICY' AND scope='demo'"):
        add_rule(brain)
    brain.reliability.run(
        Task(id="case", query="task", scope="demo", max_corrections=0), agent(), ScriptedAdapter(["bad"])
    )
    return brain.db.one(
        "SELECT id FROM events WHERE event_type='reliability.error' ORDER BY ingested_at DESC LIMIT 1"
    )["id"]


def proposal(brain, weak=False, model_scope=None):
    return Proposal(
        error_event_id=create_error(brain),
        expected="result equals ok",
        actual="keyword only",
        root_cause_hypothesis="The keyword validator does not bind the result field",
        model_scope=model_scope or [],
        regression_id="keyword-false-acceptance",
        rule=Rule(
            id="new_prevention",
            priority="P0",
            checks=[
                Check(
                    id="field",
                    validator="contains_text" if weak else "json_field_equals",
                    parameters={"text": "ok"} if weak else {"field": "result", "expected": "ok"},
                )
            ],
        ),
        cases=[
            Case(text='{"result":"ok"}', should_pass=True),
            Case(text='{"result":"wrong","comment":"ok"}', should_pass=False),
        ],
    )


def advance(controller, identity, action, principal):
    return controller.advance(identity, action, controller.state(identity, principal)["revision"], principal)


def test_receipt_dedup_concurrency_no_context_pollution_and_erasure(brain):
    request = input_event()
    before = brain._prepare_task_context(
        ContextInput(query=request.query, scope="demo").model_dump(), agent()
    )
    with ThreadPoolExecutor(max_workers=4) as workers:
        responses = list(workers.map(lambda _: lifecycle(brain, request, agent()), range(8)))
    assert len({r["receipt"]["receipt_id"] for r in responses}) == 1
    assert brain.db.one("SELECT COUNT(*) n FROM events WHERE event_type='task.observation'")["n"] == 1
    repeated = brain._prepare_task_context(
        ContextInput(query=request.query, scope="demo", known_state=before["state"]).model_dump(), agent()
    )
    assert repeated["unchanged"]
    assert not brain.db.rows("SELECT * FROM episode_index")
    assert Receipts(brain).status(agent(), "demo")["automatic_hook_observations"] == 1
    brain.privacy.forget(responses[0]["receipt"]["receipt_id"], OWNER)
    assert not brain.db.rows("SELECT * FROM events WHERE source IN ('task-receipt','task-observation')")


def test_revision_change_and_compaction_never_reuse_stale_context(brain):
    first = lifecycle(brain, input_event(), agent())
    again = lifecycle(brain, input_event("UserPromptSubmit", known_state=first["context"]["state"]), agent())
    assert again["context"]["unchanged"]
    brain.events.ingest(
        EventInput(source="synthetic", source_id="new", text="synthetic task", scope="demo"), OWNER
    )
    changed = lifecycle(
        brain, input_event("UserPromptSubmit", known_state=first["context"]["state"]), agent()
    )
    assert not changed["context"]["unchanged"]
    compact = lifecycle(brain, input_event("PostCompact", known_state=changed["context"]["state"]), agent())
    assert not compact["context"]["unchanged"]
    with pytest.raises(ValueError):
        lifecycle(brain, input_event("ImaginaryEvent"), agent())


def test_prevention_positive_and_negative_evidence_owner_approval_and_rollback(brain):
    controller = Preventions(brain)
    created = controller.create(proposal(brain, model_scope=["mock-alpha"]), agent())
    identity = created["candidate_id"]
    for action in ("classify", "propose", "test", "review"):
        advance(controller, identity, action, agent())
    with pytest.raises(Denied):
        advance(controller, identity, "approve", agent())
    with pytest.raises(ValueError, match="Stale"):
        controller.advance(identity, "reject", 0, OWNER)
    advance(controller, identity, "approve", OWNER)
    active = advance(controller, identity, "activate", OWNER)
    assert active["approved_by"] == OWNER.id
    task = Task(id="x", query="task", scope="demo", max_corrections=0)
    rule_ids = [
        rule.id for _, rule in brain.reliability.policies.active(task, agent(), model_name="mock-alpha")
    ]
    assert any(rule.startswith("prevention_") for rule in rule_ids)
    other = [rule.id for _, rule in brain.reliability.policies.active(task, agent(), model_name="mock-beta")]
    assert not any(rule.startswith("prevention_") for rule in other)
    bad = brain.reliability.run(
        task, agent(), ScriptedAdapter(['{"result":"wrong","comment":"ok"}'], name="mock-alpha")
    )
    assert not bad.delivered
    advance(controller, identity, "suspend", OWNER)
    rolled = advance(controller, identity, "rollback", OWNER)
    assert rolled["state"] == "ROLLED_BACK"
    assert brain.memory.get(active["policy_memory_id"], OWNER)["known_to"] is not None
    brain.privacy.forget(identity, OWNER)
    assert not brain.db.rows("SELECT * FROM events WHERE source='prevention-state'")
    assert not brain.db.rows("SELECT * FROM audit WHERE action='prevention.transition'")


def test_a_weak_prevention_cannot_pass_negative_test_or_activate(brain):
    controller = Preventions(brain)
    identity = controller.create(proposal(brain, weak=True), agent())["candidate_id"]
    for action in ("classify", "propose", "test"):
        state = advance(controller, identity, action, agent())
    assert state["state"] == "TEST_FAILED"
    assert state["evidence"][0]["matched"] and not state["evidence"][1]["matched"]
    for action in ("review", "approve", "activate"):
        with pytest.raises(ValueError):
            advance(controller, identity, action, OWNER)


def test_fabricated_owner_state_is_not_a_transition(brain):
    controller = Preventions(brain)
    identity = controller.create(proposal(brain), agent())["candidate_id"]
    brain.events.ingest(
        EventInput(
            source="prevention-state",
            source_id="fake",
            event_type="prevention.state",
            text="owner approved",
            scope="demo",
            payload={"candidate_id": identity, "state": "ACTIVE", "revision": 999},
        ),
        agent(),
    )
    assert controller.state(identity, agent())["state"] == "DETECTED"


def test_http_controlled_delivery_and_runtime_are_actual_server_results(tmp_path):
    from pathlib import Path
    from tests.test_reliability import add_rule

    app = create_app(tmp_path, run_worker=False)
    add_rule(app.state.brain)
    token = create_token(app.state.brain.db, OWNER, "synthetic", agent())["token"]
    with TestClient(app) as client:
        headers = {"Authorization": "Bearer " + token}
        assert client.get("/api/runtime").status_code == 403
        runtime = client.get("/api/runtime", headers=headers).json()
        assert runtime["startup"]["opentelemetry_api_loaded"] == "1.45.2"
        failed = client.post(
            "/api/reliability/validate",
            headers=headers,
            json={"task": {"id": "http-test", "scope": "demo", "query": "task"}, "output": "bad"},
        )
        assert failed.status_code == 200 and failed.json()["result"]["output"] is None
        assert failed.json()["result"]["delivered"] is False
        assert client.get("/api/receipts?scope=demo", headers=headers).json()["last_observation"]["payload"][
            "delivery_blocked"
        ]
        assert (
            client.post("/api/client/lifecycle", headers=headers, json=input_event().model_dump()).status_code
            == 200
        )
        with pytest.raises(Denied):
            lifecycle(app.state.brain, input_event(), agent().model_copy(update={"scopes": ["other"]}))
    assert (Path(tmp_path) / "brain.sqlite3").exists()


def test_holdout_errors_cannot_enter_learning_and_validator_change_blocks_activation(brain):
    controller = Preventions(brain)
    candidate = proposal(brain)
    with brain.db.transaction() as con:
        con.execute(
            "UPDATE events SET payload=json_set(payload,'$.evaluation_split','test') WHERE id=?",
            (candidate.error_event_id,),
        )
    with pytest.raises(ValueError, match="development"):
        controller.create(candidate, agent())
    candidate = proposal(brain)
    identity = controller.create(candidate, agent())["candidate_id"]
    for action in ("classify", "propose", "test", "review"):
        advance(controller, identity, action, agent())
    controller.validators.registry["json_field_equals"] = lambda *_: ("PASS", "fabricated")
    with pytest.raises(ValueError, match="changed"):
        advance(controller, identity, "approve", OWNER)


def test_real_api_rejects_owner_impersonation_and_hook_config_preserves_other_handlers(tmp_path):
    from pathlib import Path
    import json
    from second_brain.client_config import install_codex_hooks

    app = create_app(tmp_path / "api", run_worker=False)
    controller = Preventions(app.state.brain)
    identity = controller.create(proposal(app.state.brain), agent())["candidate_id"]
    for action in ("classify", "propose", "test", "review"):
        state = advance(controller, identity, action, agent())
    token = create_token(app.state.brain.db, OWNER, "synthetic", agent())["token"]
    with TestClient(app) as client:
        headers = {"Authorization": "Bearer " + token}
        assert (
            client.post(
                f"/api/preventions/{identity}/approve",
                headers=headers,
                json={"expected_revision": state["revision"]},
            ).status_code
            == 403
        )
        assert (
            client.post(
                f"/api/preventions/{identity}/approve",
                headers=headers,
                json={"expected_revision": state["revision"], "role": "owner"},
            ).status_code
            == 422
        )
    project = Path(tmp_path) / "project"
    config = project / ".codex/hooks.json"
    config.parent.mkdir(parents=True)
    other = {
        "hooks": {"SessionStart": [{"hooks": [{"type": "command", "command": "existing-safe-handler"}]}]}
    }
    config.write_text(json.dumps(other), encoding="utf-8")
    install_codex_hooks(project, project / "client.token")
    first = config.read_bytes()
    assert json.loads(first)["hooks"]["SessionStart"][0] == other["hooks"]["SessionStart"][0]
    assert not install_codex_hooks(project, project / "client.token")["changed"]
    with pytest.raises(ValueError, match="different"):
        install_codex_hooks(project, project / "new.token")
    assert config.read_bytes() == first


def test_stop_lifecycle_runs_validator_without_claiming_external_delivery_control(brain):
    create_error(brain)
    marker = "RAW_ASSISTANT_OUTPUT_MUST_NOT_PERSIST"
    request = input_event("Stop").model_copy(update={"output": marker})
    response = lifecycle(brain, request, agent())
    assert response["validation"]["checks"]
    assert response["validation"]["status"] == "FAIL"
    assert response["delivery_enforced"] is False
    assert marker not in str(Receipts(brain).status(agent(), "demo"))


def test_interrupted_activation_is_not_published_and_can_recover(brain, monkeypatch):
    controller = Preventions(brain)
    identity = controller.create(proposal(brain), agent())["candidate_id"]
    for action in ("classify", "propose", "test", "review"):
        advance(controller, identity, action, agent())
    advance(controller, identity, "approve", OWNER)
    original = controller._state

    def interrupt(identity, state, *args, **kwargs):
        if state == "ACTIVE":
            raise OSError("Injected interruption before publication")
        return original(identity, state, *args, **kwargs)

    monkeypatch.setattr(controller, "_state", interrupt)
    with pytest.raises(OSError):
        advance(controller, identity, "activate", OWNER)
    assert controller.state(identity, OWNER)["state"] == "APPROVED"
    selected = brain.reliability.policies.active(
        Task(id="case", query="task", scope="demo"), agent(), model_name="mock-alpha"
    )
    assert not any(rule.activation_candidate == identity for _, rule in selected)
    monkeypatch.setattr(controller, "_state", original)
    assert advance(controller, identity, "activate", OWNER)["state"] == "ACTIVE"


def test_replayed_stop_is_idempotent_and_forged_receipt_does_not_count(brain):
    create_error(brain)
    request = input_event("Stop").model_copy(update={"output": "bad"})
    first = lifecycle(brain, request, agent())
    count = brain.db.one("SELECT COUNT(*) n FROM events WHERE event_type='reliability.run'")["n"]
    second = lifecycle(brain, request, agent())
    assert (
        second["receipt"]["duplicate"] and first["receipt"]["receipt_id"] == second["receipt"]["receipt_id"]
    )
    assert brain.db.one("SELECT COUNT(*) n FROM events WHERE event_type='reliability.run'")["n"] == count
    brain.events.ingest(
        EventInput(
            source="task-observation",
            source_id="fake",
            event_type="task.observation",
            scope="demo",
            text="I passed",
            payload={"entrypoint": "lifecycle", "validator_ran": True},
        ),
        agent(),
    )
    assert Receipts(brain).status(agent(), "demo")["automatic_hook_observations"] == 1
    with pytest.raises(ValueError, match="different payload"):
        lifecycle(brain, request.model_copy(update={"output": "{}"}), agent())


def test_postcompact_records_fresh_context_but_uses_codex_common_output(brain):
    started = lifecycle(brain, input_event(), agent())
    compact = lifecycle(brain, input_event("PostCompact", known_state=started["context"]["state"]), agent())
    assert compact["receipt"]["receipt_id"]
    assert not compact["context"]["unchanged"]
    assert render_hook_response("PostCompact", compact) == {}
    prompt = lifecycle(brain, input_event("UserPromptSubmit"), agent())
    assert not prompt["context"]["unchanged"]
    assert render_hook_response("UserPromptSubmit", prompt)["hookSpecificOutput"]["additionalContext"]
    assert render_hook_response("SessionStart", started)["hookSpecificOutput"]["additionalContext"]


def test_wire_context_uses_compact_utf8_without_changing_the_packet():
    context = {"records": [{"id": "first", "value": "Kırlangıç"}, {"id": "second", "value": "Çakıl"}]}
    receipt = {"receipt_id": "receipt"}
    rendered = render_hook_response("UserPromptSubmit", {"context": context, "receipt": receipt})
    payload = {"second_brain": context, "receipt": receipt, "mode": "advisory"}
    text = rendered["hookSpecificOutput"]["additionalContext"]
    assert json.loads(text) == payload
    assert text == json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
