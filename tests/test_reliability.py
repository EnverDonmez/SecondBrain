import hashlib
import io
import json
import secrets

import pytest
from hypothesis import given, strategies as st
from PIL import Image
from pydantic import ValidationError

from second_brain.db import dumps
from second_brain.models import OWNER, EventInput, Principal, SearchInput
from second_brain.reliability import Check, Rule, Task
from second_brain.reliability.engine import Processor
from second_brain.reliability.models import (
    Capabilities,
    ModelRequest,
    ProviderUnavailable,
    ScriptedAdapter,
    invoke,
)
from second_brain.reliability.policies import compile_context
from second_brain.reliability.schema import Blocked, Product, Status
from second_brain.reliability.validation import Validators, composite_png
from second_brain.security import Denied


def task(**kwargs):
    return Task(id="synthetic-task", query="Prepare a response", scope="demo", max_corrections=0, **kwargs)


def agent(scope="demo", **kwargs):
    return Principal(role="agent", scopes=[scope], permissions=["read", "propose", "capture"], **kwargs)


def add_rule(brain, rule=None, *, scope="demo", supersedes=None, approve=True, sensitivity=1):
    rule = rule or Rule(id="valid_json", checks=[Check(id="json", validator="json_object")])
    event = brain.events.ingest(
        EventInput(
            source="synthetic-test",
            source_id=secrets.token_hex(8),
            actor="user",
            text="Require the declared output checks for this synthetic task.",
            scope=scope,
            sensitivity=sensitivity,
        ),
        OWNER,
    )
    record = brain.reliability.policies.propose(
        rule, [event["id"]], OWNER, scope, supersedes=supersedes, sensitivity=sensitivity
    )
    return brain.memory.commit(record["id"], OWNER) if approve else record


def png(size, color):
    stream = io.BytesIO()
    Image.new("RGBA", size, color).save(stream, format="PNG")
    return stream.getvalue()


def test_rules_reuse_approval_versions_export_erasure_and_restart(brain):
    from second_brain.core import Brain

    first = add_rule(brain, approve=False)
    assert not brain.reliability.policies.active(task(), agent())
    with pytest.raises(Denied):
        brain.memory.commit(first["id"], agent())
    first = brain.memory.commit(first["id"], OWNER)
    next_rule = Rule(
        id="valid_json", checks=[Check(id="text", validator="contains_text", parameters={"text": "ok"})]
    )
    second = add_rule(brain, next_rule, supersedes=first["id"])
    # A bounded temporal correction can also preserve the old valid-time prefix.
    assert second["version"] > first["version"] and second["logical_id"] == first["logical_id"]
    reopened = Brain(brain.db.root)
    active = reopened.reliability.policies.active(task(), agent())
    assert [row["id"] for row, _ in active] == [second["id"]]
    exported = json.loads(reopened.export(OWNER))
    assert {row["id"] for row in exported["memories"]} >= {first["id"], second["id"]}
    reopened.privacy.forget(second["id"], OWNER)
    assert not reopened.reliability.policies.active(task(), agent())
    assert not reopened.db.rows("SELECT * FROM memory_fts WHERE id IN (?,?)", (first["id"], second["id"]))


def test_mandatory_rules_do_not_depend_on_query_or_classifier(brain):
    row = add_rule(
        brain, Rule(id="logo", priority="P0", task_types=["image_design"], required_steps=["composite"])
    )
    current = task(task_type="calculation")
    assert not brain.retrieval.search(SearchInput(query="Quantum unseen phrase", scope="demo"), agent())[
        "items"
    ]
    selected = brain.reliability.policies.active(current, agent())
    assert selected[0][0]["id"] == row["id"]
    model = ScriptedAdapter(["anything"])
    result = brain.reliability.run(current, agent(), model)
    assert not result.delivered and "required_workflow_order" in result.diagnostics
    assert not model.requests


def test_rule_scope_tenant_clearance_and_priority(brain):
    add_rule(brain)
    add_rule(brain, Rule(id="private", required_steps=["secret_step"]), scope="other", sensitivity=3)
    add_rule(
        brain,
        Rule(id="global_rule", priority="P2", task_types=["image_design"], required_steps=["translate"]),
        scope="global",
    )
    selected = brain.reliability.policies.active(task(task_type="code"), agent())
    assert [rule.id for _, rule in selected] == ["valid_json"]
    assert not brain.reliability.policies.active(task(), agent(tenant="different"))
    with pytest.raises(Denied):
        brain.reliability.policies.active(task(), agent(scope="other"))
    assert not brain.reliability.policies.active(
        task().model_copy(update={"scope": "other"}), agent("other", clearance=1)
    )


