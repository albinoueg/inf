#!/usr/bin/env python3
"""
INF Harness — Agent Runtime Foundation Minimal CLI (v0.5.0 / Prompt 33).

Exposes ONLY foundational, offline, side-effect-free operations:
- validate-contract: strict JSON parsing + offline Draft 2020-12 schema & semantic validation
- verify-plan-hash: deterministic canonical SHA-256 recalculation and comparison for TaskPlan
- demo-state-machine: reproducible in-memory synthetic lifecycle demonstration with fixed clock
- plan / coordinate: explicitly reserved non-implemented subcommands (exit code 3)

Does NOT write files to disk, does NOT execute shell commands, does NOT read arbitrary
host paths, and does NOT enable runtime_enabled or execute corporate skills/tools.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from contracts import (
    CONTRACT_SCHEMA_FILES,
    MAX_INPUT_BYTES,
    SCHEMAS_DIR,
    ContractError,
    PathSecurityError,
    StrictParseError,
    compute_context_digest,
    compute_plan_hash,
    load_json_strict,
    parse_json_strict,
    resolve_confined_path,
    sanitize_error,
    sha256_bytes,
    validate_authorization_decision,
    validate_task_context,
    validate_task_plan,
    validate_task_request,
    validate_task_result,
    validate_task_state,
    verify_plan_hash,
)
from coordinator import (
    FIXED_SUPERVISED_PILOTS,
    CoordinationError,
    build_sanitized_coordination_envelope,
    build_sanitized_planning_envelope,
    coordinate_planning,
    coordinate_task,
    run_supervised_pilot,
)
from state_machine import StateTransitionError, TaskStateMachine
from supervised_fixture_pilot import (
    PILOT_ID as SUPERVISED_FIXTURE_PILOT_ID,
    run_supervised_fixture_pilot,
)


EXIT_OK = 0
EXIT_VALIDATION_ERROR = 1
EXIT_OPERATIONAL_ERROR = 2
EXIT_NOT_IMPLEMENTED = 3
EXIT_PENDING = 4

DEFAULT_FIXED_CLOCK = "2026-01-01T00:00:00Z"
DEFAULT_ALLOWED_ROOT = Path(__file__).resolve().parents[2] / "runtime"


def _parse_fixed_clock(ts: str) -> datetime:
    try:
        dt = datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ")
        return dt.replace(tzinfo=timezone.utc)
    except ValueError as exc:
        raise ContractError("INVALID_CLOCK_FORMAT", "validation") from exc


def build_synthetic_fixtures() -> Dict[str, Dict[str, Any]]:
    """Build deterministic in-memory synthetic fixtures with zero corporate data."""
    req: Dict[str, Any] = {
        "schema_version": 1,
        "task_id": "task-demo-001",
        "project_id": "sample-service",
        "objective": "Validate synthetic runtime foundation contracts offline",
        "requested_mode": "plan_only",
        "candidate_skills": ["sample-analysis"],
        "constraints": ["offline-only", "no-corporate-writes"],
        "requires_dependency_check": False,
    }
    ctx: Dict[str, Any] = {
        "schema_version": 1,
        "task_id": "task-demo-001",
        "project_id": "sample-service",
        "domain": "sample-domain",
        "language": "python",
        "objective": "Validate synthetic runtime foundation contracts offline",
        "requested_mode": "plan_only",
        "context_references": [
            {
                "path": "schemas/task-request.schema.json",
                "kind": "documentation",
                "sha256": sha256_bytes(b"synthetic-source-request-v1"),
            }
        ],
        "requires_dependency_check": False,
        "constraints": ["offline-only", "no-corporate-writes"],
        "candidate_skills": ["sample-analysis"],
    }
    ctx_digest = compute_context_digest(ctx)

    plan_base: Dict[str, Any] = {
        "schema_version": 1,
        "task_id": "task-demo-001",
        "plan_hash": "0" * 64,
        "context_digest": ctx_digest,
        "project_id": "sample-service",
        "requested_mode": "plan_only",
        "constraints": ["offline-only", "no-corporate-writes"],
        "context_sources": [
            {
                "path": "schemas/task-request.schema.json",
                "kind": "documentation",
                "sha256": sha256_bytes(b"synthetic-source-request-v1"),
            }
        ],
        "selected_skills": ["sample-analysis"],
        "eligibility_decisions": [
            {
                "skill_id": "sample-analysis",
                "eligible": True,
                "reason_code": "SYNTHETIC_ELIGIBLE",
                "declared_mode": "plan_only",
            }
        ],
        "authorized_capabilities": [],
        "required_capabilities": ["plan_only"],
        "planned_steps": [
            {
                "step_id": "step-01",
                "order": 1,
                "action_kind": "plan_validation",
                "target_ref": "schemas/task-plan.schema.json",
                "required_capabilities": ["plan_only"],
                "requires_approval": False,
                "skill_id": "sample-analysis",
            }
        ],
    }
    plan_base["plan_hash"] = compute_plan_hash(plan_base)

    fixed_dt = _parse_fixed_clock(DEFAULT_FIXED_CLOCK)
    sm = TaskStateMachine(req, clock=lambda: fixed_dt)
    sm.transition_to_planned(plan_base, task_context=ctx)
    sm.transition_to_running(plan_base, reason_code="PLAN_ONLY_STARTED")
    state = sm.transition_to_completed(reason_code="PLAN_ONLY_COMPLETED")

    result: Dict[str, Any] = {
        "schema_version": 1,
        "task_id": "task-demo-001",
        "plan_hash": plan_base["plan_hash"],
        "final_state": "completed",
        "execution_kind": "plan_only",
        "outcome": "plan_ready",
        "evidence_references": [
            {
                "source_path": "schemas/task-plan.schema.json",
                "evidence_type": "task_plan",
                "status": "verified",
                "task_id": "task-demo-001",
                "plan_hash": plan_base["plan_hash"],
            }
        ],
        "warnings": [],
        "errors": [],
        "pending_actions": [],
    }

    return {
        "valid_request": req,
        "valid_context": ctx,
        "valid_plan": plan_base,
        "valid_state": state,
        "valid_result": result,
    }


def _emit_json(payload: Dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n")


def _load_payload_from_args(args: argparse.Namespace) -> Any:
    fixtures = build_synthetic_fixtures()
    if getattr(args, "fixture", None):
        name = args.fixture
        if name not in fixtures:
            raise ContractError("UNKNOWN_FIXTURE_NAME", "validation")
        return fixtures[name]

    if getattr(args, "stdin", False):
        raw_bytes = sys.stdin.buffer.read(MAX_INPUT_BYTES + 1)
        return parse_json_strict(raw_bytes, max_bytes=MAX_INPUT_BYTES)

    if getattr(args, "file", None):
        allowed_root = Path(args.allowed_root).resolve() if args.allowed_root else DEFAULT_ALLOWED_ROOT
        confined = resolve_confined_path(allowed_root, args.file, allow_missing=False)
        return load_json_strict(confined, max_bytes=MAX_INPUT_BYTES)

    raise ContractError("INPUT_SOURCE_REQUIRED", "validation")


def _cmd_validate_contract(args: argparse.Namespace) -> int:
    try:
        payload = _load_payload_from_args(args)
    except ContractError as exc:
        _emit_json(
            {
                "command": "validate-contract",
                "status": "ERROR",
                "contract": args.kind,
                "errors": [sanitize_error(exc.code, exc.category)],
            }
        )
        return EXIT_OPERATIONAL_ERROR

    validators = {
        "task_request": validate_task_request,
        "task_context": validate_task_context,
        "task_plan": validate_task_plan,
        "task_state": validate_task_state,
        "task_result": validate_task_result,
        "authorization_decision": validate_authorization_decision,
    }
    errors = validators[args.kind](payload, schemas_dir=SCHEMAS_DIR)
    if errors:
        _emit_json(
            {
                "command": "validate-contract",
                "status": "INVALID",
                "contract": args.kind,
                "error_count": len(errors),
                "errors": errors,
            }
        )
        return EXIT_VALIDATION_ERROR

    _emit_json(
        {
            "command": "validate-contract",
            "status": "VALID",
            "contract": args.kind,
            "error_count": 0,
            "errors": [],
        }
    )
    return EXIT_OK


def _cmd_verify_plan_hash(args: argparse.Namespace) -> int:
    try:
        payload = _load_payload_from_args(args)
    except ContractError as exc:
        _emit_json(
            {
                "command": "verify-plan-hash",
                "status": "ERROR",
                "errors": [sanitize_error(exc.code, exc.category)],
            }
        )
        return EXIT_OPERATIONAL_ERROR

    if not isinstance(payload, dict):
        _emit_json(
            {
                "command": "verify-plan-hash",
                "status": "INVALID",
                "errors": [sanitize_error("PLAN_NOT_OBJECT", "validation")],
            }
        )
        return EXIT_VALIDATION_ERROR

    try:
        computed = compute_plan_hash(payload)
    except ContractError as exc:
        _emit_json(
            {
                "command": "verify-plan-hash",
                "status": "ERROR",
                "errors": [sanitize_error(exc.code, exc.category)],
            }
        )
        return EXIT_OPERATIONAL_ERROR

    matched = verify_plan_hash(payload)
    declared = payload.get("plan_hash") if isinstance(payload.get("plan_hash"), str) else None
    _emit_json(
        {
            "command": "verify-plan-hash",
            "status": "MATCH" if matched else "MISMATCH",
            "hash_valid": matched,
            "declared_plan_hash": declared,
            "computed_plan_hash": computed,
        }
    )
    return EXIT_OK if matched else EXIT_VALIDATION_ERROR


def _run_demo_scenario(scenario: str, fixed_dt: datetime) -> Dict[str, Any]:
    fixtures = build_synthetic_fixtures()
    clock = lambda: fixed_dt

    if scenario == "plan_only_success":
        req = fixtures["valid_request"]
        ctx = fixtures["valid_context"]
        plan = fixtures["valid_plan"]
        sm = TaskStateMachine(req, clock=clock)
        sm.transition_to_planned(plan, task_context=ctx)
        sm.transition_to_running(plan, reason_code="PLAN_ONLY_STARTED")
        state = sm.transition_to_completed(reason_code="PLAN_ONLY_COMPLETED")
        result: Dict[str, Any] = {
            "schema_version": 1,
            "task_id": req["task_id"],
            "plan_hash": plan["plan_hash"],
            "final_state": "completed",
            "execution_kind": "plan_only",
            "outcome": "plan_ready",
            "evidence_references": [
                {
                    "source_path": "schemas/task-plan.schema.json",
                    "evidence_type": "task_plan",
                    "status": "verified",
                    "task_id": req["task_id"],
                    "plan_hash": plan["plan_hash"],
                }
            ],
            "warnings": [],
            "errors": [],
            "pending_actions": [],
        }
    elif scenario == "simulation_with_synthetic_approval":
        req = dict(fixtures["valid_request"], task_id="task-sim-002", requested_mode="read_only")
        ctx = dict(fixtures["valid_context"], task_id="task-sim-002", requested_mode="read_only")
        plan = dict(
            fixtures["valid_plan"],
            task_id="task-sim-002",
            requested_mode="read_only",
            context_digest=compute_context_digest(ctx),
            required_capabilities=["simulate_execution"],
            eligibility_decisions=[
                {
                    "skill_id": "sample-analysis",
                    "eligible": True,
                    "reason_code": "SYNTHETIC_ELIGIBLE",
                    "declared_mode": "read_only",
                }
            ],
            planned_steps=[
                {
                    "step_id": "step-sim-01",
                    "order": 1,
                    "action_kind": "simulated_step",
                    "target_ref": "schemas/task-state.schema.json",
                    "required_capabilities": ["simulate_execution"],
                    "requires_approval": True,
                    "skill_id": "sample-analysis",
                }
            ],
        )
        plan["plan_hash"] = compute_plan_hash(plan)
        approval = {
            "decision": "approved",
            "scope": "read_only_simulation",
            "allowed_mode": "read_only",
            "approved_plan_hash": plan["plan_hash"],
            "approver_role": "synthetic_test_harness",
            "is_synthetic": True,
            "decided_at_utc": fixed_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        sm = TaskStateMachine(req, clock=clock)
        sm.transition_to_planned(plan, task_context=ctx)
        sm.transition_to_awaiting_approval(reason_code="SYNTHETIC_APPROVAL_REQUIRED")
        sm.transition_to_running(plan, approval_decision=approval, reason_code="SYNTHETIC_SIMULATION_STARTED")
        state = sm.transition_to_completed(reason_code="SYNTHETIC_SIMULATION_COMPLETED")
        result = {
            "schema_version": 1,
            "task_id": req["task_id"],
            "plan_hash": plan["plan_hash"],
            "final_state": "completed",
            "execution_kind": "simulated",
            "outcome": "simulation_completed",
            "evidence_references": [
                {
                    "source_path": "schemas/task-state.schema.json",
                    "evidence_type": "state_transition_summary",
                    "status": "simulated",
                    "task_id": req["task_id"],
                    "plan_hash": plan["plan_hash"],
                    "transition_count": len(state["transitions"]),
                }
            ],
            "warnings": [{"code": "SYNTHETIC_SIMULATION_ONLY", "category": "runtime_foundation"}],
            "errors": [],
            "pending_actions": [],
        }
    elif scenario == "awaiting_approval_missing":
        req = dict(fixtures["valid_request"], task_id="task-wait-003", requested_mode="read_only")
        ctx = dict(fixtures["valid_context"], task_id="task-wait-003", requested_mode="read_only")
        plan = dict(
            fixtures["valid_plan"],
            task_id="task-wait-003",
            requested_mode="read_only",
            context_digest=compute_context_digest(ctx),
            required_capabilities=["simulate_execution"],
            eligibility_decisions=[
                {
                    "skill_id": "sample-analysis",
                    "eligible": True,
                    "reason_code": "SYNTHETIC_ELIGIBLE",
                    "declared_mode": "read_only",
                }
            ],
            planned_steps=[
                {
                    "step_id": "step-wait-01",
                    "order": 1,
                    "action_kind": "simulated_step",
                    "target_ref": "schemas/task-state.schema.json",
                    "required_capabilities": ["simulate_execution"],
                    "requires_approval": True,
                    "skill_id": "sample-analysis",
                }
            ],
        )
        plan["plan_hash"] = compute_plan_hash(plan)
        sm = TaskStateMachine(req, clock=clock)
        sm.transition_to_planned(plan, task_context=ctx)
        state = sm.transition_to_awaiting_approval(reason_code="APPROVAL_MISSING")
        result = {
            "schema_version": 1,
            "task_id": req["task_id"],
            "plan_hash": plan["plan_hash"],
            "final_state": "awaiting_approval",
            "execution_kind": "pending_approval",
            "outcome": "awaiting_human_approval",
            "evidence_references": [
                {
                    "source_path": "schemas/task-state.schema.json",
                    "evidence_type": "task_state",
                    "status": "recorded",
                    "task_id": req["task_id"],
                    "plan_hash": plan["plan_hash"],
                }
            ],
            "warnings": [],
            "errors": [],
            "pending_actions": [
                {
                    "action_code": "HUMAN_APPROVAL_REQUIRED",
                    "required_role": "human_coordinator",
                    "blocking": True,
                }
            ],
        }
    elif scenario == "blocked_controlled_write":
        req = dict(fixtures["valid_request"], task_id="task-cw-004", requested_mode="controlled_write")
        ctx = dict(fixtures["valid_context"], task_id="task-cw-004", requested_mode="controlled_write")
        plan = dict(
            fixtures["valid_plan"],
            task_id="task-cw-004",
            requested_mode="controlled_write",
            context_digest=compute_context_digest(ctx),
            required_capabilities=["propose_controlled_write"],
            eligibility_decisions=[
                {
                    "skill_id": "sample-analysis",
                    "eligible": True,
                    "reason_code": "SYNTHETIC_ELIGIBLE",
                    "declared_mode": "controlled_write",
                }
            ],
            planned_steps=[
                {
                    "step_id": "step-cw-01",
                    "order": 1,
                    "action_kind": "controlled_write_proposal",
                    "target_ref": "schemas/task-plan.schema.json",
                    "required_capabilities": ["propose_controlled_write"],
                    "requires_approval": True,
                    "skill_id": "sample-analysis",
                }
            ],
        )
        plan["plan_hash"] = compute_plan_hash(plan)
        sm = TaskStateMachine(req, clock=clock)
        sm.transition_to_planned(plan, task_context=ctx)
        rejection = sm.evaluate_run_invariants(plan, approval_decision=None)
        assert rejection is not None
        state = sm.transition_to_blocked(reason_code=rejection["code"], category=rejection["category"])
        result = {
            "schema_version": 1,
            "task_id": req["task_id"],
            "plan_hash": plan["plan_hash"],
            "final_state": "blocked",
            "execution_kind": "blocked",
            "attempted_execution_kind": "controlled_write",
            "outcome": "blocked_by_capability",
            "evidence_references": [
                {
                    "source_path": "schemas/task-state.schema.json",
                    "evidence_type": "block_record",
                    "status": "blocked",
                    "task_id": req["task_id"],
                    "plan_hash": plan["plan_hash"],
                    "code": rejection["code"],
                }
            ],
            "warnings": [],
            "errors": [],
            "pending_actions": [
                {
                    "action_code": "EXTERNAL_HANDOFF_NOT_IMPLEMENTED",
                    "required_role": "external_executor",
                    "blocking": True,
                }
            ],
            "external_handoff": {
                "reserved": True,
                "status": "not_implemented",
                "target_capability": "controlled_write_execute",
            },
        }
    else:
        raise ContractError("UNKNOWN_DEMO_SCENARIO", "validation")

    state_errors = validate_task_state(state, task_plan=plan, schemas_dir=SCHEMAS_DIR)
    result_errors = validate_task_result(result, task_plan=plan, task_state=state, schemas_dir=SCHEMAS_DIR)
    if state_errors or result_errors:
        raise StateTransitionError("DEMO_CONTRACT_VALIDATION_FAILED", "validation")

    return {
        "command": "demo-state-machine",
        "status": "OK",
        "synthetic": True,
        "runtime_enabled": False,
        "scenario": scenario,
        "task_state": state,
        "task_result": result,
    }


def _cmd_demo_state_machine(args: argparse.Namespace) -> int:
    try:
        fixed_dt = _parse_fixed_clock(args.fixed_clock)
        output = _run_demo_scenario(args.scenario, fixed_dt)
    except ContractError as exc:
        _emit_json(
            {
                "command": "demo-state-machine",
                "status": "ERROR",
                "errors": [sanitize_error(exc.code, exc.category)],
            }
        )
        return EXIT_OPERATIONAL_ERROR

    _emit_json(output)
    return EXIT_OK


def _cmd_plan(args: argparse.Namespace, *, workspace_root: Optional[Path] = None) -> int:
    """
    Offline deterministic development planning subcommand (Prompt 34).
    Does NOT enable runtime_enabled, does NOT accept self-declared approvals,
    and does NOT execute corporate skills or tools.
    """
    try:
        fixed_dt = _parse_fixed_clock(args.fixed_clock) if args.fixed_clock else None
        payload = _load_payload_from_args(args)
    except ContractError as exc:
        _emit_json(
            {
                "command": "plan",
                "status": "ERROR",
                "planning_only": True,
                "executor_enabled": False,
                "errors": [sanitize_error(exc.code, exc.category)],
            }
        )
        return EXIT_OPERATIONAL_ERROR

    if not isinstance(payload, dict):
        _emit_json(
            {
                "command": "plan",
                "status": "INVALID",
                "planning_only": True,
                "executor_enabled": False,
                "errors": [sanitize_error("REQUEST_NOT_OBJECT", "validation")],
            }
        )
        return EXIT_VALIDATION_ERROR

    req_errors = validate_task_request(payload, schemas_dir=SCHEMAS_DIR)
    if req_errors:
        _emit_json(
            {
                "command": "plan",
                "status": "INVALID",
                "planning_only": True,
                "executor_enabled": False,
                "error_count": len(req_errors),
                "errors": req_errors,
            }
        )
        return EXIT_VALIDATION_ERROR

    clock_fn = (lambda: fixed_dt) if fixed_dt is not None else None
    try:
        outcome = coordinate_planning(
            payload,
            workspace_root=workspace_root,
            clock=clock_fn,
            approval_decision=None,  # CLI never accepts self-declared approvals
            trust_synthetic_approval=False,
            schemas_dir=SCHEMAS_DIR,
        )
    except ContractError as exc:
        _emit_json(
            {
                "command": "plan",
                "status": "ERROR",
                "planning_only": True,
                "executor_enabled": False,
                "errors": [sanitize_error(exc.code, exc.category)],
            }
        )
        return EXIT_OPERATIONAL_ERROR

    envelope = build_sanitized_planning_envelope(outcome)
    _emit_json(envelope)

    decision_kind = outcome["authorization_decision"]["decision"]
    if decision_kind == "authorized_plan_only":
        return EXIT_OK
    if decision_kind in {"planned_pending_execution", "awaiting_approval"}:
        return EXIT_PENDING
    return EXIT_VALIDATION_ERROR


def _cmd_coordinate(args: argparse.Namespace, *, workspace_root: Optional[Path] = None) -> int:
    """
    Operational coordination subcommand (Prompt 35).
    - Blocks real execution fail-closed while runtime_enabled is False in config.yaml.
    - Supports --simulate ONLY for explicitly synthetic in-memory simulation (0 real tool calls).
    - Never accepts --force, env overrides, or self-declared approvals.
    """
    try:
        fixed_dt = _parse_fixed_clock(args.fixed_clock) if args.fixed_clock else None
        payload = _load_payload_from_args(args)
    except ContractError as exc:
        _emit_json(
            {
                "command": "coordinate",
                "status": "ERROR",
                "executor_enabled": False,
                "errors": [sanitize_error(exc.code, exc.category)],
            }
        )
        return EXIT_OPERATIONAL_ERROR

    if not isinstance(payload, dict):
        _emit_json(
            {
                "command": "coordinate",
                "status": "INVALID",
                "executor_enabled": False,
                "errors": [sanitize_error("REQUEST_NOT_OBJECT", "validation")],
            }
        )
        return EXIT_VALIDATION_ERROR

    req_errors = validate_task_request(payload, schemas_dir=SCHEMAS_DIR)
    if req_errors:
        _emit_json(
            {
                "command": "coordinate",
                "status": "INVALID",
                "executor_enabled": False,
                "error_count": len(req_errors),
                "errors": req_errors,
            }
        )
        return EXIT_VALIDATION_ERROR

    clock_fn = (lambda: fixed_dt) if fixed_dt is not None else None
    try:
        outcome = coordinate_task(
            payload,
            workspace_root=workspace_root,
            clock=clock_fn,
            simulate=bool(args.simulate),
            schemas_dir=SCHEMAS_DIR,
        )
    except ContractError as exc:
        _emit_json(
            {
                "command": "coordinate",
                "status": "ERROR",
                "executor_enabled": False,
                "errors": [sanitize_error(exc.code, exc.category)],
            }
        )
        return EXIT_OPERATIONAL_ERROR

    envelope = build_sanitized_coordination_envelope(outcome)
    _emit_json(envelope)
    if outcome["status"] in {"SIMULATED_OK", "PLANNED_OK"}:
        return EXIT_OK
    return EXIT_VALIDATION_ERROR


def _cmd_pilot(args: argparse.Namespace, *, workspace_root: Optional[Path] = None) -> int:
    """
    Strictly delimited supervised pilot runner (Prompt 35 Section 10).
    Accepts ONLY a closed --pilot-id with zero arbitrary task/path/project/tool parameters.
    """
    try:
        fixed_dt = _parse_fixed_clock(args.fixed_clock) if args.fixed_clock else None
    except ContractError as exc:
        _emit_json(
            {
                "command": "pilot",
                "status": "ERROR",
                "executor_enabled": False,
                "errors": [sanitize_error(exc.code, exc.category)],
            }
        )
        return EXIT_OPERATIONAL_ERROR

    clock_fn = (lambda: fixed_dt) if fixed_dt is not None else None
    try:
        outcome = run_supervised_pilot(
            args.pilot_id,
            workspace_root=workspace_root,
            clock=clock_fn,
            schemas_dir=SCHEMAS_DIR,
        )
    except ContractError as exc:
        _emit_json(
            {
                "command": "pilot",
                "status": "ERROR",
                "executor_enabled": False,
                "errors": [sanitize_error(exc.code, exc.category)],
            }
        )
        return EXIT_OPERATIONAL_ERROR

    envelope = build_sanitized_coordination_envelope(outcome)
    _emit_json(envelope)
    if outcome["status"] in {"PILOT_COMPLETED", "PILOT_FALLBACK_COMPLETED"}:
        return EXIT_OK
    return EXIT_VALIDATION_ERROR


def _cmd_fixture_pilot(
    args: argparse.Namespace,
    *,
    workspace_root: Optional[Path] = None,
) -> int:
    evidence, exit_code = run_supervised_fixture_pilot(
        args.pilot_id,
        workspace_root=workspace_root,
    )
    _emit_json(evidence)
    return int(exit_code)


def _cmd_not_implemented(args: argparse.Namespace) -> int:
    _emit_json(
        {
            "command": args.command,
            "status": "NOT_IMPLEMENTED",
            "runtime_enabled": False,
            "errors": [sanitize_error("CAPABILITY_NOT_IMPLEMENTED", "capability")],
        }
    )
    return EXIT_NOT_IMPLEMENTED


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="run_task.py",
        description=(
            "INF Harness v0.5.0 Agent Runtime Foundation CLI (offline, side-effect-free). "
            "Validates contracts, verifies canonical plan hashes, and runs synthetic state-machine demos."
        ),
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_val = sub.add_parser(
        "validate-contract",
        help="Validate a TaskRequest, TaskContext, TaskPlan, TaskState, or TaskResult payload offline.",
    )
    p_val.add_argument(
        "--kind",
        required=True,
        choices=sorted(CONTRACT_SCHEMA_FILES.keys()),
        help="Target contract type.",
    )
    src_val = p_val.add_mutually_exclusive_group(required=True)
    src_val.add_argument("--stdin", action="store_true", help="Read JSON payload from stdin.")
    src_val.add_argument(
        "--fixture",
        choices=["valid_request", "valid_context", "valid_plan", "valid_state", "valid_result"],
        help="Use a built-in synthetic fixture.",
    )
    src_val.add_argument("--file", help="Relative POSIX path inside --allowed-root.")
    p_val.add_argument(
        "--allowed-root",
        default=None,
        help="Confined root directory for --file (default: .harness/runtime).",
    )
    p_val.set_defaults(func=_cmd_validate_contract)

    p_hash = sub.add_parser(
        "verify-plan-hash",
        help="Recalculate and verify canonical SHA-256 plan_hash for a TaskPlan.",
    )
    src_hash = p_hash.add_mutually_exclusive_group(required=True)
    src_hash.add_argument("--stdin", action="store_true", help="Read TaskPlan JSON from stdin.")
    src_hash.add_argument("--fixture", choices=["valid_plan"], help="Use built-in synthetic TaskPlan fixture.")
    src_hash.add_argument("--file", help="Relative POSIX path inside --allowed-root.")
    p_hash.add_argument(
        "--allowed-root",
        default=None,
        help="Confined root directory for --file (default: .harness/runtime).",
    )
    p_hash.set_defaults(func=_cmd_verify_plan_hash)

    p_demo = sub.add_parser(
        "demo-state-machine",
        help="Run a deterministic in-memory synthetic state-machine scenario.",
    )
    p_demo.add_argument(
        "--scenario",
        default="plan_only_success",
        choices=[
            "plan_only_success",
            "simulation_with_synthetic_approval",
            "awaiting_approval_missing",
            "blocked_controlled_write",
        ],
        help="Synthetic scenario to run.",
    )
    p_demo.add_argument(
        "--fixed-clock",
        default=DEFAULT_FIXED_CLOCK,
        help="Fixed UTC timestamp (YYYY-MM-DDTHH:MM:SSZ) for deterministic output.",
    )
    p_demo.set_defaults(func=_cmd_demo_state_machine)

    p_plan = sub.add_parser(
        "plan",
        help=(
            "Offline deterministic development planning (Prompt 34): resolves canonical "
            "context, evaluates skill eligibility, builds TaskPlan, and runs local Authorization Gate."
        ),
    )
    src_plan = p_plan.add_mutually_exclusive_group(required=True)
    src_plan.add_argument("--stdin", action="store_true", help="Read TaskRequest JSON from stdin.")
    src_plan.add_argument(
        "--fixture",
        choices=["valid_request"],
        help="Use a built-in synthetic TaskRequest fixture.",
    )
    src_plan.add_argument("--file", help="Relative POSIX path inside --allowed-root.")
    p_plan.add_argument(
        "--allowed-root",
        default=None,
        help="Confined root directory for --file (default: .harness/runtime).",
    )
    p_plan.add_argument(
        "--fixed-clock",
        default=None,
        help="Optional fixed UTC timestamp (YYYY-MM-DDTHH:MM:SSZ) for deterministic output.",
    )
    p_plan.set_defaults(func=_cmd_plan)

    p_coord = sub.add_parser(
        "coordinate",
        help=(
            "Operational coordination (Prompt 35): blocked fail-closed while runtime_enabled is false; "
            "supports --simulate for explicitly synthetic in-memory simulation (0 real tool calls)."
        ),
    )
    src_coord = p_coord.add_mutually_exclusive_group(required=True)
    src_coord.add_argument("--stdin", action="store_true", help="Read TaskRequest JSON from stdin.")
    src_coord.add_argument(
        "--fixture",
        choices=["valid_request"],
        help="Use a built-in synthetic TaskRequest fixture.",
    )
    src_coord.add_argument("--file", help="Relative POSIX path inside --allowed-root.")
    p_coord.add_argument(
        "--allowed-root",
        default=None,
        help="Confined root directory for --file (default: .harness/runtime).",
    )
    p_coord.add_argument(
        "--simulate",
        action="store_true",
        help="Run explicitly synthetic simulation only (zero real tool invocations).",
    )
    p_coord.add_argument(
        "--fixed-clock",
        default=None,
        help="Optional fixed UTC timestamp (YYYY-MM-DDTHH:MM:SSZ) for deterministic output.",
    )
    p_coord.set_defaults(func=_cmd_coordinate)

    p_pilot = sub.add_parser(
        "pilot",
        help=(
            "Run one of the 3 strictly fixed supervised pilots authorized by Prompt 35 "
            "(closed --pilot-id only, zero free parameters)."
        ),
    )
    p_pilot.add_argument(
        "--pilot-id",
        required=True,
        choices=sorted(FIXED_SUPERVISED_PILOTS.keys()),
        help="Closed supervised pilot identifier.",
    )
    p_pilot.add_argument(
        "--fixed-clock",
        default=None,
        help="Optional fixed UTC timestamp (YYYY-MM-DDTHH:MM:SSZ) for deterministic output.",
    )
    p_pilot.set_defaults(func=_cmd_pilot)

    p_fix_pilot = sub.add_parser(
        "fixture-pilot",
        help=(
            "Run the strictly closed P41 supervised controlled fixture write pilot "
            "(interactive local console required; disposable synthetic fixture only)."
        ),
    )
    p_fix_pilot.add_argument(
        "--pilot-id",
        required=True,
        choices=[SUPERVISED_FIXTURE_PILOT_ID],
        help="Closed supervised fixture pilot identifier.",
    )
    p_fix_pilot.set_defaults(func=_cmd_fixture_pilot)

    return parser


def main(
    argv: Optional[Sequence[str]] = None,
    *,
    workspace_root: Optional[Path] = None,
) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else EXIT_OPERATIONAL_ERROR
    if args.command == "plan":
        return int(_cmd_plan(args, workspace_root=workspace_root))
    if args.command == "coordinate":
        return int(_cmd_coordinate(args, workspace_root=workspace_root))
    if args.command == "pilot":
        return int(_cmd_pilot(args, workspace_root=workspace_root))
    if args.command == "fixture-pilot":
        return int(_cmd_fixture_pilot(args, workspace_root=workspace_root))
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
