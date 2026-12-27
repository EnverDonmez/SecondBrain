import json

import httpx
import pytest

from second_brain.models import OWNER, Principal
from second_brain.auto_prompt_hook import automatic_context
from second_brain.onboarding import hook_entry, staged_config
from second_brain.language import is_continuity_query, followup_topic


def save(brain, text, date, topics, scope="global"):
    result = brain.dispatch(
        "brain.remember",
        dict(
            actor="assistant",
            source_text=text,
            checkpoint=text,
            topics=topics,
            occurred_at=date,
            scope=scope,
            facts=[],
        ),
        OWNER,
    )
    assert result["source_searchable"] and result["checkpoint_saved"]
    return result["source_event_id"]


@pytest.mark.parametrize(
    "prompt",
    [
        "evet hocam bu haldeyiz",
        "Hocam, şu an bu durumdayız!",
        "Peki hocam... şimdi böyle oldu",
        "Son durum böyle hocam",
        "evet, şu anda bu aşamadayız",
    ],
)
def test_progress(prompt):
    assert is_continuity_query(prompt)
    assert not followup_topic(prompt)


def test_progress_with_topic():
    assert followup_topic("Evet hocam, Atlas şu an bu haldeyiz.") == "atlas"
    assert not is_continuity_query("Bu haldeyiz diye ne yapalım?")
    assert not followup_topic("Hocam şimdi böyle oldu ama konu değişti")


def test_profile_replaces_old_and_respects_time_and_scope(brain):
    old = save(brain, "Prior drill", "2025-01-01", ["profile/atlas"])
    current = save(brain, "Drill X655 and Scatha", "2025-01-03", ["profile/atlas"])
    save(brain, "Hidden equipment", "2025-01-04", ["profile/atlas"], scope="private")
    save(brain, "Other equipment", "2025-01-04", ["profile/atlas2"])
    task = save(brain, "Divan complete", "2025-01-02", ["project/atlas"])

    def recall(**kwargs):
        return brain.dispatch(
            "brain.prepare_context", dict(query="Divan nerede kaldık?", budget=2400, **kwargs), OWNER
        )

    result = recall()
    assert set(result["sources"]) == {task, current}
    assert old not in str(result)
    assert set(recall(valid_at="2025-01-02")["sources"]) == {task, old}
    assert not recall(since="2025-01-03").get("sources")
    assert result["estimated_tokens_upper_bound"] <= 2400


def test_latest_state_beats_wordy_plan(brain, make_memory):
    make_memory("3.7M", subject="Hypixel SkyBlock", predicate="Gemstone Powder")
    for day in range(1, 7):
        save(
            brain,
            f"Plan {day} Hypixel SkyBlock mining Divan gemstone " + "z" * 420,
            f"2025-01-0{day}",
            ["Divan"],
        )
    latest = save(brain, "Divan complete " + "y" * 420, "2025-02-01", ["Hypixel SkyBlock", "Divan"])
    save(brain, "Unrelated mining", "2025-03-01", ["mining"])
    result = brain.dispatch(
        "brain.prepare_context",
        dict(query="Hypixel SkyBlock mining Divan gemstone nerede kalmıştık?", budget=2400),
        OWNER,
    )
    assert result["episodes"][0]["id"] == latest
    assert result["estimated_tokens_upper_bound"] <= 2400
    item = result["episodes"][0]
    assert item["end_char"] == item["start_char"] + len(item["text"])


def test_checkpoint_receipt_verifies_retries_and_new_versions(brain):
    data = dict(actor="assistant", source_text="Evidence", checkpoint="İlk durum", topics=["profile/örnek"])

    def write():
        return brain.dispatch("brain.remember", data, OWNER)

    first = write()
    assert first["checkpoint_saved"]
    assert write()["source_event_id"] == first["source_event_id"]
    data["checkpoint"] = "Different"
    updated = write()
    assert updated["checkpoint_saved"] and updated["source_event_id"] != first["source_event_id"]


def test_hook_uses_real_reader_and_respects_opt_in(brain, tmp_path):
    save(brain, "Private", "2025-01-02", ["atlas"], scope="private")
    saved = save(brain, "Atlas complete", "2025-01-01", ["atlas"])
    reader = Principal(id="test", role="reader", scopes=["global"], permissions=["read"], clearance=1)

    def handle(request):
        body = json.loads(request.content)
        assert body["scope"] == "global" and body["automatic"]
        result = brain.dispatch("brain.prepare_context", body, reader)
        return httpx.Response(200, json=result)

    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        for prompt in ("Evet hocam bu haldeyiz", "Atlas nerede kaldık?"):
            out = automatic_context(
                dict(hook_event_name="UserPromptSubmit", prompt=prompt), client, 8765, "test", projects=True
            )
            context = out["hookSpecificOutput"]["additionalContext"]
            assert saved in context and "Private" not in context and len(context.encode()) <= 1400
    base = hook_entry(tmp_path, tmp_path / "reader.token", 8765)
    assert "--projects" not in base["command"]
    upgrade = hook_entry(tmp_path, tmp_path / "reader.token", 8765, projects=True)
    staged = staged_config(staged_config(b"", base), upgrade)
    assert staged.count(b"--projects") == 1
    assert staged_config(staged, upgrade) == staged


def test_plain_query_expands_only_exact_project(brain):
    save(brain, "Ancient", "2025-01-01", ["profile/atlas"])
    profile = save(brain, "New equipment", "2025-01-02", ["profile/atlas"])
    save(brain, "Other equipment", "2025-01-03", ["profile/atlas2"])
    task = save(brain, "Workshop complete", "2025-01-04", ["project/atlas"])
    packet = brain.dispatch("brain.prepare_context", {"query": "Workshop"}, OWNER)
    assert [e["id"] for e in packet["episodes"]] == [task, profile]
    assert "Ancient" not in str(packet)


def test_ambiguous_project_does_not_expand(brain):
    save(brain, "One", "2025-01-02", ["profile/atlas"])
    save(brain, "Two", "2025-01-03", ["profile/other"])
    task = save(brain, "Comparison", "2025-01-04", ["project/atlas", "project/other"])
    result = brain.dispatch("brain.prepare_context", {"query": "Comparison nerede kaldık?"}, OWNER)
    assert result["sources"] == [task]


def test_preference_consent_does_not_grant_project_injection():
    def handle(request):
        assert request.url.path == "/api/action/brain.search"
        return httpx.Response(200, json={"items": []})

    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        assert not automatic_context(
            dict(hook_event_name="UserPromptSubmit", prompt="Evet hocam bu haldeyiz"), client, 8765, "test"
        )
