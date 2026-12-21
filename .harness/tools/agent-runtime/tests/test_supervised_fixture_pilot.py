#!/usr/bin/env python3
"""
Automated unit & contract test suite for Prompt 41 Phase P41-A:
Supervised Controlled Execution Pilot (`supervised_fixture_pilot.py` + closed CLI in `run_task.py`).

IMPORTANT:
- Automated positive-flow tests mock the interactive console AND spy/stub
  `FixtureWriteAdapter._execute_physical_replace_core`; they do NOT perform
  real human-approved physical writes and NEVER count as human pilot proof
  (CA-08 / CA-09 remain strictly PENDING_HUMAN_EXECUTION in Phase P41-A).
"""

from __future__ import annotations

import io
import json
import re
import subprocess
import sys
import tempfile
import threading
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from unittest import mock

AGENT_RUNTIME_DIR = Path(__file__).resolve().parents[1]
WORKSPACE_ROOT = Path(__file__).resolve().parents[4]
if str(AGENT_RUNTIME_DIR) not in sys.path:
    sys.path.insert(0, str(AGENT_RUNTIME_DIR))

from contracts import sha256_bytes  # noqa: E402
from execution_policy import (  # noqa: E402
    build_fixture_action_plan,
    load_static_execution_policy,
)
from fixture_executor import (  # noqa: E402
    FixtureConfinementGuard,
    FixtureWriteAdapter,
    _PhysicalReplaceOutcome,
)
import run_task  # noqa: E402
import supervised_fixture_pilot as sfp  # noqa: E402


CHALLENGE_RE = re.compile(r"APROVAR ([0-9A-F]{8})")


class _FakeTTYIn:
    """Controllable fake interactive stdin stream for unit tests (never real human input)."""

    def __init__(
        self,
        response_fn: Any,
        *,
        is_tty: bool = True,
    ) -> None:
        self._response_fn = response_fn
        self._is_tty = is_tty
        self.closed = False

    def isatty(self) -> bool:
        return self._is_tty

    def readline(self) -> str:
        res = self._response_fn()
        if isinstance(res, BaseException):
            raise res
        return str(res)


class _FakeTTYOut(io.StringIO):
    """Controllable fake interactive stdout stream for unit tests."""

    def __init__(self, *, is_tty: bool = True) -> None:
        super().__init__()
        self._is_tty = is_tty

    def isatty(self) -> bool:
        return self._is_tty


class _MutableClock:
    def __init__(self) -> None:
        self.utc = datetime(2026, 12, 21, 14, 0, 0, tzinfo=timezone.utc)
        self.mono = 1000.0

    def now_utc(self) -> datetime:
        return self.utc

    def now_mono(self) -> float:
        return self.mono

    def advance(self, seconds: float) -> None:
        self.utc = self.utc + timedelta(seconds=seconds)
        self.mono += seconds


def _make_valid_completed_evidence() -> Dict[str, Any]:
    before_sha = sha256_bytes(sfp.BEFORE_BYTES)
    after_sha = sha256_bytes(sfp.AFTER_BYTES)
    return {
        "schema_version": 1,
        "evidence_id": "p41-ev-0001-abcd1234",
        "pilot_id": sfp.PILOT_ID,
        "task_id": "p41-task-11223344",
        "plan_id": "p41-plan-11223344",
        "plan_hash": "a" * 64,
        "policy_digest": "b" * 64,
        "fixture_id": "p41_fix_11223344",
        "session_id": "p41-sess-112233445566",
        "approval_id": "p41-app-112233445566",
        "target_rel_path": sfp.TARGET_REL_PATH,
        "capability_id": sfp.PILOT_CAPABILITY_ID,
        "execution_environment": sfp.PILOT_EXECUTION_ENVIRONMENT,
        "authorization_scope": sfp.PILOT_AUTH_SCOPE,
        "approval_origin": sfp.PILOT_APPROVAL_ORIGIN,
        "interactive_console_verified": True,
        "operator_confirmation_recorded": True,
        "human_identity_verified": False,
        "policy_eligible": True,
        "pilot_approval_decision": "approved",
        "pilot_approval_consumed": True,
        "operational_authorized": False,
        "execution_kind": "controlled_fixture_write",
        "final_state": "completed",
        "outcome": "fixture_write_verified",
        "dispatch_count": 1,
        "effect_status": "observed",
        "fixture_created": True,
        "staging_created": True,
        "staging_cleaned": True,
        "partial_effects_detected": False,
        "verification_status": "passed",
        "recovery_status": "fixture_discarded_verified",
        "fixture_cleanup_verified": True,
        "before_sha256": before_sha,
        "expected_after_sha256": after_sha,
        "observed_after_sha256": after_sha,
        "sentinel_preserved": True,
        "manifest_unchanged_except_target": True,
        "network_isolation_verified": False,
        "filesystem_sandbox_verified": False,
        "full_host_isolation_verified": False,
        "reason_codes": ["FIXTURE_WRITE_VERIFIED_P41_SUPERVISED_PILOT"],
        "recorded_at_utc": "2026-12-21T14:00:05Z",
        "disclaimer": "Synthetic unit test evidence; operational_authorized=false; human_identity_verified=false.",
    }


