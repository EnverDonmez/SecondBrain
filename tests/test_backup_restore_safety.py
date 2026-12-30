"""A created backup is restorable, and an unusable one never replaces live data."""

import io
import sys
import zipfile

import pytest

from second_brain import backup as backup_module
from second_brain.importers import safe_zip
from second_brain.models import OWNER

PASSPHRASE = "synthetic-test-passphrase"  # noqa: S105 -- synthetic test value


def test_newer_schema_backup_is_refused_before_live_files_change(brain, make_memory, monkeypatch):
    make_memory("Canlı kayıt")
    created = brain.backups.create(PASSPHRASE, OWNER)
    live = (brain.db.root / "brain.sqlite3").read_bytes()
    key = (brain.db.root / "master.key").read_bytes()
    monkeypatch.setattr(backup_module, "supported_schema", lambda: 1)
    with pytest.raises(ValueError, match="newer SecondBrain version"):
        brain.backups.restore(created["id"], PASSPHRASE, OWNER)
    assert (brain.db.root / "brain.sqlite3").read_bytes() == live
    assert (brain.db.root / "master.key").read_bytes() == key
    assert not (brain.db.root / "restore-stage").exists()


def test_backup_budget_accepts_archives_beyond_the_import_budget():
    content = io.BytesIO()
    with zipfile.ZipFile(content, "w") as archive:
        for index in range(2001):
            archive.writestr(f"assets/{index:032x}.enc", b"x")
    with pytest.raises(Exception, match="extraction budget"):
        safe_zip(content.getvalue())
    safe_zip(content.getvalue(), **backup_module.BACKUP_LIMITS).close()


def test_backup_that_could_not_be_restored_is_not_created(brain, make_memory, monkeypatch):
    make_memory("Kayıt")
    monkeypatch.setattr(backup_module, "BACKUP_LIMITS", {**backup_module.BACKUP_LIMITS, "max_entries": 3})
    with pytest.raises(ValueError, match="backup size limits"):
        brain.backups.create(PASSPHRASE, OWNER)
    assert list(brain.backups.directory.glob("*.sbbackup")) == []


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX permission bits")
def test_restored_master_key_and_data_directory_are_private(brain, make_memory):
    make_memory("Kayıt")
    created = brain.backups.create(PASSPHRASE, OWNER)
    brain.backups.restore(created["id"], PASSPHRASE, OWNER)
    assert (brain.db.root / "master.key").stat().st_mode & 0o077 == 0
    assert brain.db.root.stat().st_mode & 0o077 == 0
