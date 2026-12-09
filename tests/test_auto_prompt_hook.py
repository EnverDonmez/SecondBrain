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
