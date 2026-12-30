"""Reviewable declarative prevention, never arbitrary generated code execution."""

import hashlib
import json
import marshal
import secrets
import types
from typing import Literal

from pydantic import Field

from ..db import dumps
from ..models import EventInput, MemoryInput, MemoryType, StrictModel
from ..security import Denied, audit, require
from .schema import Product, Rule, Status
from .validation import Validators


class Case(StrictModel):
    text: str = Field(max_length=2000)
    should_pass: bool = Field(strict=True)


class Proposal(StrictModel):
    error_event_id: str = Field(pattern=r"^[0-9a-f]{32}$")
    kind: Literal[
        "executable_rule",
        "validator",
        "workflow_constraint",
        "context_requirement",
        "trusted_processor",
        "regression_test",
        "tool_restriction",
    ] = "executable_rule"
    expected: str = Field(min_length=1, max_length=2000)
    actual: str = Field(min_length=1, max_length=2000)
    root_cause_hypothesis: str = Field(min_length=1, max_length=2000)
    root_cause_status: Literal["UNVERIFIED", "VERIFIED"] = "UNVERIFIED"
    model_scope: list[str] = Field(default_factory=list, max_length=12)
    rule: Rule
    cases: list[Case] = Field(min_length=2, max_length=10)
    regression_id: str = Field(min_length=1, max_length=200)


def _portable(code):
    """Code object without file path and line positions, nested code included."""
    consts = tuple(_portable(c) if isinstance(c, types.CodeType) else c for c in code.co_consts)
    return code.replace(co_filename="", co_firstlineno=1, co_linetable=b"", co_consts=consts)


def _behaviour(fn, seen=None):
    # The digest follows what a validator executes: its own code and the module
    # functions it calls (e.g. a shared JSON parser), but not where the file lives
    # or on which line the function starts. marshal(fn.__code__) changed when the
    # checkout moved or a line was added above, and missed helper changes.
    seen = set() if seen is None else seen
    code = getattr(fn, "__code__", None)
    if code is None or id(code) in seen:
        return []
    seen.add(id(code))
    parts = [hashlib.sha256(marshal.dumps(_portable(code))).hexdigest()]
    names = set(code.co_names)
    for nested in code.co_consts:
        if isinstance(nested, types.CodeType):
            names |= set(nested.co_names)
    for name in sorted(names):
        helper = getattr(fn, "__globals__", {}).get(name)
        if isinstance(helper, types.FunctionType) and helper.__module__.startswith("second_brain"):
            parts += [name, *_behaviour(helper, seen)]
    return parts


def registry_digest(validators):
    return hashlib.sha256(
        dumps(
            {
                name: hashlib.sha256(dumps(_behaviour(fn)).encode()).hexdigest()
                for name, fn in sorted(validators.registry.items())
            }
        ).encode()
    ).hexdigest()


