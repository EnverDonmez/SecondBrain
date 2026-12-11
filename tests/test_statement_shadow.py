import io
import json
import sys

import pytest

from second_brain.cli import main
from second_brain.models import OWNER
from second_brain.statement_shadow import compare_values, preview

# These cases are intentionally close to accepted spellings, not random negatives.
CASES = {
    "database.engine": (
        "Bu projede SQLite kullanıyoruz.",
        [
            "SQLite",
            "Projenin veritabanı motoru SQLite.",
            "Veri tabanı altyapımız SQLite üzerine kurulu.",
            "Projede verileri SQLite ile saklıyoruz.",
            "The project database engine is SQLite.",
            "Veritabanı motorumuz SQLite.",
            "We are using SQLite.",
        ],
        [
            "Testte SQLite kullanıyoruz.",
            "SQLite kullanmıyoruz.",
            "SQLite kullanmayı planlıyoruz.",
            "SQLite kullanıyoruz, PostgreSQL'e geçeceğiz.",
            "Bu projede sadece SQLite kullanıyoruz.",
            "Geçen sene SQLite kullanıyorduk.",
            "Veritabanımız PostgreSQL.",
            "Postgres",
            "SQLite kullanıyor muyuz?",
            '"SQLite kullanıyoruz."',
            "SQLite kullanıyoruz!\nAma sadece testte.",
            "SQLite 3.48 kullanıyoruz.",
        ],
    ),
    "backup.retention": (
        "Yedeklerin saklama süresi 30 gündür.",
        [
            "30 gün",
            "Yedekleri 30 gün tutuyoruz.",
            "Yedekler 30 gün boyunca saklanır.",
            "Yedek dosyalarını 30 gün muhafaza ediyoruz.",
            "Backups are retained for 30 days.",
            "Backup retention period is 30 days.",
            "We keep backups for 30 days.",
        ],
        [
            "Yedekler en az 30 gün saklanır.",
            "Yedekler en çok 30 gün saklanır.",
            "31 gün",
            "Yedekleri 30 saat tutuyoruz.",
            "Yedekler 30 günde bir alınır.",
            "Yalnızca silinen yedekler 30 gün saklanır.",
            "Yedekleri 30 takvim günü tutuyoruz.",
            "Backups are kept for about 30 days.",
            "We may keep backups for 30 days.",
            "Yedekleri 30 iş günü tutuyoruz.",
            "Yedekler 30 gün saklanmaz.",
            "Yedeklerin saklama süresi 30,5 gündür.",
        ],
    ),
    "report.export.format": (
        "Uygulamanın rapor dışa aktarma formatı CSV.",
        [
            "CSV",
            "Raporların dışa aktarma biçimi CSV.",
            "Uygulama raporları CSV olarak dışa aktarıyor.",
            "Raporları CSV dosyası olarak dışa aktarıyoruz.",
            "Raporlar CSV olarak dışa aktarılır.",
            "We export reports as CSV.",
            "Reports are exported in CSV.",
        ],
        [
            "Uygulama raporları CSV olarak içe aktarıyor.",
            "Raporların dışa aktarma biçimi TSV.",
            "Raporlar CSV ve PDF olarak dışa aktarılıyor.",
            "Raporların dışa aktarma biçimi yalnızca CSV.",
            "CSV dışa aktarma ileride eklenecek.",
            "Raporları CSV olarak dışa aktarmıyoruz.",
            "Sadece hata raporları CSV olarak dışa aktarılır.",
            "Report import format is CSV.",
            "CSV/TSV",
            "Raporların dışa aktarma biçimi daha önce CSV idi.",
            "PDF",
            "We may export reports as CSV.",
        ],
    ),
    "report.import.format": (
        "Raporların içe aktarma biçimi JSON.",
        [
            "JSON",
            "Uygulamanın rapor içe aktarma formatı JSON.",
            "Uygulama raporları JSON olarak içe aktarıyor.",
            "Raporları JSON dosyası olarak içe aktarıyoruz.",
            "Raporlar JSON olarak içe aktarılır.",
            "We import reports as JSON.",
            "Report import format is JSON.",
        ],
        [
            "Raporların dışa aktarma biçimi JSON.",
            "Raporları JSON olarak içe aktarmayı düşünüyoruz.",
            "Raporların içe aktarma biçimi JSONL.",
            "Raporları JSON olarak içe aktarmıyoruz.",
            "Raporlar JSON ve CSV olarak içe aktarılır.",
            "Sadece test raporları JSON olarak içe aktarılır.",
            "Reports are exported in JSON.",
            "Report import format was JSON.",
            "JSON (geliştirme)",
            "Parquet",
            "Raporları JSON olarak içe aktarıyor muyuz?",
            "Uygulama kullanıcıları JSON olarak içe aktarıyor.",
        ],
    ),
}