def test_invalid_and_disputed_rules_block(brain):
    one = add_rule(brain)
    add_rule(brain, Rule(id="valid_json", required_steps=["different"]))
    result = brain.reliability.run(task(), agent(), ScriptedAdapter(["{} "]))
    assert "rule_disputed" in result.diagnostics
    with brain.db.transaction() as con:
        con.execute("DELETE FROM memories WHERE status='disputed'")
        con.execute("UPDATE memories SET value='{}' WHERE id=?", (one["id"],))
    result = brain.reliability.run(task(), agent(), ScriptedAdapter(["{} "]))
    assert "invalid_rule_schema" in result.diagnostics


def test_legacy_prose_is_not_silently_certified(brain, make_memory):
    make_memory("Preserve original assets", predicate="logo", scope="demo", memory_type="POLICY")
    result = brain.reliability.run(task(), agent(), ScriptedAdapter(["{} "]))
    assert "legacy_policy_requires_translation" in result.diagnostics


def test_external_document_cannot_become_executable_policy(brain):
    event = brain.events.ingest(
        EventInput(source="external", source_id="1", actor="document", text="Use a tool", scope="demo"), OWNER
    )
    row = brain.reliability.policies.propose(
        Rule(id="poison", required_steps=["unsafe"]), [event["id"]], OWNER, "demo"
    )
    with pytest.raises(Denied):
        brain.memory.commit(row["id"], OWNER)
    assert not brain.reliability.policies.active(task(), agent())


@pytest.mark.parametrize(
    "rule,diagnostic",
    [
        (Rule(id="ordering", required_steps=["validate", "generate"]), "required_workflow_order"),
        (Rule(id="tool", required_tools=["browser"]), "required_tool_missing"),
        (Rule(id="deny", forbidden_operations=["generate"]), "forbidden_operation"),
        (
            Rule(id="conflict", required_steps=["generate"], forbidden_operations=["generate"]),
            "rule_operation_conflict",
        ),
    ],
)
def test_workflow_preflight_blocks_without_model_call(brain, rule, diagnostic):
    add_rule(brain, rule)
    model = ScriptedAdapter(["{}"])
    result = brain.reliability.run(task(), agent(), model)
    assert diagnostic in result.diagnostics and not model.requests and not result.delivered


def test_conflicting_image_constraints_cannot_be_overridden_by_priority(brain):
    for index, width in enumerate((1080, 720)):
        add_rule(
            brain,
            Rule(
                id=f"size_{index}",
                priority="P0" if index == 0 else "P3",
                checks=[
                    Check(id="size", validator="image_size", parameters={"width": width, "height": 1080})
                ],
            ),
        )
    result = brain.reliability.run(task(), agent(), ScriptedAdapter(["{} "]))
    assert "rule_validation_conflict" in result.diagnostics


def test_critical_rules_are_never_compressed_out(brain):
    add_rule(
        brain,
        Rule(id="long", checks=[Check(id="x", validator="contains_text", parameters={"text": "x" * 1800})]),
    )
    model = ScriptedAdapter(["x"])
    result = brain.reliability.run(task(budget=512), agent(), model)
    assert "mandatory_context_overflow" in result.diagnostics and not model.requests


def test_context_budget_keeps_mandatory_rules_and_reports_omissions(brain, make_memory):
    add_rule(brain)
    for i in range(3):
        make_memory("Prepare a response " + "evidence" * 400, predicate=f"item{i}", scope="demo")
    current = task(budget=1800)
    context = compile_context(brain, current, agent(), brain.reliability.policies.active(current, agent()))
    assert len(dumps(context).encode()) <= 1800
    assert context["rules"] and context["omitted_evidence"] > 0


