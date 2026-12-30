import sqlite3
from concurrent.futures import ThreadPoolExecutor

import pytest

from second_brain.models import OWNER, EventInput


def test_nested_write_is_visible_only_to_writer_until_outer_commit(brain):
    def count_events():
        with brain.db.connect() as con:
            return con.execute("SELECT count(*) FROM events").fetchone()[0]

    with ThreadPoolExecutor(max_workers=1) as pool:
        with brain.db.transaction():
            saved = brain.events.ingest(EventInput(source="test", source_id="outer"), OWNER)
            assert brain.events.get(saved["id"], OWNER)["source_id"] == "outer"
            assert pool.submit(count_events).result(timeout=5) == 0
            with pytest.raises(ValueError, match="cancel inner"):
                with brain.db.transaction():
                    brain.events.ingest(EventInput(source="test", source_id="inner"), OWNER)
                    assert count_events() == 2
                    raise ValueError("cancel inner")
            assert count_events() == 1
        assert pool.submit(count_events).result(timeout=5) == 1
    assert brain.events.get(saved["id"], OWNER)["source_id"] == "outer"


def test_sqlite_rollback_cannot_split_the_outer_transaction(brain):
    with pytest.raises(sqlite3.OperationalError, match="outer transaction was aborted"):
        with brain.db.transaction() as con:
            con.execute("INSERT INTO settings VALUES ('fixture', 'first')")
            with pytest.raises(sqlite3.IntegrityError):
                with brain.db.transaction() as nested:
                    nested.execute("INSERT OR ROLLBACK INTO settings VALUES ('fixture', 'second')")
            with pytest.raises(sqlite3.OperationalError, match="outer transaction was aborted"):
                with brain.db.transaction() as later:
                    later.execute("INSERT INTO settings VALUES ('fixture', 'third')")
    assert not brain.db.one("SELECT 1 FROM settings WHERE key='fixture'")
