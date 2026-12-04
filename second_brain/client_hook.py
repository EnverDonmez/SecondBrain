"""Privacy-preserving Codex hook command. Only context metadata is persisted server-side."""

import argparse
import json
import sys
from pathlib import Path

import httpx

from .client_adapters import hook_payload, render_hook_response
from .service import validate_service


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--project-root", type=Path, required=True)
    parser.add_argument("--scope", required=True)
    parser.add_argument("--token-file", type=Path, required=True)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--client-version", default="unknown")
    args = parser.parse_args()
    try:
        raw = sys.stdin.buffer.read(128001)
        if len(raw) > 128000:
            raise ValueError("Hook payload exceeds limit")
        payload = json.loads(raw.decode("utf-8-sig"))
        if not isinstance(payload, dict) or not 1 <= args.port <= 65535:
            raise ValueError("Invalid hook input or port")
        if not isinstance(payload.get("cwd"), str) or not Path(payload["cwd"]).is_absolute():
            raise ValueError("An explicit client working directory is required")
        cwd = Path(payload.get("cwd", "")).resolve()
        if not cwd.is_relative_to(args.project_root.resolve()) or payload.get("no_memory") is True:
            print("{}")
            return
        if args.token_file.name.casefold() == "owner.token" or args.token_file.stat().st_size > 4096:
            raise ValueError("A restricted token file is required")
        token = args.token_file.read_text("utf-8").strip()
        request = hook_payload(payload, args.scope, args.client_version)
        with httpx.Client(
            trust_env=False, follow_redirects=False, timeout=0.5 if request.event == "SessionEnd" else 3
        ) as client:
            # Identify the expected local data directory before transmitting the credential.
            health = client.get(f"http://127.0.0.1:{args.port}/healthz")
            health.raise_for_status()
            info = health.json()
            if not isinstance(info, dict) or info.get("application") != "second-brain-os":
                raise ValueError("Unexpected local service")
            validate_service(info, args.project_root / "data")
            response = client.post(
                f"http://127.0.0.1:{args.port}/api/client/lifecycle",
                headers={"Authorization": "Bearer " + token},
                json=request.model_dump(),
            )
            response.raise_for_status()
        print(json.dumps(render_hook_response(request.event, response.json()), ensure_ascii=False))
    except (ValueError, RuntimeError, OSError, httpx.HTTPError):
        # Failure is visible to the host. It cannot be reported as a successful injection.
        print(
            json.dumps({"systemMessage": "Second Brain hook unavailable; automatic context was not loaded."})
        )
        print("second_brain_hook_unavailable", file=sys.stderr)
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
