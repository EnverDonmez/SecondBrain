"""Offline A–F plumbing demonstration. Not an LLM efficacy experiment."""

import argparse
import hashlib
import json
import platform
import tempfile
import time
from pathlib import Path

from ..core import Brain
from ..db import dumps
from ..models import OWNER, ContextInput, EventInput, now
from .engine import ReliabilityEngine
from .metrics import difference, summarize
from .models import ModelRequest, ProviderUnavailable, ScriptedAdapter, invoke
from .policies import compile_context, conflicts
from .schema import Check, Rule, Task

GROUPS = {
    "A": {"memory": "none", "rules": False, "validation": False, "correction": False},
    "B": {"memory": "standard", "rules": False, "validation": False, "correction": False},
    "C": {"memory": "advanced", "rules": False, "validation": False, "correction": False},
    "D": {"memory": "advanced", "rules": True, "validation": False, "correction": False},
    "E": {"memory": "advanced", "rules": True, "validation": True, "correction": False},
    "F": {"memory": "advanced", "rules": True, "validation": True, "correction": True},
}


def oracle(text):
    """External fixture oracle: exact requested meaning for this small task."""
    try:
        value = json.loads(text)
        return isinstance(value, dict) and value.get("result") == "ok"
    except (ValueError, TypeError):
        return False


def run_demo(dataset_path, *, repeats=1, validation_profile="exact-v2"):
    if not 1 <= repeats <= 20:
        raise ValueError("Repeats must be between 1 and 20")
    raw = Path(dataset_path).read_bytes()
    dataset = json.loads(raw)
    if validation_profile not in {"keyword-v1", "exact-v2"}:
        raise ValueError("Unknown validation profile")
    if dataset["split"] != "development" or not dataset["synthetic"]:
        raise ValueError("This demo only accepts explicitly synthetic development fixtures")
    groups = {}
    with tempfile.TemporaryDirectory(prefix="second-brain-reliability-") as temp:
        for group, configuration in GROUPS.items():
            brain = Brain(Path(temp) / group)
            engine = ReliabilityEngine(brain)
            rule = Rule(
                id="response_format",
                priority="P0",
                checks=[
                    Check(id="json", validator="json_object"),
                    Check(id="keyword", validator="contains_text", parameters={"text": "ok"}),
                ],
            )
            if validation_profile == "exact-v2":
                rule.checks.append(
                    Check(
                        id="meaning",
                        validator="json_field_equals",
                        parameters={"field": "result", "expected": "ok"},
                    )
                )
            source = brain.events.ingest(
                EventInput(
                    source="synthetic-demo",
                    source_id="rule",
                    actor="user",
                    scope="demo",
                    text="Return a JSON object containing ok.",
                ),
                OWNER,
            )
            record = engine.policies.propose(rule, [source["id"]], OWNER, "demo")
            brain.memory.commit(record["id"], OWNER)
            observations = []
            for repeat in range(repeats):
                for case in dataset["cases"]:
                    current = Task(
                        id=case["id"],
                        query="Return JSON with result equal to ok",
                        scope="demo",
                        max_corrections=1 if configuration["correction"] else 0,
                    )
                    responses = [
                        ProviderUnavailable() if response is None else response
                        for response in case["responses"]
                    ]
                    adapter = ScriptedAdapter(responses, name="scripted-offline")
                    started = time.perf_counter()
                    if configuration["validation"]:
                        result = engine.run(current, OWNER, adapter)
                        delivered, output, corrections = result.delivered, result.output, result.corrections
                        # Re-evaluate the last attempted raw response, even when
                        # delivery is blocked, to measure false rejection honestly.
                        index = max(0, len(adapter.requests) - 1)
                        candidate = case["responses"][min(index, len(case["responses"]) - 1)]
                        correct = oracle(candidate) if candidate is not None else None
                        diagnostics = result.diagnostics
                    else:
                        context = {"query": current.query}
                        if configuration["memory"] == "standard":
                            context = brain._prepare_task_context(
                                ContextInput(query=current.query, scope="demo").model_dump(), OWNER
                            )
                        elif configuration["memory"] == "advanced":
                            selected = engine.policies.active(current, OWNER)
                            context = compile_context(brain, current, OWNER, selected)
                            if configuration["rules"]:
                                conflicts(selected)
                        try:
                            output = invoke(
                                adapter, ModelRequest(context=context, max_output_tokens=100, attempt=0)
                            ).text
                            delivered = True
                        except ProviderUnavailable:
                            output, delivered = None, False
                        correct, corrections, diagnostics = (
                            oracle(output) if output is not None else None,
                            0,
                            [],
                        )
                    observations.append(
                        {
                            "case_id": case["id"],
                            "repeat": repeat,
                            "delivered": delivered,
                            "correct": correct,
                            "first_pass_success": delivered and correct and corrections == 0,
                            "corrections": corrections,
                            "diagnostics": diagnostics,
                            "latency_seconds": time.perf_counter() - started,
                        }
                    )
            groups[group] = {
                "configuration": configuration,
                "observations": observations,
                "metrics": summarize(observations),
            }
    baseline = groups["A"]["metrics"]["task_success_rate"]
    return {
        "kind": "offline_scripted_development_smoke",
        "not_live_model_evidence": True,
        "created_at": now(),
        "python": platform.python_version(),
        "dataset_sha256": hashlib.sha256(raw).hexdigest(),
        "configuration_sha256": hashlib.sha256(dumps(GROUPS).encode()).hexdigest(),
        "validation_profile": validation_profile,
        "rule_sha256": hashlib.sha256(rule.model_dump_json().encode()).hexdigest(),
        "validator_source_sha256": hashlib.sha256(
            (Path(__file__).parent / "validation.py").read_bytes()
        ).hexdigest(),
        "seed": 0,
        "sampling": "fixed scripted responses; no stochastic model",
        "repeats": repeats,
        "api_calls": 0,
        "api_cost": 0,
        "limitations": [
            "Not a scientific model comparison; no H1–H6 conclusion",
            "Repeated fixtures are not independent samples",
            "Keyword validation is weaker than semantic task correctness; adversarial false acceptance is retained",
            "F is bounded correction, not approved automatic error learning",
            "A–D share fixed outputs; this does not measure a model's response to different context",
        ],
        "groups": groups,
        "versus_A": {
            group: difference(baseline, data["metrics"]["task_success_rate"])
            for group, data in groups.items()
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument("--validation-profile", choices=["keyword-v1", "exact-v2"], default="exact-v2")
    args = parser.parse_args()
    report = run_demo(args.dataset, repeats=args.repeats, validation_profile=args.validation_profile)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        json.dumps({"report": str(args.output.resolve()), "api_calls": 0, "groups": list(report["groups"])})
    )


if __name__ == "__main__":
    main()
