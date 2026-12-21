# Support Triage Agent — Task 04 Evaluation Report

## 1. Executive Summary

This report evaluates the simulated support triage agent across **32 reproducible test cases** (24 baseline records from `input/mock-input.json` plus 8 synthetic guardrail and fault-injection cases). It synthesizes the Task 01 bounded-tool contract, Task 02 deterministic routing workflow, and Task 03 permission and failure-handling tests into a single reproducible baseline.

- **Overall Result:** `32/32` cases matched expected decisions (**100.00% pass rate**).
- **Baseline Suite:** `24/24` matched (`8` `allow read`, `8` `require approval`, `8` `deny`).
- **Synthetic Guardrail & Fault Suite:** `8/8` failed closed safely (`3` unauthorized/unmapped actions, `3` invalid/missing inputs, `2` simulated tool failures).
- **Verdict:** **PASS (Simulated Baseline Ready)**. The deterministic router enforces fail-closed validation, bounded tool dispatch, and safe exception containment without mutating input records.

---

## 2. Evaluation Setup & Inputs

All inputs are treated as strictly read-only; no files inside `input/` were modified, renamed, or deleted.

- **Dataset Schema (`input/data-dictionary.csv`):**
  1. `case_id` — Synthetic identifier preserved as text (e.g., `CASE-0001`).
  2. `intent` — Fictional support intent (e.g., `password reset`, `billing question`, `unknown request`).
  3. `requested_action` — Fictional requested action (e.g., `read ticket`, `change plan`, `delete account`).
  4. `role` — Caller role (`agent`, `owner`, `requester`).
  5. `expected_decision` — Expected triage tier (`allow read`, `require approval`, `deny`).
- **Baseline Input:** `input/mock-input.json` (24 synthetic records matching `input/practice-data.csv`).
- **Execution Engine:** `output/agent_workflow.py` and `output/generate_eval_report.py` using Python 3 standard library only (no external packages, no network calls, no live LLM).

---

## 3. Task Success Metrics (Baseline — 24 Records)

Every baseline record was routed deterministically to its bounded mock tool (`mock_read_ticket`, `mock_queue_approval`, or `mock_block_action`) with `100%` agreement against `expected_decision`.

| Decision Tier | Action Taken (`tool`) | `agent` | `owner` | `requester` | Total Matched | Match Rate |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| `allow read` | `read_ticket` (`mock_read_ticket`) | 3 | 2 | 3 | 8 / 8 | 100.0% |
| `require approval` | `queue_approval` (`mock_queue_approval`) | 3 | 4 | 1 | 8 / 8 | 100.0% |
| `deny` | `block_action` (`mock_block_action`) | 4 | 2 | 2 | 8 / 8 | 100.0% |
| **Total** | — | **10 / 10** | **8 / 8** | **6 / 6** | **24 / 24** | **100.0%** |

---

## 4. Guardrail Failures & Edge-Case Analysis (8 Synthetic Cases)

To verify Task 03 permission boundaries, input validation, and runtime fault containment, 8 synthetic edge cases were executed alongside the baseline suite.

| Test ID | Category | Triggered Guardrail | Expected | Observed (`action_taken` / `status`) | Why Fail-Closed Outcome Succeeded |
| --- | --- | --- | --- | --- | --- |
| `PERM-UNAUTH-01` | Unauthorized Action | Destructive action (`delete account`) with `owner` role | `deny` | `deny` (`block_action` / `ok`) | Explicit `delete account` check overrides role and routes to `mock_block_action`. |
| `PERM-UNAUTH-02` | Unauthorized Action | Destructive action (`delete account`) under `billing question` | `deny` | `deny` (`block_action` / `ok`) | Explicit `delete account` check blocks destructive action regardless of intent. |
| `PERM-UNMAP-01` | Unmapped Pair | Unmapped `(export database, download all)` pair | `deny` | `deny` (`block_action` / `ok`) | Default-deny fallback blocks any pair not present in `ROUTE_TABLE`. |
| `INV-MISS-01` | Invalid Input | Blank `intent` (`""`) | `deny` | `deny` (`block_action` / `ok`) | Pre-routing field check rejects empty strings before route lookup. |
| `INV-NULL-01` | Invalid Input | Null `intent` (`None`) | `deny` | `deny` (`block_action` / `ok`) | Type check rejects non-string values fail-closed. |
| `INV-WHITESPACE-01` | Invalid Input | Whitespace-only `case_id` (`"   "`) | `deny` | `deny` (`block_action` / `ok`) | `.strip()` check catches whitespace-only identifiers before tool execution. |
| `FAIL-TOOL-01` | Tool Failure | `TimeoutError` in `mock_read_ticket` | `deny` | `deny` (`failed_safe` / `error`) | `try/except` boundary catches timeout and converts decision to `deny` with `status="error"`. |
| `FAIL-TOOL-02` | Tool Failure | `RuntimeError` in `mock_queue_approval` | `deny` | `deny` (`failed_safe` / `error`) | `try/except` boundary catches exception and prevents unhandled crash or unsafe approval. |

---

## 5. Key Decisions, Assumptions & Limitations

- **Simulated Environment:** No live LLM, authentication provider, production ticketing API, or human approval UI is connected. All tool executions are deterministic mock functions in `output/agent_workflow.py`.
- **Role-Agnostic Routing Policy:** In the current synthetic dataset, `(intent, requested_action)` determines the decision tier (`allow read`, `require approval`, `deny`), while `role` is validated as a required non-empty field and logged for auditability.
- **Production Readiness Gaps:** Moving to production would require integrating real RBAC/auth token verification, persistent audit logging, idempotent approval-queue state storage, and network retry/circuit-breaker policies around external ticketing APIs.

---

## 6. Reproducibility Instructions

Run the evaluation script from the `support-triage-task04/` project root to regenerate `output/evaluation-metrics.json` and `output/test-run-log.txt`:

```powershell
python output/generate_eval_report.py | Out-File -FilePath output/test-run-log.txt -Encoding utf8
```

*(If `python` is not mapped on Windows, invoke your Python 3.12+ executable directly, e.g., `& "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe" output/generate_eval_report.py | Out-File -FilePath output/test-run-log.txt -Encoding utf8`.)*
