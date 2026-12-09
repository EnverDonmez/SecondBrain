import json
from datetime import UTC, date, datetime

from fastapi.testclient import TestClient

from second_brain.api import create_app
from second_brain.capture import normalize_hook
from second_brain.core import Brain
from second_brain.episode_hygiene import nightly_tick, read_report, scan
from second_brain.models import NavigateInput, OWNER, Principal
from second_brain.security import create_token


def hook(brain, name="Stop", session="pilot", moment="2026-11-20T10:00:00Z", **additional):
    event = normalize_hook(
        "codex",
        {"hook_event_name": name, "session_id": session, "timestamp": moment, **additional},
        "pilot",
    )
    return brain.events.ingest(event, OWNER)["id"]


def test_api_refills_with_original_evidence_without_changing_raw_history(tmp_path, monkeypatch):
    app = create_app(tmp_path, run_worker=False)
    brain = app.state.brain
    reader = Principal(role="reader", scopes=["pilot"], permissions=["read"], clearance=1)
    token = create_token(brain.db, OWNER, "fixture", reader)["token"]
    source = hook(brain, "UserPromptSubmit", moment="2026-11-20T09:00:00Z", prompt="Kesin kod mor-614.")
    noise = {hook(brain, moment=f"2026-11-20T10:0{k}:00Z") for k in range(3)}
    before = brain.db.rows("SELECT * FROM events ORDER BY id")
    request = NavigateInput(branch="conversations", scope="pilot", query="", limit=3)
    packet = {"sources": [], "records": [], "budget": 3000, "uncertainties": [], "truncated": False}
    monkeypatch.setenv("SB_EPISODE_HYGIENE", "0")
    raw = brain.directory.add_source_context(packet.copy(), request, reader)
    assert {x["id"] for x in raw["episodes"]} == noise
    monkeypatch.setenv("SB_EPISODE_HYGIENE", "1")
    curated = brain.directory.add_source_context(packet.copy(), request, reader)
    assert [x["id"] for x in curated["episodes"]] == [source]
    assert curated["episodes"][0]["text"] == "Kesin kod mor-614."
    with TestClient(app) as client:
        headers = {"Authorization": "Bearer " + token}
        assert client.get("/api/events/" + source, headers=headers).status_code == 200
        assert {x["id"] for x in brain.directory.episodes(request, reader)} >= noise | {source}
    assert brain.db.rows("SELECT * FROM events ORDER BY id") == before


def test_exact_replay_requires_matching_identity_and_full_content(tmp_path):
    brain = Brain(tmp_path)
    reader = Principal(role="reader", scopes=["pilot"], permissions=["read"], clearance=1)
    original = normalize_hook(
        "codex",
        {
            "hook_event_name": "UserPromptSubmit",
            "session_id": "s",
            "item_id": "item",
            "timestamp": "2026-11-20T10:00:00Z",
            "prompt": "kod kesin: mor-123",
        },
        "pilot",
    )
    a = brain.events.ingest(original, OWNER)["id"]

    def append(**changes):
        return brain.events.ingest(original.model_copy(update=changes), OWNER)["id"]

    b = append(source_id="legacy-alias")
    separate = append(source_id="different", payload={**original.payload, "item_id": "another-item"})
    corrected = append(source_id="changed", text="kod kesin: mor-999")
    other_scope = append(source_id="foreign", scope="other")
    other_sensitivity = append(source_id="restricted", sensitivity=3)
    request = NavigateInput(branch="conversations", scope="pilot", query="kod", limit=3)
    cards, _ = brain.directory._context_cards(request, reader, set())
    ids = {x["id"] for x in cards}
    assert len(ids & {a, b}) == 1
    assert {separate, corrected} <= ids
    assert not ids & {other_scope, other_sensitivity}


