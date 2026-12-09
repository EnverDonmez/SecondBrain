"""Owner-only preview of memory writes with durable conversation audit evidence."""

import json

from .models import Principal
from .security import Denied, require

FIELDS = ("status", "known_to", "topics", "related_memory_ids")
OPERATIONS = {"organize", "approve", "reject", "hide"}


def session_writes(brain, principal: Principal, scope: str, session_id: str, limit: int = 50) -> dict:
    require(principal, "admin", scope)
    require(principal, "read", scope)
    if principal.role != "owner":
        raise Denied("Session write preview requires the owner")
    if not scope.strip() or not session_id.strip() or len(session_id) > 200 or not 1 <= limit <= 100:
        raise ValueError("Provide an exact scope, session identifier, and limit from 1 to 100")

    # Filter before limiting. Joining the actual source event (not a timestamp or
    # receipt) prevents unproved writes from being attributed to this session.
    rows = brain.db.rows(
        """
        SELECT a.target, a.created_at, a.details, m.memory_type,
               m.status, m.known_to, m.topics, m.related_memory_ids,
               EXISTS (
                   SELECT 1 FROM audit later
                   WHERE later.tenant=a.tenant AND later.target=a.target
                   AND later.rowid>a.rowid AND later.action LIKE 'memory.%'
               ) AS later_write
        FROM audit a
        JOIN events e ON e.tenant=a.tenant
             AND e.id=json_extract(
                 CASE WHEN json_valid(a.details) THEN a.details ELSE '{}' END, '$.source_event_id'
             )
        JOIN memories m ON m.tenant=a.tenant AND m.id=a.target AND m.scope=e.scope
        WHERE a.tenant=? AND a.action='memory.conversation_change'
          AND e.scope=? AND (e.session_id=? OR e.conversation_id=?)
          AND e.sensitivity<=? AND m.sensitivity<=?
        ORDER BY a.rowid DESC LIMIT ?
        """,
        (
            principal.tenant,
            scope,
            session_id,
            session_id,
            principal.clearance,
            principal.clearance,
            limit + 1,
        ),
    )
    entries = []
    for row in rows[:limit]:
        metadata = json.loads(row["details"])
        operation = metadata.get("operation")
        if operation not in OPERATIONS:
            continue
        before, after = metadata.get("before"), metadata.get("after")
        changed = []
        review = "insufficient_evidence"
        if (
            isinstance(before, dict)
            and isinstance(after, dict)
            and all(field in before and field in after for field in FIELDS)
        ):
            changed = [field for field in FIELDS if before[field] != after[field]]
            current = {
                "status": row["status"],
                "known_to": row["known_to"],
                "topics": json.loads(row["topics"]),
                "related_memory_ids": json.loads(row["related_memory_ids"]),
            }
            if row["later_write"] or any(current[field] != after[field] for field in FIELDS):
                review = "later_change_review_latest"
            elif not changed:
                review = "no_change_to_review"
            elif operation == "organize":
                review = "review_previous_metadata"
            else:
                review = "review_memory_history"
        entries.append(
            {
                "memory_id": row["target"],
                "memory_type": row["memory_type"],
                "operation": operation,
                "at": row["created_at"],
                "changed_fields": changed,
                "rollback_preview": review,
            }
        )
    return {
        "scope": scope,
        "session_id": session_id,
        "writes": entries,
        "truncated": len(rows) > limit,
        "coverage": "audited_conversation_memory_changes_only",
        "applied": False,
    }
