#!/usr/bin/env python3
"""
INF Harness — Agent Runtime Foundation Unit Tests (v0.5.0 / Prompt 33).

Uses exclusively in-memory synthetic fixtures and tempfile.TemporaryDirectory
with automatic cleanup. Does not read or modify corporate repositories.
"""

from __future__ import annotations

import copy
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

import yaml

AGENT_RUNTIME_DIR = Path(__file__).resolve().parents[1]
if str(AGENT_RUNTIME_DIR) not in sys.path:
    sys.path.insert(0, str(AGENT_RUNTIME_DIR))

from contracts import (  # noqa: E402
    ALLOWED_TRANSITIONS,
    CONTRACT_SCHEMA_FILES,
    SCHEMAS_DIR,
    TERMINAL_STATES,
    PathSecurityError,
    SchemaValidationError,
    StrictParseError,
    canonical_json_bytes,
    compute_context_digest,
    compute_plan_hash,
    load_offline_schema_registry,
    parse_json_strict,
    parse_yaml_strict,
    redact_structure,
    resolve_confined_path,
    sanitize_error,
    sanitize_string,
    sha256_bytes,
    validate_against_schema,
    validate_authorization_decision,
    validate_relative_path,
    validate_task_context,
    validate_task_plan,
    validate_task_request,
    validate_task_result,
    validate_task_state,
    verify_plan_hash,
)
from coordinator import (  # noqa: E402
    FIXED_SUPERVISED_PILOTS,
    CoordinationError,
    build_sanitized_coordination_envelope,
    build_sanitized_planning_envelope,
    coordinate_planning,
    coordinate_task,
    evaluate_authorization,
    evaluate_skills_and_compose,
    load_workspace_snapshot,
    reconcile_snapshot_digests,
    resolve_project_identity,
    run_supervised_pilot,
    verify_pre_call_integrity,
)
from state_machine import StateTransitionError, TaskStateMachine  # noqa: E402
from tool_adapter import (  # noqa: E402
    TOOL_CATALOG,
    NoOpHandoffAdapter,
    SimulatedExecutorAdapter,
    ToolAdapter,
    ToolAdapterError,
    _classify_deps_validate_report,
    validate_tool_arguments,
)
import run_task  # noqa: E402


FIXED_DT = datetime(2026, 1, 1, 0, 0, 0, tzinfo=timezone.utc)


def _make_request(
    task_id: str = "task-syn-001",
    project_id: str = "demo-service",
    requested_mode: str = "plan_only",
    objective: str = "Analyze synthetic contract behavior offline",
) -> Dict[str, Any]:
    return {
        "schema_version": 1,
        "task_id": task_id,
        "project_id": project_id,
        "objective": objective,
        "requested_mode": requested_mode,
        "candidate_skills": ["demo-skill"],
        "constraints": ["offline-only"],
        "requires_dependency_check": False,
    }


def _make_context(
    task_id: str = "task-syn-001",
    project_id: str = "demo-service",
    requested_mode: str = "plan_only",
    objective: str = "Analyze synthetic contract behavior offline",
) -> Dict[str, Any]:
    return {
        "schema_version": 1,
        "task_id": task_id,
        "project_id": project_id,
        "domain": "demo-domain",
        "language": "python",
        "objective": objective,
        "requested_mode": requested_mode,
        "context_references": [
            {
                "path": "schemas/task-request.schema.json",
                "kind": "documentation",
                "sha256": sha256_bytes(b"synthetic-context-v1"),
            }
        ],
        "requires_dependency_check": False,
        "constraints": ["offline-only"],
        "candidate_skills": ["demo-skill"],
    }


def _make_plan(
    ctx: Dict[str, Any],
    *,
    requested_mode: str = "plan_only",
    required_capabilities: list[str] | None = None,
    requires_approval: bool = False,
    action_kind: str = "plan_validation",
) -> Dict[str, Any]:
    req_caps = required_capabilities if required_capabilities is not None else ["plan_only"]
    plan: Dict[str, Any] = {
        "schema_version": 1,
        "task_id": ctx["task_id"],
        "plan_hash": "0" * 64,
        "context_digest": compute_context_digest(ctx),
        "project_id": ctx["project_id"],
        "requested_mode": requested_mode,
        "constraints": list(ctx.get("constraints", [])),
        "context_sources": [
            {
                "path": "schemas/task-request.schema.json",
                "kind": "documentation",
                "sha256": sha256_bytes(b"synthetic-source-v1"),
            }
        ],
        "selected_skills": ["demo-skill"],
        "eligibility_decisions": [
            {
                "skill_id": "demo-skill",
                "eligible": True,
                "reason_code": "SYNTHETIC_ELIGIBLE",
                "declared_mode": requested_mode,
            }
        ],
        "authorized_capabilities": [],
        "required_capabilities": list(req_caps),
        "planned_steps": [
            {
                "step_id": "step-01",
                "order": 1,
                "action_kind": action_kind,
                "target_ref": "schemas/task-plan.schema.json",
                "required_capabilities": list(req_caps),
                "requires_approval": requires_approval,
                "skill_id": "demo-skill",
            }
        ],
    }
    plan["plan_hash"] = compute_plan_hash(plan)
    return plan


class TestSchemasAndParsing(unittest.TestCase):
    """Category 1 & 2: Offline Draft 2020-12 schemas, strict JSON/YAML parsing, input limits."""

    def test_all_five_schemas_load_and_pass_check_schema_offline(self) -> None:
        schemas, registry = load_offline_schema_registry(SCHEMAS_DIR)
        self.assertEqual(set(schemas.keys()), set(CONTRACT_SCHEMA_FILES.keys()))
        # Remote ref must fail closed with NoSuchResource
        with self.assertRaises(Exception):
            registry.get_or_retrieve("https://example.com/remote.schema.json")

    def test_valid_and_invalid_task_request_schema(self) -> None:
        req = _make_request()
        self.assertEqual(validate_task_request(req), [])

        # Reject extra field (e.g., embedded approval or command)
        with_extra = dict(req, approved=True)
        errs = validate_task_request(with_extra)
        self.assertTrue(any("ADDITIONALPROPERTIES" in e["code"] for e in errs))

        # Reject wrong schema_version
        bad_ver = dict(req, schema_version=2)
        self.assertTrue(len(validate_task_request(bad_ver)) > 0)

        # Reject unsafe task_id / project_id / invalid mode
        bad_id = dict(req, task_id="../evil", project_id="BAD_ID", requested_mode="admin_write")
        errs = validate_task_request(bad_id)
        self.assertGreaterEqual(len(errs), 3)

    def test_task_context_rejects_duplicate_and_unsafe_references(self) -> None:
        ctx = _make_context()
        self.assertEqual(validate_task_context(ctx), [])

        ctx_dup = copy.deepcopy(ctx)
        ctx_dup["context_references"].append(copy.deepcopy(ctx["context_references"][0]))
        errs = validate_task_context(ctx_dup)
        self.assertTrue(any(e["code"] == "DUPLICATE_CONTEXT_REFERENCE_PATH" for e in errs))

        ctx_unsafe = copy.deepcopy(ctx)
        ctx_unsafe["context_references"][0]["path"] = "../outside/secret.yaml"
        errs = validate_task_context(ctx_unsafe)
        self.assertTrue(any(e["code"] == "UNSAFE_CONTEXT_REFERENCE_PATH" for e in errs))

    def test_strict_json_rejects_duplicates_nan_infinity_and_oversize(self) -> None:
        with self.assertRaises(StrictParseError) as ctx_dup:
            parse_json_strict('{"a": 1, "a": 2}')
        self.assertEqual(ctx_dup.exception.code, "DUPLICATE_JSON_KEY")

        for bad_num in ('{"x": NaN}', '{"x": Infinity}', '{"x": -Infinity}'):
            with self.assertRaises(StrictParseError) as ctx_num:
                parse_json_strict(bad_num)
            self.assertEqual(ctx_num.exception.code, "NON_FINITE_NUMBER_REJECTED")

        # Oversize payload rejected
        with self.assertRaises(StrictParseError) as ctx_big:
            parse_json_strict('{"x": "' + ("a" * 200) + '"}', max_bytes=64)
        self.assertEqual(ctx_big.exception.code, "INPUT_SIZE_EXCEEDED")

        # Malformed JSON must not leak secret payload in exception message
        secret_marker = "SUPER_SECRET_TOKEN_XYZ_999"
        with self.assertRaises(StrictParseError) as ctx_mal:
            parse_json_strict(f'{{"token": "{secret_marker}"')
        self.assertNotIn(secret_marker, str(ctx_mal.exception))

    def test_strict_yaml_rejects_duplicates_non_string_keys_and_nan(self) -> None:
        with self.assertRaises(StrictParseError) as ctx_dup:
            parse_yaml_strict("a: 1\na: 2\n")
        self.assertEqual(ctx_dup.exception.code, "DUPLICATE_YAML_KEY")

        with self.assertRaises(StrictParseError) as ctx_non_str:
            parse_yaml_strict("123: value\n")
        self.assertEqual(ctx_non_str.exception.code, "NON_STRING_YAML_KEY")

        with self.assertRaises(StrictParseError) as ctx_nan:
            parse_yaml_strict("val: .nan\n")
        self.assertEqual(ctx_nan.exception.code, "NON_FINITE_NUMBER_REJECTED")

        # Executable YAML tag must be rejected by SafeLoader
        with self.assertRaises(StrictParseError):
            parse_yaml_strict("evil: !!python/object/apply:os.system ['echo hi']\n")


