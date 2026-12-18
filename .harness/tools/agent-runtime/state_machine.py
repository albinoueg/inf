#!/usr/bin/env python3
"""
INF Harness — Agent Runtime Foundation State Machine (v0.5.0 / Prompt 33).

Closed-table deterministic task lifecycle state machine with:
- strict transition enforcement and immutable terminal states
- no state mutation when a transition is rejected
- injectable UTC clock for deterministic testing
- separation between state-machine invariants (implemented here) and
  the future Authorization Gate (Prompt 34)
- explicit prohibition of real controlled_write execution and unimplemented
  capabilities even when synthetic approval is provided.
"""

from __future__ import annotations

import copy
import hmac
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional

from contracts import (
    ALLOWED_TRANSITIONS,
    CONTRACT_SCHEMA_FILES,
    SCHEMAS_DIR,
    TERMINAL_STATES,
    UNIMPLEMENTED_CAPABILITIES,
    ContractError,
    validate_task_plan,
    validate_task_request,
    validate_task_state,
    verify_plan_hash,
)


ClockFn = Callable[[], datetime]

# Capabilities that may be exercised in synthetic planning/simulation fixtures in v0.5.0.
# Real repository reads, dependency queries, or writes are NOT executed here.
FOUNDATION_SIMULATABLE_MODES = frozenset({"plan_only", "read_only"})

# Allowed approval_decision scopes per requested_mode for synthetic simulation fixtures.
MODE_COMPATIBLE_APPROVAL_SCOPES: Dict[str, frozenset[str]] = {
    "plan_only": frozenset({"plan_only"}),
    "read_only": frozenset({"read_only_simulation"}),
    "controlled_write": frozenset(),  # Never runnable in v0.5.0 Foundation
}


class StateTransitionError(ContractError):
    """Raised when a state transition violates the closed table or lifecycle invariants."""


def _default_utc_clock() -> datetime:
    return datetime.now(timezone.utc)


