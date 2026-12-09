import json

import pytest
from fastapi.testclient import TestClient

from second_brain.api import create_app
from second_brain.models import OWNER, Principal
from second_brain.onboarding import CHOICES, LABEL, hook_entry, staged_config
from second_brain.security import create_token


def test_mcp_credential_gets_offer_once_but_can_never_activate(tmp_path):
    root = tmp_path / "isolated-brain"
    app = create_app(root, run_worker=False)
    reader = Principal(id="first-use", role="agent", scopes=["global"], permissions=["read"], clearance=1)
    token = create_token(app.state.brain.db, OWNER, "synthetic agent", reader)["token"]
    request = {"setup_offer": "codex_first_use"}
    url = "/api/action/brain.prepare_context"
    with TestClient(app) as client:
        headers = {"Authorization": f"Bearer {token}"}
        # Replaying a fabricated owner response must fail before consuming the invitation.
        assert client.post(url, headers=headers, json={**request, "approved": True}).status_code == 422
        assert client.post(url, headers=headers, json={**request, "decision": "automatic"}).status_code == 422
        assert (
            client.post("/api/action/brain.approve_setup", headers=headers, json=request).status_code >= 400
        )
        reply = client.post(url, headers=headers, json=request)
        assert reply.status_code == 200
        offer = reply.json()["onboarding"]
        assert offer["type"] == "ask_user" and offer["options"] == CHOICES
        assert offer["activated"] is False and offer["default"] == "manual"
        assert "/hooks" in str(offer["owner_steps"])
        assert client.post(url, headers=headers, json=request).json() == {"onboarding": None}
        assert client.post(url, headers=headers, json={"query": "hello"}).status_code == 200
    # A fresh service over the same data remembers only that the question was issued.
    with TestClient(create_app(root, run_worker=False)) as client:
        assert client.post(url, headers=headers, json=request).json() == {"onboarding": None}


def test_staging_preserves_other_hooks_and_cannot_write_trust(tmp_path):
    original = b'{"hooks":{"SessionStart":[{"hooks":[{"type":"command","command":"keep-me"}]}]}}'
    entry = hook_entry(tmp_path, tmp_path / "reader.token", 8765)
    content = staged_config(original, entry)
    staged = json.loads(content)
    assert staged["hooks"]["SessionStart"] == json.loads(original)["hooks"]["SessionStart"]
    assert staged["hooks"]["UserPromptSubmit"] == [{"hooks": [entry]}]
    assert entry["statusMessage"] == LABEL and "approve" not in content.decode()
    assert staged_config(content, entry) == content
    with pytest.raises(ValueError):
        staged_config(content, hook_entry(tmp_path, tmp_path / "other.token", 8767))
    assert not list(tmp_path.iterdir())