class TestPathSecurity(unittest.TestCase):
    """Category 3: Relative path validation and symlink/junction confinement."""

    def test_rejects_unsafe_windows_posix_unc_traversal_and_reserved_paths(self) -> None:
        unsafe_paths = [
            "",
            "/etc/passwd",
            "\\windows\\system32",
            "C:\\Users\\test\\file.json",
            "C:/Users/test/file.json",
            "C:relative.json",
            "\\\\server\\share\\file.json",
            "//server/share/file.json",
            "../secret.json",
            "a/../../secret.json",
            "a/./b.json",
            "a//b.json",
            "dir\\file.json",
            "dir/CON",
            "dir/NUL.txt",
            "dir/COM1.json",
            "dir/file. ",
            "dir/file.",
            "dir/stream:ads.txt",
            "bad\x00path.json",
        ]
        for p in unsafe_paths:
            with self.subTest(path=p):
                self.assertFalse(validate_relative_path(p))

        safe_paths = [
            "schemas/task-request.schema.json",
            "a/b/c-1_2.json",
            "README.md",
        ]
        for p in safe_paths:
            with self.subTest(path=p):
                self.assertTrue(validate_relative_path(p))

    def test_confined_path_resolution_and_symlink_or_junction_escape(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_base:
            base = Path(tmp_base)
            allowed = base / "allowed"
            outside = base / "outside"
            allowed.mkdir()
            outside.mkdir()
            (allowed / "ok.json").write_text("{}", encoding="utf-8")
            (outside / "secret.json").write_text("{}", encoding="utf-8")

            resolved = resolve_confined_path(allowed, "ok.json")
            self.assertEqual(resolved, (allowed / "ok.json").resolve())

            with self.assertRaises(PathSecurityError):
                resolve_confined_path(allowed, "../outside/secret.json")

            # Attempt symlink creation first; on Windows without symlink privilege, try directory junction
            link_path = allowed / "escape_link"
            created_link = False
            try:
                os.symlink(outside, link_path, target_is_directory=True)
                created_link = True
            except OSError:
                if os.name == "nt":
                    proc = subprocess.run(
                        ["cmd", "/c", "mklink", "/J", str(link_path), str(outside)],
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                    created_link = proc.returncode == 0

            if created_link:
                with self.assertRaises(PathSecurityError) as ctx_err:
                    resolve_confined_path(allowed, "escape_link/secret.json")
                self.assertEqual(ctx_err.exception.code, "REPARSE_POINT_OR_SYMLINK_REJECTED")
            else:
                self.skipTest("OS privilege prevented creating symlink or Windows junction in temp dir")

    def test_reparse_point_guard_rejects_detected_reparse_point_deterministically(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_base:
            allowed = Path(tmp_base) / "allowed"
            sub = allowed / "sub"
            sub.mkdir(parents=True)
            (sub / "ok.json").write_text("{}", encoding="utf-8")

            with mock.patch(
                "contracts.is_reparse_point_or_symlink",
                side_effect=lambda p: p.name == "sub",
            ):
                with self.assertRaises(PathSecurityError) as ctx_err:
                    resolve_confined_path(allowed, "sub/ok.json")
                self.assertEqual(ctx_err.exception.code, "REPARSE_POINT_OR_SYMLINK_REJECTED")


class TestPlanHashAndSemantics(unittest.TestCase):
    """Category 4 & 5: Canonical SHA-256 plan_hash, skill eligibility, no implicit authorization."""

    def test_plan_hash_invariant_to_key_order_and_volatile_metadata(self) -> None:
        ctx = _make_context()
        plan = _make_plan(ctx)
        h1 = compute_plan_hash(plan)

        # Reconstruct with reversed key order and added volatile_metadata
        reordered = {k: plan[k] for k in reversed(list(plan.keys()))}
        reordered["volatile_metadata"] = {"generated_at_utc": "2026-01-01T12:00:00Z"}
        h2 = compute_plan_hash(reordered)
        self.assertEqual(h1, h2)
        self.assertTrue(verify_plan_hash(reordered))

    def test_plan_hash_sensitive_to_material_changes_and_step_order(self) -> None:
        ctx = _make_context()
        plan = _make_plan(ctx)
        # Add a second step so we can test step ordering sensitivity
        plan["planned_steps"].append(
            {
                "step_id": "step-02",
                "order": 2,
                "action_kind": "context_read",
                "target_ref": "schemas/task-context.schema.json",
                "required_capabilities": ["plan_only"],
                "requires_approval": False,
                "skill_id": "demo-skill",
            }
        )
        plan["plan_hash"] = compute_plan_hash(plan)
        baseline_hash = plan["plan_hash"]

        # 1. Objective change -> context_digest changes -> plan_hash changes
        ctx_mod = _make_context(objective="Modified objective")
        plan_obj = copy.deepcopy(plan)
        plan_obj["context_digest"] = compute_context_digest(ctx_mod)
        self.assertNotEqual(compute_plan_hash(plan_obj), baseline_hash)

        # 2. Source digest change
        plan_src = copy.deepcopy(plan)
        plan_src["context_sources"][0]["sha256"] = sha256_bytes(b"different-source")
        self.assertNotEqual(compute_plan_hash(plan_src), baseline_hash)

        # 3. Mode / constraints change
        plan_mode = copy.deepcopy(plan)
        plan_mode["requested_mode"] = "read_only"
        self.assertNotEqual(compute_plan_hash(plan_mode), baseline_hash)

        # 4. Step order swap
        plan_swap = copy.deepcopy(plan)
        plan_swap["planned_steps"] = [plan_swap["planned_steps"][1], plan_swap["planned_steps"][0]]
        self.assertNotEqual(compute_plan_hash(plan_swap), baseline_hash)

        # 5. Forged hash rejected
        plan_forged = copy.deepcopy(plan)
        plan_forged["plan_hash"] = "a" * 64
        errs = validate_task_plan(plan_forged, task_context=ctx)
        self.assertTrue(any(e["code"] == "PLAN_HASH_MISMATCH" for e in errs))

        # 6. Incompatible task_id against context rejected
        ctx_other = _make_context(task_id="task-other-999")
        errs_id = validate_task_plan(plan, task_context=ctx_other)
        self.assertTrue(any(e["code"] == "TASK_ID_MISMATCH_WITH_CONTEXT" for e in errs_id))

    def test_selected_skill_eligibility_and_no_implicit_authorization(self) -> None:
        ctx = _make_context()

        # Ineligible selected skill
        plan_inelig = _make_plan(ctx)
        plan_inelig["eligibility_decisions"][0]["eligible"] = False
        plan_inelig["plan_hash"] = compute_plan_hash(plan_inelig)
        errs = validate_task_plan(plan_inelig, task_context=ctx)
        self.assertTrue(any(e["code"] == "SELECTED_SKILL_NOT_ELIGIBLE" for e in errs))

        # Missing eligibility decision for selected skill
        plan_missing = _make_plan(ctx)
        plan_missing["eligibility_decisions"] = []
        plan_missing["plan_hash"] = compute_plan_hash(plan_missing)
        errs = validate_task_plan(plan_missing, task_context=ctx)
        self.assertTrue(any(e["code"] == "SELECTED_SKILL_MISSING_ELIGIBILITY_DECISION" for e in errs))

        # Non-empty authorized_capabilities forbidden in v0.5.0 Foundation
        plan_auth = _make_plan(ctx)
        plan_auth["authorized_capabilities"] = ["plan_only"]
        plan_auth["plan_hash"] = compute_plan_hash(plan_auth)
        errs = validate_task_plan(plan_auth, task_context=ctx)
        self.assertTrue(any(e["code"] == "IMPLICIT_AUTHORIZATION_FORBIDDEN" for e in errs))


class TestStateMachineAndApprovals(unittest.TestCase):
    """Category 6 & 7: Closed transition table, immutability, approvals, controlled_write block."""

    def _reach_state(self, target: str) -> tuple[TaskStateMachine, Dict[str, Any], Dict[str, Any]]:
        req = _make_request()
        ctx = _make_context()
        plan = _make_plan(ctx)
        sm = TaskStateMachine(req, clock=lambda: FIXED_DT)
        if target == "received":
            return sm, ctx, plan
        if target == "failed":
            sm.transition_to_failed(reason_code="EARLY_FAIL")
            return sm, ctx, plan
        sm.transition_to_planned(plan, task_context=ctx)
        if target == "planned":
            return sm, ctx, plan
        if target == "awaiting_approval":
            sm.transition_to_awaiting_approval(reason_code="WAIT_APPROVAL")
            return sm, ctx, plan
        if target == "blocked":
            sm.transition_to_blocked(reason_code="POLICY_BLOCK")
            return sm, ctx, plan
        sm.transition_to_running(plan, reason_code="RUN_START")
        if target == "running":
            return sm, ctx, plan
        if target == "completed":
            sm.transition_to_completed(reason_code="RUN_DONE")
            return sm, ctx, plan
        raise AssertionError(f"Unexpected target {target}")

    def test_exhaustive_transition_matrix_and_no_mutation_on_rejection(self) -> None:
        all_states = list(ALLOWED_TRANSITIONS.keys())
        for origin in all_states:
            for dest in all_states:
                sm, ctx, plan = self._reach_state(origin)
                before_snapshot = sm.to_dict()
                is_allowed = dest in ALLOWED_TRANSITIONS[origin]

                def _attempt() -> None:
                    if dest == "planned":
                        sm.transition_to_planned(plan, task_context=ctx)
                    elif dest == "awaiting_approval":
                        sm.transition_to_awaiting_approval()
                    elif dest == "running":
                        sm.transition_to_running(plan)
                    elif dest == "completed":
                        sm.transition_to_completed()
                    elif dest == "blocked":
                        sm.transition_to_blocked(reason_code="TEST_BLOCK")
                    elif dest == "failed":
                        sm.transition_to_failed(reason_code="TEST_FAIL")
                    elif dest == "received":
                        sm._assert_transition_allowed("received")

                with self.subTest(origin=origin, dest=dest, allowed=is_allowed):
                    if is_allowed:
                        _attempt()
                        self.assertEqual(sm.current_state, dest)
                        self.assertEqual(validate_task_state(sm.to_dict()), [])
                    else:
                        with self.assertRaises(StateTransitionError):
                            _attempt()
                        # State MUST remain unmutated on rejection
                        self.assertEqual(sm.to_dict(), before_snapshot)

    def test_tampered_history_and_terminal_reopen_rejected(self) -> None:
        sm, _, _ = self._reach_state("completed")
        self.assertTrue(sm.is_terminal)
        state = sm.to_dict()
        # Shortcut history: received -> completed directly
        tampered = copy.deepcopy(state)
        tampered["transitions"] = [
            {
                "from_state": "received",
                "to_state": "completed",
                "timestamp_utc": "2026-01-01T00:00:00Z",
                "reason_code": "SHORTCUT",
            }
        ]
        with self.assertRaises(StateTransitionError):
            TaskStateMachine.from_state_dict(tampered)

    def test_approvals_missing_denied_mismatched_and_controlled_write_blocked(self) -> None:
        # 1. Read-only simulation step requiring approval: missing approval -> awaiting_approval
        req = _make_request(requested_mode="read_only")
        ctx = _make_context(requested_mode="read_only")
        plan = _make_plan(
            ctx,
            requested_mode="read_only",
            required_capabilities=["simulate_execution"],
            requires_approval=True,
            action_kind="simulated_step",
        )
        sm = TaskStateMachine(req, clock=lambda: FIXED_DT)
        sm.transition_to_planned(plan, task_context=ctx)

        eval_missing = sm.evaluate_run_invariants(plan, approval_decision=None)
        self.assertIsNotNone(eval_missing)
        self.assertEqual(eval_missing["action"], "awaiting_approval")

        # Direct transition to running without approval fails without mutating state
        snap = sm.to_dict()
        with self.assertRaises(StateTransitionError):
            sm.transition_to_running(plan, approval_decision=None)
        self.assertEqual(sm.to_dict(), snap)

        # Denied approval -> blocked
        denied = {
            "decision": "denied",
            "scope": "read_only_simulation",
            "allowed_mode": "read_only",
            "approved_plan_hash": plan["plan_hash"],
            "approver_role": "human_coordinator",
            "is_synthetic": True,
        }
        eval_denied = sm.evaluate_run_invariants(plan, approval_decision=denied)
        self.assertEqual(eval_denied["action"], "blocked")

        # Hash-mismatched approval -> blocked
        wrong_hash = dict(denied, decision="approved", approved_plan_hash="f" * 64)
        eval_hash = sm.evaluate_run_invariants(plan, approval_decision=wrong_hash)
        self.assertEqual(eval_hash["action"], "blocked")
        self.assertEqual(eval_hash["code"], "APPROVAL_PLAN_HASH_MISMATCH")

        # Mode-mismatched approval -> blocked
        wrong_mode = dict(denied, decision="approved", allowed_mode="plan_only")
        eval_mode = sm.evaluate_run_invariants(plan, approval_decision=wrong_mode)
        self.assertEqual(eval_mode["action"], "blocked")
        self.assertEqual(eval_mode["code"], "APPROVAL_MODE_MISMATCH")

        # 2. controlled_write NEVER executes even with synthetic approval
        req_cw = _make_request(task_id="task-cw-99", requested_mode="controlled_write")
        ctx_cw = _make_context(task_id="task-cw-99", requested_mode="controlled_write")
        plan_cw = _make_plan(
            ctx_cw,
            requested_mode="controlled_write",
            required_capabilities=["propose_controlled_write"],
            requires_approval=True,
            action_kind="controlled_write_proposal",
        )
        sm_cw = TaskStateMachine(req_cw, clock=lambda: FIXED_DT)
        sm_cw.transition_to_planned(plan_cw, task_context=ctx_cw)
        syn_cw_approval = {
            "decision": "approved",
            "scope": "controlled_write_proposal",
            "allowed_mode": "controlled_write",
            "approved_plan_hash": plan_cw["plan_hash"],
            "approver_role": "human_coordinator",
            "is_synthetic": True,
        }
        eval_cw = sm_cw.evaluate_run_invariants(plan_cw, approval_decision=syn_cw_approval)
        self.assertEqual(eval_cw["action"], "blocked")
        self.assertEqual(eval_cw["code"], "CONTROLLED_WRITE_NOT_EXECUTABLE_IN_V050")
        with self.assertRaises(StateTransitionError):
            sm_cw.transition_to_running(plan_cw, approval_decision=syn_cw_approval)
        self.assertEqual(sm_cw.current_state, "planned")

        # 3. Unimplemented capability never executes even with approval
        req_unimp = _make_request(task_id="task-unimp-01", requested_mode="read_only")
        ctx_unimp = _make_context(task_id="task-unimp-01", requested_mode="read_only")
        plan_unimp = _make_plan(
            ctx_unimp,
            requested_mode="read_only",
            required_capabilities=["external_handoff"],
            requires_approval=True,
            action_kind="external_handoff_proposal",
        )
        sm_unimp = TaskStateMachine(req_unimp, clock=lambda: FIXED_DT)
        sm_unimp.transition_to_planned(plan_unimp, task_context=ctx_unimp)
        syn_unimp = {
            "decision": "approved",
            "scope": "read_only_simulation",
            "allowed_mode": "read_only",
            "approved_plan_hash": plan_unimp["plan_hash"],
            "approver_role": "human_coordinator",
            "is_synthetic": True,
        }
        eval_unimp = sm_unimp.evaluate_run_invariants(plan_unimp, approval_decision=syn_unimp)
        self.assertEqual(eval_unimp["action"], "blocked")
        self.assertEqual(eval_unimp["code"], "CAPABILITY_NOT_IMPLEMENTED")


class TestResultMatrixAndSanitization(unittest.TestCase):
    """Category 8 & 9: TaskResult consistency matrix and redact-by-default sanitization."""

    def test_result_matrix_valid_and_invalid_combinations(self) -> None:
        valid_cases = [
            {
                "schema_version": 1,
                "task_id": "task-r-01",
                "plan_hash": "a" * 64,
                "final_state": "completed",
                "execution_kind": "plan_only",
                "outcome": "plan_ready",
                "evidence_references": [],
                "warnings": [],
                "errors": [],
                "pending_actions": [],
            },
            {
                "schema_version": 1,
                "task_id": "task-r-02",
                "plan_hash": "b" * 64,
                "final_state": "completed",
                "execution_kind": "simulated",
                "outcome": "simulation_completed",
                "evidence_references": [],
                "warnings": [{"code": "SYNTHETIC_SIMULATION_ONLY", "category": "runtime_foundation"}],
                "errors": [],
                "pending_actions": [],
            },
            {
                "schema_version": 1,
                "task_id": "task-r-03",
                "plan_hash": "c" * 64,
                "final_state": "blocked",
                "execution_kind": "blocked",
                "attempted_execution_kind": "deterministic_read_only",
                "outcome": "blocked_by_policy",
                "evidence_references": [],
                "warnings": [],
                "errors": [],
                "pending_actions": [],
            },
            {
                "schema_version": 1,
                "task_id": "task-r-04",
                "plan_hash": "d" * 64,
                "final_state": "awaiting_approval",
                "execution_kind": "pending_approval",
                "outcome": "awaiting_human_approval",
                "evidence_references": [],
                "warnings": [],
                "errors": [],
                "pending_actions": [
                    {"action_code": "HUMAN_APPROVAL_REQUIRED", "required_role": "human_coordinator", "blocking": True}
                ],
            },
            {
                "schema_version": 1,
                "task_id": "task-r-05",
                "plan_hash": None,
                "final_state": "failed",
                "execution_kind": "not_executed",
                "outcome": "failed_validation",
                "evidence_references": [],
                "warnings": [],
                "errors": [{"code": "MALFORMED_JSON", "category": "validation"}],
                "pending_actions": [],
            },
        ]
        for case in valid_cases:
            with self.subTest(task_id=case["task_id"]):
                self.assertEqual(validate_task_result(case), [])

        # Invalid: completed with blocked execution_kind
        bad_completed = copy.deepcopy(valid_cases[0])
        bad_completed["execution_kind"] = "blocked"
        self.assertTrue(
            any(e["code"] == "INCONSISTENT_RESULT_EXECUTION_KIND" for e in validate_task_result(bad_completed))
        )

        # Invalid: failed without errors
        bad_failed = copy.deepcopy(valid_cases[4])
        bad_failed["errors"] = []
        self.assertTrue(any(e["code"] == "FAILED_RESULT_REQUIRES_ERRORS" for e in validate_task_result(bad_failed)))

        # Invalid: pending_external is NOT a valid execution_kind
        bad_ext = copy.deepcopy(valid_cases[3])
        bad_ext["execution_kind"] = "pending_external"
        self.assertTrue(len(validate_task_result(bad_ext)) > 0)

    def test_redaction_of_sensitive_keys_and_secret_patterns(self) -> None:
        raw = {
            "task_id": "task-sec-01",
            "password": "my-secret-password",
            "api_key": "sk-1234567890",
            "nested": {
                "authorization": "Bearer abcdefghijklmnop",
                "note": "connect via https://user:topsecret@example.local/api token=supersecret123",
            },
        }
        redacted = redact_structure(raw)
        self.assertEqual(redacted["password"], "[REDACTED]")
        self.assertEqual(redacted["api_key"], "[REDACTED]")
        self.assertEqual(redacted["nested"]["authorization"], "[REDACTED]")
        self.assertNotIn("topsecret", redacted["nested"]["note"])
        self.assertNotIn("supersecret123", redacted["nested"]["note"])

        jwt_sample = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.abcDEF1234567890"
        self.assertNotIn(jwt_sample, sanitize_string(f"header {jwt_sample}"))

        err = sanitize_error("raw free text with secret=123", "unknown")
        self.assertEqual(err, {"code": "INTERNAL_ERROR", "category": "validation"})


class TestCLI(unittest.TestCase):
    """Category 10: CLI execution, stdout JSON, exit codes, determinism, and boundaries."""

    def _run_cli(self, *args: str, stdin_text: str | None = None) -> subprocess.CompletedProcess[str]:
        cmd = [sys.executable, "-B", str(AGENT_RUNTIME_DIR / "run_task.py"), *args]
        return subprocess.run(
            cmd,
            input=stdin_text,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )

    def test_cli_validate_contract_and_verify_hash_success_and_error(self) -> None:
        p1 = self._run_cli("validate-contract", "--kind", "task_plan", "--fixture", "valid_plan")
        self.assertEqual(p1.returncode, 0)
        d1 = json.loads(p1.stdout)
        self.assertEqual(d1["status"], "VALID")

        p2 = self._run_cli("verify-plan-hash", "--fixture", "valid_plan")
        self.assertEqual(p2.returncode, 0)
        d2 = json.loads(p2.stdout)
        self.assertTrue(d2["hash_valid"])

        # Malformed JSON on stdin -> exit 2 and sanitized JSON error
        p3 = self._run_cli(
            "validate-contract",
            "--kind",
            "task_request",
            "--stdin",
            stdin_text='{"secret": "DO_NOT_LEAK_123"',
        )
        self.assertEqual(p3.returncode, 2)
        self.assertNotIn("DO_NOT_LEAK_123", p3.stdout)
        self.assertEqual(json.loads(p3.stdout)["errors"][0]["code"], "MALFORMED_JSON")

        # Invalid contract on stdin -> exit 1
        p4 = self._run_cli(
            "validate-contract",
            "--kind",
            "task_request",
            "--stdin",
            stdin_text='{"schema_version": 1, "task_id": "t1"}',
        )
        self.assertEqual(p4.returncode, 1)
        self.assertEqual(json.loads(p4.stdout)["status"], "INVALID")

        # Traversal via --file rejected with exit 2
        p5 = self._run_cli("validate-contract", "--kind", "task_request", "--file", "../config.yaml")
        self.assertEqual(p5.returncode, 2)
        self.assertEqual(json.loads(p5.stdout)["errors"][0]["code"], "UNSAFE_RELATIVE_PATH")

    def test_cli_demo_determinism_and_unimplemented_subcommands(self) -> None:
        args = (
            "demo-state-machine",
            "--scenario",
            "simulation_with_synthetic_approval",
            "--fixed-clock",
            "2026-01-01T00:00:00Z",
        )
        run1 = self._run_cli(*args)
        run2 = self._run_cli(*args)
        self.assertEqual(run1.returncode, 0)
        self.assertEqual(run2.returncode, 0)
        self.assertEqual(run1.stdout, run2.stdout)
        parsed = json.loads(run1.stdout)
        self.assertTrue(parsed["synthetic"])
        self.assertFalse(parsed["runtime_enabled"])
        self.assertEqual(parsed["task_result"]["execution_kind"], "simulated")

        # Prompt 35: coordinate without --simulate is blocked fail-closed when runtime_enabled=false
        req_json = json.dumps(
            {
                "schema_version": 1,
                "task_id": "task-coord-block-01",
                "project_id": "fis",
                "objective": "Verify coordinate blocks when runtime_enabled is false",
                "requested_mode": "read_only",
                "candidate_skills": ["context-selection"],
                "constraints": ["offline-only"],
                "requires_dependency_check": False,
            }
        )
        res = self._run_cli("coordinate", "--stdin", "--fixed-clock", "2026-01-01T00:00:00Z", stdin_text=req_json)
        self.assertEqual(res.returncode, 1)
        body = json.loads(res.stdout)
        self.assertEqual(body["status"], "BLOCKED")
        self.assertEqual(body["real_tool_invocations"], 0)
        self.assertIn("RUNTIME_DISABLED_IN_CONFIG", body["authorization_decision"]["reason_codes"])


def _write_yaml(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")


def _write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _create_synthetic_workspace(base: Path) -> Path:
    """Create a complete, self-contained synthetic INF Harness workspace in a temp dir."""
    root = base / "ws"
    root.mkdir(parents=True, exist_ok=True)

    _write_text(root / "AGENTS.md", "# Synthetic Global Agents\n")
    _write_text(root / ".harness/rules/security.md", "# Security\n")
    _write_text(root / ".harness/rules/git.md", "# Git\n")
    _write_text(root / ".harness/rules/cross-project.md", "# Cross-Project\n")
    _write_text(root / ".harness/rules/context-quality.md", "# Context Quality\n")
    _write_text(root / ".harness/rules/skill-quality.md", "# Skill Quality\n")
    _write_text(root / ".harness/dependencies/USAGE-CONTRACT.md", "# Dependency Usage Contract\n")
    _write_text(root / "docs/DEPENDENCIES.md", "# Dependencies Doc\n")
    _write_text(root / "projects/dom-a/AGENTS.md", "# Domain A Agents\n")

    _write_yaml(
        root / "workspace.yaml",
        {
            "schema_version": 1,
            "workspace": {"id": "syn", "name": "SYN"},
            "harness": {"version": "0.4.0", "status": "released"},
            "domains": {
                "dom-a": {
                    "name": "Domain Alpha",
                    "path": "projects/dom-a",
                    "projects": [
                        {
                            "id": "alpha-core",
                            "name": "ALPHA-CORE",
                            "path": "alpha-core",
                            "language": "java",
                            "type": "library",
                            "dependencies": [],
                        },
                        {
                            "id": "alpha-api",
                            "name": "ALPHA-API",
                            "path": "alpha-api",
                            "language": "java",
                            "type": "rest-api",
                            "dependencies": [{"project": "alpha-core", "type": "build"}],
                        },
                        {
                            "id": "alpha-mobile",
                            "name": "ALPHA-MOBILE",
                            "path": "alpha-mobile",
                            "language": "dart",
                            "type": "mobile",
                            "dependencies": [{"project": "alpha-api", "type": "rest-api"}],
                        },
                    ],
                }
            },
        },
    )

    _write_yaml(
        root / ".harness/config.yaml",
        {
            "schema_version": 1,
            "harness": {
                "name": "Synthetic Harness",
                "version": "0.4.0",
                "status": "released",
                "runtime_enabled": False,
            },
            "permissions": {
                "default_mode": "read-only",
                "filesystem": {
                    "read": True,
                    "write": "requires-approval",
                    "delete": "requires-approval",
                    "outside_workspace": "denied",
                },
                "network": {
                    "external_access": "requires-approval",
                    "production_access": "denied",
                },
            },
        },
    )

    _write_yaml(
        root / ".harness/context/index.yaml",
        {
            "schema_version": 1,
            "path_conventions": {"workspace_root": ".", "context_root": ".harness/context"},
            "domains": {
                "dom-a": {
                    "name": "Domain Alpha",
                    "instructions": {"base": "workspace_root", "path": "projects/dom-a/AGENTS.md"},
                    "projects": ["alpha-core", "alpha-api", "alpha-mobile"],
                }
            },
            "projects": {
                "base": "context_root",
                "entries": [
                    {
                        "id": "alpha-core",
                        "domain": "dom-a",
                        "repository_path": {"base": "workspace_root", "path": "projects/dom-a/alpha-core"},
                        "discovery_state": "completed",
                        "human_review_state": "approved",
                        "schema_validation_state": "passed",
                        "freshness_state": "current",
                        "profile": "projects/alpha-core/PROFILE.yaml",
                        "documents": {"agents": "projects/alpha-core/AGENTS.md"},
                    },
                    {
                        "id": "alpha-api",
                        "domain": "dom-a",
                        "repository_path": {"base": "workspace_root", "path": "projects/dom-a/alpha-api"},
                        "discovery_state": "completed",
                        "human_review_state": "pending",
                        "schema_validation_state": "passed",
                        "freshness_state": "stale",
                        "profile": "projects/alpha-api/PROFILE.yaml",
                        "documents": {"agents": "projects/alpha-api/AGENTS.md"},
                    },
                    {
                        "id": "alpha-mobile",
                        "domain": "dom-a",
                        "repository_path": {"base": "workspace_root", "path": "projects/dom-a/alpha-mobile"},
                        "discovery_state": "completed",
                        "human_review_state": "approved",
                        "schema_validation_state": "passed",
                        "freshness_state": "current",
                        "profile": "projects/alpha-mobile/PROFILE.yaml",
                        "documents": {"agents": "projects/alpha-mobile/AGENTS.md"},
                    },
                ],
            },
        },
    )

    for pid, lang in (("alpha-core", "java"), ("alpha-api", "java"), ("alpha-mobile", "dart")):
        _write_yaml(
            root / f".harness/context/projects/{pid}/PROFILE.yaml",
            {
                "schema_version": 1,
                "project": {"id": pid, "domain": "dom-a"},
                "language": {"primary": lang},
            },
        )
        _write_text(root / f".harness/context/projects/{pid}/AGENTS.md", f"# Agents {pid}\n")

    skills = [
        {
            "id": "context-selection",
            "path": ".harness/skills/context-selection/SKILL.md",
            "origin": "native",
            "category": "context",
            "status": "active",
            "execution_mode": "read-only",
            "languages": ["any"],
            "security_review_state": "approved",
            "references_skills": ["context-reconciliation"],
        },
        {
            "id": "context-reconciliation",
            "path": ".harness/skills/context-reconciliation/SKILL.md",
            "origin": "native",
            "category": "context",
            "status": "active",
            "execution_mode": "controlled-write",
            "languages": ["any"],
            "security_review_state": "approved",
        },
        {
            "id": "code-review",
            "path": ".harness/skills/code-review/SKILL.md",
            "origin": "native",
            "category": "quality",
            "status": "experimental",
            "execution_mode": "read-only",
            "languages": ["java", "dart"],
            "security_review_state": "approved",
            "references_skills": ["context-selection"],
        },
        {
            "id": "impact-analysis",
            "path": ".harness/skills/impact-analysis/SKILL.md",
            "origin": "native",
            "category": "quality",
            "status": "experimental",
            "execution_mode": "read-only",
            "languages": ["java", "dart"],
            "security_review_state": "approved",
            "references_skills": ["context-selection"],
        },
        {
            "id": "java-rest-endpoint",
            "path": ".harness/skills/java-rest-endpoint/SKILL.md",
            "origin": "native",
            "category": "java",
            "status": "experimental",
            "execution_mode": "controlled-write",
            "languages": ["java"],
            "security_review_state": "approved",
            "references_skills": ["context-selection", "code-review"],
        },
        {
            "id": "draft-skill",
            "path": ".harness/skills/draft-skill/SKILL.md",
            "origin": "native",
            "category": "quality",
            "status": "draft",
            "execution_mode": "read-only",
            "languages": ["any"],
            "security_review_state": "approved",
        },
        {
            "id": "deprecated-skill",
            "path": ".harness/skills/deprecated-skill/SKILL.md",
            "origin": "native",
            "category": "quality",
            "status": "deprecated",
            "execution_mode": "read-only",
            "languages": ["any"],
            "security_review_state": "approved",
        },
        {
            "id": "unreviewed-skill",
            "path": ".harness/skills/unreviewed-skill/SKILL.md",
            "origin": "native",
            "category": "quality",
            "status": "active",
            "execution_mode": "read-only",
            "languages": ["any"],
            "security_review_state": "needs-revalidation",
        },
        {
            "id": "rejected-skill",
            "path": ".harness/skills/rejected-skill/SKILL.md",
            "origin": "native",
            "category": "quality",
            "status": "active",
            "execution_mode": "read-only",
            "languages": ["any"],
            "security_review_state": "rejected",
        },
        {
            "id": "cycle-a",
            "path": ".harness/skills/cycle-a/SKILL.md",
            "origin": "native",
            "category": "quality",
            "status": "active",
            "execution_mode": "read-only",
            "languages": ["any"],
            "security_review_state": "approved",
            "references_skills": ["cycle-b"],
        },
        {
            "id": "cycle-b",
            "path": ".harness/skills/cycle-b/SKILL.md",
            "origin": "native",
            "category": "quality",
            "status": "active",
            "execution_mode": "read-only",
            "languages": ["any"],
            "security_review_state": "approved",
            "references_skills": ["cycle-a"],
        },
        {
            "id": "missing-dep-skill",
            "path": ".harness/skills/missing-dep-skill/SKILL.md",
            "origin": "native",
            "category": "quality",
            "status": "active",
            "execution_mode": "read-only",
            "languages": ["any"],
            "security_review_state": "approved",
            "references_skills": ["nonexistent-skill"],
        },
    ]
    _write_yaml(root / ".harness/skills/registry.yaml", {"schema_version": 1, "skills": skills})
    for s in skills:
        _write_text(root / s["path"], f"---\nname: {s['id']}\n---\n# {s['id']}\n")

    return root


class TestCoordinatorIdentityContextAndDependencies(unittest.TestCase):
    """Prompt 34: Canonical identity, progressive context, quality states, and Dependency Intelligence planning."""

    def test_identity_known_unknown_duplicate_and_mismatches(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = _create_synthetic_workspace(Path(tmp))
            snap = load_workspace_snapshot(ws)
            ident = resolve_project_identity(snap, "alpha-core")
            self.assertEqual(ident.domain, "dom-a")
            self.assertEqual(ident.language, "java")
            self.assertTrue(ident.context_quality_states["is_ready"])
            self.assertEqual(ident.direct_consumers, ["alpha-api"])

            # Unknown project rejected
            with self.assertRaises(CoordinationError) as err_unk:
                resolve_project_identity(snap, "no-such-project")
            self.assertEqual(err_unk.exception.code, "UNKNOWN_PROJECT_ID")

            # Duplicate project ID in workspace.yaml rejected
            ws_dup = copy.deepcopy(snap.workspace_data)
            ws_dup["domains"]["dom-a"]["projects"].append(copy.deepcopy(ws_dup["domains"]["dom-a"]["projects"][0]))
            _write_yaml(ws / "workspace.yaml", ws_dup)
            with self.assertRaises(CoordinationError) as err_dup:
                resolve_project_identity(load_workspace_snapshot(ws), "alpha-core")
            self.assertEqual(err_dup.exception.code, "DUPLICATE_PROJECT_ID")

    def test_identity_rejects_domain_language_mismatch_and_missing_source(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = _create_synthetic_workspace(Path(tmp))
            # Profile language mismatch
            _write_yaml(
                ws / ".harness/context/projects/alpha-core/PROFILE.yaml",
                {
                    "schema_version": 1,
                    "project": {"id": "alpha-core", "domain": "dom-a"},
                    "language": {"primary": "dart"},
                },
            )
            with self.assertRaises(CoordinationError) as err_lang:
                resolve_project_identity(load_workspace_snapshot(ws), "alpha-core")
            self.assertEqual(err_lang.exception.code, "PROFILE_LANGUAGE_MISMATCH")

            # Domain mismatch in index.yaml
            idx = yaml.safe_load((ws / ".harness/context/index.yaml").read_text(encoding="utf-8"))
            idx["projects"]["entries"][0]["domain"] = "dom-other"
            _write_yaml(ws / ".harness/context/index.yaml", idx)
            with self.assertRaises(CoordinationError) as err_dom:
                resolve_project_identity(load_workspace_snapshot(ws), "alpha-core")
            self.assertEqual(err_dom.exception.code, "PROJECT_DOMAIN_MISMATCH")

            # Missing required workspace.yaml
            (ws / "workspace.yaml").unlink()
            with self.assertRaises(CoordinationError) as err_miss:
                load_workspace_snapshot(ws)
            self.assertEqual(err_miss.exception.code, "WORKSPACE_MANIFEST_MISSING")

    def test_progressive_context_order_quality_warnings_and_no_inventory_read(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = _create_synthetic_workspace(Path(tmp))
            # Place a sentinel graph.json that must NEVER be referenced or read
            _write_text(ws / ".harness/dependencies/graph.json", '{"sentinel": true}')

            req = {
                "schema_version": 1,
                "task_id": "task-ctx-01",
                "project_id": "alpha-api",
                "objective": "Local analysis on stale context project",
                "requested_mode": "plan_only",
                "candidate_skills": ["context-selection"],
                "constraints": ["offline-only"],
                "requires_dependency_check": False,
            }
            outcome = coordinate_planning(req, workspace_root=ws, clock=lambda: FIXED_DT)
            ctx = outcome["task_context"]
            paths = [r["path"] for r in ctx["context_references"]]
            # Progressive order: global -> domain -> project
            self.assertEqual(paths[0], "AGENTS.md")
            self.assertEqual(paths[1], "workspace.yaml")
            self.assertLess(paths.index("projects/dom-a/AGENTS.md"), paths.index(".harness/context/projects/alpha-api/PROFILE.yaml"))
            # Deduplicated
            self.assertEqual(len(paths), len(set(paths)))
            # Never loads graph.json or cross-project docs in local task
            self.assertNotIn(".harness/dependencies/graph.json", paths)
            self.assertNotIn(".harness/rules/cross-project.md", paths)
            # Non-ready context emits warnings and sets is_ready=False
            self.assertFalse(ctx["context_quality_states"]["is_ready"])
            warn_codes = {w["code"] for w in outcome["warnings"]}
            self.assertIn("CONTEXT_NOT_CURRENT", warn_codes)
            self.assertIn("CONTEXT_NOT_APPROVED", warn_codes)
            # Local task has dependency_check_status == not_required
            self.assertEqual(ctx["dependency_check_status"], "not_required")
            self.assertNotIn("deps.validate", outcome["task_plan"]["required_capabilities"])

    def test_dependency_intelligence_planning_policy_override_and_no_execution(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = _create_synthetic_workspace(Path(tmp))
            # Explicit false MUST NOT bypass cross-project policy when impact-analysis is requested
            req = {
                "schema_version": 1,
                "task_id": "task-dep-01",
                "project_id": "alpha-core",
                "objective": "Assess cross-project impact of shared library change",
                "requested_mode": "read_only",
                "candidate_skills": ["impact-analysis"],
                "constraints": ["cross-project"],
                "requires_dependency_check": False,
            }
            outcome = coordinate_planning(req, workspace_root=ws, clock=lambda: FIXED_DT)
            ctx = outcome["task_context"]
            plan = outcome["task_plan"]

            self.assertTrue(ctx["requires_dependency_check"])
            self.assertEqual(ctx["dependency_check_status"], "required_pending")
            self.assertEqual(plan["dependency_check_status"], "required_pending")
            self.assertIn("DEPENDENCY_CHECK_REQUIRED_BY_POLICY", {w["code"] for w in outcome["warnings"]})
            self.assertIn("deps.validate", plan["required_capabilities"])
            self.assertIn("deps.query", plan["required_capabilities"])
            # Validate comes before query and neither is authorized for execution
            kinds = [s["action_kind"] for s in plan["planned_steps"]]
            self.assertLess(kinds.index("dependency_validate"), kinds.index("dependency_query"))
            self.assertEqual(outcome["authorization_decision"]["authorized_capabilities"], [])
            # Never reads graph.json
            src_paths = [s["path"] for s in plan["context_sources"]]
            self.assertNotIn(".harness/dependencies/graph.json", src_paths)


class TestSkillEligibilityAndComposition(unittest.TestCase):
    """Prompt 34: Cumulative skill eligibility, supervision, documentary vs mandatory deps, cycles."""

    def test_active_experimental_language_status_security_and_controlled_write(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = _create_synthetic_workspace(Path(tmp))
            snap = load_workspace_snapshot(ws)

            # 1. Experimental read-only skill composes mandatory context-selection first;
            # documentary reference context-reconciliation (controlled-write) does NOT block read_only!
            ev_cr = evaluate_skills_and_compose(
                snap, ["code-review"], project_language="java", requested_mode="read_only"
            )
            self.assertEqual(ev_cr["selected_skills"], ["context-selection", "code-review"])
            self.assertEqual(ev_cr["blocking_reasons"], [])
            self.assertIn("EXPERIMENTAL_SKILL_REQUIRES_SUPERVISION", {w["code"] for w in ev_cr["warnings"]})
            cs_dec = next(d for d in ev_cr["eligibility_decisions"] if d["skill_id"] == "context-selection")
            self.assertEqual(cs_dec["documentary_references"], ["context-reconciliation"])

            # 2. Blocking status/security/language cases
            for sid, lang, expected_code in (
                ("draft-skill", "java", "SKILL_STATUS_DRAFT"),
                ("deprecated-skill", "java", "SKILL_STATUS_DEPRECATED"),
                ("unreviewed-skill", "java", "SECURITY_REVIEW_NEEDS_REVALIDATION"),
                ("rejected-skill", "java", "SECURITY_REVIEW_REJECTED"),
                ("java-rest-endpoint", "dart", "LANGUAGE_INCOMPATIBLE"),
            ):
                with self.subTest(skill=sid, lang=lang):
                    ev = evaluate_skills_and_compose(snap, [sid], project_language=lang, requested_mode="read_only")
                    self.assertEqual(ev["selected_skills"], [])
                    self.assertIn(expected_code, ev["blocking_reasons"])

            # 3. controlled-write skill: planning_eligible=True, operational_eligible=False
            ev_cw_plan = evaluate_skills_and_compose(
                snap, ["java-rest-endpoint"], project_language="java", requested_mode="plan_only"
            )
            self.assertIn("java-rest-endpoint", ev_cw_plan["selected_skills"])
            jre_dec = next(d for d in ev_cw_plan["eligibility_decisions"] if d["skill_id"] == "java-rest-endpoint")
            self.assertTrue(jre_dec["planning_eligible"])
            self.assertFalse(jre_dec["operational_eligible"])
            self.assertEqual(jre_dec["documentary_references"], ["code-review"])

            # In read_only mode, controlled-write skill is ineligible
            ev_cw_ro = evaluate_skills_and_compose(
                snap, ["java-rest-endpoint"], project_language="java", requested_mode="read_only"
            )
            self.assertIn("EXECUTION_MODE_INCOMPATIBLE", ev_cw_ro["blocking_reasons"])

            # 4. Cycle, missing reference, and ineligible mandatory dependency fail closed
            ev_cyc = evaluate_skills_and_compose(
                snap, ["cycle-a"], project_language="java", requested_mode="plan_only"
            )
            self.assertIn("SKILL_DEPENDENCY_CYCLE", ev_cyc["blocking_reasons"])

            ev_miss = evaluate_skills_and_compose(
                snap, ["missing-dep-skill"], project_language="java", requested_mode="plan_only"
            )
            self.assertIn("REFERENCED_SKILL_MISSING", ev_miss["blocking_reasons"])

            ev_inelig_dep = evaluate_skills_and_compose(
                snap,
                ["code-review"],
                project_language="java",
                requested_mode="read_only",
                mandatory_dependencies={"code-review": ["unreviewed-skill"]},
            )
            self.assertIn("REQUIRED_DEPENDENCY_INELIGIBLE", ev_inelig_dep["blocking_reasons"])

            # 5. Empty candidate_skills -> explicit guidance required, never guesses
            ev_empty = evaluate_skills_and_compose(
                snap, [], project_language="java", requested_mode="plan_only"
            )
            self.assertTrue(ev_empty["selection_guidance_required"])
            self.assertEqual(ev_empty["selected_skills"], [])


class TestAuthorizationGateIntegrityAndDrift(unittest.TestCase):
    """Prompt 34: Local Authorization Gate, plan immutability, cross-checks, drift, and approvals."""

    def test_modes_plan_only_read_only_and_controlled_write(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = _create_synthetic_workspace(Path(tmp))

            # 1. plan_only -> authorized_plan_only, completed/plan_only, executor_enabled=False
            req_plan = {
                "schema_version": 1,
                "task_id": "task-gate-01",
                "project_id": "alpha-core",
                "objective": "Plan local review",
                "requested_mode": "plan_only",
                "candidate_skills": ["code-review"],
                "constraints": ["offline-only"],
                "requires_dependency_check": False,
            }
            out_plan = coordinate_planning(req_plan, workspace_root=ws, clock=lambda: FIXED_DT)
            self.assertEqual(out_plan["authorization_decision"]["decision"], "authorized_plan_only")
            self.assertEqual(out_plan["authorization_decision"]["authorized_capabilities"], ["plan_only"])
            self.assertFalse(out_plan["authorization_decision"]["executor_enabled"])
            self.assertEqual(out_plan["task_plan"]["authorized_capabilities"], [])  # Plan remains immutable
            self.assertEqual(out_plan["task_state"]["current_state"], "completed")
            self.assertEqual(out_plan["task_result"]["execution_kind"], "plan_only")

            # 2. read_only -> planned_pending_execution, stays in planned, NO fake TaskResult
            req_ro = dict(req_plan, task_id="task-gate-02", requested_mode="read_only")
            out_ro = coordinate_planning(req_ro, workspace_root=ws, clock=lambda: FIXED_DT)
            self.assertEqual(out_ro["authorization_decision"]["decision"], "planned_pending_execution")
            self.assertEqual(out_ro["authorization_decision"]["authorized_capabilities"], [])
            self.assertEqual(out_ro["task_state"]["current_state"], "planned")
            self.assertIsNone(out_ro["task_result"])

            # 3. controlled_write without approval -> blocked_capability with both release & approval reasons
            req_cw = dict(
                req_plan,
                task_id="task-gate-03",
                requested_mode="controlled_write",
                candidate_skills=["java-rest-endpoint"],
            )
            out_cw = coordinate_planning(req_cw, workspace_root=ws, clock=lambda: FIXED_DT)
            self.assertEqual(out_cw["authorization_decision"]["decision"], "blocked_capability")
            self.assertIn("CONTROLLED_WRITE_NOT_EXECUTABLE_IN_V050", out_cw["authorization_decision"]["reason_codes"])
            self.assertIn("APPROVAL_MISSING", out_cw["authorization_decision"]["reason_codes"])
            self.assertEqual(out_cw["task_state"]["current_state"], "blocked")
            self.assertEqual(out_cw["task_result"]["outcome"], "blocked_by_capability")

            # 4. controlled_write EVEN WITH valid synthetic approval -> still blocked_capability
            syn_cw_app = {
                "decision": "approved",
                "scope": "controlled_write_proposal",
                "allowed_mode": "controlled_write",
                "approved_plan_hash": out_cw["task_plan"]["plan_hash"],
                "approver_role": "synthetic_test_harness",
                "is_synthetic": True,
            }
            dec_cw_syn = evaluate_authorization(
                workspace_root=ws,
                config_data=load_workspace_snapshot(ws).config_data,
                task_request=req_cw,
                task_context=out_cw["task_context"],
                task_plan=out_cw["task_plan"],
                approval_decision=syn_cw_app,
                trust_synthetic_approval=True,
            )
            self.assertEqual(dec_cw_syn["decision"], "blocked_capability")
            self.assertEqual(dec_cw_syn["approval_status"], "approved_synthetic")
            self.assertEqual(dec_cw_syn["authorized_capabilities"], [])

    def test_drift_cross_artifact_mismatch_and_untrusted_approval_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = _create_synthetic_workspace(Path(tmp))
            req = {
                "schema_version": 1,
                "task_id": "task-drift-01",
                "project_id": "alpha-core",
                "objective": "Verify drift and approval checks",
                "requested_mode": "plan_only",
                "candidate_skills": ["context-selection"],
                "constraints": ["offline-only"],
                "requires_dependency_check": False,
            }
            out = coordinate_planning(req, workspace_root=ws, clock=lambda: FIXED_DT)
            cfg = load_workspace_snapshot(ws).config_data

            # 1. Self-declared non-synthetic approval rejected fail-closed
            self_decl = {
                "decision": "approved",
                "scope": "plan_only",
                "allowed_mode": "plan_only",
                "approved_plan_hash": out["task_plan"]["plan_hash"],
                "approver_role": "human_coordinator",
                "is_synthetic": False,
            }
            dec_untrusted = evaluate_authorization(
                workspace_root=ws,
                config_data=cfg,
                task_request=req,
                task_context=out["task_context"],
                task_plan=out["task_plan"],
                approval_decision=self_decl,
                trust_synthetic_approval=True,
            )
            self.assertEqual(dec_untrusted["decision"], "denied")
            self.assertIn("UNTRUSTED_SELF_DECLARED_APPROVAL", dec_untrusted["reason_codes"])

            # 2. Scope/project mismatch on synthetic approval rejected
            bad_proj_app = {
                "decision": "approved",
                "scope": "plan_only",
                "allowed_mode": "plan_only",
                "approved_plan_hash": out["task_plan"]["plan_hash"],
                "approver_role": "synthetic_test_harness",
                "is_synthetic": True,
                "project_id": "alpha-api",
            }
            dec_bad_proj = evaluate_authorization(
                workspace_root=ws,
                config_data=cfg,
                task_request=req,
                task_context=out["task_context"],
                task_plan=out["task_plan"],
                approval_decision=bad_proj_app,
                trust_synthetic_approval=True,
            )
            self.assertEqual(dec_bad_proj["decision"], "denied")
            self.assertIn("APPROVAL_PROJECT_SCOPE_MISMATCH", dec_bad_proj["reason_codes"])

            # 3. Request constraints mismatch with plan rejected
            req_tampered = dict(req, constraints=["offline-only", "extra-constraint"])
            dec_tampered = evaluate_authorization(
                workspace_root=ws,
                config_data=cfg,
                task_request=req_tampered,
                task_context=out["task_context"],
                task_plan=out["task_plan"],
            )
            self.assertEqual(dec_tampered["decision"], "denied")
            self.assertIn("CONSTRAINTS_MISMATCH_WITH_REQUEST", dec_tampered["reason_codes"])

            # 4. Source drift on disk invalidates previous plan
            _write_text(ws / ".harness/rules/security.md", "# Modified security rule\n")
            dec_drift = evaluate_authorization(
                workspace_root=ws,
                config_data=cfg,
                task_request=req,
                task_context=out["task_context"],
                task_plan=out["task_plan"],
            )
            self.assertEqual(dec_drift["decision"], "denied")
            self.assertIn("SOURCE_DRIFT_DETECTED", dec_drift["reason_codes"])


class TestSecuritySanitizationCLICoordinationAndDeterminism(unittest.TestCase):
    """Prompt 34: Diagnostic field_path sanitization, CLI plan subcommand, and determinism."""

    def test_schema_validation_redacts_user_controlled_field_paths(self) -> None:
        secret_key = "USER_SECRET_FIELD_KEY_999"
        payload = {
            "schema_version": 1,
            "task_id": "task-san-01",
            "project_id": "alpha-core",
            "objective": "Sanitization test",
            "requested_mode": "plan_only",
            secret_key: "TOP_SECRET_VALUE_888",
        }
        errs = validate_task_request(payload)
        serialized = json.dumps(errs)
        self.assertTrue(len(errs) > 0)
        self.assertNotIn(secret_key, serialized)
        self.assertNotIn("TOP_SECRET_VALUE_888", serialized)

    def test_cli_plan_success_pending_blocked_sanitized_and_deterministic(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = _create_synthetic_workspace(Path(tmp))
            raw_objective = "SENSITIVE_OBJECTIVE_MARKER_DO_NOT_ECHO"
            raw_constraint = "SENSITIVE_CONSTRAINT_MARKER_DO_NOT_ECHO"

            def _invoke_plan(req_obj: Dict[str, Any]) -> tuple[int, str]:
                buf = io.StringIO()
                raw_bytes = json.dumps(req_obj).encode("utf-8")
                fake_stdin = mock.Mock()
                fake_stdin.buffer = io.BytesIO(raw_bytes)
                with mock.patch.object(sys, "stdin", fake_stdin), redirect_stdout(buf):
                    rc = run_task.main(
                        ["plan", "--stdin", "--fixed-clock", "2026-01-01T00:00:00Z"],
                        workspace_root=ws,
                    )
                return rc, buf.getvalue()

            req_ok = {
                "schema_version": 1,
                "task_id": "task-cli-01",
                "project_id": "alpha-core",
                "objective": raw_objective,
                "requested_mode": "plan_only",
                "candidate_skills": ["code-review"],
                "constraints": [raw_constraint],
                "requires_dependency_check": False,
            }
            rc1, out1 = _invoke_plan(req_ok)
            rc2, out2 = _invoke_plan(req_ok)
            self.assertEqual(rc1, run_task.EXIT_OK)
            self.assertEqual(rc2, run_task.EXIT_OK)
            # Determinism: byte-for-byte identical output
            self.assertEqual(out1, out2)
            # Sanitization: raw objective and constraints NEVER printed
            self.assertNotIn(raw_objective, out1)
            self.assertNotIn(raw_constraint, out1)
            parsed = json.loads(out1)
            self.assertTrue(parsed["plan_preview"]["redacted_preview"])
            self.assertFalse(parsed["executor_enabled"])
            self.assertFalse(parsed["runtime_enabled"])
            self.assertEqual(parsed["status"], "PLANNED_OK")

            # read_only -> exit 4 (EXIT_PENDING), task_result is None
            req_ro = dict(req_ok, task_id="task-cli-02", requested_mode="read_only")
            rc_ro, out_ro = _invoke_plan(req_ro)
            self.assertEqual(rc_ro, run_task.EXIT_PENDING)
            parsed_ro = json.loads(out_ro)
            self.assertEqual(parsed_ro["status"], "PLANNED_PENDING_EXECUTION")
            self.assertIsNone(parsed_ro["task_result"])

            # controlled_write -> exit 1 (BLOCKED)
            req_cw = dict(
                req_ok,
                task_id="task-cli-03",
                requested_mode="controlled_write",
                candidate_skills=["java-rest-endpoint"],
            )
            rc_cw, out_cw = _invoke_plan(req_cw)
            self.assertEqual(rc_cw, run_task.EXIT_VALIDATION_ERROR)
            self.assertEqual(json.loads(out_cw)["status"], "BLOCKED")

            # Unknown project -> exit 2 (ERROR)
            req_unk = dict(req_ok, task_id="task-cli-04", project_id="unknown-proj")
            rc_unk, out_unk = _invoke_plan(req_unk)
            self.assertEqual(rc_unk, run_task.EXIT_OPERATIONAL_ERROR)
            self.assertEqual(json.loads(out_unk)["errors"][0]["code"], "UNKNOWN_PROJECT_ID")

            # Validate AuthorizationDecision contract via validate-contract
            auth_dec = parsed["authorization_decision"]
            self.assertEqual(validate_authorization_decision(auth_dec), [])

    def test_closed_allowlist_unsafe_index_path_and_privilege_escalation_payloads(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = _create_synthetic_workspace(Path(tmp))
            # 1. Privilege escalation / command injection attempt in TaskRequest rejected
            evil_req = {
                "schema_version": 1,
                "task_id": "task-evil-01",
                "project_id": "alpha-core",
                "objective": "Attempt command injection",
                "requested_mode": "plan_only",
                "command": "rm -rf /",
                "approved": True,
            }
            errs = validate_task_request(evil_req)
            self.assertTrue(any("ADDITIONALPROPERTIES" in e["code"] for e in errs))

            # 2. Capability outside KNOWN_MVP_CAPABILITIES (e.g., read_repository) denied fail-closed
            req = {
                "schema_version": 1,
                "task_id": "task-allow-01",
                "project_id": "alpha-core",
                "objective": "Test closed allowlist",
                "requested_mode": "read_only",
                "candidate_skills": ["context-selection"],
                "constraints": [],
                "requires_dependency_check": False,
            }
            out = coordinate_planning(req, workspace_root=ws, clock=lambda: FIXED_DT)
            plan_forb = copy.deepcopy(out["task_plan"])
            plan_forb["required_capabilities"] = ["plan_only", "read_context", "read_repository"]
            plan_forb["planned_steps"][1]["required_capabilities"] = ["read_repository"]
            plan_forb["plan_hash"] = compute_plan_hash(plan_forb)
            dec_forb = evaluate_authorization(
                workspace_root=ws,
                config_data=load_workspace_snapshot(ws).config_data,
                task_request=req,
                task_context=out["task_context"],
                task_plan=plan_forb,
            )
            self.assertEqual(dec_forb["decision"], "denied")
            self.assertIn("UNKNOWN_OR_FORBIDDEN_CAPABILITY", dec_forb["reason_codes"])

            # 3. Unsafe traversal path in index.yaml rejected fail-closed
            idx = yaml.safe_load((ws / ".harness/context/index.yaml").read_text(encoding="utf-8"))
            idx["domains"]["dom-a"]["instructions"]["path"] = "../outside/AGENTS.md"
            _write_yaml(ws / ".harness/context/index.yaml", idx)
            with self.assertRaises(CoordinationError) as err_unsafe:
                resolve_project_identity(load_workspace_snapshot(ws), "alpha-core")
            self.assertEqual(err_unsafe.exception.code, "UNSAFE_DOMAIN_INSTRUCTIONS_PATH")


class TestToolAdapterAllowlistAndDispatchGate(unittest.TestCase):
    """Prompt 35: Closed tool allowlist, typed arguments, dispatch gate, and namespace isolation."""

    def test_allowlist_argument_validation_positive_and_negative(self) -> None:
        self.assertEqual(
            set(TOOL_CATALOG.keys()),
            {"context.validate", "skills.validate", "deps.validate", "deps.query"},
        )
        allowed = frozenset({"alpha-core", "alpha-api"})

        # Valid arguments
        self.assertEqual(validate_tool_arguments("skills.validate", {}), {})
        self.assertEqual(
            validate_tool_arguments("context.validate", {"project_id": "alpha-core"}, allowed_projects=allowed),
            {"project_id": "alpha-core"},
        )
        self.assertEqual(
            validate_tool_arguments(
                "deps.query",
                {"query_kind": "consumers", "project_id": "alpha-core", "transitive": True},
                allowed_projects=allowed,
            ),
            {"query_kind": "consumers", "project_id": "alpha-core", "transitive": True},
        )

        # Declarative / unknown capabilities rejected
        for bad_cap in ("plan_only", "read_context", "read_dependencies", "propose_controlled_write", "shell.exec"):
            with self.subTest(cap=bad_cap):
                with self.assertRaises(ToolAdapterError) as err:
                    validate_tool_arguments(bad_cap, {})
                self.assertEqual(err.exception.code, "CAPABILITY_NOT_IN_TOOL_ALLOWLIST")

        # Extra unexpected flag rejected
        with self.assertRaises(ToolAdapterError) as err_extra:
            validate_tool_arguments("skills.validate", {"extra_flag": True})
        self.assertEqual(err_extra.exception.code, "UNEXPECTED_TOOL_ARGUMENT")

        # Out-of-scope project rejected
        with self.assertRaises(ToolAdapterError) as err_scope:
            validate_tool_arguments(
                "deps.query",
                {"query_kind": "consumers", "project_id": "other-proj"},
                allowed_projects=allowed,
            )
        self.assertEqual(err_scope.exception.code, "INVALID_OR_OUT_OF_SCOPE_PROJECT_ID")

        # Transitive on anomalies/summary rejected
        with self.assertRaises(ToolAdapterError) as err_tr:
            validate_tool_arguments(
                "deps.query",
                {"query_kind": "summary", "project_id": "alpha-core", "transitive": True},
                allowed_projects=allowed,
            )
        self.assertEqual(err_tr.exception.code, "TRANSITIVE_NOT_SUPPORTED_FOR_QUERY")

    def test_dispatch_gate_blocks_unauthorized_forged_and_runtime_disabled_calls(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = _create_synthetic_workspace(Path(tmp))
            adapter = ToolAdapter(ws)
            fake_plan = {
                "task_id": "task-disp-01",
                "plan_hash": "a" * 64,
                "required_capabilities": ["context.validate"],
            }
            fake_dec = {
                "task_id": "task-disp-01",
                "plan_hash": "a" * 64,
                "decision": "planned_pending_execution",
                "pilot_id": None,
                "authorized_capabilities": ["context.validate"],
            }

            # Blocked when runtime_enabled=False and not an authorized fixed pilot
            with self.assertRaises(ToolAdapterError) as err_rt:
                adapter.invoke(
                    "context.validate",
                    {},
                    task_plan=fake_plan,
                    authorization_decision=fake_dec,
                    runtime_enabled=False,
                )
            self.assertEqual(err_rt.exception.code, "RUNTIME_DISABLED_REAL_DISPATCH_FORBIDDEN")
            self.assertEqual(adapter.invocation_count, 0)

            # Forged plan_hash rejected
            forged_dec = dict(fake_dec, decision="authorized_supervised_pilot", pilot_id="pilot_02_gal_mobile", plan_hash="b" * 64)
            with self.assertRaises(ToolAdapterError) as err_hash:
                adapter.invoke(
                    "context.validate",
                    {},
                    task_plan=fake_plan,
                    authorization_decision=forged_dec,
                    runtime_enabled=False,
                )
            self.assertEqual(err_hash.exception.code, "DISPATCH_PLAN_HASH_MISMATCH")
            self.assertEqual(adapter.invocation_count, 0)

            # Capability not in authorized_capabilities rejected
            no_cap_dec = dict(fake_dec, decision="authorized_supervised_pilot", pilot_id="pilot_02_gal_mobile", authorized_capabilities=[])
            with self.assertRaises(ToolAdapterError) as err_cap:
                adapter.invoke(
                    "context.validate",
                    {},
                    task_plan=fake_plan,
                    authorization_decision=no_cap_dec,
                    runtime_enabled=False,
                )
            self.assertEqual(err_cap.exception.code, "CAPABILITY_NOT_AUTHORIZED_FOR_DISPATCH")
            self.assertEqual(adapter.invocation_count, 0)

    def test_tool_exception_sanitized_and_real_invocation_counted(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = _create_synthetic_workspace(Path(tmp))
            adapter = ToolAdapter(ws)
            fake_plan = {
                "task_id": "task-err-01",
                "plan_hash": "a" * 64,
                "required_capabilities": ["skills.validate"],
            }
            fake_dec = {
                "task_id": "task-err-01",
                "plan_hash": "a" * 64,
                "decision": "authorized_supervised_pilot",
                "pilot_id": "pilot_02_gal_mobile",
                "authorized_capabilities": ["skills.validate"],
            }
            boom_mod = mock.Mock()
            boom_mod.validate_skills_workspace.side_effect = RuntimeError("SECRET_PATH C:\\secret\\token=abc")
            with mock.patch.object(adapter, "_get_module", return_value=boom_mod):
                res = adapter.invoke(
                    "skills.validate",
                    {},
                    task_plan=fake_plan,
                    authorization_decision=fake_dec,
                    runtime_enabled=False,
                )
            self.assertEqual(adapter.invocation_count, 1)
            self.assertEqual(res["status"], "error")
            self.assertFalse(res["timeout_enforced"])
            serialized = json.dumps(res)
            self.assertNotIn("SECRET_PATH", serialized)
            self.assertNotIn("token=abc", serialized)


class TestDependencyIntelligenceClassificationAndFallback(unittest.TestCase):
    """Prompt 35: PASS/QUALITY/FAIL/STALE/indeterminate classification, artifact drift, and fallback."""

    def test_classify_deps_validate_pass_quality_fail_stale_and_indeterminate(self) -> None:
        # PASS with QUALITY warnings only -> usable_as_current=True, warnings preserved
        r_qual = _classify_deps_validate_report(
            {
                "status": "PASS",
                "inventories_validated": 9,
                "errors": [],
                "warnings": ["[QUALITY] eon: anomalia 'LOCKFILE_MISSING' (limitation/medium)."],
            },
            artifact_digests={"graph": "a" * 64},
            scope_project_id="gal-common",
        )
        self.assertEqual(r_qual["status"], "success")
        self.assertTrue(r_qual["indicators"]["usable_as_current"])
        self.assertEqual(r_qual["indicators"]["quality_warning_count"], 1)
        self.assertIn("PREEXISTING_QUALITY_WARNINGS_PRESENT", r_qual["warning_codes"])

        # PASS with [STALE] warning (exit 0 case!) -> status='stale', NOT usable as current
        r_stale = _classify_deps_validate_report(
            {
                "status": "PASS",
                "inventories_validated": 9,
                "errors": [],
                "warnings": ["[STALE] gal-common: manifesto alterado."],
            },
            artifact_digests={},
            scope_project_id="gal-common",
        )
        self.assertEqual(r_stale["status"], "stale")
        self.assertFalse(r_stale["indicators"]["usable_as_current"])
        self.assertIn("DEPENDENCY_ARTIFACTS_STALE", r_stale["warning_codes"])

        # FAIL -> status='invalid', NOT usable
        r_fail = _classify_deps_validate_report(
            {"status": "FAIL", "inventories_validated": 9, "errors": ["[SCHEMA] invalid"], "warnings": []},
            artifact_digests={},
            scope_project_id="gal-common",
        )
        self.assertEqual(r_fail["status"], "invalid")
        self.assertFalse(r_fail["indicators"]["usable_as_current"])

        # Malformed report -> status='error'
        r_mal = _classify_deps_validate_report("not-a-dict", artifact_digests={}, scope_project_id="gal-common")
        self.assertEqual(r_mal["status"], "error")

    def test_pilot_stale_deps_triggers_declarative_fallback_without_query(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = _create_synthetic_workspace(Path(tmp))
            # Add gal-common to synthetic workspace so fixed pilot_01_gal_common can run synthetically
            ws_data = yaml.safe_load((ws / "workspace.yaml").read_text(encoding="utf-8"))
            ws_data["domains"]["gal"] = {
                "name": "GAL",
                "path": "projects/gal",
                "projects": [
                    {"id": "gal-common", "name": "GAL-COMMON", "path": "gal-common", "language": "java", "type": "library", "dependencies": []},
                    {"id": "gal-service", "name": "GAL-SERVICE", "path": "gal-service", "language": "java", "type": "rest-api", "dependencies": [{"project": "gal-common", "type": "build"}]},
                ],
            }
            _write_yaml(ws / "workspace.yaml", ws_data)
            _write_text(ws / "projects/gal/AGENTS.md", "# GAL\n")
            idx_data = yaml.safe_load((ws / ".harness/context/index.yaml").read_text(encoding="utf-8"))
            idx_data["domains"]["gal"] = {
                "name": "GAL",
                "instructions": {"base": "workspace_root", "path": "projects/gal/AGENTS.md"},
                "projects": ["gal-common", "gal-service"],
            }
            idx_data["projects"]["entries"].append(
                {
                    "id": "gal-common",
                    "domain": "gal",
                    "repository_path": {"base": "workspace_root", "path": "projects/gal/gal-common"},
                    "discovery_state": "completed",
                    "human_review_state": "approved",
                    "schema_validation_state": "passed",
                    "freshness_state": "current",
                    "profile": "projects/gal-common/PROFILE.yaml",
                    "documents": {"agents": "projects/gal-common/AGENTS.md"},
                }
            )
            _write_yaml(ws / ".harness/context/index.yaml", idx_data)
            _write_yaml(
                ws / ".harness/context/projects/gal-common/PROFILE.yaml",
                {"schema_version": 1, "project": {"id": "gal-common", "domain": "gal"}, "language": {"primary": "java"}},
            )
            _write_text(ws / ".harness/context/projects/gal-common/AGENTS.md", "# gal-common\n")

            adapter = ToolAdapter(ws)
            stale_result = {
                "capability_id": "deps.validate",
                "status": "stale",
                "execution_mode": "real",
                "read_scope": "global_dependency_artifacts_and_git_readonly",
                "timeout_enforced": False,
                "scope_project_id": "gal-common",
                "indicators": {"usable_as_current": False, "stale_warning_count": 1},
                "warning_codes": ["DEPENDENCY_ARTIFACTS_STALE"],
                "error_codes": [],
                "artifact_digests": {},
                "limitations": ["STALE_INVENTORIES_CANNOT_BE_USED_AS_CURRENT"],
            }

            def _fake_invoke(cap: str, args: Any, **kwargs: Any) -> Dict[str, Any]:
                self.assertEqual(cap, "deps.validate")  # deps.query MUST NOT be called!
                adapter._invocation_count += 1
                adapter._invocations_by_capability[cap] = adapter._invocations_by_capability.get(cap, 0) + 1
                return stale_result

            with mock.patch.object(adapter, "invoke", side_effect=_fake_invoke):
                out = run_supervised_pilot(
                    "pilot_01_gal_common",
                    workspace_root=ws,
                    clock=lambda: FIXED_DT,
                    tool_adapter=adapter,
                )

            self.assertEqual(out["status"], "PILOT_FALLBACK_COMPLETED")
            self.assertEqual(out["real_tool_invocations"], 1)
            self.assertEqual(out["invocations_by_capability"], {"deps.validate": 1})
            self.assertEqual(out["task_result"]["outcome"], "read_only_fallback_completed")
            self.assertTrue(out["fallback_evidence"]["fallback_activated"])
            self.assertEqual(
                out["fallback_evidence"]["macro_static_summary"]["declared_direct_consumers_from_workspace_yaml"],
                ["gal-service"],
            )


class TestSimulationHandoffCoordinateAndPilotIsolation(unittest.TestCase):
    """Prompt 35: Simulation vs real separation, NoOpHandoffAdapter, coordinate flag, pilot isolation."""

    def test_noop_handoff_and_simulated_executor_never_touch_real_tools(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = _create_synthetic_workspace(Path(tmp))
            req = {
                "schema_version": 1,
                "task_id": "task-sim-p35-01",
                "project_id": "alpha-core",
                "objective": "Synthetic simulation test",
                "requested_mode": "read_only",
                "candidate_skills": ["code-review"],
                "constraints": ["offline-only"],
                "requires_dependency_check": False,
            }
            out_sim = coordinate_task(req, workspace_root=ws, clock=lambda: FIXED_DT, simulate=True)
            self.assertEqual(out_sim["status"], "SIMULATED_OK")
            self.assertTrue(out_sim["is_synthetic"])
            self.assertEqual(out_sim["real_tool_invocations"], 0)
            self.assertEqual(out_sim["task_result"]["execution_kind"], "simulated")
            self.assertEqual(out_sim["task_result"]["outcome"], "simulation_completed")

            # NoOpHandoffAdapter never dispatches or grants authorization
            pkg = NoOpHandoffAdapter().build_handoff_package(task_plan=out_sim["task_plan"])
            self.assertFalse(pkg["dispatched"])
            self.assertEqual(pkg["handoff_status"], "not_dispatched")
            self.assertFalse(pkg["authorization_granted"])
            self.assertEqual(pkg["plan_hash"], out_sim["task_plan"]["plan_hash"])

            # Generic coordinate without --simulate is blocked when runtime_enabled=false
            out_blk = coordinate_task(req, workspace_root=ws, clock=lambda: FIXED_DT, simulate=False)
            self.assertEqual(out_blk["status"], "BLOCKED")
            self.assertEqual(out_blk["real_tool_invocations"], 0)
            self.assertIn("RUNTIME_DISABLED_IN_CONFIG", out_blk["authorization_decision"]["reason_codes"])

            # Unknown pilot ID rejected fail-closed
            with self.assertRaises(CoordinationError) as err_pid:
                run_supervised_pilot("arbitrary_user_pilot", workspace_root=ws, clock=lambda: FIXED_DT)
            self.assertEqual(err_pid.exception.code, "UNKNOWN_SUPERVISED_PILOT_ID")

    def test_pre_call_integrity_detects_source_drift_before_tool_call(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = _create_synthetic_workspace(Path(tmp))
            req = {
                "schema_version": 1,
                "task_id": "task-precall-01",
                "project_id": "alpha-core",
                "objective": "Verify pre-call source drift detection",
                "requested_mode": "read_only",
                "candidate_skills": ["context-selection"],
                "constraints": ["offline-only"],
                "requires_dependency_check": False,
            }
            out = coordinate_planning(req, workspace_root=ws, clock=lambda: FIXED_DT)
            # Mutate security.md on disk after planning
            _write_text(ws / ".harness/rules/security.md", "# Drifted security rule\n")
            fake_running_state = copy.deepcopy(out["task_state"])
            fake_running_state["current_state"] = "running"
            fake_dec = copy.deepcopy(out["authorization_decision"])
            fake_dec["decision"] = "authorized_supervised_pilot"
            fake_dec["allowed_mode"] = "read_only"
            fake_dec["pilot_id"] = "pilot_02_gal_mobile"
            fake_dec["authorized_capabilities"] = ["context.validate"]
            fake_plan = copy.deepcopy(out["task_plan"])
            fake_plan["required_capabilities"] = sorted(set(fake_plan["required_capabilities"]) | {"context.validate"})
            fake_plan["plan_hash"] = compute_plan_hash(fake_plan)
            fake_dec["plan_hash"] = fake_plan["plan_hash"]
            fake_dec["required_capabilities"] = list(fake_plan["required_capabilities"])
            fake_running_state["plan_hash"] = fake_plan["plan_hash"]
            fake_running_state["transitions"].append(
                {
                    "from_state": "planned",
                    "to_state": "running",
                    "timestamp_utc": "2026-01-01T00:00:00Z",
                    "reason_code": "TEST_RUN",
                }
            )
            err = verify_pre_call_integrity(
                workspace_root=ws,
                config_data=load_workspace_snapshot(ws).config_data,
                task_request=req,
                task_context=out["task_context"],
                task_plan=fake_plan,
                task_state=fake_running_state,
                authorization_decision=fake_dec,
                capability_id="context.validate",
            )
            self.assertIsNotNone(err)
            self.assertEqual(err["code"], "SOURCE_DRIFT_DETECTED")


if __name__ == "__main__":
    unittest.main()
