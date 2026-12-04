"""Explicit denominators; blocked tasks cannot inflate success."""

import math
from statistics import mean


def ratio(numerator, denominator):
    return numerator / denominator if denominator else None


def wilson(successes, total, z=1.959963984540054):
    if not 0 <= successes <= total:
        raise ValueError("Invalid binomial counts")
    if not total:
        return None
    center = (successes + z * z / 2) / (total + z * z)
    half = z * math.sqrt(successes * (total - successes) / total + z * z / 4) / (total + z * z)
    return [max(0, center - half), min(1, center + half)]


def summarize(observations, *, independent_trials=False):
    rows = list(observations)
    total = len(rows)
    delivered = sum(row["delivered"] for row in rows)
    correct = sum(row["correct"] is True for row in rows)
    incorrect = sum(row["correct"] is False for row in rows)
    incomplete = total - correct - incorrect
    success = sum(row["correct"] is True and row["delivered"] for row in rows)
    wrong_accepted = sum(row["delivered"] and row["correct"] is False for row in rows)
    correct_rejected = sum(not row["delivered"] and row["correct"] is True for row in rows)
    result = {
        "total": total,
        "delivered": delivered,
        "blocked": total - delivered,
        "incomplete_no_candidate": incomplete,
        "evaluated_candidates": correct + incorrect,
        "successful_deliveries": success,
        "wrong_deliveries": wrong_accepted,
        "task_success_rate": ratio(success, total),
        "delivery_completion_rate": ratio(delivered, total),
        "false_acceptance_rate": ratio(wrong_accepted, incorrect),
        "false_rejection_rate": ratio(correct_rejected, correct),
        "instruction_adherence_rate": ratio(correct, correct + incorrect),
        "first_pass_success_rate": ratio(sum(row["first_pass_success"] for row in rows), total),
        "mean_correction_attempts": mean([row["corrections"] for row in rows]) if rows else None,
        "mean_latency_seconds": mean([row["latency_seconds"] for row in rows]) if rows else None,
        "task_success_wilson_95": wilson(success, total) if independent_trials else None,
        "confidence_interval_note": "Requires independent sampling; repeated scripted fixtures are not independent trials",
    }
    # Unknown is not zero. Uninstrumented metrics are explicitly unmeasured.
    for name in (
        "critical_rule_violation_rate",
        "memory_retrieval_precision",
        "memory_retrieval_recall",
        "context_completeness",
        "factual_accuracy",
        "repeated_error_rate",
        "regression_prevention_rate",
        "cross_model_transfer_effectiveness",
        "token_consumption",
        "api_cost",
        "computational_overhead",
    ):
        result[name] = None
    return result


def difference(baseline, treatment):
    if baseline is None or treatment is None:
        return {"percentage_points": None, "relative_improvement": None}
    return {
        "percentage_points": 100 * (treatment - baseline),
        "relative_improvement": (treatment - baseline) / baseline if baseline else None,
    }
