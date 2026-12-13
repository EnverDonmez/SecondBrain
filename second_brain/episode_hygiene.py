"""Conservative episode selection and a local, aggregate-only maintenance report."""

import hmac
import json
import logging
import os
import sqlite3
from collections import Counter
from contextlib import closing
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path

from .capture import HOOKS
from .db import dumps
from .inbox import PUBLISHED_EPISODE
from .models import OWNER, timestamp
from .vault import Vault

WINDOW = 12
REPORT_LIMIT = 2000
BATCH_SIZE = 128
REPORT_KEY = "episode_hygiene.latest.v1"
LIFECYCLE_FIELDS = frozenset(
    {
        "hook_event_name",
        "hookEventName",
        "event_name",
        "session_id",
        "conversation_id",
        "item_id",
        "event_id",
        "timestamp",
        "cwd",
        "transcript_path",
        "permission_mode",
        "stop_hook_active",
        "reason",
        "source",
    }
)
HOOK_CLIENTS = frozenset({"codex", "claude-code", "gemini-cli", "cursor"})
TECHNICAL_KINDS = frozenset({"session.started", "session.turn_ended", "session.ended"})

# Never materialize oversized body/payload/metadata for this classifier. Such sources
# are kept, as are sources with linked assets even if their JSON snapshot is empty.
EVENT_COLUMNS = """
 e.id,e.tenant,e.source,e.event_type,e.actor,e.scope,e.sensitivity,e.session_id,
 e.conversation_id,e.parent_id,e.occurred_at,e.text='' AS empty_text,
 CASE WHEN length(e.payload)<=8192 THEN e.payload END AS payload,
 CASE WHEN length(e.metadata)<=4096 THEN e.metadata END AS metadata,
 (e.attachments!='[]' OR EXISTS(SELECT 1 FROM event_assets a WHERE a.event_id=e.id)) AS has_assets
"""


def enabled():
    return os.environ.get("SB_EPISODE_HYGIENE", "1") != "0"


def disposition(row, seen):
    """Omit only from the derived view. Never infer equivalence from similar prose."""
    if not row or row["has_assets"] or row["payload"] is None or row["metadata"] is None:
        return None
    try:
        payload, meta = json.loads(row["payload"]), json.loads(row["metadata"])
    except (ValueError, TypeError, RecursionError):
        return None
    if not isinstance(payload, dict) or not isinstance(meta, dict):
        return None
    source, path = row["source"], meta.get("capture_path")
    hook = meta.get("hook")
    if (
        source in HOOK_CLIENTS
        and path == "official_hook"
        and isinstance(hook, str)
        and HOOKS.get(hook) == (row["event_type"], row["actor"])
        and (payload.get("hook_event_name") or payload.get("hookEventName") or payload.get("event_name"))
        == hook
    ):
        if (
            row["actor"] == "system"
            and row["event_type"] in TECHNICAL_KINDS
            and row["empty_text"]
            and not row["parent_id"]
            and set(meta) <= {"capture_path", "hook", "coverage"}
            and payload.keys() <= LIFECYCLE_FIELDS
            and all(v is None or type(v) in (str, int, float, bool) for v in payload.values())
        ):
            return "technical"
        stable_id = payload.get("item_id") or payload.get("event_id")
    elif source == "codex-app-server" and path == "official_app_server":
        stable_id = payload.get("id")
        if stable_id != meta.get("item_id"):
            return None
    else:
        return None
    if not isinstance(stable_id, str) or not stable_id or not row["session_id"] or not row["conversation_id"]:
        return None
    # EventStore already rejects content-hash replays of the same source ID. This
    # covers a legacy/reimport alias only when the comparable payload is also exact.
    key = tuple(
        row[k]
        for k in (
            "tenant",
            "source",
            "event_type",
            "actor",
            "scope",
            "sensitivity",
            "session_id",
            "conversation_id",
            "parent_id",
            "occurred_at",
        )
    )
    # The persisted event hash contains source_id; compare full bounded content instead.
    if row.get("exact_text") is None:
        return None
    key += (stable_id, row["exact_text"], row["metadata"], row["payload"])
    if key in seen:
        return "exact_replay"
    seen.add(key)
    return None