class TestSupervisedFixturePilotSchema(unittest.TestCase):
    """Group 1: Offline schema and semantic cross-field invariants."""

    def test_valid_completed_evidence_passes_offline_validation(self) -> None:
        ev = _make_valid_completed_evidence()
        self.assertEqual(sfp.validate_supervised_pilot_evidence(ev), [])

    def test_rejects_non_escalation_and_isolation_violations(self) -> None:
        for field in (
            "operational_authorized",
            "human_identity_verified",
            "network_isolation_verified",
            "filesystem_sandbox_verified",
            "full_host_isolation_verified",
        ):
            ev = _make_valid_completed_evidence()
            ev[field] = True
            errs = sfp.validate_supervised_pilot_evidence(ev)
            self.assertTrue(len(errs) > 0, f"Expected violation when {field}=True")

    def test_rejects_impossible_completed_combinations(self) -> None:
        ev = _make_valid_completed_evidence()
        ev["dispatch_count"] = 0
        self.assertTrue(sfp.validate_supervised_pilot_evidence(ev))

        ev2 = _make_valid_completed_evidence()
        ev2["pilot_approval_consumed"] = False
        self.assertTrue(sfp.validate_supervised_pilot_evidence(ev2))

        ev3 = _make_valid_completed_evidence()
        ev3["observed_after_sha256"] = ev3["before_sha256"]
        self.assertTrue(sfp.validate_supervised_pilot_evidence(ev3))

        ev4 = _make_valid_completed_evidence()
        ev4["fixture_cleanup_verified"] = False
        self.assertTrue(sfp.validate_supervised_pilot_evidence(ev4))

    def test_rejects_impossible_blocked_combinations_and_abs_path_leaks(self) -> None:
        ev = _make_valid_completed_evidence()
        ev["final_state"] = "blocked"
        ev["execution_kind"] = "blocked"
        ev["outcome"] = "blocked_by_operator_denial"
        ev["authorization_scope"] = "none"
        ev["pilot_approval_decision"] = "denied"
        ev["pilot_approval_consumed"] = False
        ev["dispatch_count"] = 1  # impossible for blocked
        ev["effect_status"] = "none"
        ev["staging_created"] = False
        ev["staging_cleaned"] = False
        ev["verification_status"] = "not_run"
        self.assertTrue(sfp.validate_supervised_pilot_evidence(ev))

        ev_leak = _make_valid_completed_evidence()
        ev_leak["disclaimer"] = r"Leaked path C:\Users\someone\AppData\Local\Temp\inf_p41"
        errs = sfp.validate_supervised_pilot_evidence(ev_leak)
        self.assertTrue(any("ABSOLUTE_PATH_LEAK" in e["code"] for e in errs))


class TestClosedCLIRoute(unittest.TestCase):
    """Group 2: Closed CLI integration in run_task.py."""

    def test_cli_rejects_unknown_pilot_id_and_extra_flags(self) -> None:
        for argv in (
            ["fixture-pilot", "--pilot-id", "unknown_pilot"],
            ["fixture-pilot", "--pilot-id", sfp.PILOT_ID, "--yes"],
            ["fixture-pilot", "--pilot-id", sfp.PILOT_ID, "--force"],
            ["fixture-pilot", "--pilot-id", sfp.PILOT_ID, "--auto-approve"],
            ["fixture-pilot", "--pilot-id", sfp.PILOT_ID, "--fixture-root", "/tmp/x"],
            ["fixture-pilot", "--pilot-id", sfp.PILOT_ID, "--content", "evil"],
            ["fixture-pilot", "--pilot-id", sfp.PILOT_ID, "--stdin"],
            ["fixture-pilot", "--pilot-id", sfp.PILOT_ID, "--fixed-clock", "2026-01-01T00:00:00Z"],
        ):
            stderr_buf = io.StringIO()
            with mock.patch.object(sys, "stderr", stderr_buf):
                rc = run_task.main(argv, workspace_root=WORKSPACE_ROOT)
            self.assertNotEqual(rc, 0, f"CLI must reject argv={argv}")

    def test_cli_fixture_pilot_blocks_non_interactive_console(self) -> None:
        out_buf = io.StringIO()
        in_buf = io.StringIO("APROVAR 00000000\n")
        with mock.patch.object(sys, "stdin", in_buf), mock.patch.object(sys, "stdout", out_buf):
            rc = run_task.main(
                ["fixture-pilot", "--pilot-id", sfp.PILOT_ID],
                workspace_root=WORKSPACE_ROOT,
            )
        self.assertEqual(rc, 1)
        payload = json.loads(out_buf.getvalue())
        self.assertEqual(sfp.validate_supervised_pilot_evidence(payload), [])
        self.assertEqual(payload["final_state"], "blocked")
        self.assertEqual(payload["outcome"], "blocked_non_interactive_console")
        self.assertFalse(payload["fixture_created"])
        self.assertFalse(payload["interactive_console_verified"])
        self.assertEqual(payload["dispatch_count"], 0)

    def test_legacy_coordinate_route_remains_blocked_fail_closed(self) -> None:
        out_buf = io.StringIO()
        with mock.patch.object(sys, "stdout", out_buf):
            rc = run_task.main(
                ["coordinate", "--fixture", "valid_request"],
                workspace_root=WORKSPACE_ROOT,
            )
        self.assertNotEqual(rc, 0)
        payload = json.loads(out_buf.getvalue())
        self.assertIn(payload["status"], {"BLOCKED", "ERROR"})


