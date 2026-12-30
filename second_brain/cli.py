import argparse
import json
import os
import sys
from pathlib import Path

import httpx


def main():
    parser = argparse.ArgumentParser(prog="second-brain")
    parser.add_argument("--data", default=os.environ.get("SB_DATA_DIR", "data"))
    sub = parser.add_subparsers(dest="command", required=True)
    serve = sub.add_parser("serve")
    serve.add_argument("--port", type=int, default=8765)
    start = sub.add_parser("start", help="Start or reuse the local background service")
    start.add_argument("--port", type=int, default=8765)
    doctor = sub.add_parser("doctor", help="Read-only database and connection checks")
    doctor.add_argument("--port", type=int, default=8765)
    sub.add_parser("mcp")
    usage = sub.add_parser("usage", help="Read server-observed memory and lifecycle receipts")
    usage.add_argument("--scope")
    review = sub.add_parser("policy-review", help="Read scoped POLICY candidates and their evidence")
    review.add_argument("--scope")
    session = sub.add_parser("session-writes", help="Preview audited memory writes without changing them")
    session.add_argument("--scope", required=True)
    session.add_argument("--session-id", required=True)
    session.add_argument("--limit", type=int, default=50)
    rotation = sub.add_parser(
        "rotate-owner-key", help="Replace the local owner key while the service is stopped"
    )
    rotation.add_argument("--rollback-id", help="Offline emergency recovery; restores the previous key")
    hygiene = sub.add_parser("memory-review", help="Read the latest local memory hygiene report")
    hygiene.add_argument("--day", help="Preview a local day (YYYY-MM-DD), without writing a report")
    statement_preview = sub.add_parser(
        "statement-preview", help="Compare an explicit statement locally without writing"
    )
    statement_preview.add_argument("--scope", required=True)
    statement_preview.add_argument("--subject", required=True)
    statement_preview.add_argument("--predicate", required=True)
    statement_preview.add_argument("--sensitivity", type=int, choices=range(4), required=True)
    statement_preview.add_argument(
        "--memory-type", required=True, choices=["USER_ASSERTED_FACT", "PROJECT_STATE", "DECISION"]
    )
    statement_preview.add_argument("--correction", action="store_true")
    statement_preview.add_argument("--explicit-interval", action="store_true")
    sub.add_parser("model-install")
    sub.add_parser("speech-model-install")
    app_server = sub.add_parser("codex-capture")
    app_server.add_argument("--thread-id", required=True)
    app_server.add_argument("--scope", default="global")
    app_server.add_argument("--watch-seconds", type=int, default=0)
    benchmark = sub.add_parser("benchmark")
    benchmark.add_argument(
        "--split", choices=["development", "validation", "test", "all"], default="validation"
    )
    benchmark.add_argument("--performance", action="store_true")
    search = sub.add_parser("search")
    search.add_argument("query")
    search.add_argument("--scope")
    clip = sub.add_parser("clip", help="Capture a link, text, or file for the assistant's inbox")
    clip_source = clip.add_mutually_exclusive_group(required=True)
    clip_source.add_argument("--url")
    clip_source.add_argument("--text")
    clip_source.add_argument("--stdin", action="store_true", help="Read UTF-8 clipboard text or a link")
    clip_source.add_argument("--file", type=Path)
    clip.add_argument("--scope", default=os.environ.get("SB_SCOPE", "global"))
    clip.add_argument("--sensitivity", type=int, choices=range(4), default=1)
    clip.add_argument("--note", default="")
    hook = sub.add_parser("hook")
    hook.add_argument("--client", required=True, choices=["codex", "claude-code", "gemini-cli", "cursor"])
    hook.add_argument("--scope", default=os.environ.get("SB_SCOPE", "global"))
    hook.add_argument("--project-root", type=Path, default=os.environ.get("SB_PROJECT_ROOT"))
    hook.add_argument(
        "--context-only", action="store_true", help="Read continuity context without capturing events"
    )
    setup = sub.add_parser("client-config")
    setup.add_argument("--client", required=True, choices=["codex", "claude-code", "gemini-cli", "cursor"])
    automatic = sub.add_parser(
        "setup-codex-default", help="Owner setup: stage a hook for native Codex approval"
    )
    automatic.add_argument("--port", type=int, default=8765)
    automatic.add_argument(
        "--projects",
        action="store_true",
        help="Also return global assistant summaries for progress and handoff prompts",
    )
    args = parser.parse_args()
    if args.command == "setup-codex-default":
        from .onboarding import setup_codex_default

        try:
            print(
                json.dumps(
                    setup_codex_default(args.data, args.port, projects=args.projects), ensure_ascii=False
                )
            )
        except (ValueError, OSError, RuntimeError, httpx.HTTPError) as exc:
            parser.error(str(exc))
    elif args.command == "serve":
        from .api import create_app
        from .service import service_lock
        import uvicorn

        root = Path(args.data).resolve()
        try:
            if not 1 <= args.port <= 65535:
                parser.error("Port must be between 1 and 65535")
            with service_lock(root):
                print(f"Second Brain OS: http://127.0.0.1:{args.port}")
                print(f"Owner login key: {root / 'owner.token'} (never share this key with models)")
                uvicorn.run(
                    create_app(root),
                    host="127.0.0.1",
                    port=args.port,
                    access_log=False,
                    log_level="warning",
                    proxy_headers=False,
                )
        except RuntimeError as exc:
            parser.error(str(exc))
    elif args.command == "rotate-owner-key":
        from .maintenance import rotate_owner

        print(json.dumps(rotate_owner(args.data, args.rollback_id)))
    elif args.command == "memory-review":
        from datetime import date
        import sqlite3

        from .episode_hygiene import read_report

        try:
            day = date.fromisoformat(args.day) if args.day else None
            print(json.dumps(read_report(args.data, day), ensure_ascii=False))
        except (ValueError, OSError, sqlite3.Error):
            parser.error("Use YYYY-MM-DD and an existing SecondBrain data directory")
    elif args.command == "statement-preview":
        import sqlite3

        from .statement_shadow import preview

        value = sys.stdin.read(515).removesuffix("\n").removesuffix("\r")
        if len(value) > 512 or "\n" in value or "\r" in value:
            parser.error("Supply one statement of at most 512 characters on stdin")
        try:
            result = preview(
                args.data,
                scope=args.scope,
                subject=args.subject,
                predicate=args.predicate,
                value=value,
                sensitivity=args.sensitivity,
                memory_type=args.memory_type,
                correction=args.correction,
                explicit_interval=args.explicit_interval,
            )
        except (ValueError, OSError, sqlite3.Error) as exc:
            parser.error(f"Could not read statement preview: {exc}")
        print(json.dumps(result, ensure_ascii=False))
    elif args.command == "start":
        from .service import ensure_service

        try:
            print(json.dumps(ensure_service(args.data, args.port), ensure_ascii=False))
        except (RuntimeError, ValueError, OSError) as exc:
            parser.error(str(exc))
    elif args.command == "doctor":
        from .doctor import diagnose

        report = diagnose(args.data, args.port)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        raise SystemExit(0 if report["ready"] else 1)
    elif args.command == "mcp":
        from .runtime import record_mcp_startup
        from .mcp_server import main as mcp_main

        record_mcp_startup(args.data)
        mcp_main()
    elif args.command == "codex-capture":
        from .app_server import capture_thread

        print(json.dumps(capture_thread(args.thread_id, args.scope, args.watch_seconds), ensure_ascii=False))
    elif args.command == "speech-model-install":
        from .local_media import install_speech_model

        result = install_speech_model(Path(args.data))
        print(
            json.dumps(
                {
                    "repository": result["repository"],
                    "revision": result["revision"],
                    "files": len(result["sha256"]),
                }
            )
        )
    elif args.command == "session-writes":
        owner_file = Path(args.data) / "owner.token"
        if not owner_file.is_file() or owner_file.stat().st_size > 4096:
            parser.error("Local owner token is unavailable; select the running service's data directory")
        from .service import service_health, validate_service

        port = int(os.environ.get("SB_PORT", "8765"))
        health = service_health(port)
        if health is None:
            parser.error("The local SecondBrain service is not running")
        validate_service(health, args.data)
        with httpx.Client(
            base_url=f"http://127.0.0.1:{port}",
            headers={"Authorization": "Bearer " + owner_file.read_text("utf-8").strip()},
            trust_env=False,
            timeout=10,
        ) as client:
            response = client.get(
                "/api/session-writes",
                params={"scope": args.scope, "session_id": args.session_id, "limit": args.limit},
            )
            response.raise_for_status()
            print(json.dumps(response.json(), ensure_ascii=False, indent=2))
    elif args.command == "model-install":
        from .providers import install_model

        print(json.dumps(install_model(Path(args.data)), ensure_ascii=False))
    elif args.command == "benchmark":
        from .benchmark import run_evaluation, run_performance

        result = (
            run_performance(Path(args.data) / "performance")
            if args.performance
            else run_evaluation(Path(args.data) / "evaluation", split=args.split)
        )
        print(json.dumps(result, ensure_ascii=False, indent=2))
    elif args.command == "client-config":
        from .client_config import generate

        print(json.dumps(generate(args.client, Path.cwd()), ensure_ascii=False, indent=2))
    else:
        from .credentials import client_token

        payload = None
        if args.command == "hook":
            payload = json.loads(sys.stdin.buffer.read(2_000_001).decode("utf-8-sig"))
            if payload.get("no_memory") is True:
                print("{}")
                return
            if args.project_root:
                cwd = payload.get("cwd")
                if (
                    not isinstance(cwd, str)
                    or not Path(cwd).is_absolute()
                    or not Path(cwd).resolve().is_relative_to(args.project_root.resolve())
                ):
                    print("{}")
                    return
        token = client_token()
        if not token and args.command in {"usage", "policy-review"}:
            managed = Path(args.data) / "connections/codex/client.token"
            if managed.is_file() and managed.stat().st_size <= 4096:
                token = managed.read_text("utf-8").strip()
        if not token:
            if args.command == "hook" and args.context_only:
                print("{}")
                return
            parser.error("SB_TOKEN must contain a restricted API token")
        port = int(os.environ.get("SB_PORT", "8765"))
        from .service import service_health

        # service_health refuses ports that do not answer as this application.
        if service_health(port) is None:
            if args.command == "hook" and args.context_only:
                print("{}")
                return
            parser.error("The local SecondBrain service is not running")
        with httpx.Client(
            base_url=f"http://127.0.0.1:{port}",
            headers={"Authorization": "Bearer " + token},
            trust_env=False,
            timeout=30,
        ) as client:
            if args.command in {"usage", "policy-review"}:
                endpoint = "/api/receipts" if args.command == "usage" else "/api/policies/review"
                response = client.get(endpoint, params={"scope": args.scope} if args.scope else {})
                if response.status_code == 404:
                    print(
                        json.dumps(
                            {
                                "service_reachable": True,
                                "receipts_available": False,
                                "status": "UNVERIFIED",
                                "reason": "Running service needs the new receipt API; reload pending",
                            }
                        )
                    )
                    return
                response.raise_for_status()
                print(json.dumps(response.json(), ensure_ascii=False, indent=2))
            elif args.command == "clip":
                clip_request(client, args)
            elif args.command == "hook":
                assert payload is not None
                if not args.context_only:
                    response = client.post(
                        "/api/capture/" + args.client, params={"scope": args.scope}, json=payload
                    )
                    response.raise_for_status()
                event_name = (
                    payload.get("hook_event_name")
                    or payload.get("hookEventName")
                    or payload.get("event_name")
                )
                if event_name in {"SessionStart", "sessionStart"}:
                    try:
                        response = client.post(
                            "/api/context/preview"
                            if args.context_only
                            else "/api/action/brain.prepare_context",
                            json={"query": "Nerede kalmıştık?", "scope": args.scope, "budget": 2000},
                            timeout=2,
                        )
                        response.raise_for_status()
                        context = response.json()
                    except (httpx.HTTPError, ValueError):
                        # Normal MCP retrieval can still resume the project when the hook is unavailable.
                        print("{}")
                        return
                    print(
                        json.dumps(
                            {
                                "hookSpecificOutput": {
                                    "hookEventName": event_name,
                                    "additionalContext": json.dumps(context, ensure_ascii=False),
                                }
                            },
                            ensure_ascii=False,
                        )
                    )
                else:
                    print("{}")
            else:
                response = client.post("/api/search", json={"query": args.query, "scope": args.scope})
                response.raise_for_status()
                print(json.dumps(response.json(), ensure_ascii=False, indent=2))


def clip_request(client, args):
    options = {"scope": args.scope, "sensitivity": args.sensitivity, "note": args.note}
    if args.file is not None:
        from .importers import MAX_FILE

        with args.file.open("rb") as source:
            if not 0 < os.fstat(source.fileno()).st_size <= MAX_FILE:
                raise ValueError("File must be between 1 byte and 100 MiB")
            response = client.post("/api/inbox/file", data=options, files={"file": (args.file.name, source)})
    else:
        value = sys.stdin.buffer.read(96_004).decode("utf-8-sig") if args.stdin else args.url or args.text
        value = value.strip()
        is_url = args.url is not None or (
            args.stdin
            and value.lower().startswith(("https://", "http://"))
            and not any(c.isspace() for c in value)
        )
        response = client.post(
            "/api/inbox", json={**options, "text": value, "kind": "url" if is_url else "text"}
        )
    response.raise_for_status()
    print(json.dumps(response.json(), ensure_ascii=False))


if __name__ == "__main__":
    main()