def day_bounds(day, zone_context):
    start = datetime.combine(day, time.min, tzinfo=zone_context)
    end = datetime.combine(day + timedelta(days=1), time.min, tzinfo=zone_context)
    if zone_context is None:
        start, end = start.astimezone(), end.astimezone()
    return timestamp(start.isoformat()), timestamp(end.isoformat()), start.strftime("%z")


def source_rows(conn, start, end, cursor, limit):
    return conn.execute(
        "SELECT " + EVENT_COLUMNS + ",CASE WHEN length(e.text)<=2048 THEN e.text END AS exact_text "
        "FROM events e JOIN episode_index ei ON ei.event_id=e.id "
        "WHERE e.tenant=? AND e.occurred_at>=? AND e.occurred_at<? AND ei.quarantined=0 AND "
        "(e.occurred_at,e.id)>(?,?) AND " + PUBLISHED_EPISODE + " ORDER BY e.occurred_at,e.id LIMIT ?",
        (OWNER.tenant, start, end, *cursor, limit),
    ).fetchall()


def format_report(day, offset, scanned, technical, exact, truncated=False):
    return {
        "day": day.isoformat(),
        "utc_offset_at_start": offset,
        "scanned": scanned,
        "truncated": truncated,
        "kept": scanned - technical - exact,
        "technical": technical,
        "exact_replay": exact,
        "records_deleted": 0,
        "model_calls": 0,
    }


def scan(conn, day, zone_context):
    """Bounded read-only manual preview when no completed report exists."""
    start, end, offset = day_bounds(day, zone_context)
    rows = source_rows(conn, start, end, ("", ""), REPORT_LIMIT + 1)
    seen: set[tuple] = set()
    counts = Counter(disposition(dict(row), seen) or "kept" for row in rows[:REPORT_LIMIT])
    return format_report(
        day,
        offset,
        min(len(rows), REPORT_LIMIT),
        counts["technical"],
        counts["exact_replay"],
        truncated=len(rows) > REPORT_LIMIT,
    )


class DailyFingerprints:
    """Persist only keyed digests until a day completes; preserve replay counts across a restart."""

    def __init__(self, conn, day, key):
        self.conn, self.day, self.key = conn, day, key

    def digest(self, fingerprint):
        return hmac.digest(self.key, b"episode-review:" + dumps(fingerprint).encode(), "sha256")

    def __contains__(self, fingerprint):
        return bool(
            self.conn.execute(
                "SELECT 1 FROM episode_review_seen WHERE day=? AND digest=?",
                (self.day, self.digest(fingerprint)),
            ).fetchone()
        )

    def add(self, fingerprint):
        self.conn.execute(
            "INSERT OR IGNORE INTO episode_review_seen VALUES (?,?)",
            (self.day, self.digest(fingerprint)),
        )


def _due_day(conn, eligible, allow_start):
    pending = conn.execute(
        "SELECT day FROM episode_review_day WHERE day<=? AND (done=0 OR dirty=1) ORDER BY day LIMIT 1",
        (eligible.isoformat(),),
    ).fetchone()
    maximum = conn.execute("SELECT max(day) FROM episode_review_day").fetchone()[0]
    if maximum:
        next_day = date.fromisoformat(maximum) + timedelta(days=1)
    else:
        old = conn.execute("SELECT value FROM settings WHERE key=?", (REPORT_KEY,)).fetchone()
        if old:
            # Recheck the last v1 report once, then advance one day per completed report.
            next_day = date.fromisoformat(json.loads(old[0])["day"])
        elif allow_start:
            next_day = eligible
        else:
            return None
    if pending:
        return min(date.fromisoformat(pending["day"]), next_day)
    return next_day if next_day <= eligible else None