def test_background_report_is_bounded_idempotent_and_read_only_for_sources(tmp_path, monkeypatch):
    brain = Brain(tmp_path)
    hook(brain)
    hook(brain, checkpoint="do not discard unknown payload field")
    hook(brain, output="nonempty payload may be valuable")
    hook(brain, "UserPromptSubmit", prompt="A normal conversation survives.", moment="2026-11-20T11:00:00Z")
    # Event occurred on the target day and was recently imported. Sweep must wait.
    tested_at = datetime(2026, 11, 21, 3, 55, tzinfo=UTC)
    with brain.db.transaction() as con:
        con.execute("UPDATE events SET ingested_at='2026-11-21T03:40:00.000000+00:00'")
    assert nightly_tick(brain.db, tested_at) is None
    with brain.db.transaction() as con:
        con.execute("UPDATE events SET ingested_at='2026-11-21T01:00:00.000000+00:00'")
    snapshot = brain.db.rows("SELECT * FROM events ORDER BY id")
    assert nightly_tick(brain.db, datetime(2026, 11, 21, 2, 55, tzinfo=UTC)) is None
    report = nightly_tick(brain.db, tested_at)
    assert read_report(tmp_path) == report
    assert (report["scanned"], report["technical"], report["kept"]) == (4, 1, 3)
    assert report["records_deleted"] == report["model_calls"] == 0
    assert nightly_tick(brain.db, tested_at) is None
    assert snapshot == brain.db.rows("SELECT * FROM events ORDER BY id")
    assert "normal conversation" not in json.dumps(report)
    assert scan_preview(brain)["scanned"] == 4
    monkeypatch.setenv("SB_NIGHTLY_REVIEW", "0")
    assert nightly_tick(brain.db, datetime(2026, 11, 22, 6, tzinfo=UTC)) is None


def scan_preview(brain):
    with brain.db.connect() as con:
        return scan(con, date(2026, 11, 20), UTC)


def test_context_keeps_ambiguous_lifecycle_and_reports_window_saturation(tmp_path):
    brain = Brain(tmp_path)
    attachment = brain.events.store_asset(b"evidence", "test.txt", "text/plain", "pilot", 1, OWNER)
    attached = normalize_hook(
        "codex",
        {"hook_event_name": "Stop", "session_id": "s", "timestamp": "2026-11-20T12:00:00Z"},
        "pilot",
    ).model_copy(update={"attachments": [attachment["id"]]})
    with_asset = brain.events.ingest(attached, OWNER)["id"]
    with_text = hook(brain, moment="2026-11-20T12:11:00Z", response="Decision: keep this.")
    with_hint = hook(brain, moment="2026-11-20T12:12:00Z", output={"status": "important"})
    for idx in range(13):
        hook(brain, moment=f"2026-11-20T12:{30 + idx}:00Z")
    request = NavigateInput(branch="conversations", scope="pilot", query="", limit=3)
    cards, saturated = brain.directory._context_cards(request, OWNER, set())
    assert cards == [] and saturated
    req = request.model_copy(update={"until": "2026-11-20T12:12:01.000000+00:00"})
    actual, _ = brain.directory._context_cards(req, OWNER, set())
    assert {x["id"] for x in actual} == {with_asset, with_text, with_hint}


def test_task_packet_backfills_a_source_blocked_by_identical_replays(tmp_path, monkeypatch):
    brain = Brain(tmp_path)
    reader = Principal(role="reader", scopes=["pilot"], permissions=["read"], clearance=1)
    gold = hook(
        brain,
        "UserPromptSubmit",
        moment="2026-11-20T08:00:00Z",
        prompt="Teslimat onay kodu mor-714.",
        item_id="official",
    )
    draft = normalize_hook(
        "codex",
        {
            "hook_event_name": "UserPromptSubmit",
            "session_id": "s",
            "item_id": "draft",
            "timestamp": "2026-11-20T11:00:00Z",
            "prompt": "Teslimat onay kodu taslak. Teslimat onay kodu kesinlesmedi.",
        },
        "pilot",
    )
    for index in range(5):
        brain.events.ingest(draft.model_copy(update={"source_id": f"alias-{index}"}), OWNER)
    args = {"query": "teslimat onay kodu", "scope": "pilot", "budget": 3000}
    monkeypatch.setenv("SB_EPISODE_HYGIENE", "0")
    raw = brain.dispatch("brain.prepare_context", args, reader)
    monkeypatch.setenv("SB_EPISODE_HYGIENE", "1")
    curated = brain.dispatch("brain.prepare_context", args, reader)
    assert gold not in {item["id"] for item in raw["episodes"]}
    assert {item["text"] for item in curated["episodes"]} == {
        "Teslimat onay kodu mor-714.",
        "Teslimat onay kodu taslak. Teslimat onay kodu kesinlesmedi.",
    }
    assert gold in curated["sources"]
    assert len(raw["episodes"]) == 3 and len(curated["episodes"]) == 2
    assert curated["estimated_tokens_upper_bound"] < raw["estimated_tokens_upper_bound"]
