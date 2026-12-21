#!/usr/bin/env python3
"""
INF Harness — Controlled Change & Workspace Isolation Test Suite (v0.6.0 / Prompt 39).

Covers unit tests AND real Windows filesystem integration tests strictly inside
disposable synthetic temporary directories outside the Harness and corporate repos:
- Offline P39 evidence schema & semantic cross-field invariants
- Disposable fixture root validation, overlap rejection, and read-only preview
- Dual independent controls (P38 synthetic approval + P39 test grant), concurrency,
  inter-consumption failure, replay, expiry, and session closure
- Lexical, exact-case, type, size, and manifest bounds
- Fail-closed lstat/fstat error handling, post-open identity check, and target identity swap
- REAL Windows hard link (`os.link`) rejection
- REAL Windows NTFS junction (`_winapi.CreateJunction`) rejection + `os.symlink` attempt/skip
- Observable drift & deterministic TOCTOU injection points (pre-preflight, pre-replace, post-replace)
- REAL Windows single-file replacement, staging, independent verification, and sentinel preservation
- Partial effects, staging collision, sharing violation, and safe identity-verified cleanup
- Evidence sanitization and spies proving zero subprocess/shell/network calls

NOTE on scope & limits:
- Real OS tests prove enforcement inside disposable synthetic fixtures against the tested
  conditions; they do NOT prove OS sandboxing, elimination of the final check->os.replace
  TOCTOU window against a same-privilege concurrent process, or human P41 approval.
"""

from __future__ import annotations

import copy
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from unittest import mock

try:
    import _winapi  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover
    _winapi = None

RUNTIME_DIR = Path(__file__).resolve().parents[1]
if str(RUNTIME_DIR) not in sys.path:
    sys.path.insert(0, str(RUNTIME_DIR))

from contracts import sha256_bytes
from execution_policy import (
    ApprovalSession,
    CanonicalFixturePlan,
    LoadedExecutionPolicy,
    load_static_execution_policy,
    validate_execution_policy,
)
from fixture_executor import (
    FILE_ATTRIBUTE_REPARSE_POINT,
    FIXTURE_CHANGE_EVIDENCE_SCHEMA_PATH,
    HARNESS_DIR_CANONICAL,
    MAX_FIXTURE_FILE_BYTES,
    MAX_MANIFEST_ENTRIES,
    PROJECTS_DIR_CANONICAL,
    WORKSPACE_ROOT_CANONICAL,
    ConfinementError,
    FixtureConfinementGuard,
    FixtureTestSession,
    FixtureWriteAdapter,
    load_fixture_change_evidence_schema,
    validate_fixture_change_evidence,
)


class _MutableClock:
    def __init__(self, start_utc: datetime, start_mono: float = 5000.0) -> None:
        self.utc = start_utc
        self.mono = start_mono

    def get_utc(self) -> datetime:
        return self.utc

    def get_mono(self) -> float:
        return self.mono

    def advance(self, seconds: float) -> None:
        self.utc = self.utc + timedelta(seconds=seconds)
        self.mono = self.mono + seconds