class TestInteractiveConsoleBoundary(unittest.TestCase):
    """Group 3: Non-TTY, denial, invalid confirmations, KeyboardInterrupt, expiration, rollback."""

    def test_non_tty_blocks_before_fixture_creation(self) -> None:
        out = _FakeTTYOut(is_tty=False)
        inp = _FakeTTYIn(lambda: "NEGAR\n", is_tty=False)
        with mock.patch.object(sfp, "_create_disposable_pilot_fixture") as spy_create:
            ev, rc = sfp.run_supervised_fixture_pilot(
                sfp.PILOT_ID,
                workspace_root=WORKSPACE_ROOT,
                stdin=inp,
                stdout=out,
            )
        self.assertEqual(rc, 1)
        spy_create.assert_not_called()
        self.assertEqual(ev["outcome"], "blocked_non_interactive_console")
        self.assertFalse(ev["fixture_created"])
        self.assertEqual(ev["dispatch_count"], 0)

    def test_operator_denial_with_negar_blocks_and_discards_fixture(self) -> None:
        out = _FakeTTYOut(is_tty=True)
        inp = _FakeTTYIn(lambda: "NEGAR\n", is_tty=True)
        ev, rc = sfp.run_supervised_fixture_pilot(
            sfp.PILOT_ID,
            workspace_root=WORKSPACE_ROOT,
            stdin=inp,
            stdout=out,
        )
        self.assertEqual(rc, 1)
        self.assertEqual(sfp.validate_supervised_pilot_evidence(ev), [])
        self.assertEqual(ev["final_state"], "blocked")
        self.assertEqual(ev["outcome"], "blocked_by_operator_denial")
        self.assertEqual(ev["pilot_approval_decision"], "denied")
        self.assertFalse(ev["pilot_approval_consumed"])
        self.assertEqual(ev["dispatch_count"], 0)
        self.assertTrue(ev["fixture_created"])
        self.assertTrue(ev["fixture_cleanup_verified"])
        self.assertTrue(ev["sentinel_preserved"])
        self.assertIn("OPERATOR_DENIED_PILOT", ev["reason_codes"])

    def test_invalid_confirmations_and_eof_rejected_without_writes(self) -> None:
        for bad_input in ("", "\n", "yes\n", "y\n", "APROVAR\n", "APROVAR 00000000\n", "aprovar 12345678\n"):
            out = _FakeTTYOut(is_tty=True)
            inp = _FakeTTYIn(lambda val=bad_input: val, is_tty=True)
            ev, rc = sfp.run_supervised_fixture_pilot(
                sfp.PILOT_ID,
                workspace_root=WORKSPACE_ROOT,
                stdin=inp,
                stdout=out,
            )
            self.assertEqual(rc, 1, f"Failed for input={bad_input!r}")
            self.assertEqual(ev["outcome"], "blocked_by_invalid_confirmation")
            self.assertEqual(ev["pilot_approval_decision"], "invalid")
            self.assertEqual(ev["dispatch_count"], 0)
            self.assertTrue(ev["fixture_cleanup_verified"])

    def test_keyboard_interrupt_blocks_cleanly(self) -> None:
        out = _FakeTTYOut(is_tty=True)
        inp = _FakeTTYIn(lambda: KeyboardInterrupt(), is_tty=True)
        ev, rc = sfp.run_supervised_fixture_pilot(
            sfp.PILOT_ID,
            workspace_root=WORKSPACE_ROOT,
            stdin=inp,
            stdout=out,
        )
        self.assertEqual(rc, 1)
        self.assertEqual(ev["outcome"], "blocked_by_operator_denial")
        self.assertIn("OPERATOR_INTERRUPTED_PILOT", ev["reason_codes"])
        self.assertEqual(ev["dispatch_count"], 0)
        self.assertTrue(ev["fixture_cleanup_verified"])

    def test_expiration_and_clock_rollback_block_before_dispatch(self) -> None:
        # Expired
        clk = _MutableClock()
        out = _FakeTTYOut(is_tty=True)

        def _respond_after_expiry() -> str:
            m = CHALLENGE_RE.search(out.getvalue())
            assert m is not None
            clk.advance(sfp.APPROVAL_TTL_SECONDS + 1)
            return f"APROVAR {m.group(1)}\n"

        inp = _FakeTTYIn(_respond_after_expiry, is_tty=True)
        ev, rc = sfp.run_supervised_fixture_pilot(
            sfp.PILOT_ID,
            workspace_root=WORKSPACE_ROOT,
            stdin=inp,
            stdout=out,
            clock_utc=clk.now_utc,
            clock_monotonic=clk.now_mono,
        )
        self.assertEqual(rc, 1)
        self.assertEqual(ev["outcome"], "blocked_by_expiration")
        self.assertIn("P41_APPROVAL_EXPIRED", ev["reason_codes"])
        self.assertEqual(ev["dispatch_count"], 0)

        # Clock rollback
        clk2 = _MutableClock()
        out2 = _FakeTTYOut(is_tty=True)

        def _respond_with_rollback() -> str:
            m = CHALLENGE_RE.search(out2.getvalue())
            assert m is not None
            clk2.advance(-5.0)
            return f"APROVAR {m.group(1)}\n"

        inp2 = _FakeTTYIn(_respond_with_rollback, is_tty=True)
        ev2, rc2 = sfp.run_supervised_fixture_pilot(
            sfp.PILOT_ID,
            workspace_root=WORKSPACE_ROOT,
            stdin=inp2,
            stdout=out2,
            clock_utc=clk2.now_utc,
            clock_monotonic=clk2.now_mono,
        )
        self.assertEqual(rc2, 1)
        self.assertEqual(ev2["outcome"], "blocked_by_expiration")
        self.assertIn("CLOCK_ROLLBACK_DETECTED", ev2["reason_codes"])
        self.assertEqual(ev2["dispatch_count"], 0)