@pytest.mark.parametrize(
    "field,current,proposed,duplicate",
    [(field, anchor, item, True) for field, (anchor, yes, _) in CASES.items() for item in yes]
    + [(field, anchor, item, False) for field, (anchor, _, no) in CASES.items() for item in no],
)
def test_benchmark(field, current, proposed, duplicate):
    verdict, _ = compare_values(field, field, "PROJECT_STATE", "atlas", current, proposed)
    assert (verdict in {"candidate_duplicate", "already_covered"}) is duplicate


def remember(brain, value, key, predicate="backup.retention", scope="atlas"):
    result = brain.dispatch(
        "brain.remember",
        {
            "source": "statement-preview-test",
            "source_id": key,
            "source_text": value,
            "actor": "user",
            "scope": scope,
            "sensitivity": 1,
            "facts": [
                {
                    "assertion": "direct_user",
                    "subject": "Düzen",
                    "predicate": predicate,
                    "memory_type": "PROJECT_STATE",
                    "value": value,
                }
            ],
        },
        OWNER,
    )
    assert result["review"] == []
    return result


def predict(brain, **overrides):
    args = dict(
        scope="atlas",
        subject="Düzen",
        predicate="backup.retention",
        value="Yedekleri 30 gün tutuyoruz.",
        sensitivity=1,
        memory_type="PROJECT_STATE",
    )
    return preview(brain.db.root, **(args | overrides))


def snapshot(brain):
    with brain.db.connect() as con:
        return tuple(con.iterdump())


def test_review_cli_reads_without_capture_or_writes(brain, monkeypatch, capsys):
    remember(brain, "Yedeklerin saklama süresi 30 gündür.", "first")
    original = snapshot(brain)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "second-brain",
            "--data",
            str(brain.db.root),
            "statement-preview",
            "--scope",
            "atlas",
            "--subject",
            "Düzen",
            "--predicate",
            "backup.retention",
            "--sensitivity",
            "1",
            "--memory-type",
            "PROJECT_STATE",
        ],
    )
    monkeypatch.setattr(sys, "stdin", io.StringIO("Yedekleme dosyalarını 30 gün muhafaza ediyoruz.\n"))
    main()
    result = json.loads(capsys.readouterr().out)
    assert result == {
        "field": "backup.retention",
        "mode": "preview_only",
        "reason": "same_structured_value",
        "verdict": "candidate_duplicate",
    }
    assert snapshot(brain) == original


@pytest.mark.parametrize(
    "overrides",
    [
        {"scope": "another-project"},
        {"subject": "Other subject"},
        {"sensitivity": 2},
        {"sensitivity": 0},
        {"memory_type": "DECISION"},
        {"memory_type": "POLICY"},
        {"predicate": "backup.schedule"},
        {"correction": True},
        {"explicit_interval": True},
        {"value": "Yedekleri gelecek ay 30 gün tutacağız."},
        {"value": "Yedekleri en az 30 gün tutuyoruz."},
        {"value": "Yedekleri 30 gün tutuyoruz.\nAma sadece testte."},
        {"value": "x" * 513},
    ],
)
def test_scope_metadata_and_qualifiers_abstain(brain, overrides):
    remember(brain, "Yedeklerin saklama süresi 30 gündür.", "first")
    assert predict(brain, **overrides)["verdict"] == "abstain"


def test_old_matching_statement_is_not_a_current_duplicate(brain):
    remember(brain, "Yedeklerin saklama süresi 30 gündür.", "first")
    remember(brain, "Yedeklerin saklama süresi 60 gündür.", "second")
    assert predict(brain)["verdict"] == "keep_separate"
    assert predict(brain, value="Yedekleri 60 gün tutuyoruz.")["verdict"] == "candidate_duplicate"


