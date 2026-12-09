"""Disposable FTS layouts; canonical text and evidence IDs never move."""

import sqlite3
from contextlib import closing

SPECS = (
    ("memory_fts", "search_text"),
    ("episode_fts", "text"),
)
COMPACT = ", content='', contentless_delete=1, contentless_unindexed=1"


def compact_supported():
    try:
        with closing(sqlite3.connect(":memory:")) as probe:
            probe.execute("CREATE VIRTUAL TABLE fts_probe USING fts5(id UNINDEXED, text" + COMPACT + ")")
            probe.execute("INSERT INTO fts_probe VALUES ('source', 'token')")
            if probe.execute("SELECT id,text FROM fts_probe WHERE fts_probe MATCH 'token'").fetchone() != (
                "source",
                None,
            ):
                return False
            probe.execute("DELETE FROM fts_probe")
            return True
    except sqlite3.OperationalError:
        return False


def layout(con):
    return tuple(
        "contentless_delete=1"
        in con.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (name,)).fetchone()[0]
        for name, _ in SPECS
    )


def configure(con, *, compact):
    """Run inside an owned transaction; retain the original rowids and canonical sources."""
    state = layout(con)
    if state == (compact, compact):
        return False
    for (name, column), was_compact in zip(SPECS, state, strict=True):
        if compact == was_compact:
            continue
        # Do not ALTER a contentless-unindexed virtual table: some SQLite
        # builds leave its auxiliary unindexed-content table at the old name.
        con.execute("CREATE TEMP TABLE sb_fts_stage (rowid INTEGER PRIMARY KEY,id TEXT,body TEXT)")
        if compact:
            con.execute(
                f"INSERT INTO sb_fts_stage SELECT rowid,id,{column} FROM {name}"  # noqa: S608
            )
        else:
            con.executemany(
                "INSERT INTO sb_fts_stage VALUES (?,?,?)", reindexed_rows(con, name, keep_rowids=True)
            )
        old_count = con.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0]  # noqa: S608
        if con.execute("SELECT COUNT(*) FROM sb_fts_stage").fetchone()[0] != old_count:
            raise RuntimeError("FTS conversion would change indexed record count")
        if name == "episode_fts":
            con.execute("DROP TRIGGER episode_delete")
        con.execute(f"DROP TABLE {name}")
        if was_compact:
            # Some SQLite builds leave the unindexed-ID shadow table behind
            # when dropping a contentless virtual table. No canonical rows live here.
            con.execute(f"DROP TABLE IF EXISTS {name}_content")
        args = COMPACT if compact else ""
        con.execute(
            f"CREATE VIRTUAL TABLE {name} USING fts5(id UNINDEXED,{column}, "
            f"tokenize='unicode61 remove_diacritics 2'{args})"
        )
        con.execute(f"INSERT INTO {name}(rowid,id,{column}) SELECT rowid,id,body FROM sb_fts_stage")  # noqa: S608
        con.execute(f"INSERT INTO {name}({name}) VALUES ('integrity-check')")  # noqa: S608
        con.execute("DROP TABLE sb_fts_stage")
        if name == "episode_fts":
            con.execute(
                "CREATE TRIGGER episode_delete AFTER DELETE ON events BEGIN "
                "DELETE FROM episode_fts WHERE id=old.id; END"
            )
    return True


def reindexed_rows(con, name, *, keep_rowids=False):
    from .catalog_index import episode_searchable
    from .memory import indexed_memory_text

    if name == "episode_fts":
        source, text_fn = "events", lambda row: episode_searchable(row)[1]
    elif name == "memory_fts":
        source, text_fn = "memories", lambda row: indexed_memory_text(con, row)
    else:
        raise ValueError("Unknown full-text index")
    if keep_rowids:
        sql = f"SELECT old.rowid AS fts_rowid,s.* FROM {name} old JOIN {source} s ON s.id=old.id ORDER BY old.rowid"  # noqa: S608
    elif name == "episode_fts":
        sql = (
            "SELECT NULL AS fts_rowid,e.* FROM events e JOIN episode_index i ON i.event_id=e.id ORDER BY e.id"
        )
    else:
        sql = "SELECT NULL AS fts_rowid,m.* FROM memories m WHERE status='active' ORDER BY m.id"
    for row in con.execute(sql):
        yield row["fts_rowid"], row["id"], text_fn(row)


def repopulate(con, name):
    column = "text" if name == "episode_fts" else "search_text"
    con.executemany(f"INSERT INTO {name}(rowid,id,{column}) VALUES (?,?,?)", reindexed_rows(con, name))  # noqa: S608


def purge_deleted_terms(con, *, memories, episodes):
    """Rebuild selected compact FTS from live rows on explicit privacy erasure."""
    for (name, _), active, wanted in zip(SPECS, layout(con), (memories, episodes), strict=True):
        if active and wanted:
            # Recreating the index (not merely logical DELETE) removes the FTS
            # postings and tombstones for erased records. Core secure_delete is on.
            con.execute(f"INSERT INTO {name}({name}) VALUES ('delete-all')")  # noqa: S608
            repopulate(con, name)