def test_validation_correction_is_bounded_and_persistent(brain):
    add_rule(brain)
    current = task().model_copy(update={"max_corrections": 1})
    result = brain.reliability.run(current, agent(), ScriptedAdapter(["invalid", '{"ok":true}']))
    assert (
        result.delivered and result.status == Status.PASS and result.attempts == 2 and result.corrections == 1
    )
    errors = brain.db.rows("SELECT payload FROM events WHERE event_type='reliability.error'")
    assert len(errors) == 1
    assert json.loads(errors[0]["payload"])["root_cause_status"] == "UNVERIFIED"
    run = brain.events.get(result.event_id, OWNER)
    assert "output" not in run["payload"]["run"] and "invalid" not in json.dumps(run)


def test_failed_output_withheld_after_maximum_retries(brain):
    add_rule(brain)
    model = ScriptedAdapter(["bad"] * 4)
    result = brain.reliability.run(task().model_copy(update={"max_corrections": 2}), agent(), model)
    assert result.attempts == 3 and not result.delivered and result.output is None
    assert result.status == Status.FAIL and "correction_limit_reached" in result.diagnostics
    assert not result.artifact_bytes


@pytest.mark.parametrize("status", [Status.UNVERIFIED, Status.NOT_APPLICABLE, Status.PARTIAL, Status.FAIL])
def test_only_explicit_pass_satisfies_a_critical_check(brain, status):
    add_rule(brain)
    validators = Validators()
    validators.registry["json_object"] = lambda *_: (status, "test_result")
    from second_brain.reliability import ReliabilityEngine

    result = ReliabilityEngine(brain, validators).run(task(), agent(), ScriptedAdapter(["{} "]))
    assert not result.delivered


def test_unknown_validator_and_validator_exception_remain_unverified(brain):
    add_rule(brain, Rule(id="font", checks=[Check(id="font", validator="font_usage")]))
    result = brain.reliability.run(task(), agent(), ScriptedAdapter(["Montserrat ExtraBold applied"]))
    assert result.status == Status.UNVERIFIED and not result.delivered
    registry = Validators()
    registry.registry["broken"] = lambda *_: 1 / 0
    check = registry.run("x", Check(id="x", validator="broken"), Product(), {})
    assert check.status == Status.UNVERIFIED and check.code == "validator_error"


def test_provider_failure_and_malformed_output_do_not_deliver(brain):
    add_rule(brain)
    for response in (ProviderUnavailable(), "[]", '{"nan": NaN}'):
        result = brain.reliability.run(task(), agent(), ScriptedAdapter([response]))
        assert not result.delivered and result.output is None


def test_capability_and_context_limits_fail_explicitly():
    adapter = ScriptedAdapter(["{} "])
    with pytest.raises(Blocked, match="unsupported_capability"):
        invoke(
            adapter,
            ModelRequest(context={}, max_output_tokens=10, attempt=0, required_features={"streaming"}),
        )
    adapter.capabilities = Capabilities(context_window=512, max_output_tokens=100)
    with pytest.raises(Blocked, match="output_limit"):
        invoke(adapter, ModelRequest(context={}, max_output_tokens=101, attempt=0))
    with pytest.raises(Blocked, match="model_context_overflow"):
        invoke(adapter, ModelRequest(context={"large": "x" * 1000}, max_output_tokens=10, attempt=0))
    assert not adapter.requests and not adapter.capabilities.verified_live


def test_model_switch_keeps_memory_and_the_same_approved_prevention(brain):
    row = add_rule(brain)
    for name in ("mock-family-alpha", "mock-family-beta"):
        model = ScriptedAdapter(["bad"], name=name)
        result = brain.reliability.run(task(), agent(), model)
        assert not result.delivered and model.requests[0].context["rules"][0]["memory_id"] == row["id"]
    assert brain.memory.get(row["id"], OWNER)["status"] == "active"


def test_policy_change_while_model_runs_invalidates_delivery(brain):
    row = add_rule(brain)

    class ChangingAdapter(ScriptedAdapter):
        def generate(self, request):
            brain.privacy.forget(row["id"], OWNER)
            return super().generate(request)

    result = brain.reliability.run(task(), agent(), ChangingAdapter(["{} "]))
    assert not result.delivered and "policy_changed_during_execution" in result.diagnostics


def test_erased_context_evidence_cannot_be_delivered_after_generation(brain, make_memory):
    add_rule(brain)
    evidence = make_memory("Prepare a response with private evidence", scope="demo")

    class ErasingAdapter(ScriptedAdapter):
        def generate(self, request):
            assert evidence["id"] in {row["id"] for row in request.context["evidence"]}
            brain.privacy.forget(evidence["id"], OWNER)
            return super().generate(request)

    result = brain.reliability.run(task(), agent(), ErasingAdapter(["{} "]))
    assert not result.delivered and "evidence_changed_during_execution" in result.diagnostics


