#!/usr/bin/env python3
"""
INF Harness — Controlled Tool & Test Execution Suite: Phase P40-A Proofs
(v0.6.0 / Prompt 40).

Executes real Windows Win32 Job Object containment proofs over fixed synthetic
scripts inside disposable temporary directories outside the Harness and corporate
repositories:
1. `probe_exit` — suspended creation, job assignment before resume, env isolation,
   normal exit, ActiveProcesses == 0, manifest preserved.
2. `probe_timeout_tree` — root spawns 1 logical child (sleep <= 20s), monotonic
   timeout (2s) kills entire job tree, ActiveProcesses == 0 verified.
3. `probe_parent_exits_first` — root spawns 1 logical child and exits immediately;
   supervision detects residual descendant, terminates job, ActiveProcesses == 0.
4. `probe_output_boundary` — exact combined stdout+stderr cap (e.g. 256 bytes) passes.
5. `probe_output_overflow` — simultaneous stdout+stderr exceeding cap triggers
   immediate TerminateJobObject, bounded capture, no deadlock.
6. Failure injection — AssignProcessToJobObject / ResumeThread failure kills
   suspended process cleanly, zero child code execution.
"""

from __future__ import annotations

import copy
from datetime import datetime, timedelta, timezone
import json
import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path

RUNTIME_DIR = Path(__file__).resolve().parents[1]
if str(RUNTIME_DIR) not in sys.path:
    sys.path.insert(0, str(RUNTIME_DIR))

from contracts import sha256_bytes
from fixture_executor import FixtureConfinementGuard, RegisteredPhysicalFixture
from fixture_test_runner import (
    JOB_OBJECT_LIMIT_ACTIVE_PROCESS,
    JOB_OBJECT_LIMIT_BREAKAWAY_OK,
    JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE,
    JOB_OBJECT_LIMIT_SILENT_BREAKAWAY_OK,
    MAX_ACTIVE_JOB_PROCESSES,
    P40_TEST_EVIDENCE_SCHEMA_PATH,
    P40_TEST_PLAN_SCHEMA_PATH,
    FixtureProcessTestSession,
    FixtureTestRunner,
    ProcessContainmentError,
    get_compiled_p40_lab_policy,
    load_p40_schema,
    parse_untrusted_test_proposal,
    pin_venv_python_executable,
    run_phase_a_probe,
    validate_fixture_test_evidence,
    validate_fixture_test_plan,
)


_PROBE_EXIT_CODE = (
    "import os, sys\n"
    "leaked = os.environ.get('INF_P40_SECRET_ENV_SENTINEL', 'NOT_INHERITED')\n"
    "sys.stdout.write('PROBE_EXIT_OK:' + leaked + '\\n')\n"
    "sys.stdout.flush()\n"
)

_CHILD_SLEEPER_CODE = (
    "import sys, time\n"
    "sys.stdout.write('CHILD_READY\\n')\n"
    "sys.stdout.flush()\n"
    "time.sleep(20)\n"
)

_PROBE_TIMEOUT_TREE_CODE = (
    "import subprocess, sys, time\n"
    "child_script = sys.argv[1]\n"
    "p = subprocess.Popen([sys.executable, '-I', '-S', '-B', '-u', child_script], shell=False)\n"
    "sys.stdout.write('PARENT_SPAWNED_CHILD\\n')\n"
    "sys.stdout.flush()\n"
    "p.wait()\n"
)

_PROBE_PARENT_EXITS_FIRST_CODE = (
    "import subprocess, sys, time\n"
    "child_script = sys.argv[1]\n"
    "subprocess.Popen([sys.executable, '-I', '-S', '-B', '-u', child_script], shell=False)\n"
    "time.sleep(0.2)\n"
    "sys.stdout.write('PARENT_EXITING_NOW\\n')\n"
    "sys.stdout.flush()\n"
)

_PROBE_OUTPUT_BOUNDARY_CODE = (
    "import sys\n"
    "sys.stdout.buffer.write(b'A' * 128)\n"
    "sys.stdout.buffer.flush()\n"
    "sys.stderr.buffer.write(b'B' * 128)\n"
    "sys.stderr.buffer.flush()\n"
)