def test_manual_or_inferred_memory_cannot_be_a_direct_statement_target(brain, make_memory):
    make_memory(
        value="Yedeklerin saklama süresi 30 gündür.",
        predicate="backup.retention",
        subject="Düzen",
        scope="atlas",
        memory_type="PROJECT_STATE",
    )
    assert predict(brain)["verdict"] == "abstain"


def test_missing_db_is_not_created(tmp_path):
    import sqlite3

    unused = tmp_path / "missing"
    with pytest.raises(sqlite3.Error):
        preview(
            unused,
            scope="atlas",
            subject="Düzen",
            predicate="backup.retention",
            value="Yedekleri 30 gün tutuyoruz.",
            sensitivity=1,
            memory_type="PROJECT_STATE",
        )
    assert not unused.exists()


@pytest.mark.parametrize(
    "field,current,proposed",
    [
        ("backup.retention", anchor, "Yedekleme dosyalarını 30 gün muhafaza ediyoruz.")
        for anchor in (
            "Yedekler 30 gün boyunca saklanır.",
            "Yedeklerin saklama süresi 30 gündür.",
            "Yedekleri 30 gün tutuyoruz.",
        )
    ]
    + [
        ("report.export.format", anchor, "Raporları uygulamadan CSV dosyası olarak çıkartıyoruz.")
        for anchor in (
            "Uygulama raporları CSV olarak dışa aktarıyor.",
            "Raporların dışa aktarma biçimi CSV.",
            "Uygulamanın rapor dışa aktarma formatı CSV.",
        )
    ]
    + [
        ("backup.retention", "3 hafta", "Yedekleme dosyalarını 3 hafta boyunca saklıyoruz."),
        ("report.export.format", "TSV", "Uygulamadan raporları TSV olarak çıkarıyoruz."),
    ],
)
def test_compositional_retention_and_export(field, current, proposed):
    verdict, _ = compare_values(field, field, "PROJECT_STATE", "atlas", current, proposed)
    assert verdict == "candidate_duplicate"


@pytest.mark.parametrize(
    "field,current,proposed",
    [
        ("backup.retention", "30 gün", text)
        for text in (
            "Yedekleme dosyalarını en az 30 gün muhafaza ediyoruz.",
            "Yedekleme dosyalarını en çok 30 gün tutuyoruz.",
            "Yedekleme dosyalarını 30 saat saklıyoruz.",
            "Yedekleme dosyalarını 31 gün muhafaza ediyoruz.",
            "Yedekleme dosyalarını sadece testte 30 gün tutuyoruz.",
            "Yedekleme dosyalarını 30 gün muhafaza etmiyoruz.",
            "Yedekleme günlüklerini 30 gün muhafaza ediyoruz.",
            "Yedekleme dosyalarını 30 günde bir oluşturuyoruz.",
        )
    ]
    + [
        ("report.export.format", "CSV", text)
        for text in (
            "Raporları Excel'den CSV dosyası olarak çıkartıyoruz.",
            "Raporları uygulamaya CSV dosyası olarak aktarıyoruz.",
            "Raporları uygulamadan CSV dosyası olarak çıkartmıyoruz.",
            "Raporları uygulamadan CSV dosyası olarak çıkartacağız.",
            "Sadece hata raporlarını uygulamadan CSV dosyası olarak çıkartıyoruz.",
            "Raporları uygulamadan yalnızca CSV dosyası olarak çıkartıyoruz.",
            "Raporları uygulamadan JSON olarak çıkarıyoruz.",
            "Raporları uygulamadan CSV ve PDF olarak çıkarıyoruz.",
            "Raporları CSV olarak çıkartıyoruz.",
        )
    ]
    + [("report.import.format", "CSV", "Raporları uygulamadan CSV dosyası olarak çıkartıyoruz.")],
)
def test_new_surface_forms_do_not_drop_qualifiers_or_flow_direction(field, current, proposed):
    verdict, _ = compare_values(field, field, "PROJECT_STATE", "atlas", current, proposed)
    assert verdict in {"abstain", "keep_separate"}
