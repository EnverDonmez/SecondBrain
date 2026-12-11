"""Owner-only, local, read-only preview of typed statement equivalence."""

import re
import sqlite3
import unicodedata
from contextlib import closing
from pathlib import Path
from typing import Literal

from .identity import keys
from .models import OWNER, now
from .security import risks
from .statement_equivalence import DATABASE_FIELDS, DB_CLAUSES, DB_NAME, ENGINES, same_value

FIELDS = {
    **dict.fromkeys(DATABASE_FIELDS, "database.engine"),
    "veritabanı": "database.engine",
    "veritabanı.motoru": "database.engine",
    "veri.tabanı.motoru": "database.engine",
    "backup.retention": "backup.retention",
    "backup.retention.period": "backup.retention",
    "yedek.saklama.süresi": "backup.retention",
    "yedek.saklama.suresi": "backup.retention",
    "report.export.format": "report.export.format",
    "rapor.dışa.aktarma.biçimi": "report.export.format",
    "report.import.format": "report.import.format",
    "rapor.içe.aktarma.biçimi": "report.import.format",
}
MEMORY_TYPES = ("USER_ASSERTED_FACT", "PROJECT_STATE", "DECISION")
TR_ASCII = str.maketrans("çğıöşü", "cgiosu")
UNITS = (
    dict.fromkeys(("gun", "day", "days"), "days")
    | dict.fromkeys(("hafta", "week", "weeks"), "weeks")
    | dict.fromkeys(("saat", "hour", "hours"), "hours")
)
QUANTITY = r"(?P<number>[1-9][0-9]{0,3}) (?P<unit>gun|hafta|saat|days?|weeks?|hours?)"
BACKUP_OBJECT = r"(?:yedekler|yedekleri|yedek(?:leme)? dosyalarini)"
RETENTION = (
    QUANTITY,
    BACKUP_OBJECT
    + " "
    + QUANTITY
    + r"(?: boyunca)? (?:sakliyoruz|saklariz|saklanir|tutuyoruz|tutulur|muhafaza ediyoruz|muhafaza edilir)",
    r"yedek(?:lerin)? saklama suresi " + QUANTITY + r"(?:dur|dir|tur|tir)?",
    r"(?:backups are (?:kept|retained) for |we (?:keep|retain) backups for )" + QUANTITY,
    r"backup retention(?: period)? (?:is|:) " + QUANTITY,
)
FILE_FORMAT = r"(?P<format>csv|tsv|json|xlsx|pdf|parquet|xml)"
DB_EXTRA = (
    r"(?:projenin )?veri ?tabani (?:motoru|motorumuz|altyapisi|altyapimiz|sistemi|sistemimiz) (?:olarak )?"
    + DB_NAME
    + r"(?: uzerine kurulu| kullaniyoruz)?",
    r"(?:projede )?verileri " + DB_NAME + r" ile sakliyoruz",
    r"the (?:project )?database engine is " + DB_NAME,
)
FLOW: dict[str, tuple[str, ...]] = {}
for field, direction, verb in (
    ("report.export.format", "disa", "export"),
    ("report.import.format", "ice", "import"),
):
    FLOW[field] = (
        FILE_FORMAT,
        r"(?:uygulamanin )?rapor(?:larin)? " + direction + r" aktarma (?:bicimi|formati) " + FILE_FORMAT,
        r"(?:uygulama )?raporlari "
        + FILE_FORMAT
        + r" (?:dosyasi )?olarak "
        + direction
        + r" (?:aktarir|aktaririz|aktariyoruz|aktariyor)",
        r"raporlar " + FILE_FORMAT + r" (?:dosyasi )?olarak " + direction + r" (?:aktarilir|aktariliyor)",
        r"(?:reports are " + verb + r"ed|we " + verb + r" reports) (?:as|in) " + FILE_FORMAT,
        r"report " + verb + r" format (?:is|:) " + FILE_FORMAT,
    )

# "Take out" alone is ambiguous. Accept it only with an explicit app source
# and a report object, and expose the rule exclusively for the export field.
FLOW["report.export.format"] += (
    r"(?:raporlari uygulamadan|uygulamadan raporlari) "
    + FILE_FORMAT
    + r" (?:dosyasi )?olarak (?:cikar(?:ir|iriz|iyoruz|iyor)|cikart(?:ir|iriz|iyoruz|iyor))",
)


Verdict = Literal["candidate_duplicate", "already_covered", "keep_separate", "abstain"]


