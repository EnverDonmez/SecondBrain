"""Scoped POLICY inspection; schema validity is not evidence of task compliance."""

from pydantic import ValidationError

from .models import MemoryType, SearchInput
from .reliability.policies import PREFIX
from .reliability.schema import Rule
from .reliability.validation import Validators
from .security import require


def inventory(brain, principal, scope=None, details=False):
    require(principal, "read", scope)
    where, args = brain.retrieval.where(SearchInput(scope=scope, memory_type=MemoryType.POLICY), principal)
    active = brain.db.one("SELECT COUNT(*) AS n FROM memories m WHERE " + where, args)["n"]  # noqa: S608
    clauses = [
        "m.tenant=?",
        "m.sensitivity<=?",
        "m.memory_type='POLICY'",
        "m.status IN ('candidate','disputed')",
        "m.known_to IS NULL",
    ]
    values = [principal.tenant, principal.clearance]
    if scope is not None:
        clauses.append("m.scope=?")
        values.append(scope)
    if "*" not in principal.scopes:
        clauses.append("m.scope IN (" + ",".join("?" for _ in principal.scopes) + ")")
        values.extend(principal.scopes)
    rows = brain.db.rows(
        "SELECT m.id FROM memories m WHERE " + " AND ".join(clauses) + " ORDER BY m.id",  # noqa: S608 -- fixed clauses, parameterized values
        values,
    )
    result = {"active_policy_count": active, "pending_policy_count": len(rows)}
    if not details:
        return result
    candidates = []
    for entry in rows[:50]:
        row = brain.memory.get(entry["id"], principal)
        sources = [brain.events.get(eid, principal) for eid in row["source_event_ids"]]
        rule = None
        issues = []
        try:
            if not row["predicate"].startswith(PREFIX):
                raise ValueError("legacy_policy_requires_translation")
            rule = Rule.model_validate_json(row["value"])
            if row["predicate"] != PREFIX + rule.id:
                raise ValueError("rule_identity_mismatch")
            unknown = [c.validator for c in rule.checks if c.validator not in Validators().registry]
            if unknown:
                issues.append("validator_unavailable")
            if any(s not in {"context", "generate", "validate", "deliver"} for s in rule.required_steps):
                issues.append("trusted_workflow_processors_required")
        except (ValidationError, ValueError):
            issues.append("schema_or_translation_review_required")
        candidates.append(
            {
                "id": row["id"],
                "scope": row["scope"],
                "status": row["status"],
                "predicate": row["predicate"],
                "value": row["value"][:12000],
                "value_truncated": len(row["value"]) > 12000,
                "rule": rule.model_dump() if rule else None,
                "source_evidence": [
                    {
                        "id": s["id"],
                        "actor": s["actor"],
                        "source": s["source"],
                        "text": s["text"][:2000],
                        "truncated": len(s["text"]) > 2000,
                        "authorship": "client_reported",
                    }
                    for s in sources[:10]
                ],
                "test_evidence": "UNVERIFIED; schema acceptance is not an executed workflow test",
                "issues": issues,
                "impact": "Approval may block controlled tasks without required processors; external clients remain advisory",
                "owner_actions": {
                    action: f"/api/memories/{row['id']}/{action}" for action in ("approve", "reject", "hide")
                },
            }
        )
    return {
        **result,
        "candidates": candidates,
        "truncated": len(rows) > 50,
        "approval_performed": False,
        "review_ui": "/",
        "rollback": "Owner hide preserves temporal history",
    }