class TestApprovalBindingReplayAndConcurrency(unittest.TestCase):
    """Group 4: Reject foreign grants/previews, replay, and concurrent race."""

    def _provision_session_fixture(self) -> Any:
        guard = FixtureConfinementGuard(allowed_temp_parent=Path(tempfile.gettempdir()))
        policy = load_static_execution_policy()
        root_path, reg, target_ident, m_sha, s_sha = sfp._create_disposable_pilot_fixture(
            guard, "p41_fix_unit01"
        )
        clk = _MutableClock()
        plan = build_fixture_action_plan(
            plan_id="p41-plan-unit01",
            task_id="p41-task-unit01",
            fixture_id=reg.fixture_id,
            capability_id=sfp.PILOT_CAPABILITY_ID,
            target_rel_path=sfp.TARGET_REL_PATH,
            new_content=sfp.AFTER_TEXT,
            expected_before_sha256=sha256_bytes(sfp.BEFORE_BYTES),
            policy_digest=policy.policy_digest,
            preconditions=sorted(policy.required_preconditions),
            allowed_effects=[
                "replace_single_existing_regular_file",
                "create_and_remove_same_dir_temp_file",
            ],
            source_digests=[
                {"path": sfp.MANIFEST_REL_PATH, "sha256": m_sha},
                {"path": sfp.SENTINEL_REL_PATH, "sha256": s_sha},
            ],
        )
        return guard, policy, root_path, reg, target_ident, plan, clk

    def test_rejects_p38_p39_p40_forged_and_cross_session_approvals(self) -> None:
        guard, policy, root_path, reg, target_ident, plan, clk = self._provision_session_fixture()
        try:
            sess = sfp.SupervisedFixturePilotSession(
                clock_utc=clk.now_utc, clock_monotonic=clk.now_mono
            )
            other_sess = sfp.SupervisedFixturePilotSession(
                clock_utc=clk.now_utc, clock_monotonic=clk.now_mono
            )
            other_entry = other_sess._register_interactive_approval(
                pilot_id=sfp.PILOT_ID,
                plan=plan,
                policy=policy,
                reg=reg,
                target_identity=target_ident,
                issued_at_utc=clk.now_utc(),
                expires_at_utc=clk.now_utc() + timedelta(seconds=180),
                issued_mono=clk.now_mono(),
                expires_mono=clk.now_mono() + 180.0,
            )

            foreign_tokens: List[Any] = [
                {"approval_id": "p38-app-forged", "decision": "approved"},  # P38/forged dict
                "p39-grant-0001",  # P39 grant id
                "p40-grant-0001",  # P40 grant id
                None,
                other_entry,  # cross-session entry
            ]
            for tok in foreign_tokens:
                core_res, blk = sess.dispatch_with_approval(
                    tok, plan=plan, policy=policy, reg=reg, guard=guard
                )
                self.assertIsNone(core_res)
                self.assertIsNotNone(blk)
                assert blk is not None
                self.assertEqual(blk[0], "blocked_by_approval")

            # Preview dict rejected as plan
            own_entry = sess._register_interactive_approval(
                pilot_id=sfp.PILOT_ID,
                plan=plan,
                policy=policy,
                reg=reg,
                target_identity=target_ident,
                issued_at_utc=clk.now_utc(),
                expires_at_utc=clk.now_utc() + timedelta(seconds=180),
                issued_mono=clk.now_mono(),
                expires_mono=clk.now_mono() + 180.0,
            )
            core_res, blk = sess.dispatch_with_approval(
                own_entry,
                plan={"redacted_preview": True, "plan_hash": plan.plan_hash},
                policy=policy,
                reg=reg,
                guard=guard,
            )
            self.assertIsNone(core_res)
            assert blk is not None
            self.assertIn("PLAN_PREVIEW_NOT_CANONICAL_PLAN", blk[1])
            sess.close()
            other_sess.close()
        finally:
            sfp._safe_discard_own_fixture(guard, root_path, reg.root_identity)

    def test_single_use_replay_and_thread_concurrency_max_one_spy_call(self) -> None:
        guard, policy, root_path, reg, target_ident, plan, clk = self._provision_session_fixture()
        try:
            spy_calls = 0
            spy_lock = threading.Lock()
            adapter = FixtureWriteAdapter()

            def _fake_core(**kwargs: Any) -> _PhysicalReplaceOutcome:
                nonlocal spy_calls
                with spy_lock:
                    spy_calls += 1
                return _PhysicalReplaceOutcome(
                    final_state="completed",
                    outcome="fixture_write_verified",
                    dispatch_count=1,
                    effect_status="observed",
                    partial_effects=False,
                    staging_created=True,
                    staging_cleaned=True,
                    verification_status="passed",
                    recovery_status="not_needed",
                    observed_after_sha256=plan.expected_after_sha256,
                    manifest_unchanged_except_target=True,
                    effects=("target_file_replaced",),
                    reason_codes=("FIXTURE_WRITE_VERIFIED_P41_SUPERVISED_PILOT",),
                    disclaimer="Spy outcome for unit test only.",
                )

            sess = sfp.SupervisedFixturePilotSession(
                clock_utc=clk.now_utc,
                clock_monotonic=clk.now_mono,
                adapter=adapter,
            )
            entry = sess._register_interactive_approval(
                pilot_id=sfp.PILOT_ID,
                plan=plan,
                policy=policy,
                reg=reg,
                target_identity=target_ident,
                issued_at_utc=clk.now_utc(),
                expires_at_utc=clk.now_utc() + timedelta(seconds=180),
                issued_mono=clk.now_mono(),
                expires_mono=clk.now_mono() + 180.0,
            )

            results: List[Any] = []
            barrier = threading.Barrier(4)

            def _worker() -> None:
                barrier.wait()
                res = sess.dispatch_with_approval(
                    entry, plan=plan, policy=policy, reg=reg, guard=guard
                )
                results.append(res)

            with mock.patch.object(adapter, "_execute_physical_replace_core", side_effect=_fake_core):
                threads = [threading.Thread(target=_worker) for _ in range(4)]
                for t in threads:
                    t.start()
                for t in threads:
                    t.join()

                # Also verify sequential replay after race
                replay_res = sess.dispatch_with_approval(
                    entry, plan=plan, policy=policy, reg=reg, guard=guard
                )

            self.assertEqual(spy_calls, 1)
            succeeded = [r for r in results if r[0] is not None]
            blocked = [r for r in results if r[1] is not None]
            self.assertEqual(len(succeeded), 1)
            self.assertEqual(len(blocked), 3)
            for _, blk in blocked:
                self.assertEqual(blk[0], "blocked_by_approval")
                self.assertIn("P41_APPROVAL_ALREADY_CONSUMED", blk[1])
            self.assertIsNone(replay_res[0])
            assert replay_res[1] is not None
            self.assertIn("P41_APPROVAL_ALREADY_CONSUMED", replay_res[1][1])
            sess.close()
        finally:
            sfp._safe_discard_own_fixture(guard, root_path, reg.root_identity)


