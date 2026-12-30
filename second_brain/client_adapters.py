"""Client lifecycle transport; separate from a generation ModelAdapter."""

import hashlib
import hmac
import json
from typing import Literal

from pydantic import Field

from .models import ContextInput, StrictModel
from .receipts import Receipts
from .security import require, Denied

CODEX_EVENTS = frozenset(
    {
        "SessionStart",
        "UserPromptSubmit",
        "PreCompact",
        "PostCompact",
        "PreToolUse",
        "PostToolUse",
        "Stop",
        "SessionEnd",
    }
)
MANIFESTS = {
    "codex": {
        "events": sorted(CODEX_EVENTS),
        "mode": "advisory",
        "level": "L3-capable",
        "reference": "https://learn.chatgpt.com/docs/hooks",
        "tested_version": "0.171.0-alpha.13.2",
        "final_answer_enforcement": False,
    },
    "claude-code": {
        "events": ["SessionStart", "UserPromptSubmit", "PreToolUse", "PostToolUse", "Stop", "SessionEnd"],
        "mode": "unverified_adapter",
        "level": "L2-configurable",
        "final_answer_enforcement": False,
    },
    "gemini-cli": {
        "events": ["SessionStart", "BeforeAgent", "BeforeTool", "AfterTool", "AfterAgent", "SessionEnd"],
        "mode": "unverified_adapter",
        "level": "L2-configurable",
        "final_answer_enforcement": False,
    },
    "cursor": {
        "events": [
            "sessionStart",
            "beforeSubmitPrompt",
            "preToolUse",
            "postToolUse",
            "afterAgentResponse",
            "sessionEnd",
        ],
        "mode": "unverified_adapter",
        "level": "L2-configurable",
        "final_answer_enforcement": False,
    },
}


class Lifecycle(StrictModel):
    client: Literal["codex"] = "codex"
    client_version: str = Field(default="unknown", max_length=100)
    session_id: str = Field(min_length=1, max_length=200)
    task_id: str = Field(min_length=1, max_length=200)
    event_id: str = Field(min_length=1, max_length=200)
    event: str = Field(min_length=1, max_length=40)
    scope: str = Field(min_length=1, max_length=200)
    query: str = Field(default="Nerede kalmıştık?", max_length=2000)
    budget: int = Field(default=2400, ge=512, le=12000)
    known_state: str | None = Field(default=None, max_length=80)
    output: str | None = Field(default=None, max_length=50000)


def lifecycle(brain, request: Lifecycle, principal):
    # One server snapshot for revision, replay checks, context and local validation.
    with brain.db.lock:
        return _lifecycle(brain, request, principal)


