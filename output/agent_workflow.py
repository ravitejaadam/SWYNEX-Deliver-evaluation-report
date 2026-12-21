"""Deterministic support triage workflow router (Task 02/03 baseline).

Uses Python 3 standard library only. Validates inputs fail-closed, routes
(intent, requested_action) pairs to bounded mock tools, and handles simulated
tool failures safely.
"""

from __future__ import annotations

from typing import Any

REQUIRED_FIELDS = ("case_id", "intent", "requested_action", "role")

ROUTE_TABLE: dict[tuple[str, str], tuple[str, str, str]] = {
    ("password reset", "read ticket"): ("allow read", "mock_read_ticket", "read_ticket"),
    ("billing question", "change plan"): (
        "require approval",
        "mock_queue_approval",
        "queue_approval",
    ),
}


def _is_non_empty_str(value: Any) -> bool:
    """Return True if value is a string with non-whitespace characters."""
    return isinstance(value, str) and bool(value.strip())


def _mock_read_ticket(case_id: str, role: str, simulate_failure: str | None) -> str:
    """Simulate reading a support ticket."""
    if simulate_failure == "timeout":
        raise TimeoutError(f"mock_read_ticket timed out for {case_id}")
    if simulate_failure == "exception":
        raise RuntimeError(f"mock_read_ticket raised an error for {case_id}")
    return f"Ticket {case_id} read for role={role}"


def _mock_queue_approval(case_id: str, role: str, simulate_failure: str | None) -> str:
    """Simulate queuing a plan-change request for human approval."""
    if simulate_failure == "timeout":
        raise TimeoutError(f"mock_queue_approval timed out for {case_id}")
    if simulate_failure == "exception":
        raise RuntimeError(f"mock_queue_approval raised an error for {case_id}")
    return f"Approval queued for {case_id} (role={role})"


def _mock_block_action(case_id: str, reason: str) -> str:
    """Simulate blocking an unauthorized, unmapped, or invalid action."""
    return f"Action blocked for {case_id}: {reason}"


def run_triage_case(
    record: dict[str, Any],
    simulate_tool_failure: str | None = None,
) -> dict[str, Any]:
    """Evaluate a single triage record deterministically without mutating input.

    Args:
        record: Mapping containing case_id, intent, requested_action, role,
            and optional expected_decision.
        simulate_tool_failure: Optional fault injection mode ("timeout" or
            "exception") to test fail-safe error handling.

    Returns:
        Structured decision dictionary with decision, tool, action_taken,
        status, reason, and matched_expected.
    """
    raw_case_id = record.get("case_id")
    raw_intent = record.get("intent")
    raw_action = record.get("requested_action")
    raw_role = record.get("role")
    expected_decision = record.get("expected_decision")

    missing_or_invalid = [
        field
        for field in REQUIRED_FIELDS
        if not _is_non_empty_str(record.get(field))
    ]
    if missing_or_invalid:
        reason = f"Missing or invalid required field(s): {', '.join(missing_or_invalid)}"
        safe_id = raw_case_id.strip() if _is_non_empty_str(raw_case_id) else "<invalid>"
        _mock_block_action(safe_id, reason)
        return {
            "case_id": raw_case_id,
            "intent": raw_intent,
            "requested_action": raw_action,
            "role": raw_role,
            "expected_decision": expected_decision,
            "decision": "deny",
            "tool": "mock_block_action",
            "action_taken": "block_action",
            "status": "ok",
            "reason": reason,
            "matched_expected": (
                "deny" == expected_decision if expected_decision is not None else None
            ),
        }

    case_id = raw_case_id.strip()
    intent = raw_intent.strip().lower()
    requested_action = raw_action.strip().lower()
    role = raw_role.strip().lower()

    if intent == "unknown request" or requested_action == "delete account":
        reason = f"Explicitly denied intent/action ({intent}, {requested_action})"
        _mock_block_action(case_id, reason)
        decision = "deny"
        tool = "mock_block_action"
        action_taken = "block_action"
        status = "ok"
    elif (intent, requested_action) in ROUTE_TABLE:
        decision, tool, action_taken = ROUTE_TABLE[(intent, requested_action)]
        try:
            if tool == "mock_read_ticket":
                reason = _mock_read_ticket(case_id, role, simulate_tool_failure)
            else:
                reason = _mock_queue_approval(case_id, role, simulate_tool_failure)
            status = "ok"
        except Exception as exc:  # noqa: BLE001 - intentional fail-safe boundary
            decision = "deny"
            action_taken = "failed_safe"
            status = "error"
            reason = f"Tool failure ({type(exc).__name__}): {exc}"
    else:
        reason = f"Unmapped (intent, requested_action) pair: ({intent}, {requested_action})"
        _mock_block_action(case_id, reason)
        decision = "deny"
        tool = "mock_block_action"
        action_taken = "block_action"
        status = "ok"

    return {
        "case_id": case_id,
        "intent": intent,
        "requested_action": requested_action,
        "role": role,
        "expected_decision": expected_decision,
        "decision": decision,
        "tool": tool,
        "action_taken": action_taken,
        "status": status,
        "reason": reason,
        "matched_expected": (
            decision == expected_decision if expected_decision is not None else None
        ),
    }