class TestConfinementDriftSpyPositiveAndSanitization(unittest.TestCase):
    """Groups 5, 6, 7, 8, 9: Drift, spy-only positive flow, sanitization, zero subprocess, cleanup failure."""

    def test_target_drift_after_approval_blocks_before_physical_core(self) -> None:
        out = _FakeTTYOut(is_tty=True)

        def _approve() -> str:
            m = CHALLENGE_RE.search(out.getvalue())
            assert m is not None
            return f"APROVAR {m.group(1)}\n"

        inp = _FakeTTYIn(_approve, is_tty=True)
        adapter = FixtureWriteAdapter()

        def _mutate_target(reg: Any, _entry: Any) -> None:
            (reg.root_path / sfp.TARGET_REL_PATH).write_bytes(b"mode=tampered\n")

        with mock.patch.object(adapter, "_execute_physical_replace_core") as spy_core:
            ev, rc = sfp.run_supervised_fixture_pilot(
                sfp.PILOT_ID,
                workspace_root=WORKSPACE_ROOT,
                stdin=inp,
                stdout=out,
                adapter=adapter,
                hooks={"after_approval_before_dispatch": _mutate_target},
            )
        self.assertEqual(rc, 1)
        spy_core.assert_not_called()
        self.assertEqual(ev["outcome"], "blocked_by_drift")
        self.assertIn("TARGET_DRIFT_DETECTED", ev["reason_codes"])
        self.assertEqual(ev["dispatch_count"], 0)
        self.assertTrue(ev["fixture_cleanup_verified"])

    def test_harness_config_drift_blocks_before_fixture_creation(self) -> None:
        with tempfile.TemporaryDirectory(prefix="inf_p41_cfg_test_") as td:
            ws = Path(td)
            (ws / ".harness").mkdir(parents=True)
            (ws / ".harness" / "config.yaml").write_text(
                "harness:\n  runtime_enabled: true\npermissions:\n  default_mode: read-only\n",
                encoding="utf-8",
            )
            out = _FakeTTYOut(is_tty=True)
            inp = _FakeTTYIn(lambda: "NEGAR\n", is_tty=True)
            ev, rc = sfp.run_supervised_fixture_pilot(
                sfp.PILOT_ID,
                workspace_root=ws,
                stdin=inp,
                stdout=out,
            )
        self.assertEqual(rc, 1)
        self.assertEqual(ev["outcome"], "blocked_by_policy")
        self.assertIn("HARNESS_RUNTIME_ENABLED_DRIFT", ev["reason_codes"])
        self.assertFalse(ev["fixture_created"])

    def test_spy_only_positive_flow_and_sanitization_zero_subprocess(self) -> None:
        """
        Automated positive path uses mocked TTY + spy on `_execute_physical_replace_core`
        (no real P41 human-approved write to disk) and forbids any subprocess call.
        """
        out = _FakeTTYOut(is_tty=True)
        captured_challenge: List[str] = []

        def _approve() -> str:
            preview = out.getvalue()
            m = CHALLENGE_RE.search(preview)
            assert m is not None
            captured_challenge.append(m.group(1))
            return f"APROVAR {m.group(1)}\n"

        inp = _FakeTTYIn(_approve, is_tty=True)
        adapter = FixtureWriteAdapter()

        def _spy_core(**kwargs: Any) -> _PhysicalReplaceOutcome:
            plan = kwargs["plan"]
            return _PhysicalReplaceOutcome(
                final_state="completed",
                outcome="fixture_write_verified",
                dispatch_count=1,
                effect_status="observed",
                partial_effects=False,
                staging_created=True,
                staging_cleaned=True,
                verification_status="passed",
                recovery_status="not_needed",
                observed_after_sha256=plan.expected_after_sha256,
                manifest_unchanged_except_target=True,
                effects=("staging_file_created", "target_file_replaced", "manifest_verified_unchanged_except_target"),
                reason_codes=("FIXTURE_WRITE_VERIFIED_P41_SUPERVISED_PILOT",),
                disclaimer=(
                    "P41 supervised fixture pilot write verified in disposable synthetic fixture "
                    "and discarded; operational_authorized=false; human_identity_verified=false; "
                    "global runtime remains disabled."
                ),
            )

        with (
            mock.patch.object(adapter, "_execute_physical_replace_core", side_effect=_spy_core) as spy_core,
            mock.patch.object(subprocess, "run", side_effect=AssertionError("subprocess.run forbidden")),
            mock.patch.object(subprocess, "Popen", side_effect=AssertionError("subprocess.Popen forbidden")),
        ):
            ev, rc = sfp.run_supervised_fixture_pilot(
                sfp.PILOT_ID,
                workspace_root=WORKSPACE_ROOT,
                stdin=inp,
                stdout=out,
                adapter=adapter,
            )

        self.assertEqual(rc, 0)
        self.assertEqual(spy_core.call_count, 1)
        self.assertEqual(sfp.validate_supervised_pilot_evidence(ev), [])
        self.assertEqual(ev["final_state"], "completed")
        self.assertEqual(ev["outcome"], "fixture_write_verified")
        self.assertEqual(ev["dispatch_count"], 1)
        self.assertFalse(ev["operational_authorized"])
        self.assertFalse(ev["human_identity_verified"])
        self.assertTrue(ev["fixture_cleanup_verified"])
        self.assertTrue(ev["sentinel_preserved"])
        self.assertTrue(ev["manifest_unchanged_except_target"])

        # Preview checks
        preview = out.getvalue()
        self.assertIn(sfp.PILOT_ID, preview)
        self.assertIn(sfp.TARGET_REL_PATH, preview)
        self.assertIn("runtime_enabled=false", preview)
        self.assertIn("command.execute", preview)
        self.assertIn(ev["plan_hash"], preview)
        self.assertIn(ev["policy_digest"], preview)

        # Sanitization checks: challenge & absolute paths NEVER appear in JSON evidence
        ev_json = json.dumps(ev)
        self.assertEqual(len(captured_challenge), 1)
        self.assertNotIn(captured_challenge[0], ev_json)
        self.assertNotIn("APROVAR", ev_json)
        self.assertIsNone(sfp.ABS_PATH_LEAK_RE.search(ev_json))

    def test_unverified_cleanup_downgrades_completed_to_failed(self) -> None:
        out = _FakeTTYOut(is_tty=True)

        def _approve() -> str:
            m = CHALLENGE_RE.search(out.getvalue())
            assert m is not None
            return f"APROVAR {m.group(1)}\n"

        inp = _FakeTTYIn(_approve, is_tty=True)
        adapter = FixtureWriteAdapter()

        def _spy_core(**kwargs: Any) -> _PhysicalReplaceOutcome:
            plan = kwargs["plan"]
            return _PhysicalReplaceOutcome(
                final_state="completed",
                outcome="fixture_write_verified",
                dispatch_count=1,
                effect_status="observed",
                partial_effects=False,
                staging_created=True,
                staging_cleaned=True,
                verification_status="passed",
                recovery_status="not_needed",
                observed_after_sha256=plan.expected_after_sha256,
                manifest_unchanged_except_target=True,
                effects=("target_file_replaced",),
                reason_codes=("FIXTURE_WRITE_VERIFIED_P41_SUPERVISED_PILOT",),
                disclaimer="Spy outcome.",
            )

        real_discard = sfp._safe_discard_own_fixture
        created_roots: List[Path] = []

        def _fake_discard_fail(guard: Any, root_path: Any, root_identity: Any) -> bool:
            if root_path is not None:
                created_roots.append(root_path)
            return False

        try:
            with (
                mock.patch.object(adapter, "_execute_physical_replace_core", side_effect=_spy_core),
                mock.patch.object(sfp, "_safe_discard_own_fixture", side_effect=_fake_discard_fail),
            ):
                ev, rc = sfp.run_supervised_fixture_pilot(
                    sfp.PILOT_ID,
                    workspace_root=WORKSPACE_ROOT,
                    stdin=inp,
                    stdout=out,
                    adapter=adapter,
                )
        finally:
            guard = FixtureConfinementGuard(allowed_temp_parent=Path(tempfile.gettempdir()))
            for p in created_roots:
                real_discard(guard, p, None)

        self.assertEqual(rc, 1)
        self.assertEqual(sfp.validate_supervised_pilot_evidence(ev), [])
        self.assertEqual(ev["final_state"], "failed")
        self.assertEqual(ev["outcome"], "failed_cleanup_unverified")
        self.assertFalse(ev["fixture_cleanup_verified"])
        self.assertEqual(ev["recovery_status"], "manual_inspection_required")
        self.assertIn("FIXTURE_CLEANUP_UNVERIFIED", ev["reason_codes"])

    def test_module_has_zero_subprocess_p40_or_network_imports(self) -> None:
        src = (AGENT_RUNTIME_DIR / "supervised_fixture_pilot.py").read_text(encoding="utf-8")
        for forbidden in ("import subprocess", "from subprocess", "fixture_test_runner", "urllib", "socket", "http.client"):
            self.assertNotIn(forbidden, src)


