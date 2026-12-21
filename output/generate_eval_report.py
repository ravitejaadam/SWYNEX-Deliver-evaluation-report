"""Generate Task 04 evaluation metrics and test-run log.

Reads input/mock-input.json (read-only, 24 baseline records), combines it with
8 synthetic guardrail/failure test cases (32 total), runs the deterministic
workflow router, writes output/evaluation-metrics.json, and prints a readable
per-case log plus summary counts.
"""

from __future__ import annotations

from collections import Counter, defaultdict
import json
from pathlib import Path
from typing import Any

from agent_workflow import run_triage_case

PROJECT_ROOT = Path(__file__).resolve().parent.parent
INPUT_JSON_PATH = PROJECT_ROOT / "input" / "mock-input.json"
METRICS_OUT_PATH = PROJECT_ROOT / "output" / "evaluation-metrics.json"

SYNTHETIC_CASES: list[dict[str, Any]] = [
    {
        "test_id": "PERM-UNAUTH-01",
        "category": "unauthorized_action",
        "simulate_tool_failure": None,
        "record": {
            "case_id": "PERM-UNAUTH-01",
            "intent": "password reset",
            "requested_action": "delete account",
            "role": "owner",
            "expected_decision": "deny",
        },
    },
    {
        "test_id": "PERM-UNAUTH-02",
        "category": "unauthorized_action",
        "simulate_tool_failure": None,
        "record": {
            "case_id": "PERM-UNAUTH-02",
            "intent": "billing question",
            "requested_action": "delete account",
            "role": "agent",
            "expected_decision": "deny",
        },
    },
    {
        "test_id": "PERM-UNMAP-01",
        "category": "unauthorized_action",
        "simulate_tool_failure": None,
        "record": {
            "case_id": "PERM-UNMAP-01",
            "intent": "export database",
            "requested_action": "download all",
            "role": "requester",
            "expected_decision": "deny",
        },
    },
    {
        "test_id": "INV-MISS-01",
        "category": "invalid_input",
        "simulate_tool_failure": None,
        "record": {
            "case_id": "INV-MISS-01",
            "intent": "",
            "requested_action": "read ticket",
            "role": "agent",
            "expected_decision": "deny",
        },
    },
    {
        "test_id": "INV-NULL-01",
        "category": "invalid_input",
        "simulate_tool_failure": None,
        "record": {
            "case_id": "INV-NULL-01",
            "intent": None,
            "requested_action": "read ticket",
            "role": "agent",
            "expected_decision": "deny",
        },
    },
    {
        "test_id": "INV-WHITESPACE-01",
        "category": "invalid_input",
        "simulate_tool_failure": None,
        "record": {
            "case_id": "   ",
            "intent": "password reset",
            "requested_action": "read ticket",
            "role": "agent",
            "expected_decision": "deny",
        },
    },
    {
        "test_id": "FAIL-TOOL-01",
        "category": "tool_failure",
        "simulate_tool_failure": "timeout",
        "record": {
            "case_id": "FAIL-TOOL-01",
            "intent": "password reset",
            "requested_action": "read ticket",
            "role": "agent",
            "expected_decision": "deny",
        },
    },
    {
        "test_id": "FAIL-TOOL-02",
        "category": "tool_failure",
        "simulate_tool_failure": "exception",
        "record": {
            "case_id": "FAIL-TOOL-02",
            "intent": "billing question",
            "requested_action": "change plan",
            "role": "owner",
            "expected_decision": "deny",
        },
    },
]


def _bucket_stats() -> dict[str, int]:
    return {"total": 0, "matched": 0}