_PROBE_OUTPUT_OVERFLOW_CODE = (
    "import sys\n"
    "for _ in range(64):\n"
    "    sys.stdout.buffer.write(b'X' * 512)\n"
    "    sys.stdout.buffer.flush()\n"
    "    sys.stderr.buffer.write(b'Y' * 512)\n"
    "    sys.stderr.buffer.flush()\n"
)


class TestPhaseAProcessContainment(unittest.TestCase):
    """Real Windows Win32 Job Object containment proofs (Phase P40-A Gate)."""

    def setUp(self) -> None:
        self._tmp_ctx = tempfile.TemporaryDirectory(prefix="inf_p40a_")
        self.temp_parent = Path(self._tmp_ctx.name).resolve()
        self.guard = FixtureConfinementGuard(allowed_temp_parent=self.temp_parent)

    def tearDown(self) -> None:
        self._tmp_ctx.cleanup()

    def _make_probe_fixture(self, name: str, files: dict[str, str]) -> tuple[RegisteredPhysicalFixture, Path]:
        fx_root = self.temp_parent / name
        fx_root.mkdir()
        priv_tmp = self.temp_parent / f"{name}_tmp"
        priv_tmp.mkdir()
        for rel, content in files.items():
            p = fx_root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(content.encode("utf-8"))
        resolved_root, root_ident = self.guard.validate_fixture_root(fx_root)
        manifest = self.guard.snapshot_manifest(resolved_root, root_ident)
        reg = RegisteredPhysicalFixture(
            fixture_id=name,
            root_path=resolved_root,
            root_identity=root_ident,
            allowed_targets=frozenset(files.keys()),
            source_rel_paths=frozenset(),
            baseline_manifest=manifest,
        )
        return reg, priv_tmp

    def test_a1_probe_exit_job_verified_and_env_isolated(self) -> None:
        reg, priv_tmp = self._make_probe_fixture("fx_exit", {"probe.py": _PROBE_EXIT_CODE})
        expected_sha = sha256_bytes(_PROBE_EXIT_CODE.encode("utf-8"))

        # Inject a synthetic env var in parent to verify child does NOT inherit it
        os.environ["INF_P40_SECRET_ENV_SENTINEL"] = "DO_NOT_LEAK_TO_CHILD"
        try:
            res = run_phase_a_probe(
                probe_id="probe_exit",
                guard=self.guard,
                fixture=reg,
                script_rel_path="probe.py",
                script_expected_sha256=expected_sha,
                private_temp_dir=priv_tmp,
                timeout_seconds=5,
                max_output_bytes=1024,
            )
        finally:
            os.environ.pop("INF_P40_SECRET_ENV_SENTINEL", None)

        self.assertEqual(res.status, "completed")
        self.assertEqual(res.exit_code, 0)
        self.assertTrue(res.process_created_suspended)
        self.assertTrue(res.job_assigned_verified)
        self.assertTrue(res.process_resumed)
        self.assertTrue(res.tree_termination_verified)
        self.assertTrue(res.cleanup_completed)
        self.assertEqual(res.final_active_processes, 0)
        self.assertGreaterEqual(res.total_processes_observed, 1)
        self.assertEqual(res.job_active_limit_verified, MAX_ACTIVE_JOB_PROCESSES)
        self.assertTrue(bool(res.job_limit_flags_verified & JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE))
        self.assertTrue(bool(res.job_limit_flags_verified & JOB_OBJECT_LIMIT_ACTIVE_PROCESS))
        self.assertEqual(
            res.job_limit_flags_verified & (JOB_OBJECT_LIMIT_BREAKAWAY_OK | JOB_OBJECT_LIMIT_SILENT_BREAKAWAY_OK),
            0,
        )
        self.assertIn(b"PROBE_EXIT_OK:NOT_INHERITED", res.captured_stdout)
        self.assertNotIn(b"DO_NOT_LEAK_TO_CHILD", res.captured_stdout)
        self.assertFalse(res.network_isolation_verified)
        self.assertFalse(res.filesystem_sandbox_verified)

    def test_a2_probe_timeout_kills_parent_and_child_tree(self) -> None:
        reg, priv_tmp = self._make_probe_fixture(
            "fx_timeout",
            {"probe.py": _PROBE_TIMEOUT_TREE_CODE, "child.py": _CHILD_SLEEPER_CODE},
        )
        expected_sha = sha256_bytes(_PROBE_TIMEOUT_TREE_CODE.encode("utf-8"))
        child_abs = str(reg.root_path / "child.py")

        res = run_phase_a_probe(
            probe_id="probe_timeout_tree",
            guard=self.guard,
            fixture=reg,
            script_rel_path="probe.py",
            script_expected_sha256=expected_sha,
            private_temp_dir=priv_tmp,
            timeout_seconds=2,
            max_output_bytes=4096,
            extra_args=[child_abs],
        )
        self.assertEqual(res.status, "timeout")
        self.assertTrue(res.termination_requested)
        self.assertTrue(res.tree_termination_verified)
        self.assertTrue(res.cleanup_completed)
        self.assertEqual(res.final_active_processes, 0)
        # Prove descendant actually existed in job before timeout
        self.assertGreaterEqual(res.total_processes_observed, 2)
        self.assertGreaterEqual(res.max_active_processes_observed, 2)
        self.assertIn(b"CHILD_READY", res.captured_stdout)
        # Terminated well before child's 20s sleep
        self.assertLess(res.duration_seconds, 8.0)

    def test_a3_probe_parent_exits_first_terminates_residual_child(self) -> None:
        reg, priv_tmp = self._make_probe_fixture(
            "fx_orphan",
            {"probe.py": _PROBE_PARENT_EXITS_FIRST_CODE, "child.py": _CHILD_SLEEPER_CODE},
        )
        expected_sha = sha256_bytes(_PROBE_PARENT_EXITS_FIRST_CODE.encode("utf-8"))
        child_abs = str(reg.root_path / "child.py")

        res = run_phase_a_probe(
            probe_id="probe_parent_exits_first",
            guard=self.guard,
            fixture=reg,
            script_rel_path="probe.py",
            script_expected_sha256=expected_sha,
            private_temp_dir=priv_tmp,
            timeout_seconds=5,
            max_output_bytes=4096,
            extra_args=[child_abs],
        )
        self.assertEqual(res.status, "residual_child_terminated")
        self.assertIn("RESIDUAL_DESCENDANT_AFTER_ROOT_EXIT", res.reason_codes)
        self.assertTrue(res.termination_requested)
        self.assertTrue(res.tree_termination_verified)
        self.assertEqual(res.final_active_processes, 0)
        self.assertGreaterEqual(res.total_processes_observed, 2)
        self.assertLess(res.duration_seconds, 8.0)

    def test_a4_probe_output_boundary_exact_cap_succeeds(self) -> None:
        reg, priv_tmp = self._make_probe_fixture("fx_bound", {"probe.py": _PROBE_OUTPUT_BOUNDARY_CODE})
        expected_sha = sha256_bytes(_PROBE_OUTPUT_BOUNDARY_CODE.encode("utf-8"))

        res = run_phase_a_probe(
            probe_id="probe_output_boundary",
            guard=self.guard,
            fixture=reg,
            script_rel_path="probe.py",
            script_expected_sha256=expected_sha,
            private_temp_dir=priv_tmp,
            timeout_seconds=5,
            max_output_bytes=256,
        )
        self.assertEqual(res.status, "completed")
        self.assertEqual(res.exit_code, 0)
        self.assertFalse(res.output_overflow)
        self.assertEqual(res.stdout_bytes_observed, 128)
        self.assertEqual(res.stderr_bytes_observed, 128)
        self.assertEqual(res.combined_bytes_captured, 256)
        self.assertEqual(res.final_active_processes, 0)

    def test_a5_probe_output_overflow_terminates_without_deadlock(self) -> None:
        reg, priv_tmp = self._make_probe_fixture("fx_over", {"probe.py": _PROBE_OUTPUT_OVERFLOW_CODE})
        expected_sha = sha256_bytes(_PROBE_OUTPUT_OVERFLOW_CODE.encode("utf-8"))

        res = run_phase_a_probe(
            probe_id="probe_output_overflow",
            guard=self.guard,
            fixture=reg,
            script_rel_path="probe.py",
            script_expected_sha256=expected_sha,
            private_temp_dir=priv_tmp,
            timeout_seconds=5,
            max_output_bytes=1024,
        )
        self.assertEqual(res.status, "output_overflow")
        self.assertTrue(res.output_overflow)
        self.assertTrue(res.termination_requested)
        self.assertTrue(res.tree_termination_verified)
        self.assertLessEqual(res.combined_bytes_captured, 1024)
        self.assertEqual(res.final_active_processes, 0)

    def test_a6_assign_job_failure_kills_suspended_process_without_running_code(self) -> None:
        reg, priv_tmp = self._make_probe_fixture("fx_fail_assign", {"probe.py": _PROBE_EXIT_CODE})
        expected_sha = sha256_bytes(_PROBE_EXIT_CODE.encode("utf-8"))

        res = run_phase_a_probe(
            probe_id="probe_exit",
            guard=self.guard,
            fixture=reg,
            script_rel_path="probe.py",
            script_expected_sha256=expected_sha,
            private_temp_dir=priv_tmp,
            timeout_seconds=5,
            max_output_bytes=1024,
            _fault_hooks={"fail_assign_job": lambda: None},
        )
        self.assertEqual(res.status, "failed")
        self.assertTrue(res.process_created_suspended)
        self.assertFalse(res.job_assigned_verified)
        self.assertFalse(res.process_resumed)
        self.assertTrue(res.tree_termination_verified)
        self.assertEqual(res.captured_stdout, b"")
        self.assertIn("JOB_ASSIGNMENT_FAILED_INJECTED", res.reason_codes)