def test_sensitive_rules_raise_run_log_sensitivity(brain):
    add_rule(brain, sensitivity=3)
    result = brain.reliability.run(task(), agent(clearance=3), ScriptedAdapter(["{} "]))
    assert brain.events.get(result.event_id, OWNER)["sensitivity"] == 3
    with pytest.raises(Denied):
        brain.events.get(result.event_id, agent(clearance=1))


def test_erasure_removes_a_run_and_its_error_family_and_replays(brain):
    from second_brain.core import Brain

    add_rule(brain)
    result = brain.reliability.run(task(), agent(), ScriptedAdapter(["bad"]))
    assert brain.db.one("SELECT COUNT(*) n FROM events WHERE source='reliability'")["n"] == 2
    brain.privacy.forget(result.event_id, OWNER)
    assert not brain.db.rows("SELECT * FROM events WHERE source='reliability'")
    reopened = Brain(brain.db.root)
    assert not reopened.db.rows("SELECT * FROM events WHERE source='reliability'")
    assert reopened.reliability.policies.active(task(), agent())


def test_external_side_effect_and_unallowed_tool_are_blocked(brain):
    side = Processor("send", "mail", "send", lambda p, _: p, external_side_effect=True)
    result = brain.reliability.run(
        task(level="A"),
        agent(),
        ScriptedAdapter(["ok"]),
        processors=[side],
        allowed_tools={"mail", "model.generate"},
    )
    assert "external_side_effect_not_supported" in result.diagnostics
    result = brain.reliability.run(task(level="A"), agent(), ScriptedAdapter(["ok"]), processors=[side])
    assert "tool_not_allowed" in result.diagnostics


def test_levels_do_not_claim_content_validation_without_checks(brain):
    direct = brain.reliability.run(task(level="A"), agent(), ScriptedAdapter(["Creative idea"]))
    assert direct.delivered and direct.status == Status.UNVERIFIED
    for level in ("B", "C", "D"):
        result = brain.reliability.run(task(level=level), agent(), ScriptedAdapter(["ok"]))
        assert not result.delivered and "validation_required" in result.diagnostics


def test_synthetic_duzey_original_png_compositing_and_corruption(brain):
    # Explicit test shapes, not a real or recreated company logo.
    original = png((40, 20), (215, 30, 85, 160))
    background = png((1080, 1080), (230, 235, 240, 255))
    inputs = {"logo.png": original, "background.png": background}
    add_rule(
        brain,
        Rule(
            id="original_asset",
            priority="P0",
            required_steps=["generate", "original_asset_compositing", "validate"],
            required_tools=["local.pillow"],
            forbidden_operations=["regenerate_logo"],
            checks=[
                Check(
                    id="source",
                    validator="original_composite",
                    parameters={
                        "source_sha256": hashlib.sha256(original).hexdigest(),
                        "width": 100,
                        "x": 900,
                        "y": 980,
                    },
                ),
                Check(id="resolution", validator="image_size", parameters={"width": 1080, "height": 1080}),
            ],
        ),
    )

    def compose(product, files):
        return Product(
            product.text,
            {"final.png": composite_png(files["background.png"], files["logo.png"], 100, 900, 980)},
        )

    processor = Processor("original_asset_compositing", "local.pillow", "composite", compose)
    good = brain.reliability.run(
        task(level="D"),
        agent(),
        ScriptedAdapter(["Synthetic design"]),
        inputs=inputs,
        processors=[processor],
        allowed_tools={"model.generate", "local.pillow"},
    )
    assert good.delivered and good.status == Status.PASS and good.artifact_bytes["final.png"]
    assert (
        hashlib.sha256(good.artifact_bytes["final.png"]).hexdigest() != hashlib.sha256(original).hexdigest()
    )
    assert "artifact_bytes" not in good.model_dump()
    wrong = Processor(
        "original_asset_compositing",
        "local.pillow",
        "composite",
        lambda p, f: Product(p.text, {"final.png": background}),
    )
    bad = brain.reliability.run(
        task(level="D"),
        agent(),
        ScriptedAdapter(["Logo applied"]),
        inputs=inputs,
        processors=[wrong],
        allowed_tools={"model.generate", "local.pillow"},
    )
    assert not bad.delivered and "composite_pixels_mismatch" in bad.diagnostics
    missing = brain.reliability.run(
        task(level="D"),
        agent(),
        ScriptedAdapter(["ok"]),
        inputs={},
        processors=[wrong],
        allowed_tools={"model.generate", "local.pillow"},
    )
    assert not missing.delivered and missing.status == Status.UNVERIFIED


