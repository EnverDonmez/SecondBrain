"""Exact, source-backed recall; never substitutes a generated or ranked guess."""

import json

from .db import dumps
from .models import ContextInput, ExactFact, MemoryType, Principal, SearchInput, now

KINDS = (
    MemoryType.USER_ASSERTED_FACT,
    MemoryType.USER_PREFERENCE,
    MemoryType.DECISION,
    MemoryType.PROJECT_STATE,
)
ABSTENTION = "Bellekte doğrulayamadım."


def recall_fact(brain, principal: Principal, request: ContextInput, fact: ExactFact) -> dict:
    def abstain(reason):
        return {"answer": None, "abstain": True, "reason": reason, "message": ABSTENTION, "sources": []}

    # One snapshot and one effective instant for all types. These are exact
    # canonical keys, not text similarity. Existing tenant/scope/clearance and
    # bitemporal filters apply before looking for conflicts.
    observed = now()
    # Context packets for a project include global preferences and policies, so
    # exact recall in a project also reads the global scope. A value that differs
    # between the two scopes is a conflict, not a choice.
    scopes = [request.scope]
    if request.scope not in (None, "global") and principal.permits_scope("global"):
        scopes.append("global")
    searches = [
        SearchInput(
            scope=scope,
            subject=fact.subject,
            predicate=fact.predicate,
            valid_at=request.valid_at or observed,
            known_at=request.known_at or observed,
        )
        for scope in scopes
    ]
    search = searches[0]
    with brain.db.lock:
        rows = []
        for scoped in searches:
            where, args = brain.retrieval.where(scoped, principal)
            found = brain.db.rows(
                "SELECT m.id,m.status,m.value,m.source_event_ids FROM memories m WHERE "  # noqa: S608 -- fixed parameterized ACL predicate
                + where
                + " AND m.trust='user_asserted' AND m.memory_type IN (?,?,?,?) LIMIT 101",
                (*args, *KINDS),
            )
            if len(found) > 100:
                return abstain("evidence_window_incomplete")
            brain.retrieval.mark_disputes(found, scoped, principal)
            rows += found
        if any(row.get("review_required") for row in rows):
            return abstain("conflicting_evidence")
        ids = [row["id"] for row in rows]
        receipts = []
        if ids:
            receipts = brain.db.rows(
                "SELECT r.event_id FROM statement_receipts r JOIN events e ON e.id=r.event_id "
                "JOIN memories m ON m.id=r.memory_id WHERE r.tenant=? AND e.tenant=r.tenant AND e.scope=m.scope "
                "AND e.sensitivity<=? AND r.accepted_at<=? AND e.ingested_at<=? AND e.occurred_at<=? "
                "AND r.memory_id IN (SELECT value FROM json_each(?)) ORDER BY r.accepted_at DESC,r.event_id LIMIT 12",
                (
                    principal.tenant,
                    principal.clearance,
                    search.known_at,
                    search.known_at,
                    search.valid_at,
                    dumps(ids),
                ),
            )
    support = [(row["value"], json.loads(row["source_event_ids"])) for row in rows]
    support = [(value, sources) for value, sources in support if sources]
    values = {value for value, _ in support}
    if not values:
        return abstain("no_matching_evidence")
    if len(values) != 1:
        return abstain("conflicting_evidence")
    result = {
        "answer": next(iter(values)),
        "abstain": False,
        "reason": None,
        "sources": sorted({source for _, sources in support for source in sources}),
    }
    if len(dumps(result).encode("utf-8")) > request.budget:
        return abstain("evidence_over_budget")
    added = 0
    for receipt in receipts:
        event_id = receipt["event_id"]
        if event_id not in result["sources"]:
            trial = {**result, "sources": sorted([*result["sources"], event_id])}
            if len(dumps(trial).encode("utf-8")) <= request.budget:
                result = trial
                added += 1
                if added == 3:
                    break
    return result
