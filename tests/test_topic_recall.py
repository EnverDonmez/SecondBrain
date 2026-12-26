from second_brain.models import OWNER, Principal


def save(brain, text, date, topics, scope="global"):
    return brain.dispatch(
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
    )["source_event_id"]


def test_focused_recall_keeps_source_over_course_preferences(brain, make_memory):
    for i in range(15):
        make_memory(
            "Quiz details " * 10, subject="Course", predicate=f"exercise{i}", memory_type="USER_PREFERENCE"
        )
    event = save(brain, "Current plan " + "x" * 420, "2025-01-01", ["sandbox/game/atlas"])
    packet = brain.dispatch("brain.prepare_context", {"query": "sandbox inventory", "budget": 1500}, OWNER)
    assert event in packet["sources"]
    assert not packet["records"]
    assert packet["estimated_tokens_upper_bound"] <= 1500
    assert packet["episodes"][0]["trust"] == "source_only"


def test_topic_followup_prefers_latest_matching_checkpoint(brain):
    for day in range(1, 6):
        save(brain, "Atlas Atlas previous option", f"2025-01-0{day}", ["atlas"])
    chosen = save(brain, "Current plan " + "y" * 450, "2025-02-01", ["sandbox/atlas"])
    save(brain, "Unrelated", "2025-03-01", ["orion"])
    save(brain, "Restricted Atlas", "2025-04-01", ["atlas"], scope="private")
    reader = Principal(id="test", scopes=["global"], permissions=["read"])
    packet = brain.dispatch("brain.prepare_context", {"query": "Hocam Atlas nerede kalmıştık?"}, reader)
    assert packet["episodes"][0]["id"] == chosen
    assert "Restricted" not in str(packet)
    assert "Unrelated" not in str(packet)
    assert packet["episodes"][0]["checkpoint_trust"] == "client_summary"


def test_informal_handoff(brain):
    chosen = save(brain, "Atlas", "2025-01-01", ["atlas"])
    packet = brain.dispatch("brain.prepare_context", {"query": "Hocam, şimdi böyle oldu."}, OWNER)
    assert packet["handoffs"][0]["id"] == chosen


def test_topic_history_and_unrelated_queries(brain):
    first = save(brain, "Initial plan", "2025-01-01", ["atlas"])
    later = save(brain, "New plan", "2025-02-01", ["atlas"])
    request = {"query": "Atlas nerede kaldık?", "valid_at": "2025-01-15"}
    packet = brain.dispatch("brain.prepare_context", request, OWNER)
    assert packet["sources"] == [first]
    assert later not in str(packet)
    miss = brain.dispatch("brain.prepare_context", {"query": "Orion nerede kaldık?"}, OWNER)
    assert not miss["sources"]
    assert "No task-specific evidence found." in miss["uncertainties"]


def test_matching_preference_and_policy_survive(brain, make_memory):
    rule = make_memory("General rule", predicate="rule", memory_type="POLICY")
    pref = make_memory("Quiz details", subject="Course", predicate="quiz", memory_type="USER_PREFERENCE")
    packet = brain.dispatch("brain.prepare_context", {"query": "Quiz"}, OWNER)
    assert {rule["id"], pref["id"]} <= {row["id"] for row in packet["records"]}
    assert packet["policy_context_complete"]


def test_global_subject_preference_needs_topic_in_project(brain, make_memory):
    pref = make_memory("Quiz details", subject="Course", predicate="quiz", memory_type="USER_PREFERENCE")
    for query, expected in [("Quiz", True), ("Inventory", False)]:
        packet = brain.dispatch("brain.prepare_context", {"scope": "project", "query": query}, OWNER)
        assert (pref["id"] in {r["id"] for r in packet["records"]}) == expected


def test_impossible_episode_range_has_no_source(brain):
    save(brain, "New plan", "2025-02-01", ["atlas"])
    packet = brain.dispatch(
        "brain.prepare_context",
        {"query": "atlas nerede kaldık?", "valid_at": "2025-01-01", "since": "2025-02-01"},
        OWNER,
    )
    assert not packet["sources"]
