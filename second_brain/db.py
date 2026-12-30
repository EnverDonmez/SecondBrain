import json
import os
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path

from .models import now


def dumps(value) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


class Database:
    def __init__(self, root: Path | str):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.path = self.root / "brain.sqlite3"
        self.lock = threading.RLock()
        self._local = threading.local()
        self.migrate()

    def _require_active_writer(self):
        if self._local.aborted or not self._local.writer.in_transaction:
            raise sqlite3.OperationalError("The outer transaction was aborted")

    @contextmanager
    def connect(self):
        # Synchronous helpers must see this thread's uncommitted writes. Only
        # the outer context owns the connection and may close it.
        writer = getattr(self._local, "writer", None)
        if writer is not None:
            self._require_active_writer()
            yield writer
            return
        con = sqlite3.connect(self.path, timeout=30)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA foreign_keys=ON")
        con.execute("PRAGMA secure_delete=ON")
        con.execute("PRAGMA busy_timeout=30000")
        try:
            yield con
        finally:
            con.close()

    @contextmanager
    def transaction(self):
        with self.lock, self.connect() as con:
            if con.in_transaction:
                # SQLite resolves repeated savepoint names innermost first.
                con.execute("SAVEPOINT nested_write")
                try:
                    yield con
                except BaseException:
                    if con.in_transaction:
                        con.execute("ROLLBACK TO nested_write")
                    raise
                finally:
                    if con.in_transaction:
                        con.execute("RELEASE nested_write")
                    else:
                        # Some SQLite errors roll back the entire transaction.
                        # Even if caught, subsequent writes must not commit alone.
                        self._local.aborted = True
                return
            con.execute("BEGIN IMMEDIATE")
            self._local.writer = con
            self._local.aborted = False
            try:
                yield con
                self._require_active_writer()
                con.commit()
            except BaseException:
                con.rollback()
                raise
            finally:
                del self._local.writer, self._local.aborted

    def migrate(self):
        with self.lock, self.connect() as con:
            con.execute("PRAGMA journal_mode=WAL")
            current = con.execute("PRAGMA user_version").fetchone()[0]
            migrations = sorted((Path(__file__).parent / "migrations").glob("*.sql"))
            if current > len(migrations):
                raise RuntimeError("Database is newer than this application; downgrade refused")
            for version, migration in enumerate(migrations, start=1):
                if version <= current:
                    continue
                schema = migration.read_text("utf-8")
                con.executescript("BEGIN IMMEDIATE;\n" + schema)
                if migration.name == "005_economy_graph.sql":
                    from .memory import project

                    for row in con.execute("SELECT * FROM memories WHERE status='active'").fetchall():
                        project(con, row, catalog=False)
                if migration.name == "006_memory_directory.sql":
                    from .catalog_index import project_episode, project_routes

                    for row in con.execute("SELECT * FROM memories WHERE status='active'").fetchall():
                        project_routes(con, row)
                    for row in con.execute("SELECT * FROM events").fetchall():
                        project_episode(con, row)
                if migration.name == "007_coherent_memory.sql":
                    self._coherent_memory(con)
                if migration.name == "008_continuity_and_inbox.sql" or (
                    migration.name == "009_local_access.sql" and current == 8
                ):
                    from .catalog_index import project_episode
                    from .memory import project

                    for row in con.execute("SELECT * FROM memories WHERE status='active'"):
                        project(con, row)
                    for row in con.execute("SELECT * FROM events"):
                        project_episode(con, row)
                con.execute("INSERT INTO migrations VALUES(?,?)", (version, now()))
                con.execute(f"PRAGMA user_version={version}")
                con.commit()
            from .fts_storage import compact_supported, configure, layout

            capable = compact_supported()
            if any(layout(con)) and not capable:
                raise RuntimeError(
                    "Compact FTS requires a newer SQLite; restore a portable SecondBrain backup"
                )
            compact = capable and os.environ.get("SB_COMPACT_FTS", "1") != "0"
            if layout(con) != (compact, compact):
                con.execute("BEGIN IMMEDIATE")
                configure(con, compact=compact)
                con.commit()

    @staticmethod
    def _coherent_memory(con):
        from .identity import subject_key
        from .memory import project

        # Legacy owner-declared aliases are preserved. Ambiguous alias groups
        # are not guessed or silently combined during migration.
        mappings: dict[tuple[str, str], set[str]] = {}
        for row in con.execute("SELECT tenant,name,aliases FROM entities"):
            canonical = subject_key(row["name"])
            for alias in json.loads(row["aliases"]):
                key = (row["tenant"], subject_key(alias))
                mappings.setdefault(key, set()).add(canonical)
        for (tenant, alias), targets in mappings.items():
            if len(targets) == 1:
                con.execute(
                    "INSERT INTO identity_aliases VALUES(?,?,?)", (tenant, alias, next(iter(targets)))
                )
        for row in con.execute("SELECT * FROM memories").fetchall():
            project(con, row)
        # Scope/clearance clocks avoid exposing private activity through a
        # global database revision. Trigger inputs are a fixed table allowlist.
        for table, kind, scope, sensitivity in [
            ("memories", "memory", "{row}.scope", "{row}.sensitivity"),
            ("events", "source", "{row}.scope", "{row}.sensitivity"),
            ("skills", "skill", "'global'", "1"),
            ("tool_configs", "tool", "'global'", "1"),
        ]:
            for operation, affected in [("INSERT", ["new"]), ("DELETE", ["old"]), ("UPDATE", ["old", "new"])]:
                statements = []
                for row in affected:
                    statements.append(
                        "INSERT INTO context_clock VALUES("
                        + row
                        + ".tenant,"
                        + scope.format(row=row)
                        + ","
                        + sensitivity.format(row=row)
                        + ",'"
                        + kind
                        + "',1) ON CONFLICT(tenant,scope,sensitivity,kind) "
                        "DO UPDATE SET revision=revision+1;"
                    )
                con.execute(
                    "CREATE TRIGGER context_"
                    + table
                    + "_"
                    + operation.lower()
                    + " AFTER "
                    + operation
                    + " ON "
                    + table
                    + " BEGIN "
                    + "".join(statements)
                    + " END"
                )

    def rows(self, sql, params=()):
        with self.lock, self.connect() as con:
            return [dict(row) for row in con.execute(sql, params)]

    def one(self, sql, params=()):
        rows = self.rows(sql, params)
        return rows[0] if rows else None