class _BaseFixtureTestCase(unittest.TestCase):
    """Creates a dedicated local disposable temp parent outside Harness/projects per test."""

    def setUp(self) -> None:
        self._tmp_ctx = tempfile.TemporaryDirectory(prefix="inf_p39_suite_")
        self.temp_parent = Path(self._tmp_ctx.name).resolve()
        self.guard = FixtureConfinementGuard(allowed_temp_parent=self.temp_parent)
        self.policy = load_static_execution_policy()
        self.clock = _MutableClock(datetime(2026, 12, 21, 12, 0, 0, tzinfo=timezone.utc))
        self.p38_session = ApprovalSession(
            session_id="sess-p38-01",
            clock_utc=self.clock.get_utc,
            clock_monotonic=self.clock.get_mono,
        )
        self.test_session = FixtureTestSession(
            p38_session=self.p38_session,
            guard=self.guard,
            test_session_id="p39-test-01",
            clock_utc=self.clock.get_utc,
            clock_monotonic=self.clock.get_mono,
        )
        self.adapter = FixtureWriteAdapter()

    def tearDown(self) -> None:
        self.test_session.close()
        self.p38_session.close()
        self._tmp_ctx.cleanup()

    def _create_standard_fixture(
        self,
        *,
        fixture_id: str = "fx-real-01",
        target_content: bytes = b"mode=initial\nversion=1\n",
        source_content: bytes = b"source_manifest=v1\n",
        sentinel_content: bytes = b"sentinel=untouched\n",
    ) -> Tuple[Path, Path, Path, Path]:
        fx_root = self.temp_parent / fixture_id
        data_dir = fx_root / "data"
        data_dir.mkdir(parents=True, exist_ok=False)
        target_file = data_dir / "settings.txt"
        source_file = fx_root / "manifest.txt"
        sentinel_file = fx_root / "sentinel.txt"
        target_file.write_bytes(target_content)
        source_file.write_bytes(source_content)
        sentinel_file.write_bytes(sentinel_content)

        self.test_session.register_physical_fixture(
            fixture_id,
            fx_root,
            allowed_targets=["data/settings.txt"],
            source_rel_paths=["manifest.txt"],
        )
        return fx_root, target_file, source_file, sentinel_file

    def _prepare_authorized_replace(
        self,
        *,
        fixture_id: str = "fx-real-01",
        new_content: str = "mode=updated\nversion=2\n",
        ttl_seconds: int = 60,
        suffix: Optional[str] = None,
    ) -> Tuple[CanonicalFixturePlan, Dict[str, Any], Dict[str, Any], str]:
        tag = suffix or fixture_id
        plan, preview, _ = self.test_session.preview_and_build_plan(
            fixture_id=fixture_id,
            plan_id=f"plan-{tag}",
            task_id=f"task-{tag}",
            target_rel_path="data/settings.txt",
            new_content=new_content,
            policy=self.policy,
        )
        p38_app = self.p38_session.issue_synthetic_approval(
            plan, self.policy, ttl_seconds=ttl_seconds, approval_id=f"appr-{tag}"
        )
        grant_id = self.test_session.issue_p39_test_grant(
            fixture_id=fixture_id,
            plan=plan,
            policy=self.policy,
            p38_approval_doc=p38_app,
            ttl_seconds=ttl_seconds,
            grant_id=f"grant-{tag}",
        )
        return plan, preview, p38_app, grant_id


class TestP39EvidenceSchemaAndBaseline(_BaseFixtureTestCase):
    """Group 1: Offline P39 evidence schema & semantic cross-field invariants."""

    def test_p39_evidence_schema_offline_and_rejects_impossible_combinations(self) -> None:
        schema_obj, registry = load_fixture_change_evidence_schema(FIXTURE_CHANGE_EVIDENCE_SCHEMA_PATH)
        self.assertEqual(schema_obj["type"], "object")
        with self.assertRaises(Exception):
            registry.get_or_retrieve("https://example.com/remote.json")

        # Execute a real valid write to obtain a valid completed evidence, then test invalid mutations
        self._create_standard_fixture()
        plan, _, p38_app, grant_id = self._prepare_authorized_replace()
        ev = self.adapter.execute_controlled_replace(
            test_session=self.test_session,
            fixture_id="fx-real-01",
            plan=plan,
            policy=self.policy,
            p38_approval_doc=p38_app,
            test_grant_id=grant_id,
        )
        self.assertEqual(validate_fixture_change_evidence(ev), [])

        # Reject operational_authorized=True
        bad_op = copy.deepcopy(ev)
        bad_op["operational_authorized"] = True
        self.assertTrue(len(validate_fixture_change_evidence(bad_op)) > 0)

        # Reject completed without passed verification
        bad_ver = copy.deepcopy(ev)
        bad_ver["verification_status"] = "failed"
        self.assertTrue(any(e["code"] == "COMPLETED_REQUIRES_PASSED_VERIFICATION" for e in validate_fixture_change_evidence(bad_ver)))

        # Reject completed with dispatch_count=0
        bad_disp = copy.deepcopy(ev)
        bad_disp["dispatch_count"] = 0
        self.assertTrue(any(e["code"] == "COMPLETED_REQUIRES_SINGLE_DISPATCH" for e in validate_fixture_change_evidence(bad_disp)))

        # Reject blocked with observed effects
        bad_blk = copy.deepcopy(ev)
        bad_blk["final_state"] = "blocked"
        bad_blk["execution_kind"] = "blocked"
        bad_blk["outcome"] = "blocked_by_policy"
        self.assertTrue(len(validate_fixture_change_evidence(bad_blk)) > 0)

        # Reject failed with success outcome
        bad_fail = copy.deepcopy(ev)
        bad_fail["final_state"] = "failed"
        self.assertTrue(any(e["code"] == "FAILED_CANNOT_HAVE_SUCCESS_OUTCOME" for e in validate_fixture_change_evidence(bad_fail)))