def _step(db, instant=None):
    """One transactional batch. Return (did_work, completed_report_or_none)."""
    if not enabled() or os.environ.get("SB_NIGHTLY_REVIEW", "1") == "0":
        return False, None
    local = datetime.now(UTC).astimezone() if instant is None else instant
    if local.tzinfo is None:
        raise ValueError("Nightly evaluation requires a timezone")
    allow_start = local.hour >= 3
    eligible = local.date() - timedelta(days=1 if allow_start else 2)
    idle_since = timestamp((local.astimezone(UTC) - timedelta(minutes=45)).isoformat())
    with db.connect() as conn:
        if _due_day(conn, eligible, allow_start) is None:
            return False, None
    with db.transaction() as conn:
        recent = conn.execute(
            "SELECT 1 FROM events WHERE tenant=? AND ingested_at>=? LIMIT 1", (OWNER.tenant, idle_since)
        ).fetchone()
        if recent:
            return False, None
        day = _due_day(conn, eligible, allow_start)
        if day is None:
            return False, None
        key = day.isoformat()
        conn.execute("INSERT OR IGNORE INTO episode_review_day(day) VALUES(?)", (key,))
        row = conn.execute("SELECT * FROM episode_review_day WHERE day=?", (key,)).fetchone()
        reset = bool(row["dirty"])
        start, end, offset = day_bounds(day, instant.tzinfo if instant is not None else None)
        cursor = ("", "") if reset or row["cursor_time"] is None else (row["cursor_time"], row["cursor_id"])
        rows = source_rows(conn, start, end, cursor, BATCH_SIZE + 1)
        seen = DailyFingerprints(conn, key, Vault(db.root).key)
        counts = Counter(disposition(dict(event), seen) or "kept" for event in rows[:BATCH_SIZE])
        scanned = (0 if reset else row["scanned"]) + min(BATCH_SIZE, len(rows))
        technical = (0 if reset else row["technical"]) + counts["technical"]
        exact = (0 if reset else row["exact_replay"]) + counts["exact_replay"]
        more = len(rows) > BATCH_SIZE
        last = rows[BATCH_SIZE - 1] if more else None
        conn.execute(
            "UPDATE episode_review_day SET dirty=0,done=?,cursor_time=?,cursor_id=?,"
            "scanned=?,technical=?,exact_replay=?,utc_offset=? WHERE day=?",
            (
                not more,
                last["occurred_at"] if last else None,
                last["id"] if last else None,
                scanned,
                technical,
                exact,
                offset,
                key,
            ),
        )
        if more:
            return True, None
        conn.execute("DELETE FROM episode_review_seen WHERE day=?", (key,))
        report = format_report(day, offset, scanned, technical, exact)
        previous = conn.execute("SELECT value FROM settings WHERE key=?", (REPORT_KEY,)).fetchone()
        if previous is None or json.loads(previous[0])["day"] <= key:
            conn.execute(
                "INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)", (REPORT_KEY, dumps(report))
            )
        return True, report


def nightly_tick(db, instant=None):
    return _step(db, instant)[1]


def worker(db, stop):
    while not stop.is_set():
        progressed = False
        try:
            progressed, _ = _step(db)
        except (OSError, ValueError, sqlite3.Error):
            logging.getLogger(__name__).warning("Local episode-hygiene report was not generated")
        except Exception:
            # Any other error (e.g. a malformed settings value) used to end the thread
            # silently; the report then never ran again until a restart.
            logging.getLogger(__name__).exception("Episode-hygiene step failed; retrying later")
        stop.wait(2 if progressed else 300)


def read_report(root, day=None):
    """Read stored completed counts or preview a date, never write to the database."""
    target = (Path(root).resolve() / "brain.sqlite3").as_uri()
    with closing(sqlite3.connect(target + "?mode=ro", uri=True)) as con:
        con.row_factory = sqlite3.Row
        if day is not None:
            row = con.execute(
                "SELECT * FROM episode_review_day WHERE day=? AND done=1 AND dirty=0", (day.isoformat(),)
            ).fetchone()
            if row:
                return format_report(
                    day, row["utc_offset"], row["scanned"], row["technical"], row["exact_replay"]
                )
            return scan(con, day, None)
        row = con.execute(
            "SELECT * FROM episode_review_day WHERE done=1 AND dirty=0 ORDER BY day DESC LIMIT 1"
        ).fetchone()
        if row:
            key = date.fromisoformat(row["day"])
            return format_report(
                key, row["utc_offset"], row["scanned"], row["technical"], row["exact_replay"]
            )
        return {"report": None}