def _format_utc(dt: datetime) -> str:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class TaskStateMachine:
    """
    Deterministic lifecycle state machine for a single task execution identity.

    A new attempt after reaching a terminal state ('completed', 'blocked', 'failed')
    requires creating a new TaskStateMachine instance with a new execution identity.
    """

    def __init__(
        self,
        task_request: Mapping[str, Any],
        *,
        clock: Optional[ClockFn] = None,
        schemas_dir: Path = SCHEMAS_DIR,
    ) -> None:
        req_errors = validate_task_request(task_request, schemas_dir=schemas_dir)
        if req_errors:
            raise StateTransitionError(
                req_errors[0]["code"],
                category=req_errors[0]["category"],
            )

        self._schemas_dir = schemas_dir
        self._clock: ClockFn = clock or _default_utc_clock
        self._task_id: str = str(task_request["task_id"])
        self._project_id: Optional[str] = str(task_request["project_id"])
        self._requested_mode: str = str(task_request["requested_mode"])
        self._current_state: str = "received"
        self._plan_hash: Optional[str] = None
        self._transitions: List[Dict[str, str]] = []
        self._block_reasons: List[Dict[str, str]] = []
        self._approval_decision: Optional[Dict[str, Any]] = None

    @classmethod
    def from_state_dict(
        cls,
        state_dict: Mapping[str, Any],
        *,
        requested_mode: str = "plan_only",
        clock: Optional[ClockFn] = None,
        schemas_dir: Path = SCHEMAS_DIR,
    ) -> "TaskStateMachine":
        """
        Reconstruct a TaskStateMachine from an existing TaskState dictionary after
        validating full schema conformance and chained transition history.
        Rejects tampered history, shortcuts, cycles, and inconsistent states.
        """
        state_errors = validate_task_state(state_dict, schemas_dir=schemas_dir)
        if state_errors:
            raise StateTransitionError(
                state_errors[0]["code"],
                category=state_errors[0]["category"],
            )

        instance = cls.__new__(cls)
        instance._schemas_dir = schemas_dir
        instance._clock = clock or _default_utc_clock
        instance._task_id = str(state_dict["task_id"])
        instance._project_id = None
        instance._requested_mode = requested_mode
        instance._current_state = str(state_dict["current_state"])
        instance._plan_hash = state_dict["plan_hash"]
        instance._transitions = copy.deepcopy(list(state_dict["transitions"]))
        instance._block_reasons = copy.deepcopy(list(state_dict.get("block_reasons", [])))
        approval = state_dict.get("approval_decision")
        instance._approval_decision = copy.deepcopy(dict(approval)) if approval is not None else None
        return instance

    @property
    def task_id(self) -> str:
        return self._task_id

    @property
    def current_state(self) -> str:
        return self._current_state

    @property
    def plan_hash(self) -> Optional[str]:
        return self._plan_hash

    @property
    def is_terminal(self) -> bool:
        return self._current_state in TERMINAL_STATES

    def _assert_transition_allowed(self, target_state: str) -> None:
        if self._current_state in TERMINAL_STATES:
            raise StateTransitionError("TERMINAL_STATE_IMMUTABLE", category="state_machine")
        if target_state not in ALLOWED_TRANSITIONS.get(self._current_state, frozenset()):
            raise StateTransitionError("TRANSITION_NOT_ALLOWED", category="state_machine")

    def _record_transition(self, target_state: str, reason_code: str) -> None:
        ts = _format_utc(self._clock())
        if self._transitions and ts < self._transitions[-1]["timestamp_utc"]:
            raise StateTransitionError("NON_MONOTONIC_CLOCK", category="state_machine")
        entry = {
            "from_state": self._current_state,
            "to_state": target_state,
            "timestamp_utc": ts,
            "reason_code": reason_code,
        }
        self._transitions.append(entry)
        self._current_state = target_state

    def transition_to_planned(
        self,
        task_plan: Mapping[str, Any],
        *,
        task_context: Optional[Mapping[str, Any]] = None,
        reason_code: str = "PLAN_VALIDATED",
    ) -> Dict[str, Any]:
        """
        Transition received -> planned after validating plan integrity and task_id coherence.
        Does not mutate state on rejection.
        """
        self._assert_transition_allowed("planned")

        if not isinstance(task_plan, Mapping):
            raise StateTransitionError("PLAN_REQUIRED", category="validation")

        plan_errors = validate_task_plan(
            task_plan,
            task_context=task_context,
            schemas_dir=self._schemas_dir,
        )
        if plan_errors:
            raise StateTransitionError(
                plan_errors[0]["code"],
                category=plan_errors[0]["category"],
            )

        if task_plan["task_id"] != self._task_id:
            raise StateTransitionError("TASK_ID_MISMATCH_WITH_PLAN", category="integrity")

        if self._project_id is not None and task_plan["project_id"] != self._project_id:
            raise StateTransitionError("PROJECT_ID_MISMATCH_WITH_PLAN", category="integrity")

        if task_plan["requested_mode"] != self._requested_mode:
            raise StateTransitionError("REQUESTED_MODE_MISMATCH_WITH_PLAN", category="integrity")

        # Validate timestamp before mutating state
        ts = _format_utc(self._clock())
        if self._transitions and ts < self._transitions[-1]["timestamp_utc"]:
            raise StateTransitionError("NON_MONOTONIC_CLOCK", category="state_machine")

        self._plan_hash = str(task_plan["plan_hash"])
        self._transitions.append(
            {
                "from_state": self._current_state,
                "to_state": "planned",
                "timestamp_utc": ts,
                "reason_code": reason_code,
            }
        )
        self._current_state = "planned"
        return self.to_dict()

    def transition_to_awaiting_approval(
        self,
        *,
        reason_code: str = "APPROVAL_REQUIRED",
    ) -> Dict[str, Any]:
        """Transition planned -> awaiting_approval when an approvable action lacks approval."""
        self._assert_transition_allowed("awaiting_approval")
        if self._plan_hash is None:
            raise StateTransitionError("PLAN_HASH_REQUIRED", category="integrity")
        self._record_transition("awaiting_approval", reason_code)
        return self.to_dict()

    def evaluate_run_invariants(
        self,
        task_plan: Mapping[str, Any],
        *,
        approval_decision: Optional[Mapping[str, Any]] = None,
        authorization_decision: Optional[Mapping[str, Any]] = None,
    ) -> Optional[Dict[str, str]]:
        """
        Evaluate state-machine invariants for transitioning to 'running'.
        Returns None if invariants are satisfied for synthetic foundation simulation/planning,
        or a coded rejection dict {'action': 'awaiting_approval' | 'blocked', 'code': ..., 'category': ...}.

        Note: This validates state-machine invariants ONLY. Real authorization decisions
        against trusted identity/policy sources belong to the Prompt 34 Authorization Gate.
        """
        if self._plan_hash is None:
            return {"action": "blocked", "code": "PLAN_HASH_MISSING", "category": "integrity"}

        plan_errors = validate_task_plan(task_plan, schemas_dir=self._schemas_dir)
        if plan_errors:
            return {
                "action": "blocked",
                "code": plan_errors[0]["code"],
                "category": plan_errors[0]["category"],
            }

        if task_plan["task_id"] != self._task_id:
            return {"action": "blocked", "code": "TASK_ID_MISMATCH_WITH_PLAN", "category": "integrity"}

        if self._project_id is not None and task_plan["project_id"] != self._project_id:
            return {"action": "blocked", "code": "PROJECT_ID_MISMATCH_WITH_PLAN", "category": "integrity"}

        if not hmac.compare_digest(str(task_plan["plan_hash"]), self._plan_hash) or not verify_plan_hash(task_plan):
            return {"action": "blocked", "code": "PLAN_HASH_MISMATCH", "category": "integrity"}

        mode = str(task_plan["requested_mode"])
        required_caps = set(task_plan["required_capabilities"])

        # controlled_write NEVER executes in v0.5.0, even with synthetic/valid approval
        if mode == "controlled_write":
            return {
                "action": "blocked",
                "code": "CONTROLLED_WRITE_NOT_EXECUTABLE_IN_V050",
                "category": "mode_restriction",
            }

        # Human approval cannot grant an unimplemented capability in v0.5.0
        if required_caps & UNIMPLEMENTED_CAPABILITIES:
            return {
                "action": "blocked",
                "code": "CAPABILITY_NOT_IMPLEMENTED",
                "category": "capability",
            }

        any_step_requires_approval = any(step["requires_approval"] for step in task_plan["planned_steps"])

        if approval_decision is None:
            if mode == "plan_only" and not any_step_requires_approval:
                return None
            if (
                authorization_decision is not None
                and mode == "read_only"
                and not any_step_requires_approval
                and authorization_decision.get("decision") in {"authorized_supervised_pilot", "authorized_simulated"}
                and authorization_decision.get("allowed_mode") == "read_only"
                and isinstance(authorization_decision.get("plan_hash"), str)
                and hmac.compare_digest(str(authorization_decision["plan_hash"]), self._plan_hash)
            ):
                return None
            return {
                "action": "awaiting_approval",
                "code": "APPROVAL_MISSING",
                "category": "authorization",
            }

        # Validate approval_decision contract fields strictly
        decision = approval_decision.get("decision")
        scope = approval_decision.get("scope")
        allowed_mode = approval_decision.get("allowed_mode")
        approved_hash = approval_decision.get("approved_plan_hash")
        approver_role = approval_decision.get("approver_role")
        is_synthetic = approval_decision.get("is_synthetic")

        if decision == "pending":
            return {
                "action": "awaiting_approval",
                "code": "APPROVAL_PENDING",
                "category": "authorization",
            }

        if decision != "approved":
            return {
                "action": "blocked",
                "code": "APPROVAL_DENIED_OR_REVOKED",
                "category": "authorization",
            }

        if not isinstance(is_synthetic, bool) or not isinstance(approver_role, str):
            return {
                "action": "blocked",
                "code": "INVALID_APPROVAL_CONTRACT",
                "category": "authorization",
            }

        if not isinstance(approved_hash, str) or not hmac.compare_digest(approved_hash, self._plan_hash):
            return {
                "action": "blocked",
                "code": "APPROVAL_PLAN_HASH_MISMATCH",
                "category": "integrity",
            }

        if allowed_mode != mode:
            return {
                "action": "blocked",
                "code": "APPROVAL_MODE_MISMATCH",
                "category": "authorization",
            }

        if scope not in MODE_COMPATIBLE_APPROVAL_SCOPES.get(mode, frozenset()):
            return {
                "action": "blocked",
                "code": "APPROVAL_SCOPE_INCOMPATIBLE",
                "category": "authorization",
            }

        return None

    def transition_to_running(
        self,
        task_plan: Mapping[str, Any],
        *,
        approval_decision: Optional[Mapping[str, Any]] = None,
        authorization_decision: Optional[Mapping[str, Any]] = None,
        reason_code: str = "SIMULATED_EXECUTION_STARTED",
    ) -> Dict[str, Any]:
        """
        Transition planned|awaiting_approval -> running ONLY when all invariants pass.
        Never mutates state if invariants fail.
        """
        self._assert_transition_allowed("running")

        rejection = self.evaluate_run_invariants(
            task_plan,
            approval_decision=approval_decision,
            authorization_decision=authorization_decision,
        )
        if rejection is not None:
            raise StateTransitionError(rejection["code"], category=rejection["category"])

        # Validate clock before mutating
        ts = _format_utc(self._clock())
        if self._transitions and ts < self._transitions[-1]["timestamp_utc"]:
            raise StateTransitionError("NON_MONOTONIC_CLOCK", category="state_machine")

        if approval_decision is not None:
            self._approval_decision = copy.deepcopy(dict(approval_decision))

        self._transitions.append(
            {
                "from_state": self._current_state,
                "to_state": "running",
                "timestamp_utc": ts,
                "reason_code": reason_code,
            }
        )
        self._current_state = "running"
        return self.to_dict()

    def transition_to_completed(
        self,
        *,
        reason_code: str = "SIMULATED_EXECUTION_COMPLETED",
    ) -> Dict[str, Any]:
        """Transition running -> completed (terminal)."""
        self._assert_transition_allowed("completed")
        self._record_transition("completed", reason_code)
        return self.to_dict()

    def transition_to_blocked(
        self,
        *,
        reason_code: str,
        category: str = "policy",
        approval_decision: Optional[Mapping[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Transition received|planned|awaiting_approval|running -> blocked (terminal)."""
        self._assert_transition_allowed("blocked")

        ts = _format_utc(self._clock())
        if self._transitions and ts < self._transitions[-1]["timestamp_utc"]:
            raise StateTransitionError("NON_MONOTONIC_CLOCK", category="state_machine")

        if approval_decision is not None:
            self._approval_decision = copy.deepcopy(dict(approval_decision))

        self._block_reasons.append({"code": reason_code, "category": category})
        self._transitions.append(
            {
                "from_state": self._current_state,
                "to_state": "blocked",
                "timestamp_utc": ts,
                "reason_code": reason_code,
            }
        )
        self._current_state = "blocked"
        return self.to_dict()

    def transition_to_failed(
        self,
        *,
        reason_code: str,
        category: str = "validation",
    ) -> Dict[str, Any]:
        """Transition received|running -> failed (terminal)."""
        self._assert_transition_allowed("failed")
        self._record_transition("failed", reason_code)
        return self.to_dict()

    def to_dict(self) -> Dict[str, Any]:
        """Export current state as a TaskState contract dictionary."""
        payload: Dict[str, Any] = {
            "schema_version": 1,
            "task_id": self._task_id,
            "current_state": self._current_state,
            "plan_hash": self._plan_hash,
            "transitions": copy.deepcopy(self._transitions),
        }
        if self._block_reasons:
            payload["block_reasons"] = copy.deepcopy(self._block_reasons)
        if self._approval_decision is not None:
            payload["approval_decision"] = copy.deepcopy(self._approval_decision)
        return payload