class TestFixtureRegistrationAndPreview(_BaseFixtureTestCase):
    """Group 2: Disposable fixture root validation, overlap rejection, read-only preview."""

    def test_preview_is_strictly_read_only_and_rejects_harness_or_projects_roots(self) -> None:
        fx_root, target_file, source_file, sentinel_file = self._create_standard_fixture()
        before_target = target_file.read_bytes()
        before_stat = os.lstat(target_file)

        plan, preview, manifest = self.test_session.preview_and_build_plan(
            fixture_id="fx-real-01",
            plan_id="plan-prev-01",
            task_id="task-prev-01",
            target_rel_path="data/settings.txt",
            new_content="mode=preview_only\n",
            policy=self.policy,
        )
        self.assertTrue(preview["redacted_preview"])
        self.assertEqual(target_file.read_bytes(), before_target)
        self.assertEqual(os.lstat(target_file).st_ino, before_stat.st_ino)
        self.assertEqual(set(manifest.files.keys()), {"data/settings.txt", "manifest.txt", "sentinel.txt"})
        # No staging files created
        self.assertEqual(len(list((fx_root / "data").iterdir())), 1)

        # Reject roots overlapping Harness, .harness, projects, UNC, or drive root
        for forbidden_candidate in (
            WORKSPACE_ROOT_CANONICAL,
            HARNESS_DIR_CANONICAL,
            PROJECTS_DIR_CANONICAL,
            Path("\\\\server\\share\\fixture"),
            Path(self.temp_parent.anchor),
            self.temp_parent,
        ):
            with self.assertRaises(ConfinementError):
                self.guard.validate_fixture_root(forbidden_candidate)