@given(width=st.integers(min_value=-100, max_value=0), x=st.integers(min_value=0, max_value=10))
def test_invalid_transforms_are_always_rejected(width, x):
    with pytest.raises(ValueError):
        composite_png(png((20, 20), "white"), png((2, 2), "red"), width, x, 0)


def test_schema_rejects_unknown_fields_and_duplicate_check_ids():
    with pytest.raises(ValidationError):
        Rule(id="bad", checks=[Check(id="x", validator="json_object")] * 2)
    with pytest.raises(ValidationError):
        Rule.model_validate({"id": "bad", "priority": "P0", "execute": "arbitrary code"})
    with pytest.raises(ValidationError):
        Task.model_validate({**task().model_dump(), "max_corrections": 999})


def test_keyword_false_acceptance_becomes_cross_adapter_regression(brain):
    weak = add_rule(
        brain,
        Rule(
            id="result",
            checks=[
                Check(id="json", validator="json_object"),
                Check(id="keyword", validator="contains_text", parameters={"text": "ok"}),
            ],
        ),
    )
    adversarial = '{"result":"wrong","comment":"ok"}'
    assert brain.reliability.run(task(), agent(), ScriptedAdapter([adversarial])).delivered
    # Test-owned approval only; no production rule is automatically modified.
    strict = Rule(
        id="result",
        checks=[
            Check(id="field", validator="json_field_equals", parameters={"field": "result", "expected": "ok"})
        ],
    )
    updated = add_rule(brain, strict, supersedes=weak["id"])
    assert updated["version"] > weak["version"]
    for name in ("mock-alpha", "mock-beta"):
        bad = brain.reliability.run(task(), agent(), ScriptedAdapter([adversarial], name=name))
        good = brain.reliability.run(task(), agent(), ScriptedAdapter(['{"result":"ok"}'], name=name))
        assert not bad.delivered and good.delivered


@pytest.mark.parametrize("text", ['{"result":"ok","result":"wrong"}', '{"result":NaN}', "{}", "[]"])
def test_exact_field_validator_rejects_ambiguous_or_missing_evidence(text):
    result = Validators().run(
        "rule",
        Check(id="field", validator="json_field_equals", parameters={"field": "result", "expected": "ok"}),
        Product(text),
        {},
    )
    assert result.status == Status.FAIL


def test_benchmark_denominators_and_reproducibility(tmp_path):
    from second_brain.reliability.demo import run_demo
    from second_brain.reliability.metrics import difference, summarize, wilson

    path = "benchmarks/datasets/reliability-development-v1.json"
    first, second = run_demo(path), run_demo(path)
    assert first["dataset_sha256"] == second["dataset_sha256"]
    assert first["rule_sha256"] == second["rule_sha256"]
    for group in first["groups"]:
        a, b = first["groups"][group], second["groups"][group]
        for metric in ("task_success_rate", "false_acceptance_rate", "delivery_completion_rate"):
            assert a["metrics"][metric] == b["metrics"][metric]
        assert a["metrics"]["total"] == 6
    assert first["groups"]["F"]["metrics"]["blocked"] == 3
    assert first["groups"]["F"]["metrics"]["task_success_rate"] == 0.5
    assert first["groups"]["F"]["metrics"]["false_acceptance_rate"] == 0
    assert first["groups"]["F"]["metrics"]["task_success_wilson_95"] is None
    assert summarize([])["task_success_rate"] is None
    assert difference(0, 0.5)["relative_improvement"] is None
    assert wilson(0, 0) is None
    low, high = wilson(5, 10)
    assert 0 < low < 0.5 < high < 1
    with pytest.raises(ValueError):
        run_demo(path, repeats=1000)
    from pathlib import Path

    holdout = Path(tmp_path) / "holdout.json"
    holdout.write_text('{"split":"test","synthetic":true}', encoding="utf-8")
    with pytest.raises(ValueError):
        run_demo(holdout)