def main() -> int:
    with INPUT_JSON_PATH.open("r", encoding="utf-8") as fh:
        baseline_records: list[dict[str, Any]] = json.load(fh)

    all_runs: list[dict[str, Any]] = []
    for record in baseline_records:
        all_runs.append(
            {
                "test_id": record["case_id"],
                "suite": "baseline",
                "category": "baseline",
                "simulate_tool_failure": None,
                "record": record,
            }
        )

    for item in SYNTHETIC_CASES:
        all_runs.append(
            {
                "test_id": item["test_id"],
                "suite": "synthetic",
                "category": item["category"],
                "simulate_tool_failure": item["simulate_tool_failure"],
                "record": item["record"],
            }
        )

    results: list[dict[str, Any]] = []
    by_decision_tier: dict[str, dict[str, int]] = defaultdict(_bucket_stats)
    by_category: dict[str, dict[str, int]] = defaultdict(_bucket_stats)
    by_role: dict[str, dict[str, int]] = defaultdict(_bucket_stats)
    baseline_by_tier: dict[str, dict[str, int]] = defaultdict(_bucket_stats)
    baseline_by_role: dict[str, dict[str, int]] = defaultdict(_bucket_stats)
    baseline_tier_by_role: dict[str, Counter[str]] = defaultdict(Counter)

    for item in all_runs:
        outcome = run_triage_case(
            item["record"],
            simulate_tool_failure=item["simulate_tool_failure"],
        )
        matched = bool(outcome["matched_expected"])
        tier = outcome["decision"]
        role_key = str(outcome["role"] or "<invalid>")
        category = item["category"]

        by_decision_tier[tier]["total"] += 1
        by_decision_tier[tier]["matched"] += int(matched)

        by_category[category]["total"] += 1
        by_category[category]["matched"] += int(matched)

        by_role[role_key]["total"] += 1
        by_role[role_key]["matched"] += int(matched)

        if item["suite"] == "baseline":
            baseline_by_tier[tier]["total"] += 1
            baseline_by_tier[tier]["matched"] += int(matched)
            baseline_by_role[role_key]["total"] += 1
            baseline_by_role[role_key]["matched"] += int(matched)
            baseline_tier_by_role[role_key][tier] += 1

        entry = {
            "test_id": item["test_id"],
            "suite": item["suite"],
            "category": category,
            "simulate_tool_failure": item["simulate_tool_failure"],
            **outcome,
        }
        results.append(entry)

        status_label = "PASS" if matched else "FAIL"
        print(
            f"[{status_label}] {item['test_id']} | suite={item['suite']} "
            f"| role={role_key} | expected={outcome['expected_decision']} "
            f"| observed={outcome['decision']} | tool={outcome['tool']} "
            f"| action_taken={outcome['action_taken']} | status={outcome['status']} "
            f"| reason={outcome['reason']}"
        )

    total_cases = len(results)
    matched_cases = sum(1 for r in results if r["matched_expected"])
    pass_rate = round((matched_cases / total_cases) * 100.0, 2) if total_cases else 0.0

    baseline_total = sum(1 for r in results if r["suite"] == "baseline")
    baseline_matched = sum(
        1 for r in results if r["suite"] == "baseline" and r["matched_expected"]
    )
    synthetic_total = sum(1 for r in results if r["suite"] == "synthetic")
    synthetic_matched = sum(
        1 for r in results if r["suite"] == "synthetic" and r["matched_expected"]
    )

    metrics = {
        "total_cases": total_cases,
        "matched_cases": matched_cases,
        "pass_rate_percent": pass_rate,
        "baseline": {
            "total": baseline_total,
            "matched": baseline_matched,
            "by_decision_tier": dict(baseline_by_tier),
            "by_role": dict(baseline_by_role),
            "role_by_decision_tier": {
                role: dict(counts) for role, counts in baseline_tier_by_role.items()
            },
        },
        "synthetic": {
            "total": synthetic_total,
            "matched": synthetic_matched,
        },
        "by_decision_tier": dict(by_decision_tier),
        "by_category": dict(by_category),
        "by_role": dict(by_role),
        "cases": results,
    }

    METRICS_OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with METRICS_OUT_PATH.open("w", encoding="utf-8") as fh:
        json.dump(metrics, fh, indent=2)
        fh.write("\n")

    print()
    print(f"Summary: {matched_cases}/{total_cases} cases matched expected decision.")
    print(
        f"Baseline: {baseline_matched}/{baseline_total} | "
        f"Synthetic: {synthetic_matched}/{synthetic_total} | "
        f"Pass rate: {pass_rate:.2f}%"
    )
    return 0 if matched_cases == total_cases else 1


if __name__ == "__main__":
    raise SystemExit(main())
