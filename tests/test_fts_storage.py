import sqlite3
from contextlib import closing

import pytest

from second_brain.core import Brain
from second_brain.db import Database
from second_brain.fts_storage import compact_supported, layout
from second_brain.models import EventInput, MemoryInput, OWNER


def add(brain, value, n, scope="atlas"):
    eid = brain.events.ingest(EventInput(source="fixture", source_id=str(n), scope=scope, text=value), OWNER)[
        "id"
    ]
    pending = brain.memory.propose(
        MemoryInput(
            subject=f"Fener {n}", predicate="karar", value=value, scope=scope, source_event_ids=[eid]
        ),
        OWNER,
    )
    return eid, brain.memory.commit(pending["id"], OWNER)["id"]


def query(brain):
    memories = brain.dispatch("brain.search", {"query": "çınarlı", "engine": "fts", "scope": "atlas"}, OWNER)[
        "items"
    ]
    cards = brain.dispatch(
        "brain.navigate", {"query": "çınarlı", "branch": "conversations", "scope": "atlas"}, OWNER
    )["cards"]
    return [r["id"] for r in memories], [r["id"] for r in cards]


@pytest.mark.skipif(not compact_supported(), reason="runtime lacks FTS5 compact feature")
def test_compact_indexes_preserve_ranking_ids_history_and_rollback(tmp_path, monkeypatch):
    monkeypatch.setenv("SB_COMPACT_FTS", "0")
    brain = Brain(tmp_path)
    eid, mid = add(brain, "Çınarlı alan için değişmeyen onay kararı.", 1)
    _, _ = add(brain, "Çınarlı çınarlı kodla doğrulandı.", 2)
    add(brain, "Çınarlı özel proje.", "private", scope="other")
    before = query(brain)
    identity = brain.db.rows("SELECT * FROM memories ORDER BY id")
    with brain.db.connect() as con:
        assert layout(con) == (False, False)
        assert con.execute("SELECT text FROM episode_fts WHERE id=?", (eid,)).fetchone()[0]

    monkeypatch.setenv("SB_COMPACT_FTS", "1")
    brain = Brain(tmp_path)
    assert before == query(brain) and eid in before[1] and mid in before[0]
    assert brain.db.rows("SELECT * FROM memories ORDER BY id") == identity
    with brain.db.connect() as con:
        assert layout(con) == (True, True)
        assert tuple(con.execute("SELECT id,text FROM episode_fts WHERE id=?", (eid,)).fetchone()) == (
            eid,
            None,
        )
        assert tuple(con.execute("SELECT id,search_text FROM memory_fts WHERE id=?", (mid,)).fetchone()) == (
            mid,
            None,
        )

    result = brain.dispatch("brain.read", {"kind": "event", "id": eid}, OWNER)
    assert result["text"] == "Çınarlı alan için değişmeyen onay kararı."
    monkeypatch.setenv("SB_COMPACT_FTS", "0")
    brain = Brain(tmp_path)
    assert before == query(brain)
    with brain.db.connect() as con:
        assert layout(con) == (False, False)


def test_older_sqlite_keeps_text_index_without_failing(tmp_path, monkeypatch):
    monkeypatch.setattr("second_brain.fts_storage.compact_supported", lambda: False)
    db = Database(tmp_path)
    with db.connect() as con:
        assert layout(con) == (False, False)


@pytest.mark.skipif(not compact_supported(), reason="runtime lacks FTS5 compact feature")
def test_backup_is_portable_and_forgetting_prevents_resurrection(tmp_path, monkeypatch):
    monkeypatch.setenv("SB_COMPACT_FTS", "1")
    brain = Brain(tmp_path)
    eid, mid = add(brain, "Çınarlı silme-işareti uniqkaynakxj47.", 1)
    add(brain, "Çınarlı diğer ve değişmeyen kayıt.", 2)
    saved = brain.backups.create("portable fixture password", OWNER)
    assert brain.backups.verify(saved["id"], "portable fixture password", OWNER)["integrity"] == "ok"
    with brain.backups.unpack(
        brain.backups.path(saved["id"]).read_bytes(), "portable fixture password"
    ) as archive:
        unpacked = tmp_path / "portable-check.sqlite3"
        unpacked.write_bytes(archive.read("brain.sqlite3"))
    with closing(sqlite3.connect(unpacked)) as con:
        assert layout(con) == (False, False)
        assert con.execute("SELECT 1 FROM episode_fts WHERE episode_fts MATCH 'uniqkaynakxj47'").fetchone()
    external_copy = brain.backups.path(saved["id"]).read_bytes()
    brain.privacy.forget(eid, OWNER)
    assert not brain.backups.path(saved["id"]).exists()
    for table in ("episode_fts", "memory_fts"):
        assert not brain.db.rows(f"SELECT id FROM {table} WHERE {table} MATCH ?", ("uniqkaynakxj47",))  # noqa: S608
    assert not brain.db.one("SELECT id FROM memories WHERE id=?", (mid,))
    # Simulate reimporting an older off-device copy after local backups were erased.
    brain.backups.path(saved["id"]).write_bytes(external_copy)
    brain.backups.restore(saved["id"], "portable fixture password", OWNER)
    assert not brain.db.one("SELECT id FROM events WHERE id=?", (eid,))
    assert not brain.db.rows("SELECT id FROM episode_fts WHERE episode_fts MATCH ?", ("uniqkaynakxj47",))
    assert len(query(brain)[1]) == 1
    with brain.db.connect() as con:
        assert layout(con) == (True, True)
