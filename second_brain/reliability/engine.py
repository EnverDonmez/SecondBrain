"""Trusted ordered pipeline; no model-authored code or shell/tool dispatch."""

import copy
import secrets
import time
from collections.abc import Callable
from dataclasses import dataclass

from ..models import EventInput
from ..security import require, audit
from .models import UNVERIFIED_CLIENT_VERSION, ModelAdapter, ModelRequest, invoke, preflight
from .policies import Policies, compile_context, conflicts, context_is_current
from .schema import Blocked, Product, RunResult, Status, Task
from .validation import Validators

ERROR_CATEGORIES = frozenset(
    {
        "memory_retrieval_failure",
        "instruction_violation",
        "context_omission",
        "tool_misuse",
        "hallucination",
        "invalid_source",
        "outdated_information",
        "calculation_error",
        "code_failure",
        "format_violation",
        "artifact_corruption",
        "preference_violation",
        "workflow_violation",
        "validation_failure",
        "permission_violation",
        "provider_failure",
    }
)


@dataclass(frozen=True)
class Processor:
    name: str
    tool: str
    operation: str
    handler: Callable[[Product, dict[str, bytes]], Product]
    external_side_effect: bool = False


class ReliabilityEngine:
    def __init__(self, brain, validators=None):
        self.brain = brain
        self.policies = Policies(brain)
        self.validators = validators or Validators()

    def run(
        self,
        task: Task,
        principal,
        adapter: ModelAdapter,
        *,
        processors=(),
        inputs=None,
        allowed_tools=frozenset({"model.generate"}),
    ) -> RunResult:
        task = Task.model_validate(task.model_dump())
        require(principal, "read", task.scope, task.sensitivity)
        require(principal, "capture", task.scope, task.sensitivity)
        started = time.perf_counter()
        result = RunResult(
            run_id=secrets.token_hex(16),
            status=Status.UNVERIFIED,
            delivered=False,
            attempts=0,
            corrections=0,
            model=adapter.name,
            model_version=adapter.version,
        )
        inputs = dict(inputs or {})
        usage = []
        stages = ["context", "generate", *(p.name for p in processors), "validate", "deliver"]
        operations = {"context", "generate", "validate", "deliver", *(p.operation for p in processors)}
        tools = {"model.generate", *(p.tool for p in processors)}
        trace = []
        product = Product()
        selected = []
        context = {}
        failures: list[str] = []
        error_category = "memory_retrieval_failure"
        try:
            if len(stages) != len(set(stages)):
                raise Blocked("duplicate_workflow_stage")
            if tools - set(allowed_tools):
                raise Blocked("tool_not_allowed")
            if any(p.external_side_effect for p in processors):
                raise Blocked("external_side_effect_not_supported")
            # A client-submitted output has no verified model: model-scoped rules must
            # block (model_scope_unknown) instead of being skipped as "another model".
            model_name = (
                None if getattr(adapter, "version", None) == UNVERIFIED_CLIENT_VERSION else adapter.name
            )
            with self.brain.db.lock:
                selected = self.policies.active(task, principal, model_name=model_name)
                task = task.model_copy(
                    update={
                        "sensitivity": max([task.sensitivity, *(row["sensitivity"] for row, _ in selected)])
                    }
                )
                conflicts(selected)
                context = compile_context(self.brain, task, principal, selected)
                task = task.model_copy(
                    update={
                        "sensitivity": max(
                            [task.sensitivity, *(row["sensitivity"] for row in context["evidence"])]
                        )
                    }
                )
            error_category = "workflow_violation"
            for _, rule in selected:
                positions = [stages.index(step) if step in stages else -1 for step in rule.required_steps]
                if -1 in positions or positions != sorted(positions):
                    raise Blocked("required_workflow_order")
                if set(rule.required_tools) - tools:
                    raise Blocked("required_tool_missing")
                if set(rule.forbidden_operations) & (operations | set(stages)):
                    raise Blocked("forbidden_operation")
            features = frozenset(feature for _, rule in selected for feature in rule.required_capabilities)
            hard_checks = sum(len(rule.checks) for _, rule in selected if rule.priority in {"P0", "P1"})
            if task.level in {"B", "C", "D"} and not hard_checks:
                raise Blocked("validation_required")
            # Only P0/P1 checks block delivery, so a source check in a P2/P3 rule could
            # fail or stay UNVERIFIED while the output was still delivered.
            if task.level == "B" and not any(
                check.validator == "source_support"
                for _, rule in selected
                if rule.priority in {"P0", "P1"}
                for check in rule.checks
            ):
                raise Blocked("source_validation_required")
            for attempt in range(task.max_corrections + 1):
                request = ModelRequest(
                    context=copy.deepcopy(context),
                    max_output_tokens=task.max_output_tokens,
                    required_features=features,
                    attempt=attempt,
                    failure_codes=list(failures),
                )
                error_category = "provider_failure"
                preflight(adapter, request)
                result.attempts += 1
                result.corrections = attempt
                response = invoke(adapter, request)
                usage.append(
                    {
                        "input_tokens": response.input_tokens,
                        "output_tokens": response.output_tokens,
                        "cost": response.cost,
                    }
                )
                product = Product(text=response.text)
                trace.append({"attempt": attempt, "stage": "generate"})
                error_category = "tool_misuse"
                for processor in processors:
                    product = processor.handler(product, dict(inputs))
                    if not isinstance(product, Product):
                        raise Blocked("invalid_processor_product")
                    trace.append({"attempt": attempt, "stage": processor.name})
                # Validators get isolated copies; a validator cannot alter bytes
                # seen by another validator or the artifact returned to the caller.
                result.checks = [
                    self.validators.run(rule.id, check, copy.deepcopy(product), dict(inputs))
                    for _, rule in selected
                    for check in rule.checks
                ]
                trace.append({"attempt": attempt, "stage": "validate"})
                critical = {rule.id for _, rule in selected if rule.priority in {"P0", "P1"}}
                failed = [
                    check
                    for check in result.checks
                    if check.rule_id in critical and check.status != Status.PASS
                ]
                if task.level == "D" and not product.artifacts:
                    raise Blocked("artifact_required")
                if not failed:
                    with self.brain.db.lock:
                        current = self.policies.active(task, principal, model_name=model_name)
                        if not context_is_current(self.brain, task, principal, context):
                            raise Blocked("evidence_changed_during_execution")
                        if [(r["id"], r["value"]) for r, _ in current] != [
                            (r["id"], r["value"]) for r, _ in selected
                        ]:
                            raise Blocked("policy_changed_during_execution")
                        result.delivered = True
                        result.status = (
                            Status.UNVERIFIED
                            if not result.checks
                            else Status.PARTIAL
                            if any(c.status != Status.PASS for c in result.checks)
                            else Status.PASS
                        )
                        result.output = product.text
                        result.artifact_names = sorted(product.artifacts)
                        result.artifact_bytes = dict(product.artifacts)
                    break
                result.status = (
                    Status.FAIL if any(c.status == Status.FAIL for c in failed) else Status.UNVERIFIED
                )
                failures = sorted({check.code for check in failed})
                self._error(task, principal, result, "validation_failure", failures)
            if not result.delivered:
                result.diagnostics.extend(failures)
                result.diagnostics.append("correction_limit_reached")
        except Blocked as exc:
            result.diagnostics.append(str(exc))
            result.status = Status.UNVERIFIED
            self._error(task, principal, result, error_category, result.diagnostics)
        except Exception:
            # No retry of arbitrary exceptions or side effects; bounded validation
            # corrections are distinct from provider/network retry policy.
            result.status = Status.UNVERIFIED
            result.diagnostics.append("execution_error")
            self._error(task, principal, result, error_category, result.diagnostics)
        result.event_id = self.brain.events.ingest(
            EventInput(
                source="reliability",
                source_id=result.run_id,
                event_type="reliability.run",
                actor="system",
                text="Reliability run: " + result.status,
                scope=task.scope,
                sensitivity=task.sensitivity,
                payload={
                    "run": result.model_dump(exclude={"output", "event_id"}),
                    "trace": trace,
                    "rule_versions": [{"id": row["id"], "version": row["version"]} for row, _ in selected],
                    "context_refs": [row["id"] for row in context.get("evidence", [])],
                    "omitted_evidence": context.get("omitted_evidence"),
                    "usage": usage,
                    "latency_seconds": time.perf_counter() - started,
                },
            ),
            principal,
        )["id"]
        return result

    def _error(self, task, principal, result, category, codes):
        if category not in ERROR_CATEGORIES:
            raise ValueError("Unknown error category")
        event = self.brain.events.ingest(
            EventInput(
                source="reliability",
                source_id=result.run_id + ":" + secrets.token_hex(8),
                event_type="reliability.error",
                actor="system",
                text=category,
                scope=task.scope,
                sensitivity=task.sensitivity,
                payload={
                    "run_id": result.run_id,
                    "task_id": task.id,
                    "model": result.model,
                    "model_version": result.model_version,
                    "category": category,
                    "expected": "required checks pass before delivery",
                    "actual_codes": codes,
                    "root_cause_status": "UNVERIFIED",
                    "evaluation_split": task.evaluation_split,
                    "prevention_status": "review_required",
                    "attempt": result.attempts,
                },
            ),
            principal,
        )
        with self.brain.db.transaction() as con:
            audit(con, principal, "reliability.error.recorded", event["id"])
