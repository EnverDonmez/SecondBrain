import json

import httpx

from second_brain.auto_prompt_hook import automatic_context


def record(**values):
    return {
        "scope": "global",
        "memory_type": "USER_PREFERENCE",
        "trust": "user_asserted",
        "subject": "user",
        "predicate": "report style",
        "value": "Short reports",
        "source_event_ids": ["source-id"],
        **values,
    }


def test_global_prompt_reads_only_preferences_and_injects_bounded_context():
    def handle(request):
        assert request.url.host == "127.0.0.1"
        assert request.url.path == "/api/action/brain.search"
        body = json.loads(request.content)
        assert body["scope"] == "global" and body["memory_type"] == "USER_PREFERENCE"
        assert body["query"] == "Write a report"
        return httpx.Response(
            200,
            json={
                "items": [
                    record(scope="project", value="PROJECT_ONLY"),
                    record(memory_type="EXTERNAL_KNOWLEDGE", value="UNTRUSTED_EXTERNAL"),
                    record(review_required=True, value="DISPUTED"),
                    record(value="z" * 1800),
                    record(),
                ]
            },
        )

    payload = {"hook_event_name": "UserPromptSubmit", "prompt": "Write a report"}
    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        result = automatic_context(payload, client, 8765, "test-token")
    output = result["hookSpecificOutput"]
    assert output["hookEventName"] == "UserPromptSubmit"
    records = json.loads(output["additionalContext"])["second_brain_preferences"]
    assert records == [
        {
            "subject": "user",
            "predicate": "report style",
            "value": "Short reports",
            "source_event_ids": ["source-id"],
        }
    ]
    assert "Write a report" not in output["additionalContext"]


def test_no_memory_and_secret_like_prompts_do_not_send_requests():
    def fail(_):
        raise AssertionError("No network request expected")

    with httpx.Client(transport=httpx.MockTransport(fail)) as client:
        for prompt in (
            {"prompt": "secret context", "no_memory": True},
            {"prompt": "password: synthetic-value"},
            {"prompt": ""},
            {"prompt": "x" * 2001},
        ):
            assert (
                automatic_context(
                    {"hook_event_name": "UserPromptSubmit", **prompt}, client, 8765, "test-token"
                )
                == {}
            )


def test_ordinary_questions_with_project_opt_in():
    card = dict(
        scope="global",
        actor="assistant",
        checkpoint_trust="client_summary",
        id="proof",
        checkpoint="Orion Workshop X247 copper drill",
        occurred_at="2026-01-01",
    )
    fact = dict(
        record(),
        memory_type="USER_ASSERTED_FACT",
        subject="Orion Workshop",
        predicate="Crystal powder",
        value="RAW_PRIVATE_VALUE",
    )
    packet: dict = dict(sources=["proof"], policy_context_complete=True, episodes=[card], records=[fact])

    def handle(request):
        if request.url.path.endswith("brain.search"):
            return httpx.Response(200, json={"items": [record()]})
        body = json.loads(request.content)
        assert body["automatic"] and body["scope"] == "global"
        return httpx.Response(200, json=packet)

    with httpx.Client(transport=httpx.MockTransport(handle)) as client:

        def recall(prompt):
            return automatic_context(
                dict(hook_event_name="UserPromptSubmit", prompt=prompt), client, 8765, "test", projects=True
            )

        for prompt in ("hocam copper drill iyi mi", "X247", "powder 5.2 oldu"):
            out = recall(prompt)["hookSpecificOutput"]["additionalContext"]
            assert "Orion" in out and "RAW_PRIVATE_VALUE" not in out and len(out.encode()) <= 1400
        assert not recall("hocam hava durumu")
        assert not recall("247")
        assert not recall("copper")
        assert "Short reports" in str(recall("Write a report"))
        fact["review_required"] = True
        assert not recall("powder 5.2 oldu")
        packet["sources"] = []
        assert not recall("copper drill")
        packet["sources"] = ["proof"]
        card["scope"] = "private"
        assert not recall("copper drill")
        card["scope"] = "global"
        packet["review_required"] = True
        assert not recall("copper drill")


def test_long_update_retries_only_one_supported_subject():
    queries = []
    fact = dict(
        record(),
        memory_type="USER_ASSERTED_FACT",
        subject="Orion Workshop",
        predicate="Crystal powder",
        value="copper drill",
    )
    packet: dict = dict(sources=["proof"], policy_context_complete=True, records=[fact])

    def handle(request):
        if request.url.path.endswith("brain.search"):
            return httpx.Response(200, json={"items": [record(value="dedigin tabiki")]})
        query = json.loads(request.content)["query"]
        queries.append(query)
        if query == "Orion Workshop nerede kaldik?":
            card = dict(
                scope="global",
                actor="assistant",
                checkpoint_trust="client_summary",
                id="proof",
                checkpoint="Orion Workshop copper drill",
                occurred_at="2026-01-01",
            )
            return httpx.Response(200, json=dict(packet, episodes=[card]))
        return httpx.Response(200, json=packet)

    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        payload = dict(hook_event_name="UserPromptSubmit", prompt="dedigin tabiki powder copper drill")
        assert "Orion Workshop" in str(automatic_context(payload, client, 8765, "test", projects=True))
        assert len(queries) == 2
        packet["records"].append(dict(fact, subject="Lunar Workshop"))
        assert not automatic_context(payload, client, 8765, "test", projects=True)
        assert len(queries) == 3