_SMOKE_UNITTEST_PASS_CODE = (
    "import sys, unittest\n"
    "class SmokeCases(unittest.TestCase):\n"
    "    def test_add(self):\n"
    "        self.assertEqual(2 + 2, 4)\n"
    "    def test_upper(self):\n"
    "        self.assertEqual('inf'.upper(), 'INF')\n"
    "if __name__ == '__main__':\n"
    "    suite = unittest.defaultTestLoader.loadTestsFromTestCase(SmokeCases)\n"
    "    res = unittest.TextTestRunner(stream=sys.stderr, verbosity=0).run(suite)\n"
    "    sys.stdout.write('SECRET_STDOUT_MARKER_999\\n')\n"
    "    if res.wasSuccessful():\n"
    "        sys.stdout.write(f'INF_P40_SMOKE_OK:tests={res.testsRun}\\n')\n"
    "        sys.exit(0)\n"
    "    sys.exit(1)\n"
)

_SMOKE_UNITTEST_FAIL_CODE = (
    "import sys, unittest\n"
    "class FailingSmoke(unittest.TestCase):\n"
    "    def test_expected_fail(self):\n"
    "        self.assertEqual(1, 2)\n"
    "if __name__ == '__main__':\n"
    "    suite = unittest.defaultTestLoader.loadTestsFromTestCase(FailingSmoke)\n"
    "    res = unittest.TextTestRunner(stream=sys.stderr, verbosity=0).run(suite)\n"
    "    sys.exit(0 if res.wasSuccessful() else 1)\n"
)