def _lifecycle(brain, request: Lifecycle, principal):
    require(principal, "read", request.scope)
    require(principal, "capture", request.scope)
    if principal.role == "owner":
        raise Denied("Client hooks require a restricted agent token")
    if request.event not in CODEX_EVENTS:
        raise ValueError("Unsupported client lifecycle event")
    # Context state tokens carry an issue timestamp. Dedup uses the stable
    # reader/request/revision fingerprint, never that timestamped transport token.
    fingerprint = brain.context_state.fingerprint(
        ContextInput(query=request.query, scope=request.scope, budget=2400, automatic=True), principal
    )
    revision = fingerprint.hex()
    receipt_event = request.event_id + ":" + revision
    request_sha = hmac.digest(
        brain.vault.key, request.model_dump_json(exclude={"known_state"}).encode(), "sha256"
    ).hex()
    previous = Receipts(brain).lookup(
        principal, request.scope, request.session_id, request.task_id, request.event, receipt_event
    )
    if previous and previous["payload"].get("request_sha256") != request_sha:
        raise ValueError("Lifecycle event identity reused for a different payload")
    if previous and request.event == "Stop":
        run_id = previous["payload"].get("run_event_id")
        validation = brain.events.get(run_id, principal)["payload"]["run"] if run_id else None
        return {
            "receipt": {
                "receipt_id": previous["payload"]["receipt_id"],
                "observation_id": previous["id"],
                "duplicate": True,
            },
            "context": None,
            "validation": validation,
            "mode": "advisory",
            "delivery_enforced": False,
        }
    context = None
    if request.event in {"SessionStart", "UserPromptSubmit", "PostCompact"}:
        # Compaction and session initialization must never reuse a lost packet.
        known = request.known_state if request.event == "UserPromptSubmit" else None
        context = brain._prepare_task_context(
            ContextInput(
                query=request.query,
                scope=request.scope,
                budget=request.budget,
                known_state=known,
                automatic=True,
            ).model_dump(),
            principal,
        )
    observation = {
        "entrypoint": "lifecycle",
        "client_version": request.client_version,
        "memory_call_received": context is not None,
        "context_retrieved": context is not None,
        # PostCompact refreshes server state but Codex accepts no context there
        # (render_hook_response returns {}), so nothing is returned to the client.
        "context_returned": context is not None and request.event != "PostCompact",
        "client_consumption_verified": False,
        "integration_level": "L3-request-observed",
        "mode": "advisory",
        "rule_applied": False,
        "validator_ran": False,
        "delivery_blocked": False,
        "request_sha256": request_sha,
        "memory_revision": revision,
    }
    sensitivity = 1
    validation = None
    if request.event == "Stop" and request.output is not None:
        from .reliability import Task
        from .reliability.models import ScriptedAdapter

        result = brain.reliability.run(
            Task(
                id=hashlib.sha256(request.task_id.encode()).hexdigest(),
                scope=request.scope,
                query=request.query,
                level="A",
                max_corrections=0,
            ),
            principal,
            ScriptedAdapter([request.output], name="client-submitted", version="unverified-client-output"),
        )
        validation = result.model_dump(exclude={"output"})
        sensitivity = brain.events.get(result.event_id, principal)["sensitivity"]
        observation.update(
            validator_ran=bool(result.checks),
            validation_result=result.status,
            controlled_response_blocked=not result.delivered,
            external_client_delivery_enforced=False,
            run_event_id=result.event_id,
        )
    if context:
        refs = context.get("records", [])
        # Fetch only authorized metadata for log classification, not source contents.
        sensitivity = max([1, *(brain.memory.get(row["id"], principal)["sensitivity"] for row in refs)])
        observation.update(
            context_unchanged=context.get("unchanged", False),
            context_complete=context.get("policy_context_complete", False),
            record_ids=[row["id"] for row in refs],
            mandatory_rule_ids=[row["id"] for row in refs if row["memory_type"] == "POLICY"],
        )
    receipt = Receipts(brain).record(
        principal,
        scope=request.scope,
        session=request.session_id,
        task=request.task_id,
        client=request.client,
        trigger=request.event,
        event_id=receipt_event,
        observation=observation,
        sensitivity=sensitivity,
    )
    if validation:
        with brain.db.transaction() as con:
            con.execute(
                "UPDATE events SET parent_id=? WHERE id=?", (receipt["receipt_id"], validation["event_id"])
            )
    return {
        "receipt": receipt,
        "context": context,
        "validation": validation,
        "mode": "advisory",
        "delivery_enforced": False,
    }


def hook_payload(payload, scope, version="unknown"):
    event = payload.get("hook_event_name", "")
    session = str(payload.get("session_id", "unknown"))
    # Turn IDs are preferred. A prompt hash is a fallback identity, never a logged prompt.
    turn = str(payload.get("turn_id") or hashlib.sha256(str(payload.get("prompt", "")).encode()).hexdigest())
    event_id = str(payload.get("event_id") or payload.get("tool_use_id") or turn + ":" + event)
    output = payload.get("last_assistant_message") if event == "Stop" else None
    return Lifecycle(
        client_version=version,
        session_id=session,
        task_id=turn,
        event_id=event_id,
        output=output[:50000] if isinstance(output, str) else None,
        event=event,
        scope=scope,
        query=str(payload.get("prompt") or "Nerede kalmıştık?")[:2000],
    )


def render_hook_response(event, response):
    if event == "PostCompact":
        # Codex accepts common fields only for PostCompact. The service has
        # already recorded the event; UserPromptSubmit or SessionStart will
        # fetch and deliver fresh context before the next model turn.
        return {}
    context = response.get("context")
    if context is None:
        if response.get("validation"):
            return {
                "systemMessage": "Second Brain validation: "
                + response["validation"]["status"]
                + " (advisory; external client delivery is not blocked)."
            }
        return {}
    return {
        "hookSpecificOutput": {
            "hookEventName": event,
            "additionalContext": json.dumps(
                {"second_brain": context, "receipt": response["receipt"], "mode": "advisory"},
                ensure_ascii=False,
                separators=(",", ":"),
            ),
        }
    }