class Preventions:
    def __init__(self, brain, validators=None):
        self.brain = brain
        self.validators = validators or Validators()

    def get(self, identity, principal):
        memory = self.brain.memory.get(identity, principal)
        if memory["subject"] != "prevention" or memory["memory_type"] != "MODEL_INFERENCE":
            raise ValueError("Not a prevention candidate")
        return memory, Proposal.model_validate_json(memory["value"])

    def state(self, identity, principal):
        memory, _ = self.get(identity, principal)
        rows = self.brain.db.rows(
            "SELECT e.id,e.payload FROM events e WHERE e.tenant=? AND e.source='prevention-state' "
            "AND e.scope=? AND e.sensitivity<=? AND json_extract(e.payload,'$.candidate_id')=? "
            "AND EXISTS (SELECT 1 FROM audit a WHERE a.tenant=e.tenant AND a.target=e.id "
            "AND a.action='prevention.transition') ORDER BY e.ingested_at DESC,e.id DESC LIMIT 1",
            (principal.tenant, memory["scope"], principal.clearance, identity),
        )
        if not rows:
            return {"state": "UNVERIFIED", "revision": 0}
        return {**json.loads(rows[0]["payload"]), "state_event_id": rows[0]["id"]}

    def _state(self, identity, state, principal, previous, **details):
        memory, proposal = self.get(identity, principal)
        event = self.brain.events.ingest(
            EventInput(
                source="prevention-state",
                source_id=identity + ":" + str(previous["revision"] + 1),
                actor="system",
                event_type="prevention.state",
                parent_id=proposal.error_event_id,
                scope=memory["scope"],
                sensitivity=memory["sensitivity"],
                text="Prevention: " + state,
                payload={
                    "candidate_id": identity,
                    "state": state,
                    "revision": previous["revision"] + 1,
                    "proposal_sha256": hashlib.sha256(memory["value"].encode()).hexdigest(),
                    **details,
                },
            ),
            principal,
        )
        with self.brain.db.transaction() as con:
            audit(con, principal, "prevention.transition", event["id"], {"state": state})
        return self.state(identity, principal)

    def create(self, proposal: Proposal, principal):
        proposal = Proposal.model_validate(proposal.model_dump())
        error = self.brain.events.get(proposal.error_event_id, principal)
        require(principal, "propose", error["scope"], error["sensitivity"])
        if error["event_type"] != "reliability.error":
            raise ValueError("A real recorded error is required")
        if error["payload"].get("evaluation_split") != "development":
            raise ValueError("Only development errors may enter prevention learning")
        if not self.brain.db.one(
            "SELECT 1 FROM audit WHERE tenant=? AND target=? AND action='reliability.error.recorded'",
            (principal.tenant, error["id"]),
        ):
            raise ValueError("The error must be observed by the execution engine")
        # A model cannot assert that its root-cause hypothesis was independently verified.
        if proposal.root_cause_status != "UNVERIFIED":
            raise ValueError("Root cause verification requires separate evidence")
        memory = self.brain.memory.propose(
            MemoryInput(
                memory_type=MemoryType.MODEL_INFERENCE,
                subject="prevention",
                predicate="proposal:" + secrets.token_hex(16),
                value=proposal.model_dump_json(),
                scope=error["scope"],
                sensitivity=error["sensitivity"],
                source_event_ids=[error["id"]],
            ),
            principal,
        )
        self._state(memory["id"], "DETECTED", principal, {"revision": 0})
        return {"candidate_id": memory["id"], **self.state(memory["id"], principal)}

    def advance(self, identity, action, expected_revision, principal):
        with self.brain.db.lock:
            memory, proposal = self.get(identity, principal)
            require(principal, "propose", memory["scope"], memory["sensitivity"])
            current = self.state(identity, principal)
            if current.get("proposal_sha256") != hashlib.sha256(memory["value"].encode()).hexdigest():
                raise ValueError("Proposal content changed; create a new reviewed candidate")
            if current["revision"] != expected_revision:
                raise ValueError("Stale prevention revision")
            transitions = {
                "classify": ("DETECTED", "CLASSIFIED"),
                "propose": ("CLASSIFIED", "PROPOSED"),
                "review": ("TESTED", "REVIEW_PENDING"),
                "approve": ("REVIEW_PENDING", "APPROVED"),
                "activate": ("APPROVED", "ACTIVE"),
                "suspend": ("ACTIVE", "SUSPENDED"),
                "rollback": ("SUSPENDED", "ROLLED_BACK"),
            }
            if action in {"approve", "activate", "suspend", "rollback", "reject"}:
                require(principal, "approve", memory["scope"], memory["sensitivity"])
                if principal.role != "owner":
                    raise Denied("An authenticated owner must authorize this transition")
            if action == "reject":
                if current["state"] in {"ACTIVE", "SUSPENDED", "ROLLED_BACK"}:
                    raise ValueError("Suspend an active prevention before rollback")
                return self._state(identity, "REJECTED", principal, current)
            if action == "test":
                if current["state"] not in {"PROPOSED", "TEST_FAILED"}:
                    raise ValueError("Candidate is not ready for tests")
                if proposal.kind not in {"executable_rule", "validator"} or not proposal.rule.checks:
                    raise ValueError("Only registered declarative validator rules are testable here")
                if (
                    proposal.rule.required_steps
                    or proposal.rule.required_tools
                    or proposal.rule.forbidden_operations
                ):
                    raise ValueError("Workflow prevention needs a workflow-specific test harness")
                if not any(c.should_pass for c in proposal.cases) or not any(
                    not c.should_pass for c in proposal.cases
                ):
                    raise ValueError("Positive and negative evidence are both required")
                outcomes = []
                for case in proposal.cases:
                    checks = [
                        self.validators.run(proposal.rule.id, check, Product(case.text), {})
                        for check in proposal.rule.checks
                    ]
                    accepted = all(check.status == Status.PASS for check in checks)
                    determinate = all(check.status in {Status.PASS, Status.FAIL} for check in checks)
                    outcomes.append(
                        {
                            "expected_pass": case.should_pass,
                            "accepted": accepted,
                            "matched": determinate and accepted == case.should_pass,
                        }
                    )
                state = "TESTED" if all(row["matched"] for row in outcomes) else "TEST_FAILED"
                return self._state(
                    identity,
                    state,
                    principal,
                    current,
                    evidence=outcomes,
                    validator_digest=registry_digest(self.validators),
                )
            if action not in transitions or current["state"] != transitions[action][0]:
                raise ValueError("Invalid prevention transition")
            next_state = transitions[action][1]
            details = {
                k: current[k]
                for k in ("validator_digest", "evidence", "policy_memory_id", "approved_by")
                if k in current
            }
            if action in {"approve", "activate"} and details.get("validator_digest") != registry_digest(
                self.validators
            ):
                raise ValueError("Validator changed; new evidence is required")
            if action == "approve":
                details["approved_by"] = principal.id
            if action == "activate":
                authorization = self.brain.events.ingest(
                    EventInput(
                        source="prevention-approval",
                        source_id=identity,
                        event_type="prevention.approval",
                        actor="user",
                        parent_id=proposal.error_event_id,
                        scope=memory["scope"],
                        sensitivity=memory["sensitivity"],
                        text="Owner authorized tested prevention " + identity,
                    ),
                    principal,
                )
                rule = proposal.rule.model_copy(
                    update={
                        "id": "prevention_" + identity[:24],
                        "activation_candidate": identity,
                        "model_names": proposal.model_scope,
                    }
                )
                existing = self.brain.db.rows(
                    "SELECT id,value,source_event_ids FROM memories WHERE tenant=? AND scope=? "
                    "AND predicate=? AND status IN ('candidate','active') AND known_to IS NULL",
                    (principal.tenant, memory["scope"], "executable_rule:" + rule.id),
                )
                if existing:
                    if (
                        len(existing) != 1
                        or existing[0]["value"] != rule.model_dump_json()
                        or json.loads(existing[0]["source_event_ids"]) != [authorization["id"]]
                    ):
                        raise ValueError("A conflicting staged policy requires owner review")
                    policy = self.brain.memory.get(existing[0]["id"], principal)
                else:
                    policy = self.brain.reliability.policies.propose(
                        rule,
                        [authorization["id"]],
                        principal,
                        memory["scope"],
                        sensitivity=memory["sensitivity"],
                    )
                if policy["status"] != "active":
                    policy = self.brain.memory.commit(policy["id"], principal)
                if policy["status"] != "active":
                    raise ValueError("Policy could not be activated")
                details["policy_memory_id"] = policy["id"]
            if action == "suspend":
                self.brain.memory.hide(current["policy_memory_id"], principal)
            return self._state(identity, next_state, principal, current, **details)
