"""Read-only local diagnostics; does not create a brain or expose credentials."""

import sqlite3
import json
import importlib.metadata
from contextlib import closing
from pathlib import Path

import httpx

from . import __version__
from .credentials import client_token
from .service import service_health, validate_service


def diagnose(root, port=8765):
    root = Path(root).resolve()
    checks = []
    assurance = []

    def add(name, ok, detail):
        checks.append({"name": name, "ok": ok, "detail": detail})

    path = root / "brain.sqlite3"
    if not path.is_file():
        add("database", False, "No database yet. Start the service to initialize it.")
    else:
        try:
            with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=5)) as con:
                integrity = con.execute("PRAGMA quick_check").fetchone()[0]
                schema = con.execute("PRAGMA user_version").fetchone()[0]
                expected = len(list((Path(__file__).parent / "migrations").glob("*.sql")))
                add("database", integrity == "ok", integrity)
                add("schema", schema == expected, {"current": schema, "expected": expected})
                if schema == expected:
                    orphan = con.execute(
                        "SELECT COUNT(*) FROM memory_fts f LEFT JOIN memories m ON m.id=f.id WHERE m.id IS NULL"
                    ).fetchone()[0]
                    missing = con.execute(
                        "SELECT COUNT(*) FROM memories m WHERE m.status='active' AND NOT EXISTS(SELECT 1 FROM memory_fts f WHERE f.id=m.id)"
                    ).fetchone()[0]
                    add(
                        "canonical_fts_consistency",
                        orphan == 0 and missing == 0,
                        {"orphan": orphan, "missing_active": missing},
                    )
                    pending = con.execute(
                        "SELECT COUNT(*) FROM memories WHERE subject='prevention' AND status='candidate'"
                    ).fetchone()[0]
                    assurance.append(
                        {
                            "name": "prevention_candidates",
                            "status": "OBSERVED",
                            "count": pending,
                            "note": "Candidate records; states require authorized API inspection",
                        }
                    )
        except sqlite3.Error:
            add("database", False, "Cannot read the database; check permissions and integrity.")
    owner_path = root / "owner.token"
    add("owner_key", owner_path.is_file(), "Key contents are never included.")
    add(
        "owner_key_strength",
        owner_path.is_file() and owner_path.stat().st_size >= 48,
        "Length heuristic only; cryptographic generation is established by rotation evidence",
    )
    try:
        health = service_health(port)
        if health:
            validate_service(health, root)
        add(
            "service",
            health is not None,
            "Ready" if health else "Offline. Run scripts/Start.ps1 -Background.",
        )
    except (RuntimeError, ValueError) as exc:
        health = None
        add("service", False, str(exc))
    try:
        token = client_token()
        # The managed local connection is discoverable without opening host configuration.
        managed = root / "connections/codex/client.token"
        if not token and managed.is_file():
            token = managed.read_text("utf-8").strip() if managed.stat().st_size <= 4096 else ""
        if token and health:
            with httpx.Client(trust_env=False, timeout=5) as client:
                response = client.get(
                    f"http://127.0.0.1:{port}/api/receipts",
                    headers={"Authorization": "Bearer " + token},
                )
            add("client_connection", response.status_code == 200, {"http_status": response.status_code})
            assurance.append(
                {
                    "name": "usage",
                    "status": "OBSERVED" if response.status_code == 200 else "UNVERIFIED",
                    "details": response.json() if response.status_code == 200 else None,
                }
            )
            with httpx.Client(trust_env=False, timeout=5) as client:
                runtime = client.get(
                    f"http://127.0.0.1:{port}/api/runtime", headers={"Authorization": "Bearer " + token}
                )
            add(
                "runtime",
                runtime.status_code == 200,
                runtime.json() if runtime.status_code == 200 else "Runtime endpoint unavailable",
            )
            if runtime.status_code == 200:
                loaded = runtime.json()["startup"]["opentelemetry_api_loaded"]
                add(
                    "loaded_security_patch",
                    tuple(int(v) for v in loaded.split(".")[:3]) >= (1, 45, 2),
                    {"loaded_version": loaded, "scope": "CVE-2026-126360 only"},
                )
            with httpx.Client(trust_env=False, timeout=5) as client:
                engines = client.get(
                    f"http://127.0.0.1:{port}/api/reliability/status",
                    headers={"Authorization": "Bearer " + token},
                )
            assurance.append(
                {
                    "name": "reliability_registry",
                    "status": "OBSERVED" if engines.status_code == 200 else "UNVERIFIED",
                    "details": engines.json() if engines.status_code == 200 else "Endpoint unavailable",
                }
            )
        else:
            add("client_connection", False, "Start the service and configure a restricted client token.")
    except (OSError, ValueError, httpx.HTTPError):
        add("client_connection", False, "Cannot read the restricted token or contact the service.")
    hook_path = Path(__file__).resolve().parents[1] / ".codex/hooks.json"
    try:
        hooks = json.loads(hook_path.read_text("utf-8"))["hooks"] if hook_path.exists() else {}
        assurance.append(
            {
                "name": "codex_hook_configuration",
                "status": "CONFIGURED" if hooks else "MISSING",
                "events": sorted(hooks),
                "trust_and_actual_execution": "UNVERIFIED; inspect receipts and host /hooks",
            }
        )
    except (ValueError, KeyError, OSError):
        assurance.append({"name": "codex_hook_configuration", "status": "INVALID"})
    assurance.extend(
        [
            {
                "name": "installed_dependency",
                "opentelemetry_api": importlib.metadata.version("opentelemetry-api"),
                "status": "OBSERVED",
                "note": "Installed metadata is distinct from server startup evidence",
            },
            {
                "name": "backups",
                "count": len(list((root / "backups").glob("*.sbbackup"))),
                "status": "OBSERVED",
                "restore_test": "UNVERIFIED by this read-only diagnostic",
            },
            {
                "name": "stdio_mcp",
                "status": "UNVERIFIED",
                "note": "HTTP readiness is not stdio proof; run the separate smoke",
                "startup_reports": [str(p) for p in sorted((root / "runtime").glob("mcp-*.json"))[-5:]],
                "startup_report_note": "Local evidence; verify PID against the host process tree before treating as current",
            },
        ]
    )
    return {
        "version": __version__,
        "ready": all(c["ok"] for c in checks),
        "checks": checks,
        "assurance": assurance,
        "model_success_verified": False,
        "repairs_performed": False,
    }