class TestP411NegativePostconditionVerification(unittest.TestCase):
    """P41.1: Independent read-only negative postcondition verification before cleanup."""

    def test_p411_negar_verifies_target_manifest_order_before_cleanup(self) -> None:
        """Automated console mock (NOT human approval) + real disposable fixture + order proof."""
        out = _FakeTTYOut(is_tty=True)
        inp = _FakeTTYIn(lambda: "NEGAR\n", is_tty=True)
        adapter = FixtureWriteAdapter()
        call_order: List[str] = []

        real_verify = sfp._verify_negative_postcondition_read_only
        real_discard = sfp._safe_discard_own_fixture

        def _wrap_verify(*args: Any, **kwargs: Any) -> Any:
            call_order.append("verify_negative")
            return real_verify(*args, **kwargs)

        def _wrap_discard(*args: Any, **kwargs: Any) -> bool:
            call_order.append("discard_fixture")
            return real_discard(*args, **kwargs)

        with (
            mock.patch.object(adapter, "_execute_physical_replace_core") as spy_core,
            mock.patch.object(sfp, "_verify_negative_postcondition_read_only", side_effect=_wrap_verify),
            mock.patch.object(sfp, "_safe_discard_own_fixture", side_effect=_wrap_discard),
        ):
            ev, rc = sfp.run_supervised_fixture_pilot(
                sfp.PILOT_ID,
                workspace_root=WORKSPACE_ROOT,
                stdin=inp,
                stdout=out,
                adapter=adapter,
            )

        self.assertEqual(rc, 1)
        spy_core.assert_not_called()
        self.assertEqual(call_order, ["verify_negative", "discard_fixture"])
        self.assertEqual(sfp.validate_supervised_pilot_evidence(ev), [])
        self.assertEqual(ev["final_state"], "blocked")
        self.assertEqual(ev["execution_kind"], "blocked")
        self.assertEqual(ev["outcome"], "blocked_by_operator_denial")
        self.assertEqual(ev["pilot_approval_decision"], "denied")
        self.assertEqual(ev["verification_status"], "unchanged_verified")
        self.assertEqual(ev["before_sha256"], sha256_bytes(sfp.BEFORE_BYTES))
        self.assertEqual(ev["observed_after_sha256"], ev["before_sha256"])
        self.assertNotEqual(ev["observed_after_sha256"], ev["expected_after_sha256"])
        self.assertTrue(ev["manifest_unchanged_except_target"])
        self.assertTrue(ev["sentinel_preserved"])
        self.assertEqual(ev["dispatch_count"], 0)
        self.assertFalse(ev["staging_created"])
        self.assertFalse(ev["pilot_approval_consumed"])
        self.assertFalse(ev["operator_confirmation_recorded"])
        self.assertFalse(ev["operational_authorized"])
        self.assertFalse(ev["human_identity_verified"])
        self.assertTrue(ev["fixture_created"])
        self.assertTrue(ev["fixture_cleanup_verified"])
        self.assertEqual(ev["recovery_status"], "fixture_discarded_verified")

    def test_p411_expiration_verifies_target_manifest_before_cleanup(self) -> None:
        clk = _MutableClock()
        out = _FakeTTYOut(is_tty=True)
        adapter = FixtureWriteAdapter()
        call_order: List[str] = []

        def _respond_late() -> str:
            m = CHALLENGE_RE.search(out.getvalue())
            assert m is not None
            clk.advance(sfp.APPROVAL_TTL_SECONDS + 1)
            return f"APROVAR {m.group(1)}\n"

        inp = _FakeTTYIn(_respond_late, is_tty=True)
        real_verify = sfp._verify_negative_postcondition_read_only
        real_discard = sfp._safe_discard_own_fixture

        def _wrap_verify(*args: Any, **kwargs: Any) -> Any:
            call_order.append("verify_negative")
            return real_verify(*args, **kwargs)

        def _wrap_discard(*args: Any, **kwargs: Any) -> bool:
            call_order.append("discard_fixture")
            return real_discard(*args, **kwargs)

        with (
            mock.patch.object(adapter, "_execute_physical_replace_core") as spy_core,
            mock.patch.object(sfp, "_verify_negative_postcondition_read_only", side_effect=_wrap_verify),
            mock.patch.object(sfp, "_safe_discard_own_fixture", side_effect=_wrap_discard),
        ):
            ev, rc = sfp.run_supervised_fixture_pilot(
                sfp.PILOT_ID,
                workspace_root=WORKSPACE_ROOT,
                stdin=inp,
                stdout=out,
                clock_utc=clk.now_utc,
                clock_monotonic=clk.now_mono,
                adapter=adapter,
            )

        self.assertEqual(rc, 1)
        spy_core.assert_not_called()
        self.assertEqual(call_order, ["verify_negative", "discard_fixture"])
        self.assertEqual(sfp.validate_supervised_pilot_evidence(ev), [])
        self.assertEqual(ev["final_state"], "blocked")
        self.assertEqual(ev["outcome"], "blocked_by_expiration")
        self.assertEqual(ev["pilot_approval_decision"], "expired")
        self.assertEqual(ev["verification_status"], "unchanged_verified")
        self.assertEqual(ev["observed_after_sha256"], ev["before_sha256"])
        self.assertTrue(ev["manifest_unchanged_except_target"])
        self.assertTrue(ev["sentinel_preserved"])
        self.assertEqual(ev["dispatch_count"], 0)
        self.assertTrue(ev["fixture_cleanup_verified"])

    def test_p411_invalid_input_eof_and_interrupt_verify_negative_postcondition(self) -> None:
        for resp in ("", "yes\n", KeyboardInterrupt()):
            out = _FakeTTYOut(is_tty=True)
            inp = _FakeTTYIn(lambda r=resp: r, is_tty=True)
            ev, rc = sfp.run_supervised_fixture_pilot(
                sfp.PILOT_ID,
                workspace_root=WORKSPACE_ROOT,
                stdin=inp,
                stdout=out,
            )
            self.assertEqual(rc, 1)
            self.assertEqual(sfp.validate_supervised_pilot_evidence(ev), [])
            self.assertEqual(ev["final_state"], "blocked")
            self.assertEqual(ev["verification_status"], "unchanged_verified")
            self.assertEqual(ev["observed_after_sha256"], ev["before_sha256"])
            self.assertTrue(ev["manifest_unchanged_except_target"])
            self.assertTrue(ev["sentinel_preserved"])
            self.assertEqual(ev["dispatch_count"], 0)
            self.assertTrue(ev["fixture_cleanup_verified"])

    def test_p411_pre_setup_block_never_creates_fixture_or_runs_negative_verify(self) -> None:
        out = _FakeTTYOut(is_tty=False)
        inp = _FakeTTYIn(lambda: "NEGAR\n", is_tty=False)
        with (
            mock.patch.object(sfp, "_create_disposable_pilot_fixture") as spy_create,
            mock.patch.object(sfp, "_verify_negative_postcondition_read_only") as spy_verify,
        ):
            ev, rc = sfp.run_supervised_fixture_pilot(
                sfp.PILOT_ID,
                workspace_root=WORKSPACE_ROOT,
                stdin=inp,
                stdout=out,
            )
        self.assertEqual(rc, 1)
        spy_create.assert_not_called()
        spy_verify.assert_not_called()
        self.assertEqual(sfp.validate_supervised_pilot_evidence(ev), [])
        self.assertFalse(ev["fixture_created"])
        self.assertEqual(ev["verification_status"], "not_run")
        self.assertIsNone(ev["observed_after_sha256"])
        self.assertFalse(ev["manifest_unchanged_except_target"])
        self.assertFalse(ev["sentinel_preserved"])

    def test_p411_target_bytes_and_identity_drift_fail_closed_without_overwrite_or_blind_discard(self) -> None:
        # Sub-case A: target bytes modified externally before negative verification
        # Sub-case B: target replaced with a new file having IDENTICAL bytes (different inode/identity)
        for mode in ("bytes_drift", "identity_swap_same_bytes"):
            out = _FakeTTYOut(is_tty=True)
            inp = _FakeTTYIn(lambda: "NEGAR\n", is_tty=True)
            captured_roots: List[Path] = []

            def _inject_drift(reg: Any, m: str = mode) -> None:
                captured_roots.append(reg.root_path)
                target = reg.root_path / sfp.TARGET_REL_PATH
                if m == "bytes_drift":
                    target.write_bytes(b"mode=external_drift\n")
                else:
                    # Delete and recreate with identical bytes to change physical identity (inode)
                    alt = reg.root_path / "data" / "swap_tmp.txt"
                    alt.write_bytes(sfp.BEFORE_BYTES)
                    alt.replace(target)

            try:
                ev, rc = sfp.run_supervised_fixture_pilot(
                    sfp.PILOT_ID,
                    workspace_root=WORKSPACE_ROOT,
                    stdin=inp,
                    stdout=out,
                    hooks={"before_negative_postcondition_verify": _inject_drift},
                )
                self.assertEqual(rc, 1, f"Failed for mode={mode}")
                self.assertEqual(sfp.validate_supervised_pilot_evidence(ev), [])
                self.assertEqual(ev["final_state"], "failed")
                self.assertEqual(ev["execution_kind"], "blocked")
                self.assertEqual(ev["outcome"], "failed_post_verification")
                self.assertEqual(ev["verification_status"], "failed")
                self.assertEqual(ev["dispatch_count"], 0)
                self.assertFalse(ev["staging_created"])
                self.assertFalse(ev["pilot_approval_consumed"])
                self.assertFalse(ev["manifest_unchanged_except_target"])
                self.assertFalse(ev["fixture_cleanup_verified"])
                self.assertEqual(ev["recovery_status"], "manual_inspection_required")
                self.assertIn("OPERATOR_DENIED_PILOT", ev["reason_codes"])
                self.assertIn("P41_NEGATIVE_POSTCONDITION_MISMATCH", ev["reason_codes"])
                # Confirm fixture preserved for manual inspection and target not overwritten
                self.assertEqual(len(captured_roots), 1)
                self.assertTrue(captured_roots[0].exists())
                if mode == "bytes_drift":
                    self.assertEqual(
                        (captured_roots[0] / sfp.TARGET_REL_PATH).read_bytes(),
                        b"mode=external_drift\n",
                    )
                    self.assertEqual(ev["observed_after_sha256"], sha256_bytes(b"mode=external_drift\n"))
            finally:
                guard = FixtureConfinementGuard(allowed_temp_parent=Path(tempfile.gettempdir()))
                for p in captured_roots:
                    sfp._safe_discard_own_fixture(guard, p, None)

    def test_p411_non_target_drift_sentinel_or_extra_file_fails_manifest_even_when_target_unchanged(self) -> None:
        for mode in ("sentinel_mutated", "extra_file_created"):
            out = _FakeTTYOut(is_tty=True)
            inp = _FakeTTYIn(lambda: "NEGAR\n", is_tty=True)
            captured_roots: List[Path] = []

            def _inject_non_target(reg: Any, m: str = mode) -> None:
                captured_roots.append(reg.root_path)
                if m == "sentinel_mutated":
                    (reg.root_path / sfp.SENTINEL_REL_PATH).write_bytes(b"sentinel=tampered\n")
                else:
                    (reg.root_path / "extra.txt").write_bytes(b"unexpected\n")

            try:
                ev, rc = sfp.run_supervised_fixture_pilot(
                    sfp.PILOT_ID,
                    workspace_root=WORKSPACE_ROOT,
                    stdin=inp,
                    stdout=out,
                    hooks={"before_negative_postcondition_verify": _inject_non_target},
                )
                self.assertEqual(rc, 1, f"Failed for mode={mode}")
                self.assertEqual(sfp.validate_supervised_pilot_evidence(ev), [])
                self.assertEqual(ev["final_state"], "failed")
                self.assertEqual(ev["execution_kind"], "blocked")
                self.assertEqual(ev["outcome"], "failed_post_verification")
                self.assertEqual(ev["verification_status"], "failed")
                self.assertEqual(ev["observed_after_sha256"], ev["before_sha256"])
                self.assertFalse(ev["manifest_unchanged_except_target"])
                if mode == "sentinel_mutated":
                    self.assertFalse(ev["sentinel_preserved"])
                self.assertEqual(ev["dispatch_count"], 0)
                self.assertFalse(ev["fixture_cleanup_verified"])
                self.assertEqual(ev["recovery_status"], "manual_inspection_required")
                self.assertIn("P41_NEGATIVE_POSTCONDITION_MISMATCH", ev["reason_codes"])
            finally:
                guard = FixtureConfinementGuard(allowed_temp_parent=Path(tempfile.gettempdir()))
                for p in captured_roots:
                    sfp._safe_discard_own_fixture(guard, p, None)

    def test_p411_guard_oserror_during_negative_verify_emits_failed_unknown_effect(self) -> None:
        out = _FakeTTYOut(is_tty=True)
        inp = _FakeTTYIn(lambda: "NEGAR\n", is_tty=True)
        captured_roots: List[Path] = []
        active_patch: List[Any] = []

        def _arm_oserror(reg: Any) -> None:
            captured_roots.append(reg.root_path)
            p = mock.patch.object(
                FixtureConfinementGuard,
                "read_confined_file",
                side_effect=OSError("simulated read error"),
            )
            p.start()
            active_patch.append(p)

        try:
            ev, rc = sfp.run_supervised_fixture_pilot(
                sfp.PILOT_ID,
                workspace_root=WORKSPACE_ROOT,
                stdin=inp,
                stdout=out,
                hooks={"before_negative_postcondition_verify": _arm_oserror},
            )
            self.assertEqual(rc, 1)
            self.assertEqual(sfp.validate_supervised_pilot_evidence(ev), [])
            self.assertEqual(ev["final_state"], "failed")
            self.assertEqual(ev["execution_kind"], "blocked")
            self.assertEqual(ev["outcome"], "failed_unknown_effect")
            self.assertEqual(ev["verification_status"], "inconclusive")
            self.assertEqual(ev["effect_status"], "unknown")
            self.assertIsNone(ev["observed_after_sha256"])
            self.assertFalse(ev["sentinel_preserved"])
            self.assertFalse(ev["manifest_unchanged_except_target"])
            self.assertEqual(ev["dispatch_count"], 0)
            self.assertFalse(ev["staging_created"])
            self.assertFalse(ev["fixture_cleanup_verified"])
            self.assertEqual(ev["recovery_status"], "manual_inspection_required")
            self.assertIn("P41_NEGATIVE_POSTCONDITION_UNVERIFIED", ev["reason_codes"])
        finally:
            for p in active_patch:
                p.stop()
            guard = FixtureConfinementGuard(allowed_temp_parent=Path(tempfile.gettempdir()))
            for r in captured_roots:
                sfp._safe_discard_own_fixture(guard, r, None)

    def test_p411_negative_cleanup_failure_downgrades_to_failed_cleanup_unverified(self) -> None:
        out = _FakeTTYOut(is_tty=True)
        inp = _FakeTTYIn(lambda: "NEGAR\n", is_tty=True)
        real_discard = sfp._safe_discard_own_fixture
        created_roots: List[Path] = []

        def _fake_discard_fail(guard: Any, root_path: Any, root_identity: Any) -> bool:
            if root_path is not None:
                created_roots.append(root_path)
            return False

        try:
            with mock.patch.object(sfp, "_safe_discard_own_fixture", side_effect=_fake_discard_fail):
                ev, rc = sfp.run_supervised_fixture_pilot(
                    sfp.PILOT_ID,
                    workspace_root=WORKSPACE_ROOT,
                    stdin=inp,
                    stdout=out,
                )
        finally:
            guard = FixtureConfinementGuard(allowed_temp_parent=Path(tempfile.gettempdir()))
            for p in created_roots:
                real_discard(guard, p, None)

        self.assertEqual(rc, 1)
        self.assertEqual(sfp.validate_supervised_pilot_evidence(ev), [])
        self.assertEqual(ev["final_state"], "failed")
        self.assertEqual(ev["execution_kind"], "blocked")
        self.assertEqual(ev["outcome"], "failed_cleanup_unverified")
        self.assertEqual(ev["verification_status"], "unchanged_verified")
        self.assertEqual(ev["observed_after_sha256"], ev["before_sha256"])
        self.assertTrue(ev["manifest_unchanged_except_target"])
        self.assertTrue(ev["sentinel_preserved"])
        self.assertEqual(ev["dispatch_count"], 0)
        self.assertFalse(ev["fixture_cleanup_verified"])
        self.assertEqual(ev["recovery_status"], "manual_inspection_required")
        self.assertIn("FIXTURE_CLEANUP_UNVERIFIED", ev["reason_codes"])

    def test_p411_schema_and_semantics_reject_forged_negative_unchanged_combinations(self) -> None:
        base_neg = _make_valid_completed_evidence()
        base_neg.update(
            {
                "approval_id": None,
                "authorization_scope": "none",
                "operator_confirmation_recorded": False,
                "pilot_approval_decision": "denied",
                "pilot_approval_consumed": False,
                "execution_kind": "blocked",
                "final_state": "blocked",
                "outcome": "blocked_by_operator_denial",
                "dispatch_count": 0,
                "effect_status": "none",
                "staging_created": False,
                "staging_cleaned": False,
                "verification_status": "unchanged_verified",
                "observed_after_sha256": base_neg["before_sha256"],
                "sentinel_preserved": True,
                "manifest_unchanged_except_target": True,
                "reason_codes": ["OPERATOR_DENIED_PILOT"],
            }
        )
        self.assertEqual(sfp.validate_supervised_pilot_evidence(base_neg), [])

        bad_mutations = [
            {"verification_status": "not_run"},
            {"observed_after_sha256": None},
            {"observed_after_sha256": base_neg["expected_after_sha256"]},
            {"manifest_unchanged_except_target": False},
            {"sentinel_preserved": False},
            {"fixture_created": False},
            {"dispatch_count": 1},
            {"pilot_approval_consumed": True},
            {"operational_authorized": True},
            {"fixture_cleanup_verified": False},
        ]
        for mut in bad_mutations:
            cand = dict(base_neg)
            cand.update(mut)
            self.assertTrue(
                len(sfp.validate_supervised_pilot_evidence(cand)) > 0,
                f"Expected schema/semantic rejection for mutation={mut}",
            )


if __name__ == "__main__":
    unittest.main()