def _literal(text: str) -> str | None:
    """Don't discard meaningful qualifiers, punctuation, or additional sentences."""
    if not 1 <= len(text) <= 512 or risks(text):
        return None
    text = unicodedata.normalize("NFC", text).strip()
    if not all(c.isprintable() for c in text):
        return None
    return " ".join(text.replace("İ", "i").lower().translate(TR_ASCII).removesuffix(".").split())


def structured_value(field: str, text: str) -> tuple[str, ...] | None:
    literal = _literal(text)
    if literal is None:
        return None
    if field == "database.engine":
        for engine_pattern in (*DB_CLAUSES, *map(re.compile, DB_EXTRA)):
            if match := engine_pattern.fullmatch(literal):
                return ("engine", ENGINES[match[1]])
    elif field == "backup.retention":
        for pattern in RETENTION:
            if match := re.fullmatch(pattern, literal):
                return ("exact", match["number"], UNITS[match["unit"]])
    else:
        for pattern in FLOW.get(field, ()):
            if match := re.fullmatch(pattern, literal):
                return (field, match["format"])
    return None


def compare_values(
    field: str, predicate: str, memory_type: str, subject: str, current: str, proposed: str
) -> tuple[Verdict, str]:
    a, b = structured_value(field, current), structured_value(field, proposed)
    if a is None or b is None:
        return "abstain", "unsupported_or_qualified_statement"
    if a != b:
        return "keep_separate", "different_structured_values"
    meta = {"predicate_key": predicate, "subject_key": subject, "memory_type": memory_type}
    if same_value(dict(meta, value=current), dict(meta, value=proposed)):
        return "already_covered", "existing_equivalence"
    return "candidate_duplicate", "same_structured_value"


def _report(verdict: Verdict, reason: str, field: str | None = None) -> dict:
    return {"mode": "preview_only", "verdict": verdict, "reason": reason, "field": field}


def preview(
    data: Path | str,
    *,
    scope: str,
    subject: str,
    predicate: str,
    value: str,
    sensitivity: int,
    memory_type: str,
    correction: bool = False,
    explicit_interval: bool = False,
) -> dict:
    """Local filesystem-owner preview only. Never captures or changes a memory."""
    if correction or explicit_interval:
        return _report("abstain", "correction_or_explicit_interval")
    if memory_type not in MEMORY_TYPES:
        return _report("abstain", "unsupported_memory_type")
    if not all(0 < len(v.strip()) <= 200 and v.isprintable() for v in (scope, subject, predicate)):
        raise ValueError("Scope, subject and predicate must be nonblank and at most 200 characters")
    if not 0 <= sensitivity <= 3:
        raise ValueError("Invalid sensitivity")
    db = (Path(data).resolve() / "brain.sqlite3").as_uri()
    instant = now()
    # No Brain or Database initialization: sqlite must not migrate, start a
    # service or create a missing DB. Hold one read snapshot across both queries.
    with closing(sqlite3.connect(db + "?mode=ro", uri=True, timeout=2)) as con:
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA query_only=ON")
        con.execute("BEGIN")
        skey, pkey = keys(con, OWNER.tenant, subject, predicate)
        field = FIELDS.get(pkey)
        if field is None:
            return _report("abstain", "unsupported_property")
        if structured_value(field, value) is None:
            return _report("abstain", "unsupported_or_qualified_statement", field)
        # Count conflicts first, including future versions and different types.
        # Do not choose a historical value after A -> B -> A or lower sensitivity.
        rows = con.execute(
            "SELECT status, trust, memory_type, sensitivity, valid_from, valid_to, "
            "approved_by, CASE WHEN length(value)<=512 THEN value ELSE NULL END AS value "
            "FROM memories WHERE tenant=? AND scope=? AND subject_key=? AND predicate_key=? "
            "AND known_to IS NULL AND status IN ('active','disputed') "
            "AND (valid_to IS NULL OR valid_to>?) LIMIT 2",
            (OWNER.tenant, scope, skey, pkey, instant),
        ).fetchall()
    if len(rows) != 1:
        return _report("abstain", "no_unique_current_statement", field)
    current = rows[0]
    if (
        current["status"] != "active"
        or current["trust"] != "user_asserted"
        or not (current["approved_by"] or "").startswith("direct-user:")
        or current["memory_type"] != memory_type
        or current["sensitivity"] != sensitivity
        or current["valid_to"] is not None
        or current["valid_from"] > instant
        or current["value"] is None
    ):
        return _report("abstain", "current_statement_has_different_metadata", field)
    verdict, reason = compare_values(field, pkey, memory_type, skey, current["value"], value)
    return _report(verdict, reason, field)