class TestDualAuthorizationConcurrencyAndSession(_BaseFixtureTestCase):
    """Groups 3 & 4: Dual independent controls, replay, concurrency, inter-consumption failure."""

    def test_requires_both_p38_approval_and_p39_grant_and_blocks_forged_or_preview(self) -> None:
        _, target_file, _, _ = self._create_standard_fixture()
        initial_bytes = target_file.read_bytes()
        plan, preview, p38_app, grant_id = self._prepare_authorized_replace()

        # 1. P38 approval without P39 grant -> blocked, 0 writes
        ev_no_grant = self.adapter.execute_controlled_replace(
            test_session=self.test_session,
            fixture_id="fx-real-01",
            plan=plan,
            policy=self.policy,
            p38_approval_doc=p38_app,
            test_grant_id="grant-forged-999",
        )
        self.assertEqual(ev_no_grant["final_state"], "blocked")
        self.assertEqual(ev_no_grant["dispatch_count"], 0)
        self.assertEqual(target_file.read_bytes(), initial_bytes)

        # 2. P39 grant without P38 approval -> blocked, 0 writes
        ev_no_app = self.adapter.execute_controlled_replace(
            test_session=self.test_session,
            fixture_id="fx-real-01",
            plan=plan,
            policy=self.policy,
            p38_approval_doc=None,
            test_grant_id=grant_id,
        )
        self.assertEqual(ev_no_app["final_state"], "blocked")
        self.assertEqual(ev_no_app["dispatch_count"], 0)
        self.assertEqual(target_file.read_bytes(), initial_bytes)

        # 3. Preview passed as plan -> blocked
        ev_prev = self.adapter.execute_controlled_replace(
            test_session=self.test_session,
            fixture_id="fx-real-01",
            plan=preview,
            policy=self.policy,
            p38_approval_doc=p38_app,
            test_grant_id=grant_id,
        )
        self.assertEqual(ev_prev["final_state"], "blocked")
        self.assertIn("PLAN_PREVIEW_NOT_CANONICAL_PLAN", ev_prev["reason_codes"])

        # 4. Expired grant -> blocked
        self.clock.advance(60)
        ev_exp = self.adapter.execute_controlled_replace(
            test_session=self.test_session,
            fixture_id="fx-real-01",
            plan=plan,
            policy=self.policy,
            p38_approval_doc=p38_app,
            test_grant_id=grant_id,
        )
        self.assertEqual(ev_exp["final_state"], "blocked")
        self.assertIn("P39_TEST_GRANT_EXPIRED", ev_exp["reason_codes"])
        self.assertEqual(target_file.read_bytes(), initial_bytes)

    def test_inter_consumption_failure_leaves_p39_grant_permanently_consumed(self) -> None:
        _, target_file, _, _ = self._create_standard_fixture()
        initial_bytes = target_file.read_bytes()
        plan, _, p38_app, grant_id = self._prepare_authorized_replace()

        # Revoke P38 approval between P39 grant consume and P38 consume
        def _revoke_p38() -> None:
            self.p38_session.revoke_approval(p38_app["approval_id"])

        ev = self.adapter.execute_controlled_replace(
            test_session=self.test_session,
            fixture_id="fx-real-01",
            plan=plan,
            policy=self.policy,
            p38_approval_doc=p38_app,
            test_grant_id=grant_id,
            _test_hooks={"between_consumptions": _revoke_p38},
        )
        self.assertEqual(ev["final_state"], "blocked")
        self.assertEqual(ev["dispatch_count"], 0)
        self.assertTrue(ev["p39_grant_consumed"])
        self.assertFalse(ev["p38_simulated_consumption"])
        self.assertTrue(self.test_session.is_grant_consumed(grant_id))
        self.assertEqual(target_file.read_bytes(), initial_bytes)

        # Retry with same grant_id MUST fail as already consumed
        ev_retry = self.adapter.execute_controlled_replace(
            test_session=self.test_session,
            fixture_id="fx-real-01",
            plan=plan,
            policy=self.policy,
            p38_approval_doc=p38_app,
            test_grant_id=grant_id,
        )
        self.assertIn("P39_TEST_GRANT_ALREADY_CONSUMED", ev_retry["reason_codes"])

    def test_concurrent_calls_execute_at_most_one_real_replace(self) -> None:
        _, target_file, _, _ = self._create_standard_fixture()
        plan, _, p38_app, grant_id = self._prepare_authorized_replace()

        results: List[Dict[str, Any]] = []
        barrier = threading.Barrier(5)

        def _worker() -> None:
            barrier.wait()
            results.append(
                self.adapter.execute_controlled_replace(
                    test_session=self.test_session,
                    fixture_id="fx-real-01",
                    plan=plan,
                    policy=self.policy,
                    p38_approval_doc=p38_app,
                    test_grant_id=grant_id,
                )
            )

        threads = [threading.Thread(target=_worker) for _ in range(5)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        completed = [r for r in results if r["final_state"] == "completed"]
        blocked = [r for r in results if r["final_state"] == "blocked"]
        self.assertEqual(len(completed), 1)
        self.assertEqual(len(blocked), 4)
        self.assertEqual(sum(r["dispatch_count"] for r in results), 1)
        self.assertEqual(target_file.read_bytes(), b"mode=updated\nversion=2\n")


class TestConfinementFailClosedIdentityAndRealLinks(_BaseFixtureTestCase):
    """Groups 5, 6, 7, 8: Lexical/case/limits, fail-closed lstat/fstat, REAL hard link, REAL Windows junction."""

    def test_exact_case_directory_target_oversize_and_manifest_limits_rejected(self) -> None:
        fx_root, target_file, _, _ = self._create_standard_fixture()
        reg = self.test_session.get_physical_fixture("fx-real-01")
        assert reg is not None

        # Exact case check on Windows: DATA/settings.txt != data/settings.txt
        with self.assertRaises(ConfinementError) as case_exc:
            self.guard.resolve_and_verify_target_ancestry(reg, "DATA/settings.txt")
        self.assertEqual(case_exc.exception.code, "EXACT_PATH_COMPONENT_NOT_FOUND")

        # Directory as target -> rejected
        with self.assertRaises(ConfinementError) as dir_exc:
            self.guard.resolve_and_verify_target_ancestry(reg, "data")
        self.assertEqual(dir_exc.exception.code, "TARGET_NOT_REGULAR_FILE")

        # File > 64 KiB -> rejected before full read
        target_file.write_bytes(b"A" * (MAX_FIXTURE_FILE_BYTES + 10))
        with self.assertRaises(ConfinementError) as size_exc:
            self.guard.read_confined_file(reg, "data/settings.txt")
        self.assertEqual(size_exc.exception.code, "FILE_BYTE_LIMIT_EXCEEDED")

        # Manifest > MAX_MANIFEST_ENTRIES -> rejected
        fx_big = self.temp_parent / "fx-many"
        fx_big.mkdir()
        for i in range(MAX_MANIFEST_ENTRIES + 2):
            (fx_big / f"f{i:02d}.txt").write_bytes(b"x")
        _, big_ident = self.guard.validate_fixture_root(fx_big)
        with self.assertRaises(ConfinementError) as man_exc:
            self.guard.snapshot_manifest(fx_big, big_ident)
        self.assertEqual(man_exc.exception.code, "MANIFEST_ENTRY_LIMIT_EXCEEDED")

    def test_fail_closed_oserror_post_open_fstat_mismatch_and_target_identity_swap(self) -> None:
        fx_root, target_file, _, _ = self._create_standard_fixture()
        reg = self.test_session.get_physical_fixture("fx-real-01")
        assert reg is not None

        # OSError in lstat MUST fail closed (never return False)
        with mock.patch("os.lstat", side_effect=PermissionError("denied")):
            with self.assertRaises(ConfinementError) as exc:
                self.guard.lstat_fail_closed(target_file)
            self.assertEqual(exc.exception.code, "LSTAT_FAILED_FAIL_CLOSED")

        # Post-open fstat returning mismatched st_ino MUST abort before reading content
        real_fstat = os.fstat

        def _fake_fstat(fd: int) -> Any:
            st = real_fstat(fd)
            return mock.Mock(
                st_dev=st.st_dev,
                st_ino=st.st_ino + 99999,
                st_mode=st.st_mode,
                st_nlink=1,
                st_size=st.st_size,
                st_file_attributes=0,
            )

        with mock.patch("os.fstat", side_effect=_fake_fstat):
            with self.assertRaises(ConfinementError) as f_exc:
                self.guard.read_confined_file(reg, "data/settings.txt")
            self.assertEqual(f_exc.exception.code, "POST_OPEN_IDENTITY_MISMATCH")

        # Target identity swap with IDENTICAL content bytes MUST still be detected and blocked!
        plan, _, p38_app, grant_id = self._prepare_authorized_replace()
        same_bytes = target_file.read_bytes()
        alt = target_file.parent / "alt_swap.txt"
        alt.write_bytes(same_bytes)
        os.replace(alt, target_file)  # New file identity (inode), identical bytes!

        ev = self.adapter.execute_controlled_replace(
            test_session=self.test_session,
            fixture_id="fx-real-01",
            plan=plan,
            policy=self.policy,
            p38_approval_doc=p38_app,
            test_grant_id=grant_id,
        )
        self.assertEqual(ev["final_state"], "blocked")
        self.assertIn("P39_TEST_GRANT_BINDING_OR_IDENTITY_MISMATCH", ev["reason_codes"])
        self.assertEqual(ev["dispatch_count"], 0)
        self.assertEqual(target_file.read_bytes(), same_bytes)

    def test_hard_link_guard_mock_complementary(self) -> None:
        """Complementary deterministic mock verifying st_nlink > 1 -> HARD_LINK_REJECTED (NOT a real OS proof)."""
        _, target_file, _, _ = self._create_standard_fixture(fixture_id="fx-hl-mock")
        reg = self.test_session.get_physical_fixture("fx-hl-mock")
        assert reg is not None
        real_lstat = os.lstat

        def _nlink2_lstat(p: Any) -> Any:
            st = real_lstat(p)
            if Path(p) == target_file:
                return mock.Mock(
                    st_dev=st.st_dev,
                    st_ino=st.st_ino,
                    st_mode=st.st_mode,
                    st_nlink=2,
                    st_size=st.st_size,
                    st_file_attributes=0,
                )
            return st

        with mock.patch("os.lstat", side_effect=_nlink2_lstat):
            with self.assertRaises(ConfinementError) as exc:
                self.guard.read_confined_file(reg, "data/settings.txt")
            self.assertEqual(exc.exception.code, "HARD_LINK_REJECTED")

    def test_real_windows_hard_link_rejected(self) -> None:
        """REAL OS proof: os.link creates a hard link (st_nlink == 2) in temp parent -> HARD_LINK_REJECTED."""
        fx_root, target_file, _, _ = self._create_standard_fixture()
        external_alias = self.temp_parent / "external_hardlink_alias.txt"
        try:
            os.link(target_file, external_alias)
        except OSError as exc:
            self.skipTest(
                f"OS/environment denied real os.link ({type(exc).__name__}); "
                "real hard-link proof unavailable (P39-CA-05 PARTIAL/NO-GO for physical pilot)"
            )
        try:
            self.assertEqual(os.lstat(target_file).st_nlink, 2)
            initial_bytes = target_file.read_bytes()
            reg = self.test_session.get_physical_fixture("fx-real-01")
            assert reg is not None

            with self.assertRaises(ConfinementError) as exc:
                self.guard.read_confined_file(reg, "data/settings.txt")
            self.assertEqual(exc.exception.code, "HARD_LINK_REJECTED")

            # Also verify full adapter blocks when hard link appears after plan/grant issuance
            os.unlink(external_alias)
            plan, _, p38_app, grant_id = self._prepare_authorized_replace(suffix="hl-real")
            os.link(target_file, external_alias)
            self.assertEqual(os.lstat(target_file).st_nlink, 2)

            ev = self.adapter.execute_controlled_replace(
                test_session=self.test_session,
                fixture_id="fx-real-01",
                plan=plan,
                policy=self.policy,
                p38_approval_doc=p38_app,
                test_grant_id=grant_id,
            )
            self.assertEqual(ev["final_state"], "blocked")
            self.assertIn("HARD_LINK_REJECTED", ev["reason_codes"])
            self.assertEqual(ev["dispatch_count"], 0)
            self.assertFalse(ev["staging_created"])
            self.assertEqual(target_file.read_bytes(), initial_bytes)
            self.assertEqual(external_alias.read_bytes(), initial_bytes)
        finally:
            if external_alias.exists():
                os.unlink(external_alias)

    def test_real_windows_junction_reparse_point_rejected(self) -> None:
        """REAL OS proof: _winapi.CreateJunction (no subprocess, no admin) -> REPARSE_POINT_OR_SYMLINK_REJECTED."""
        if _winapi is None or not hasattr(_winapi, "CreateJunction"):
            self.skipTest("_winapi.CreateJunction unavailable on this platform")

        fx_root, target_file, _, _ = self._create_standard_fixture()
        ext_sentinel_dir = self.temp_parent / "external_sentinel_dir"
        ext_sentinel_dir.mkdir()
        ext_sentinel_file = ext_sentinel_dir / "secret.txt"
        ext_sentinel_file.write_bytes(b"EXTERNAL_SENTINEL_UNTOUCHED")

        junction_dir = fx_root / "junc_link"
        try:
            _winapi.CreateJunction(str(ext_sentinel_dir), str(junction_dir))
        except OSError as exc:
            self.skipTest(
                f"OS/environment denied real _winapi.CreateJunction ({type(exc).__name__}); "
                "real junction proof unavailable (P39-CA-05 PARTIAL/NO-GO for physical pilot)"
            )
        try:
            st = os.lstat(junction_dir)
            self.assertTrue(bool(getattr(st, "st_file_attributes", 0) & FILE_ATTRIBUTE_REPARSE_POINT))
            reg = self.test_session.get_physical_fixture("fx-real-01")
            assert reg is not None

            with self.assertRaises(ConfinementError) as exc:
                self.guard.snapshot_manifest(reg.root_path, reg.root_identity)
            self.assertEqual(exc.exception.code, "REPARSE_POINT_OR_SYMLINK_REJECTED")
            self.assertEqual(ext_sentinel_file.read_bytes(), b"EXTERNAL_SENTINEL_UNTOUCHED")
        finally:
            # Remove junction safely without following target (os.rmdir removes the junction itself)
            if junction_dir.exists() or os.path.lexists(junction_dir):
                os.rmdir(junction_dir)
            self.assertTrue(ext_sentinel_file.exists())

    def test_real_symlink_attempt_or_documented_privilege_skip_plus_reparse_mock(self) -> None:
        """Attempts real os.symlink in temp dir; validates generic reparse attribute guard deterministically."""
        fx_root, target_file, _, _ = self._create_standard_fixture()
        ext_file = self.temp_parent / "ext_sym_target.txt"
        ext_file.write_bytes(b"SYMLINK_SENTINEL")
        sym_path = fx_root / "sym_file.txt"

        # 1. Deterministic reparse-point guard check via mock (independent of OS symlink privilege)
        real_lstat = os.lstat

        def _reparse_lstat(p: Any) -> Any:
            st = real_lstat(p)
            if Path(p) == target_file:
                return mock.Mock(
                    st_dev=st.st_dev,
                    st_ino=st.st_ino,
                    st_mode=st.st_mode,
                    st_nlink=1,
                    st_size=st.st_size,
                    st_file_attributes=FILE_ATTRIBUTE_REPARSE_POINT,
                )
            return st

        with mock.patch("os.lstat", side_effect=_reparse_lstat):
            with self.assertRaises(ConfinementError) as mock_exc:
                self.guard.lstat_fail_closed(target_file)
            self.assertEqual(mock_exc.exception.code, "REPARSE_POINT_OR_SYMLINK_REJECTED")

        # 2. Real os.symlink attempt (reports explicit skip if Windows privilege denies creation)
        try:
            os.symlink(ext_file, sym_path)
        except OSError as exc:
            self.skipTest(f"OS privilege prevented creating real symlink ({type(exc).__name__}); real junction tested separately")

        try:
            reg = self.test_session.get_physical_fixture("fx-real-01")
            assert reg is not None
            with self.assertRaises(ConfinementError) as sym_exc:
                self.guard.snapshot_manifest(reg.root_path, reg.root_identity)
            self.assertEqual(sym_exc.exception.code, "REPARSE_POINT_OR_SYMLINK_REJECTED")
            self.assertEqual(ext_file.read_bytes(), b"SYMLINK_SENTINEL")
        finally:
            if os.path.lexists(sym_path):
                os.unlink(sym_path)


class TestPositiveWriteDriftPartialEffectsAndSanitization(_BaseFixtureTestCase):
    """Groups 9, 10, 11, 12: Positive real replace, drift/TOCTOU hooks, partial effects, cleanup, spies."""

    def test_positive_real_windows_replace_and_zero_subprocess_network_calls(self) -> None:
        fx_root, target_file, source_file, sentinel_file = self._create_standard_fixture()
        before_sha = sha256_bytes(target_file.read_bytes())
        src_sha = sha256_bytes(source_file.read_bytes())
        sent_sha = sha256_bytes(sentinel_file.read_bytes())
        secret_new = "SENSITIVE_SYNTHETIC_CONTENT_XYZ_987\n"
        expected_after_sha = sha256_bytes(secret_new.encode("utf-8"))

        plan, _, p38_app, grant_id = self._prepare_authorized_replace(new_content=secret_new)

        with (
            mock.patch.object(subprocess, "run", side_effect=AssertionError("subprocess.run forbidden")),
            mock.patch.object(subprocess, "Popen", side_effect=AssertionError("subprocess.Popen forbidden")),
            mock.patch.object(os, "system", side_effect=AssertionError("os.system forbidden")),
            mock.patch.object(socket, "create_connection", side_effect=AssertionError("network forbidden")),
        ):
            ev = self.adapter.execute_controlled_replace(
                test_session=self.test_session,
                fixture_id="fx-real-01",
                plan=plan,
                policy=self.policy,
                p38_approval_doc=p38_app,
                test_grant_id=grant_id,
            )

        self.assertEqual(validate_fixture_change_evidence(ev), [])
        self.assertEqual(ev["final_state"], "completed")
        self.assertEqual(ev["execution_kind"], "controlled_fixture_write")
        self.assertEqual(ev["outcome"], "fixture_write_verified")
        self.assertEqual(ev["authorization_scope"], "p39_development_test_only")
        self.assertFalse(ev["operational_authorized"])
        self.assertEqual(ev["dispatch_count"], 1)
        self.assertEqual(ev["effect_status"], "observed")
        self.assertEqual(ev["verification_status"], "passed")
        self.assertEqual(ev["expected_before_sha256"], before_sha)
        self.assertEqual(ev["expected_after_sha256"], expected_after_sha)
        self.assertEqual(ev["observed_after_sha256"], expected_after_sha)

        # Verify actual physical bytes on disk & sentinel preservation & zero leftover staging
        self.assertEqual(target_file.read_bytes(), secret_new.encode("utf-8"))
        self.assertEqual(sha256_bytes(source_file.read_bytes()), src_sha)
        self.assertEqual(sha256_bytes(sentinel_file.read_bytes()), sent_sha)
        self.assertEqual(len(list((fx_root / "data").iterdir())), 1)

        # Verify sanitization: no content, no absolute temp path, no private nonce in evidence
        serialized = json.dumps(ev)
        self.assertNotIn(secret_new.strip(), serialized)
        self.assertNotIn(str(self.temp_parent), serialized)
        self.assertNotIn(self.p38_session._session_nonce, serialized)

    def test_drift_before_preflight_after_staging_and_after_replace(self) -> None:
        # 1. Policy drift detected before preflight
        self._create_standard_fixture()
        plan, _, p38_app, grant_id = self._prepare_authorized_replace()
        stricter = self.policy.to_dict()
        stricter["limits"]["max_content_bytes"] = 2048
        drifted_policy = validate_execution_policy(stricter)
        ev_pol = self.adapter.execute_controlled_replace(
            test_session=self.test_session,
            fixture_id="fx-real-01",
            plan=plan,
            policy=self.policy,
            p38_approval_doc=p38_app,
            test_grant_id=grant_id,
            live_policy_provider=lambda: drifted_policy,
        )
        self.assertEqual(ev_pol["final_state"], "blocked")
        self.assertIn("POLICY_DIGEST_DRIFT", ev_pol["reason_codes"])

        # 2. Target concurrent edit AFTER staging, BEFORE os.replace -> preserves edit, cleans own staging
        fx_root, target_file, _, _ = self._create_standard_fixture(fixture_id="fx-drift-2")
        plan2, _, p38_app2, grant_id2 = self._prepare_authorized_replace(fixture_id="fx-drift-2")
        concurrent_edit = b"HUMAN_CONCURRENT_EDIT_PRESERVED\n"

        ev_stage_drift = self.adapter.execute_controlled_replace(
            test_session=self.test_session,
            fixture_id="fx-drift-2",
            plan=plan2,
            policy=self.policy,
            p38_approval_doc=p38_app2,
            test_grant_id=grant_id2,
            _test_hooks={"after_staging_before_replace": lambda: target_file.write_bytes(concurrent_edit)},
        )
        self.assertEqual(ev_stage_drift["final_state"], "failed")
        self.assertEqual(ev_stage_drift["outcome"], "failed_preflight_after_staging")
        self.assertEqual(ev_stage_drift["dispatch_count"], 0)
        self.assertTrue(ev_stage_drift["staging_created"])
        self.assertTrue(ev_stage_drift["staging_cleaned"])
        self.assertEqual(ev_stage_drift["recovery_status"], "staging_cleaned_verified")
        self.assertEqual(target_file.read_bytes(), concurrent_edit)
        self.assertEqual(len(list((fx_root / "data").iterdir())), 1)

        # 3. Concurrent edit AFTER os.replace, BEFORE post-verification -> failed, NO blind rollback
        fx_root3, target_file3, _, _ = self._create_standard_fixture(fixture_id="fx-drift-3")
        plan3, _, p38_app3, grant_id3 = self._prepare_authorized_replace(fixture_id="fx-drift-3")
        post_edit = b"POST_REPLACE_CONCURRENT_EDIT\n"

        ev_post = self.adapter.execute_controlled_replace(
            test_session=self.test_session,
            fixture_id="fx-drift-3",
            plan=plan3,
            policy=self.policy,
            p38_approval_doc=p38_app3,
            test_grant_id=grant_id3,
            _test_hooks={"after_replace_before_verify": lambda: target_file3.write_bytes(post_edit)},
        )
        self.assertEqual(ev_post["final_state"], "failed")
        self.assertEqual(ev_post["outcome"], "failed_post_verification")
        self.assertTrue(ev_post["partial_effects_detected"])
        self.assertEqual(ev_post["recovery_status"], "fixture_discard_recommended")
        self.assertEqual(target_file3.read_bytes(), post_edit)

    def test_partial_effects_staging_collision_write_error_and_replace_sharing_violation(self) -> None:
        # 1. Staging collision with existing file (O_EXCL must reject without touching existing file)
        fx_root, target_file, _, _ = self._create_standard_fixture(fixture_id="fx-col-1")
        initial_bytes = target_file.read_bytes()
        plan, _, p38_app, grant_id = self._prepare_authorized_replace(fixture_id="fx-col-1")

        ev_col = self.adapter.execute_controlled_replace(
            test_session=self.test_session,
            fixture_id="fx-col-1",
            plan=plan,
            policy=self.policy,
            p38_approval_doc=p38_app,
            test_grant_id=grant_id,
            _test_hooks={"override_staging_name": lambda: "settings.txt"},
        )
        self.assertEqual(ev_col["final_state"], "failed")
        self.assertEqual(ev_col["outcome"], "failed_staging")
        self.assertFalse(ev_col["staging_created"])
        self.assertEqual(target_file.read_bytes(), initial_bytes)

        # 2. Failure during staging write -> own staging cleaned, target untouched
        fx_root2, target_file2, _, _ = self._create_standard_fixture(fixture_id="fx-err-2")
        plan2, _, p38_app2, grant_id2 = self._prepare_authorized_replace(fixture_id="fx-err-2")

        def _io_boom() -> None:
            raise OSError("disk_full_simulated")

        ev_io = self.adapter.execute_controlled_replace(
            test_session=self.test_session,
            fixture_id="fx-err-2",
            plan=plan2,
            policy=self.policy,
            p38_approval_doc=p38_app2,
            test_grant_id=grant_id2,
            _test_hooks={"during_staging_write": _io_boom},
        )
        self.assertEqual(ev_io["final_state"], "failed")
        self.assertTrue(ev_io["staging_created"])
        self.assertTrue(ev_io["staging_cleaned"])
        self.assertEqual(ev_io["recovery_status"], "staging_cleaned_verified")
        self.assertEqual(len(list((fx_root2 / "data").iterdir())), 1)

        # 3. os.replace fails with PermissionError (sharing violation) -> staging cleaned, target preserved
        fx_root3, target_file3, _, _ = self._create_standard_fixture(fixture_id="fx-rep-3")
        initial3 = target_file3.read_bytes()
        plan3, _, p38_app3, grant_id3 = self._prepare_authorized_replace(fixture_id="fx-rep-3")

        def _sharing_err(src: Path, dst: Path) -> None:
            raise PermissionError("sharing_violation_simulated")

        ev_rep = self.adapter.execute_controlled_replace(
            test_session=self.test_session,
            fixture_id="fx-rep-3",
            plan=plan3,
            policy=self.policy,
            p38_approval_doc=p38_app3,
            test_grant_id=grant_id3,
            _test_hooks={"replace_override": _sharing_err},
        )
        self.assertEqual(ev_rep["final_state"], "failed")
        self.assertEqual(ev_rep["outcome"], "failed_replace")
        self.assertEqual(ev_rep["dispatch_count"], 1)
        self.assertTrue(ev_rep["staging_cleaned"])
        self.assertEqual(target_file3.read_bytes(), initial3)
        self.assertTrue(self.test_session.is_grant_consumed(grant_id3))
        self.assertEqual(len(list((fx_root3 / "data").iterdir())), 1)


if __name__ == "__main__":
    unittest.main()
