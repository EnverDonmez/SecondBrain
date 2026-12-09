"""Only lossless text normalization and allowlisted, complete factual clauses."""

import re
import unicodedata

from .language import folded

DATABASE_FIELDS = frozenset(
    {
        "database",
        "database.engine",
        "db.engine",
        "dbms",
        "veritabani",
        "veritabani.motoru",
        "veritabani.sistemi",
    }
)
ENGINES = {
    "sqlite": "sqlite",
    "postgres": "postgresql",
    "postgresql": "postgresql",
    "mysql": "mysql",
    "mariadb": "mariadb",
    "duckdb": "duckdb",
}
DB_NAME = r"(sqlite|postgresql|postgres|mysql|mariadb|duckdb)"
DB_CLAUSES = tuple(
    re.compile(s)
    for s in (
        DB_NAME,
        r"(?:bu projede )?(?:veritabani olarak )?" + DB_NAME + r" kullaniyoruz",
        r"(?:bu projede )?(?:veritabani olarak )?" + DB_NAME + r" kullanmaktayiz",
        r"(?:bu projede )?(?:veritabani olarak )?" + DB_NAME + r" kullaniliyor",
        r"(?:projenin |bu projenin )?veritabani(?: motoru)? " + DB_NAME,
        r"(?:we use |we are using |the database is )" + DB_NAME,
    )
)
LANG_ALIASES = {
    "turkce": "tr",
    "turkish": "tr",
    "turkce yanitlari tercih ediyorum": "tr",
    "yanitlar turkce olsun": "tr",
    "i prefer replies in turkish": "tr",
    "ingilizce": "en",
    "english": "en",
    "ingilizce yanitlari tercih ediyorum": "en",
    "yanitlar ingilizce olsun": "en",
    "i prefer replies in english": "en",
}


def typed_value(row):
    if row["memory_type"] not in {"USER_ASSERTED_FACT", "USER_PREFERENCE", "PROJECT_STATE", "DECISION"}:
        return None
    text = " ".join(folded(row["value"]).strip().rstrip(".!").split())
    field = folded(row["predicate_key"])
    if field in DATABASE_FIELDS:
        for clause in DB_CLAUSES:
            match = clause.fullmatch(text)
            if match:
                return "database", ENGINES[match[1]]
    if row["subject_key"] == "user" and field == "reply.language" and text in LANG_ALIASES:
        return "reply.language", LANG_ALIASES[text]
    return None


def same_value(left, right):
    # Do not collapse whitespace inside arbitrary values, IDs, quotations or code.
    if unicodedata.normalize("NFC", left["value"]) == unicodedata.normalize("NFC", right["value"]):
        return True
    a = typed_value(left)
    return a is not None and a == typed_value(right)
