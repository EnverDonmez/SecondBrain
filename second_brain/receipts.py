"""Minimal server observations. Receiving context never proves instruction compliance."""

import hashlib

from .db import dumps
from .models import EventInput
from .security import require, audit


class Receipts:
    def __init__(self, brain):
        self.brain = brain

    def verified(self, identity, principal):
        return bool(
            self.brain.db.one(
                "SELECT 1 FROM audit WHERE tenant=? AND target=? AND action='receipt.recorded'",
                (principal.tenant, identity),
            )
        )

    def lookup(self, principal, scope, session, task, trigger, event_id):
        require(principal, "read", scope)
        key = hashlib.sha256(dumps([principal.id, scope, session, task]).encode()).hexdigest()
        child_key = hashlib.sha256(dumps([key, trigger, event_id]).encode()).hexdigest()
        rows = self.brain.db.rows(
            "SELECT id FROM events WHERE tenant=? AND source='task-observation' AND source_id=?",
            (principal.tenant, child_key),
        )
        for row in rows:
            if self.verified(row["id"], principal):
                return self.brain.events.get(row["id"], principal)
        return None

    def record(
        self, principal, *, scope, session, task, client, trigger, event_id, observation, sensitivity=1
    ):
        require(principal, "capture", scope, sensitivity)
        key = hashlib.sha256(dumps([principal.id, scope, session, task]).encode()).hexdigest()
        with self.brain.db.lock:
            root = self.brain.db.one(
                "SELECT e.id FROM events e WHERE tenant=? AND source='task-receipt' AND source_id=? "
                "AND EXISTS (SELECT 1 FROM audit a WHERE a.tenant=e.tenant AND a.target=e.id AND a.action='receipt.recorded')",
                (principal.tenant, key),
            )
            if root is None:
                root = self.brain.events.ingest(
                    EventInput(
                        source="task-receipt",
                        source_id=key,
                        event_type="task.receipt",
                        actor="system",
                        scope=scope,
                        sensitivity=sensitivity,
                        session_id=session,
                        text="Server-observed task receipt",
                        payload={
                            "task_id": task,
                            "correlation_id": key,
                            "client": client,
                            "subject_principal": principal.id,
                        },
                    ),
                    principal,
                )
                with self.brain.db.transaction() as con:
                    audit(con, principal, "receipt.recorded", root["id"])
            elif sensitivity > self.brain.events.get(root["id"], principal)["sensitivity"]:
                with self.brain.db.transaction() as con:
                    con.execute("UPDATE events SET sensitivity=? WHERE id=?", (sensitivity, root["id"]))
            previous = self.lookup(principal, scope, session, task, trigger, event_id)
            if previous:
                return {"receipt_id": root["id"], "observation_id": previous["id"], "duplicate": True}
            child_key = hashlib.sha256(dumps([key, trigger, event_id]).encode()).hexdigest()
            child = self.brain.events.ingest(
                EventInput(
                    source="task-observation",
                    source_id=child_key,
                    event_type="task.observation",
                    actor="system",
                    parent_id=root["id"],
                    session_id=session,
                    scope=scope,
                    sensitivity=sensitivity,
                    text="Server observation: " + trigger,
                    payload={
                        "receipt_id": root["id"],
                        "trigger": trigger,
                        "client_claims_are_unverified": True,
                        "client": client,
                        **observation,
                    },
                ),
                principal,
            )
            with self.brain.db.transaction() as con:
                audit(con, principal, "receipt.recorded", child["id"])
            return {"receipt_id": root["id"], "observation_id": child["id"], "duplicate": child["duplicate"]}

    def status(self, principal, scope=None):
        require(principal, "read", scope)
        # Existing EventStore applies tenant, scope and clearance before returning metadata.
        events = self.brain.events.list(principal, scope, limit=1000)
        roots = [e for e in events if e["event_type"] == "task.receipt" and self.verified(e["id"], principal)]
        observations = [
            e for e in events if e["event_type"] == "task.observation" and self.verified(e["id"], principal)
        ]
        from .policy_review import inventory

        contexts = [e for e in observations if e["payload"].get("context_returned")]
        validations = [e for e in observations if e["payload"].get("validator_ran")]
        clients = sorted({e["payload"].get("client", "unknown") for e in observations})
        last_validation = validations[0] if validations else None
        return {
            **inventory(self.brain, principal, scope),
            "receipts_in_recent_window": len(roots),
            "window_limit": 1000,
            "automatic_hook_observations": sum(
                e["payload"].get("entrypoint") == "lifecycle" for e in observations
            ),
            "manual_observations": sum(e["payload"].get("entrypoint") == "manual" for e in observations),
            "last_observation": observations[0] if observations else None,
            "last_usage_at": observations[0]["ingested_at"] if observations else None,
            "last_successful_context_at": contexts[0]["ingested_at"] if contexts else None,
            "observed_client_claims": clients,
            "connected_client_count": None,
            "connected_client_note": "HTTP is stateless; recent authenticated observations are not live connections",
            "automatic_context_requests": sum(
                e["payload"].get("entrypoint") == "lifecycle" for e in contexts
            ),
            "desktop_execution_verified": False,
            "last_validator": {
                "at": last_validation["ingested_at"],
                "result": last_validation["payload"].get("validation_result"),
                "run_event_id": last_validation["payload"].get("run_event_id"),
            }
            if last_validation
            else None,
            "controlled_responses_withheld": sum(
                e["payload"].get("entrypoint") == "controlled_validation"
                and e["payload"].get("delivery_blocked", False)
                for e in observations
            ),
            "external_violations_observed": sum(
                e["payload"].get("entrypoint") == "lifecycle"
                and e["payload"].get("validation_result") == "FAIL"
                for e in observations
            ),
            "delivery_modes": {"controlled_response": "enforced", "external_codex": "advisory"},
            "usage_origin": "This data directory only; synthetic acceptance uses a separate temporary database",
            "limitations": [
                "Hook request received is not proof of a real client launch",
                "Context returned is not proof of model adherence",
                "Counts cover a bounded recent event window, not all historical usage",
            ],
        }
