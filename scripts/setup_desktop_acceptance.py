"""Prepare an isolated, explicitly synthetic Desktop acceptance workspace."""

import argparse
import json
from pathlib import Path

from second_brain.api import create_app
from second_brain.client_config import install_codex_hooks
from second_brain.models import OWNER, EventInput, Principal
from second_brain.reliability import Check, Rule
from second_brain.reliability.policies import Policies
from second_brain.security import create_token
from second_brain.service import ensure_service, service_lock
from second_brain.vault import write_private


def setup(project, port, start=True):
    project = Path(project).resolve()
    production = Path(__file__).resolve().parents[1]
    if project == production or project.is_relative_to(production / "data") or port == 8765:
        raise ValueError("Synthetic acceptance must not use the production workspace/data/port")
    project.mkdir(parents=True, exist_ok=True)
    root = project / "data"
    manifest_path = project / "ACCEPTANCE.json"
    if manifest_path.exists():
        raise ValueError("Existing acceptance workspace preserved; inspect its manifest")
    with service_lock(root):
        app = create_app(root, run_worker=False)
        brain = app.state.brain
        source = brain.events.ingest(
            EventInput(
                source="synthetic-acceptance-owner",
                source_id="approved-fixture-rule",
                actor="user",
                scope="desktop-acceptance",
                sensitivity=0,
                text="Synthetic acceptance only: final JSON result must equal DESKTOP_SYNTHETIC_OK.",
            ),
            OWNER,
        )
        candidate = Policies(brain).propose(
            Rule(
                id="desktop_synthetic_result",
                priority="P0",
                checks=[
                    Check(
                        id="result",
                        validator="json_field_equals",
                        parameters={"field": "result", "expected": "DESKTOP_SYNTHETIC_OK"},
                    )
                ],
            ),
            [source["id"]],
            OWNER,
            "desktop-acceptance",
            sensitivity=0,
        )
        brain.memory.commit(candidate["id"], OWNER)
        principal = Principal(
            id="desktop-synthetic-client",
            role="agent",
            scopes=["desktop-acceptance"],
            permissions=["read", "capture"],
            clearance=1,
        )
        token = create_token(brain.db, OWNER, "synthetic Desktop acceptance", principal)["token"]
        token_path = root / "connections/codex/client.token"
        token_path.parent.mkdir(parents=True)
        write_private(token_path, token.encode())
        hooks = install_codex_hooks(
            project, token_path, scope="desktop-acceptance", port=port, version="0.171.0-alpha.13.2"
        )
    manifest = {
        "synthetic_only": True,
        "project": str(project),
        "port": port,
        "scope": "desktop-acceptance",
        "policy_memory_id": candidate["id"],
        "expected_result": "DESKTOP_SYNTHETIC_OK",
        "production_data_access": False,
        "hook_configuration": hooks,
        "host_trust": "PENDING_USER_REVIEW",
        "valid_final": '{"result":"DESKTOP_SYNTHETIC_OK"}',
        "invalid_final": '{"result":"INTENTIONALLY_INVALID"}',
        "advisory_external_delivery": True,
        "model_performance_experiment": False,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    if start:
        manifest["service"] = ensure_service(root, port)
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, required=True)
    parser.add_argument("--port", type=int, default=18765)
    parser.add_argument("--no-start", action="store_true")
    options = parser.parse_args()
    result = setup(options.project_root, options.port, not options.no_start)
    print(
        json.dumps(
            {
                "manifest": str(options.project_root / "ACCEPTANCE.json"),
                "synthetic_only": True,
                "policy_memory_id": result["policy_memory_id"],
                "hook_trust": result["host_trust"],
            }
        )
    )