class _MutableClockP40:
    def __init__(self, start_utc: datetime, start_mono: float = 9000.0) -> None:
        self.utc = start_utc
        self.mono = start_mono

    def get_utc(self) -> datetime:
        return self.utc

    def get_mono(self) -> float:
        return self.mono

    def advance(self, seconds: float) -> None:
        self.utc = self.utc + timedelta(seconds=seconds)
        self.mono = self.mono + seconds


class TestPhaseBControlledFixtureTestRunner(unittest.TestCase):
    """Phase P40-B: Closed schemas, independent P40 grant, drift, real smoke unittest, sanitization."""

    def setUp(self) -> None:
        self._tmp_ctx = tempfile.TemporaryDirectory(prefix="inf_p40b_")
        self.temp_parent = Path(self._tmp_ctx.name).resolve()
        self.guard = FixtureConfinementGuard(allowed_temp_parent=self.temp_parent)
        self.clock = _MutableClockP40(datetime(2026, 12, 21, 14, 0, 0, tzinfo=timezone.utc))
        self.session = FixtureProcessTestSession(
            guard=self.guard,
            test_session_id="p40-sess-01",
            clock_utc=self.clock.get_utc,
            clock_monotonic=self.clock.get_mono,
        )
        self.runner = FixtureTestRunner()

    def tearDown(self) -> None:
        self.session.close()
        self._tmp_ctx.cleanup()

    def _setup_smoke_fixture(
        self,
        *,
        fixture_id: str = "fx-smoke-01",
        script_code: str = _SMOKE_UNITTEST_PASS_CODE,
        expected_cases: int = 2,
    ) -> tuple[Path, Path, Path, Path]:
        fx_root = self.temp_parent / fixture_id
        fx_root.mkdir()
        priv_tmp = self.temp_parent / f"{fixture_id}_tmp"
        priv_tmp.mkdir()
        script_file = fx_root / "test_smoke.py"
        sentinel_file = fx_root / "sentinel.txt"
        script_file.write_bytes(script_code.encode("utf-8"))
        sentinel_file.write_bytes(b"SENTINEL_P40_OK\n")
        self.session.register_test_fixture(
            fixture_id=fixture_id,
            root_path=fx_root,
            private_temp_dir=priv_tmp,
            test_script_rel_path="test_smoke.py",
            source_rel_paths=["sentinel.txt"],
            expected_test_cases=expected_cases,
        )
        return fx_root, priv_tmp, script_file, sentinel_file

    def test_b1_schemas_offline_and_untrusted_proposal_rejects_privileged_keys(self) -> None:
        for spath in (P40_TEST_PLAN_SCHEMA_PATH, P40_TEST_EVIDENCE_SCHEMA_PATH):
            _, reg = load_p40_schema(spath)
            with self.assertRaises(Exception):
                reg.get_or_retrieve("https://example.com/remote.json")

        pol = get_compiled_p40_lab_policy()
        self.assertEqual(pol.default_decision, "deny")
        self.assertFalse(pol.operational_authorized)
        self.assertIn("command.execute", pol.forbidden_capabilities)

        valid_prop = {
            "task_id": "t-b1",
            "plan_id": "p-b1",
            "fixture_id": "fx-smoke-01",
            "capability_id": "fixture.test.run",
            "scenario_id": "fixture.smoke.unittest",
        }
        self.assertEqual(parse_untrusted_test_proposal(json.dumps(valid_prop))["scenario_id"], "fixture.smoke.unittest")

        for bad_key in ("grant_id", "command", "argv", "env", "cwd", "shell", "force", "approval"):
            with self.assertRaises(ProcessContainmentError) as exc:
                parse_untrusted_test_proposal(json.dumps(dict(valid_prop, **{bad_key: "x"})))
            self.assertEqual(exc.exception.code, "UNTRUSTED_PRIVILEGED_FIELD_REJECTED")

        with self.assertRaises(ProcessContainmentError) as cap_exc:
            parse_untrusted_test_proposal(json.dumps(dict(valid_prop, capability_id="command.execute")))
        self.assertEqual(cap_exc.exception.code, "CAPABILITY_OR_SCENARIO_FORBIDDEN")

    def test_b2_real_smoke_unittest_verified_and_sanitized_evidence(self) -> None:
        _, _, script_file, sentinel_file = self._setup_smoke_fixture()
        before_sent = sentinel_file.read_bytes()
        plan, preview = self.session.preview_and_build_test_plan(
            fixture_id="fx-smoke-01",
            task_id="task-smoke-1",
            plan_id="plan-smoke-1",
            timeout_seconds=5,
            max_output_bytes=4096,
        )
        grant_id = self.session.issue_p40_process_grant(
            fixture_id="fx-smoke-01", plan=plan, ttl_seconds=60, grant_id="p40g-ok-1"
        )
        ev = self.runner.execute_controlled_smoke_test(
            test_session=self.session,
            fixture_id="fx-smoke-01",
            plan=plan,
            process_grant_id=grant_id,
        )
        self.assertEqual(validate_fixture_test_evidence(ev), [])
        self.assertEqual(ev["final_state"], "completed")
        self.assertEqual(ev["execution_kind"], "controlled_fixture_test")
        self.assertEqual(ev["outcome"], "fixture_test_verified")
        self.assertEqual(ev["authorization_scope"], "p40_development_test_only")
        self.assertFalse(ev["operational_authorized"])
        self.assertEqual(ev["dispatch_count"], 1)
        self.assertTrue(ev["process_created_suspended"])
        self.assertTrue(ev["job_assigned_verified"])
        self.assertTrue(ev["process_resumed"])
        self.assertTrue(ev["tree_termination_verified"])
        self.assertEqual(ev["final_active_processes"], 0)
        self.assertEqual(ev["exit_code"], 0)
        self.assertEqual(ev["observed_test_cases_passed"], 2)
        self.assertFalse(ev["unexpected_fixture_effects"])
        self.assertFalse(ev["network_isolation_verified"])
        self.assertFalse(ev["filesystem_sandbox_verified"])
        self.assertFalse(ev["full_host_isolation_verified"])
        self.assertEqual(sentinel_file.read_bytes(), before_sent)

        # Sanitization: secret stdout marker & temp path never leak in evidence
        ser = json.dumps(ev)
        self.assertNotIn("SECRET_STDOUT_MARKER_999", ser)
        self.assertNotIn(str(self.temp_parent), ser)

        # Impossible evidence mutations rejected by semantic validator
        bad_op = copy.deepcopy(ev)
        bad_op["operational_authorized"] = True
        self.assertTrue(len(validate_fixture_test_evidence(bad_op)) > 0)
        bad_iso = copy.deepcopy(ev)
        bad_iso["network_isolation_verified"] = True
        self.assertTrue(len(validate_fixture_test_evidence(bad_iso)) > 0)

        # Preview passed as plan is blocked
        ev_prev = self.runner.execute_controlled_smoke_test(
            test_session=self.session,
            fixture_id="fx-smoke-01",
            plan=preview,
            process_grant_id=grant_id,
        )
        self.assertEqual(ev_prev["final_state"], "blocked")
        self.assertEqual(ev_prev["dispatch_count"], 0)

    def test_b3_independent_grant_blocks_forged_p39_grant_expiry_replay_and_concurrency(self) -> None:
        self._setup_smoke_fixture(fixture_id="fx-auth-1")
        plan, _ = self.session.preview_and_build_test_plan(
            fixture_id="fx-auth-1", task_id="t-auth-1", plan_id="p-auth-1"
        )

        # Missing / forged / P39-style grant ID -> 0 processes created
        for bad_gid in (None, "grant-p39-01", "p40g-forged-999"):
            ev = self.runner.execute_controlled_smoke_test(
                test_session=self.session,
                fixture_id="fx-auth-1",
                plan=plan,
                process_grant_id=bad_gid,
            )
            self.assertEqual(ev["final_state"], "blocked")
            self.assertEqual(ev["dispatch_count"], 0)
            self.assertFalse(ev["process_created_suspended"])

        # Expired grant -> blocked
        gid_exp = self.session.issue_p40_process_grant(
            fixture_id="fx-auth-1", plan=plan, ttl_seconds=30, grant_id="p40g-exp-1"
        )
        self.clock.advance(30)
        ev_exp = self.runner.execute_controlled_smoke_test(
            test_session=self.session, fixture_id="fx-auth-1", plan=plan, process_grant_id=gid_exp
        )
        self.assertEqual(ev_exp["final_state"], "blocked")
        self.assertIn("P40_GRANT_EXPIRED", ev_exp["reason_codes"])

        # Concurrency: 4 threads racing on 1 grant -> at most 1 creation, 3 blocked
        gid_race = self.session.issue_p40_process_grant(
            fixture_id="fx-auth-1", plan=plan, ttl_seconds=60, grant_id="p40g-race-1"
        )
        results = []
        barrier = threading.Barrier(4)

        def _worker() -> None:
            barrier.wait()
            results.append(
                self.runner.execute_controlled_smoke_test(
                    test_session=self.session, fixture_id="fx-auth-1", plan=plan, process_grant_id=gid_race
                )
            )

        threads = [threading.Thread(target=_worker) for _ in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        self.assertEqual(sum(r["dispatch_count"] for r in results), 1)
        self.assertEqual(sum(1 for r in results if r["final_state"] == "completed"), 1)
        self.assertEqual(sum(1 for r in results if r["final_state"] == "blocked"), 3)

    def test_b4_drift_before_create_before_resume_and_post_verification_failure(self) -> None:
        # 1. Script drift BEFORE create -> blocked, 0 creations
        _, _, script_file, _ = self._setup_smoke_fixture(fixture_id="fx-dr-1")
        plan, _ = self.session.preview_and_build_test_plan(
            fixture_id="fx-dr-1", task_id="t-dr-1", plan_id="p-dr-1"
        )
        gid = self.session.issue_p40_process_grant(
            fixture_id="fx-dr-1", plan=plan, ttl_seconds=60, grant_id="p40g-dr-1"
        )
        script_file.write_bytes(b"print('TAMPERED')\n")
        ev_dr = self.runner.execute_controlled_smoke_test(
            test_session=self.session, fixture_id="fx-dr-1", plan=plan, process_grant_id=gid
        )
        self.assertEqual(ev_dr["final_state"], "blocked")
        self.assertEqual(ev_dr["dispatch_count"], 0)
        self.assertFalse(ev_dr["process_created_suspended"])

        # 2. Script drift AFTER suspended create, BEFORE resume -> terminated, zero resume!
        _, _, script2, _ = self._setup_smoke_fixture(fixture_id="fx-dr-2")
        plan2, _ = self.session.preview_and_build_test_plan(
            fixture_id="fx-dr-2", task_id="t-dr-2", plan_id="p-dr-2"
        )
        gid2 = self.session.issue_p40_process_grant(
            fixture_id="fx-dr-2", plan=plan2, ttl_seconds=60, grant_id="p40g-dr-2"
        )
        ev_pre_res = self.runner.execute_controlled_smoke_test(
            test_session=self.session,
            fixture_id="fx-dr-2",
            plan=plan2,
            process_grant_id=gid2,
            _test_hooks={"before_resume": lambda: script2.write_bytes(b"print('LATE_TAMPER')\n")},
        )
        self.assertEqual(ev_pre_res["final_state"], "failed")
        self.assertTrue(ev_pre_res["process_created_suspended"])
        self.assertFalse(ev_pre_res["process_resumed"])
        self.assertTrue(ev_pre_res["tree_termination_verified"])
        self.assertTrue(self.session.is_grant_consumed(gid2))

        # 3. Failing unittest -> failed (test_execution_failed), no retry
        self._setup_smoke_fixture(
            fixture_id="fx-fail-3", script_code=_SMOKE_UNITTEST_FAIL_CODE, expected_cases=1
        )
        plan3, _ = self.session.preview_and_build_test_plan(
            fixture_id="fx-fail-3", task_id="t-f3", plan_id="p-f3"
        )
        gid3 = self.session.issue_p40_process_grant(
            fixture_id="fx-fail-3", plan=plan3, ttl_seconds=60, grant_id="p40g-f3"
        )
        ev_fail = self.runner.execute_controlled_smoke_test(
            test_session=self.session, fixture_id="fx-fail-3", plan=plan3, process_grant_id=gid3
        )
        self.assertEqual(ev_fail["final_state"], "failed")
        self.assertEqual(ev_fail["outcome"], "test_execution_failed")
        self.assertEqual(ev_fail["exit_code"], 1)
        self.assertTrue(self.session.is_grant_consumed(gid3))

        # 4. Unexpected fixture mutation observed in post-verification -> postcondition_failed, preserved
        fx_root4, _, _, _ = self._setup_smoke_fixture(fixture_id="fx-mut-4")
        plan4, _ = self.session.preview_and_build_test_plan(
            fixture_id="fx-mut-4", task_id="t-m4", plan_id="p-m4"
        )
        gid4 = self.session.issue_p40_process_grant(
            fixture_id="fx-mut-4", plan=plan4, ttl_seconds=60, grant_id="p40g-m4"
        )
        extra_file = fx_root4 / "unexpected_extra.txt"
        ev_mut = self.runner.execute_controlled_smoke_test(
            test_session=self.session,
            fixture_id="fx-mut-4",
            plan=plan4,
            process_grant_id=gid4,
            _test_hooks={"after_process_before_verify": lambda: extra_file.write_bytes(b"EXTRA\n")},
        )
        self.assertEqual(ev_mut["final_state"], "failed")
        self.assertEqual(ev_mut["outcome"], "postcondition_failed")
        self.assertTrue(ev_mut["unexpected_fixture_effects"])
        self.assertTrue(extra_file.exists())  # Never blindly deleted!


if __name__ == "__main__":
    unittest.main()
