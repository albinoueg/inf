#!/usr/bin/env python3
"""
INF Harness — Controlled Execution Foundation Test Suite (v0.6.0 / Prompt 38).

100% offline, deterministic, in-memory unittest suite covering:
- Offline Draft 2020-12 schemas, strict parsing, and field-path redaction
- Canonical immutable FixtureActionPlan, exact UTF-8 byte digests, and preview rejection
- Static default-deny ExecutionPolicy and compiled invariants
- Syntactic target path validation and untrusted input boundary separation
- Trusted ApprovalSession issuance, forged-JSON rejection, full binding & drift detection
- UTC + monotonic expiration, clock rollback, atomic single-use consumption, session close/restart
- Sanitized ExecutionEvidence, zero real dispatches, zero filesystem/process/network side effects

NOTE on mocks/spies:
- Spies on filesystem/subprocess/socket prove that THIS foundation code performs zero real
  writes/process spawns/network calls; they do NOT prove OS sandboxing or TOCTOU elimination.
- Synthetic approval tests prove binding, origin registry, and anti-replay inside the trusted
  Python session; they do NOT prove cryptographic human identity or protection against a
  same-privilege local process.
"""

from __future__ import annotations

import copy
import json
import os
import socket
import subprocess
import sys
import threading
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List
from unittest import mock

RUNTIME_DIR = Path(__file__).resolve().parents[1]
if str(RUNTIME_DIR) not in sys.path:
    sys.path.insert(0, str(RUNTIME_DIR))

from contracts import StrictParseError, parse_json_strict, parse_yaml_strict, sha256_bytes
from execution_policy import (
    COMPILED_MAX_CONTENT_BYTES,
    CONTROLLED_EXECUTION_SCHEMA_FILES,
    CONTROLLED_EXECUTION_SCHEMAS_DIR,
    ApprovalSession,
    CanonicalFixturePlan,
    ControlledExecutionError,
    LoadedExecutionPolicy,
    build_fixture_action_plan,
    build_sanitized_plan_preview,
    compute_fixture_plan_hash,
    evaluate_policy_eligibility,
    load_controlled_execution_schemas,
    load_static_execution_policy,
    parse_untrusted_task_action_request,
    validate_controlled_contract,
    validate_execution_policy,
    validate_fixture_action_plan,
    validate_fixture_target_rel_path,
)


class _MutableClock:
    """Deterministic injectable UTC + monotonic clock pair for tests."""

    def __init__(self, start_utc: datetime, start_mono: float = 1000.0) -> None:
        self.utc = start_utc
        self.mono = start_mono

    def get_utc(self) -> datetime:
        return self.utc

    def get_mono(self) -> float:
        return self.mono

    def advance(self, seconds: float) -> None:
        self.utc = self.utc + timedelta(seconds=seconds)
        self.mono = self.mono + seconds


def _default_preconditions() -> List[str]:
    return [
        "FIXTURE_REGISTERED_IN_TRUSTED_SESSION",
        "TARGET_DIGEST_MATCHES_EXPECTED_BEFORE",
        "POLICY_AND_SOURCES_NO_DRIFT",
        "SINGLE_USE_APPROVAL_VALID",
    ]


def _default_effects() -> List[str]:
    return [
        "replace_single_existing_regular_file",
        "create_and_remove_same_dir_temp_file",
    ]


def _make_valid_setup(
    *,
    before_bytes: bytes = b'{"enabled": false}\n',
    new_content: str = '{"enabled": true}\n',
    fixture_id: str = "fx-sample-01",
    target_rel_path: str = "config/settings.json",
    source_path: str = "manifest.yaml",
    source_bytes: bytes = b"version: 1\n",
) -> tuple[LoadedExecutionPolicy, _MutableClock, ApprovalSession, CanonicalFixturePlan]:
    policy = load_static_execution_policy()
    clock = _MutableClock(datetime(2026, 12, 21, 10, 0, 0, tzinfo=timezone.utc), start_mono=1000.0)
    session = ApprovalSession(
        session_id="sess-test-01",
        clock_utc=clock.get_utc,
        clock_monotonic=clock.get_mono,
    )
    before_sha = sha256_bytes(before_bytes)
    source_sha = sha256_bytes(source_bytes)
    session.register_fixture(
        fixture_id,
        target_digests={target_rel_path: before_sha},
        source_digests={source_path: source_sha},
    )
    plan = build_fixture_action_plan(
        plan_id="plan-fx-01",
        task_id="task-fx-01",
        fixture_id=fixture_id,
        capability_id="fixture.file.replace",
        target_rel_path=target_rel_path,
        new_content=new_content,
        expected_before_sha256=before_sha,
        policy_digest=policy.policy_digest,
        preconditions=_default_preconditions(),
        allowed_effects=_default_effects(),
        source_digests=[{"path": source_path, "sha256": source_sha}],
    )
    return policy, clock, session, plan


class TestControlledContractsAndParsing(unittest.TestCase):
    """Group 1: Offline Draft 2020-12 schemas, strict parsing, limits, redacted errors."""

    def test_four_schemas_load_offline_and_block_remote_refs(self) -> None:
        schemas, registry = load_controlled_execution_schemas(CONTROLLED_EXECUTION_SCHEMAS_DIR)
        self.assertEqual(set(schemas.keys()), set(CONTROLLED_EXECUTION_SCHEMA_FILES.keys()))
        self.assertEqual(len(schemas), 4)
        with self.assertRaises(Exception):
            registry.get_or_retrieve("https://example.com/evil.schema.json")

    def test_schema_rejects_unknown_nested_fields_wrong_types_and_redacts_field_path(self) -> None:
        policy, _, _, plan = _make_valid_setup()
        raw = plan.to_dict()
        # Inject unknown nested key containing a sensitive-looking name
        raw["arguments"]["secret_backdoor_key"] = "should-not-leak"
        errs = validate_controlled_contract("fixture_action_plan", raw)
        self.assertTrue(any("ADDITIONALPROPERTIES" in e["code"] for e in errs))
        # Inject unknown top-level key and verify field_path never leaks untrusted key
        raw2 = plan.to_dict()
        raw2["user_secret_token_field"] = 123
        errs2 = validate_controlled_contract("fixture_action_plan", raw2)
        self.assertTrue(len(errs2) > 0)
        self.assertNotIn("user_secret_token_field", json.dumps(errs2))
        self.assertNotIn("should-not-leak", json.dumps(errs))

        # Wrong schema_version & type coercion rejection
        bad_pol = policy.to_dict()
        bad_pol["schema_version"] = "1"
        errs_pol = validate_controlled_contract("execution_policy", bad_pol)
        self.assertTrue(len(errs_pol) > 0)

    def test_strict_json_and_yaml_reject_duplicates_nan_and_oversize(self) -> None:
        with self.assertRaises(StrictParseError) as dup_json:
            parse_json_strict('{"a": 1, "a": 2}')
        self.assertEqual(dup_json.exception.code, "DUPLICATE_JSON_KEY")

        with self.assertRaises(StrictParseError) as nan_json:
            parse_json_strict('{"a": NaN}')
        self.assertEqual(nan_json.exception.code, "NON_FINITE_NUMBER_REJECTED")

        with self.assertRaises(StrictParseError) as dup_yaml:
            parse_yaml_strict("a: 1\na: 2\n")
        self.assertEqual(dup_yaml.exception.code, "DUPLICATE_YAML_KEY")

        with self.assertRaises(StrictParseError) as big_json:
            parse_json_strict("{" + " " * 300_000 + "}")
        self.assertEqual(big_json.exception.code, "INPUT_SIZE_EXCEEDED")


class TestCanonicalFixturePlan(unittest.TestCase):
    """Group 2: Canonical hashing, exact byte digest, immutability, preview rejection."""

    def test_plan_hash_deterministic_and_sensitive_to_every_material_field(self) -> None:
        policy, _, _, plan = _make_valid_setup()
        base = plan.to_dict()
        # Re-ordering keys yields identical canonical hash
        reordered = {k: base[k] for k in reversed(list(base.keys()))}
        self.assertEqual(compute_fixture_plan_hash(reordered), plan.plan_hash)

        # Mutating every material field changes plan_hash
        mutations = [
            {"plan_id": "plan-fx-02"},
            {"task_id": "task-fx-02"},
            {"fixture_id": "fx-sample-02"},
            {"target_rel_path": "config/other.json"},
            {"policy_digest": "f" * 64},
            {"preconditions": _default_preconditions() + ["EXTRA_PRECOND"]},
            {"allowed_effects": ["replace_single_existing_regular_file"]},
            {"source_digests": [{"path": "manifest.yaml", "sha256": "a" * 64}]},
        ]
        for patch in mutations:
            mutated = copy.deepcopy(base)
            mutated.update(patch)
            self.assertNotEqual(compute_fixture_plan_hash(mutated), plan.plan_hash)
            # Tampered plan with original plan_hash MUST be rejected (never silently re-hashed)
            with self.assertRaises(ControlledExecutionError) as ctx:
                validate_fixture_action_plan(mutated)
            self.assertEqual(ctx.exception.code, "PLAN_HASH_MISMATCH")

    def test_exact_utf8_bytes_digest_unicode_and_64kib_ceiling(self) -> None:
        policy, _, _, _ = _make_valid_setup()
        # Exact bytes (whitespace difference in JSON MUST produce different digest)
        p1 = build_fixture_action_plan(
            plan_id="p-ws-1",
            task_id="t-ws-1",
            fixture_id="fx-sample-01",
            capability_id="fixture.file.replace",
            target_rel_path="a.json",
            new_content='{"a":1}',
            expected_before_sha256="0" * 64,
            policy_digest=policy.policy_digest,
            preconditions=_default_preconditions(),
            allowed_effects=_default_effects(),
        )
        p2 = build_fixture_action_plan(
            plan_id="p-ws-1",
            task_id="t-ws-1",
            fixture_id="fx-sample-01",
            capability_id="fixture.file.replace",
            target_rel_path="a.json",
            new_content='{"a": 1}',
            expected_before_sha256="0" * 64,
            policy_digest=policy.policy_digest,
            preconditions=_default_preconditions(),
            allowed_effects=_default_effects(),
        )
        self.assertNotEqual(p1.expected_after_sha256, p2.expected_after_sha256)
        self.assertNotEqual(p1.plan_hash, p2.plan_hash)

        # Multi-byte UTF-8: 21846 copies of 'é' (2 bytes each) = 43692 bytes OK;
        # 32769 copies of 'é' = 65538 bytes > 65536 bytes MUST be rejected even though len(str) < 65536
        too_many_bytes_unicode = "é" * (COMPILED_MAX_CONTENT_BYTES // 2 + 1)
        self.assertLess(len(too_many_bytes_unicode), COMPILED_MAX_CONTENT_BYTES)
        self.assertGreater(len(too_many_bytes_unicode.encode("utf-8")), COMPILED_MAX_CONTENT_BYTES)
        with self.assertRaises(ControlledExecutionError) as exc:
            build_fixture_action_plan(
                plan_id="p-big-1",
                task_id="t-big-1",
                fixture_id="fx-sample-01",
                capability_id="fixture.file.replace",
                target_rel_path="u.txt",
                new_content=too_many_bytes_unicode,
                expected_before_sha256="0" * 64,
                policy_digest=policy.policy_digest,
                preconditions=_default_preconditions(),
                allowed_effects=_default_effects(),
            )
        self.assertEqual(exc.exception.code, "CONTENT_BYTE_LIMIT_EXCEEDED")

    def test_immutability_after_validation_and_preview_rejected_as_plan(self) -> None:
        policy, _, session, plan = _make_valid_setup()
        exported = plan.to_dict()
        exported["arguments"]["new_content"] = "MUTATED_BY_CALLER"
        exported["fixture_id"] = "evil-fixture"
        # Internal canonical plan remains completely unchanged
        self.assertEqual(plan.to_dict()["arguments"]["new_content"], '{"enabled": true}\n')
        self.assertEqual(plan.fixture_id, "fx-sample-01")

        # Preview does NOT contain raw new_content and is rejected as a canonical plan
        preview = build_sanitized_plan_preview(plan)
        self.assertTrue(preview["redacted_preview"])
        self.assertNotIn("new_content", preview)
        with self.assertRaises(ControlledExecutionError) as ctx:
            validate_fixture_action_plan(preview)
        self.assertEqual(ctx.exception.code, "PLAN_PREVIEW_NOT_CANONICAL_PLAN")

        ev = session.simulate_gate_and_consume(plan=preview, policy=policy, approval_doc=None)
        self.assertEqual(ev["execution_kind"], "blocked")
        self.assertEqual(ev["outcome"], "blocked_by_integrity")
        self.assertIn("PLAN_PREVIEW_NOT_CANONICAL_PLAN", ev["reason_codes"])


class TestClosedExecutionPolicy(unittest.TestCase):
    """Group 3: Default-deny static policy, compiled invariants, forbidden capabilities."""

    def test_static_policy_loads_and_enforces_default_deny_foundation(self) -> None:
        policy = load_static_execution_policy()
        self.assertEqual(policy.execution_environment, "synthetic_fixture_only")
        self.assertFalse(policy.corporate_repositories_writable)
        self.assertFalse(policy.operational_execution_enabled)
        self.assertEqual(policy.enabled_operational_capabilities, frozenset())
        self.assertEqual(policy.candidate_capabilities, frozenset({"fixture.file.replace"}))

    def test_malformed_or_expanded_policy_rejected_fail_closed(self) -> None:
        base = load_static_execution_policy().to_dict()
        bad_variants = [
            dict(base, default_decision="allow"),
            dict(base, execution_environment="corporate_real"),
            dict(base, corporate_repositories_writable=True),
            dict(base, operational_execution_enabled=True),
            dict(base, enabled_operational_capabilities=["fixture.file.replace"]),
            dict(base, candidate_capabilities=["command.execute"]),
            dict(base, candidate_capabilities=["fixture.file.replace", "test.run"]),
            dict(base, limits=dict(base["limits"], max_content_bytes=COMPILED_MAX_CONTENT_BYTES + 1)),
            dict(base, limits=dict(base["limits"], max_approval_ttl_seconds=301)),
            dict(base, limits=dict(base["limits"], single_use_approval_required=False)),
        ]
        for variant in bad_variants:
            with self.assertRaises(ControlledExecutionError):
                validate_execution_policy(variant)

    def test_forbidden_capabilities_and_eligibility_is_not_operational_grant(self) -> None:
        policy, _, session, plan = _make_valid_setup()
        # Eligibility returns operational_authorized=False
        elig = evaluate_policy_eligibility(
            plan, policy, trusted_fixture=session.get_trusted_fixture(plan.fixture_id)
        )
        self.assertTrue(elig.eligible)
        self.assertFalse(elig.operational_authorized)

        # Forbidden capabilities cannot even build a valid plan
        for forbidden_cap in ("command.execute", "test.run", "fixture.test.run", "corporate_write", "unknown.cap"):
            with self.assertRaises(ControlledExecutionError):
                build_fixture_action_plan(
                    plan_id="p-forb-1",
                    task_id="t-forb-1",
                    fixture_id="fx-sample-01",
                    capability_id=forbidden_cap,
                    target_rel_path="config/settings.json",
                    new_content="x",
                    expected_before_sha256="0" * 64,
                    policy_digest=policy.policy_digest,
                    preconditions=_default_preconditions(),
                    allowed_effects=_default_effects(),
                )


class TestSyntacticScopeAndUntrustedInputBoundary(unittest.TestCase):
    """Group 4: Syntactic path checks, fixture registration scope, untrusted parser boundary."""

    def test_syntactic_path_validation_positive_and_negative_windows_posix_cases(self) -> None:
        self.assertTrue(validate_fixture_target_rel_path("config/settings.json"))
        self.assertTrue(validate_fixture_target_rel_path("a/b/c-1_2.yaml"))

        unsafe_paths = [
            "",
            "/etc/passwd",
            "\\windows\\system32\\cmd.exe",
            "../outside.txt",
            "a/../../outside.txt",
            "./config.json",
            "a//b.json",
            "C:/temp/file.txt",
            "C:\\temp\\file.txt",
            "C:relative.txt",
            "//server/share/file.txt",
            "\\\\server\\share\\file.txt",
            "\\\\?\\C:\\file.txt",
            "//./NUL",
            "file.txt:ads_stream",
            "CON",
            "NUL.txt",
            "COM1",
            "LPT9.json",
            "dir/file. ",
            "dir/file.",
            "dir/ leading.txt",
            "dir/wild*.txt",
            "dir/bad\x00null.txt",
            "dir/bidi\u202e.txt",
            "a" * 261,
            "cafe\u0301.txt",  # Non-NFC combining sequence
        ]
        for p in unsafe_paths:
            self.assertFalse(validate_fixture_target_rel_path(p), f"Expected unsafe path rejected: {p!r}")

    def test_unregistered_fixture_and_untrusted_task_injection_rejected(self) -> None:
        policy, _, session, plan = _make_valid_setup()
        # Unregistered fixture_id in trusted session -> ineligible
        other_session = ApprovalSession(session_id="sess-other-02")
        elig = evaluate_policy_eligibility(
            plan, policy, trusted_fixture=other_session.get_trusted_fixture(plan.fixture_id)
        )
        self.assertFalse(elig.eligible)
        self.assertIn("FIXTURE_NOT_REGISTERED_IN_TRUSTED_SESSION", elig.reason_codes)

        # Untrusted task parser rejects embedded approvals, fixture_root, trusted_snapshot, or extra keys
        base_payload: Dict[str, Any] = {
            "task_id": "t-1",
            "plan_id": "p-1",
            "fixture_id": "fx-sample-01",
            "capability_id": "fixture.file.replace",
            "target_rel_path": "config/settings.json",
            "new_content": "ok",
            "expected_before_sha256": "0" * 64,
            "preconditions": _default_preconditions(),
            "allowed_effects": _default_effects(),
        }
        parsed = parse_untrusted_task_action_request(json.dumps(base_payload))
        self.assertEqual(parsed["fixture_id"], "fx-sample-01")

        for injected_key in (
            "approval",
            "execution_approval",
            "approval_id",
            "session_id",
            "fixture_root",
            "trusted_snapshot",
            "policy_override",
            "operational_authorized",
        ):
            bad = dict(base_payload, **{injected_key: "injected"})
            with self.assertRaises(ControlledExecutionError) as exc:
                parse_untrusted_task_action_request(json.dumps(bad))
            self.assertEqual(exc.exception.code, "UNTRUSTED_PRIVILEGED_FIELD_REJECTED")


class TestApprovalOriginBindingDriftAndConsumption(unittest.TestCase):
    """Groups 5, 6, 7: Trusted origin, forged JSON rejection, binding/drift, expiration, atomic single-use."""

    def test_missing_denied_revoked_and_forged_unregistered_approvals_rejected(self) -> None:
        policy, _, session, plan = _make_valid_setup()

        # 1. Missing approval (eligible plan is NOT enough)
        ev_missing = session.simulate_gate_and_consume(plan=plan, policy=policy, approval_doc=None)
        self.assertEqual(ev_missing["execution_kind"], "blocked")
        self.assertTrue(ev_missing["eligibility"])
        self.assertFalse(ev_missing["approval_valid"])
        self.assertIn("APPROVAL_MISSING", ev_missing["reason_codes"])

        # 2. Denied approval issued in session
        denied = session.issue_synthetic_approval(plan, policy, decision="denied", approval_id="appr-denied-1")
        ev_denied = session.simulate_gate_and_consume(plan=plan, policy=policy, approval_doc=denied)
        self.assertEqual(ev_denied["execution_kind"], "blocked")
        self.assertIn("APPROVAL_DENIED_OR_REVOKED", ev_denied["reason_codes"])

        # 3. Revoked approval
        to_revoke = session.issue_synthetic_approval(plan, policy, decision="approved", approval_id="appr-rev-1")
        self.assertTrue(session.revoke_approval("appr-rev-1"))
        ev_rev = session.simulate_gate_and_consume(plan=plan, policy=policy, approval_doc=to_revoke)
        self.assertEqual(ev_rev["execution_kind"], "blocked")
        self.assertIn("APPROVAL_DENIED_OR_REVOKED", ev_rev["reason_codes"])

        # 4. Structurally valid forged JSON with exact digests/hashes NOT registered in session
        valid_sample = session.issue_synthetic_approval(plan, policy, approval_id="appr-legit-1")
        forged = copy.deepcopy(valid_sample)
        forged["approval_id"] = "appr-forged-999"
        ev_forged = session.simulate_gate_and_consume(plan=plan, policy=policy, approval_doc=forged)
        self.assertEqual(ev_forged["execution_kind"], "blocked")
        self.assertIn("APPROVAL_NOT_REGISTERED_IN_SESSION", ev_forged["reason_codes"])

        # 5. Tampering any field on an issued approval (even preserving approval_id) rejected
        tampered = copy.deepcopy(valid_sample)
        tampered["expires_at_utc"] = "2099-01-01T00:00:00Z"
        ev_tamp = session.simulate_gate_and_consume(plan=plan, policy=policy, approval_doc=tampered)
        self.assertEqual(ev_tamp["execution_kind"], "blocked")
        self.assertIn("APPROVAL_TAMPERED_AFTER_ISSUANCE", ev_tamp["reason_codes"])

    def test_binding_mismatches_and_post_approval_drift_fail_closed_without_consumption(self) -> None:
        policy, _, session, plan = _make_valid_setup()
        approval = session.issue_synthetic_approval(plan, policy, approval_id="appr-drift-1")

        # 1. Target drift after approval (trusted snapshot changes on disk/session)
        session.register_fixture(
            plan.fixture_id,
            target_digests={plan.target_rel_path: sha256_bytes(b"human-concurrent-edit")},
            source_digests={"manifest.yaml": sha256_bytes(b"version: 1\n")},
        )
        ev_target_drift = session.simulate_gate_and_consume(plan=plan, policy=policy, approval_doc=approval)
        self.assertEqual(ev_target_drift["execution_kind"], "blocked")
        self.assertEqual(ev_target_drift["outcome"], "blocked_by_drift")
        self.assertIn("TARGET_DRIFT_DETECTED", ev_target_drift["reason_codes"])
        self.assertFalse(session.is_approval_consumed("appr-drift-1"))

        # 2. Source drift after approval
        session.register_fixture(
            plan.fixture_id,
            target_digests={plan.target_rel_path: sha256_bytes(b'{"enabled": false}\n')},
            source_digests={"manifest.yaml": sha256_bytes(b"version: 2\n")},
        )
        ev_src_drift = session.simulate_gate_and_consume(plan=plan, policy=policy, approval_doc=approval)
        self.assertEqual(ev_src_drift["execution_kind"], "blocked")
        self.assertIn("SOURCE_DRIFT_DETECTED", ev_src_drift["reason_codes"])
        self.assertFalse(session.is_approval_consumed("appr-drift-1"))

        # Restore snapshot and test plan mutation (new valid plan with different content/target)
        session.register_fixture(
            plan.fixture_id,
            target_digests={
                plan.target_rel_path: sha256_bytes(b'{"enabled": false}\n'),
                "config/other.json": sha256_bytes(b'{"enabled": false}\n'),
            },
            source_digests={"manifest.yaml": sha256_bytes(b"version: 1\n")},
        )
        other_plan = build_fixture_action_plan(
            plan_id="plan-fx-01",
            task_id="task-fx-01",
            fixture_id=plan.fixture_id,
            capability_id="fixture.file.replace",
            target_rel_path="config/other.json",
            new_content='{"enabled": true}\n',
            expected_before_sha256=sha256_bytes(b'{"enabled": false}\n'),
            policy_digest=policy.policy_digest,
            preconditions=_default_preconditions(),
            allowed_effects=_default_effects(),
            source_digests=[{"path": "manifest.yaml", "sha256": sha256_bytes(b"version: 1\n")}],
        )
        ev_plan_drift = session.simulate_gate_and_consume(plan=other_plan, policy=policy, approval_doc=approval)
        self.assertEqual(ev_plan_drift["execution_kind"], "blocked")
        self.assertEqual(ev_plan_drift["outcome"], "blocked_by_drift")
        self.assertIn("APPROVAL_PLAN_HASH_MISMATCH", ev_plan_drift["reason_codes"])
        self.assertIn("APPROVAL_TARGET_PATH_MISMATCH", ev_plan_drift["reason_codes"])
        self.assertFalse(session.is_approval_consumed("appr-drift-1"))

        # 3. Policy drift (valid stricter policy with different policy_digest)
        stricter_dict = policy.to_dict()
        stricter_dict["limits"]["max_content_bytes"] = 1024
        stricter_policy = validate_execution_policy(stricter_dict)
        ev_pol_drift = session.simulate_gate_and_consume(plan=plan, policy=stricter_policy, approval_doc=approval)
        self.assertEqual(ev_pol_drift["execution_kind"], "blocked")
        self.assertIn("POLICY_DIGEST_DRIFT", ev_pol_drift["reason_codes"])

    def test_valid_single_use_replay_expiration_rollback_session_close_and_post_consume_error(self) -> None:
        policy, clock, session, plan = _make_valid_setup()

        # Duplicate approval_id rejected
        approval = session.issue_synthetic_approval(plan, policy, ttl_seconds=60, approval_id="appr-once-1")
        with self.assertRaises(ControlledExecutionError) as dup_exc:
            session.issue_synthetic_approval(plan, policy, ttl_seconds=60, approval_id="appr-once-1")
        self.assertEqual(dup_exc.exception.code, "DUPLICATE_APPROVAL_ID")

        # Valid consumption succeeds once (simulated only, operational_authorized=False)
        ev_ok = session.simulate_gate_and_consume(plan=plan, policy=policy, approval_doc=approval)
        self.assertEqual(ev_ok["execution_kind"], "simulated")
        self.assertEqual(ev_ok["outcome"], "simulated_consumption_completed")
        self.assertTrue(ev_ok["eligibility"])
        self.assertTrue(ev_ok["approval_valid"])
        self.assertTrue(ev_ok["simulated_consumption"])
        self.assertFalse(ev_ok["operational_authorized"])
        self.assertEqual(ev_ok["dispatch_count"], 0)
        self.assertFalse(ev_ok["real_side_effects"])
        self.assertTrue(session.is_approval_consumed("appr-once-1"))

        # Replay / double-consume rejected
        ev_replay = session.simulate_gate_and_consume(plan=plan, policy=policy, approval_doc=approval)
        self.assertEqual(ev_replay["execution_kind"], "blocked")
        self.assertIn("APPROVAL_ALREADY_CONSUMED", ev_replay["reason_codes"])

        # Post-consume exception keeps approval permanently consumed (fail-closed, zero retry)
        approval_err = session.issue_synthetic_approval(plan, policy, ttl_seconds=60, approval_id="appr-err-1")

        def _boom() -> None:
            raise RuntimeError("simulated-post-consume-fault")

        ev_fault = session.simulate_gate_and_consume(
            plan=plan, policy=policy, approval_doc=approval_err, post_consume_hook=_boom
        )
        self.assertEqual(ev_fault["execution_kind"], "blocked")
        self.assertTrue(ev_fault["simulated_consumption"])
        self.assertIn("POST_CONSUME_ERROR_APPROVAL_REMAINS_CONSUMED", ev_fault["reason_codes"])
        self.assertTrue(session.is_approval_consumed("appr-err-1"))
        # Retry after fault MUST be rejected as already consumed
        ev_retry = session.simulate_gate_and_consume(plan=plan, policy=policy, approval_doc=approval_err)
        self.assertIn("APPROVAL_ALREADY_CONSUMED", ev_retry["reason_codes"])

        # Expiration at exact boundary (now == expires -> expired)
        approval_exp = session.issue_synthetic_approval(plan, policy, ttl_seconds=30, approval_id="appr-exp-1")
        clock.advance(30)
        ev_exp = session.simulate_gate_and_consume(plan=plan, policy=policy, approval_doc=approval_exp)
        self.assertEqual(ev_exp["execution_kind"], "blocked")
        self.assertIn("APPROVAL_EXPIRED", ev_exp["reason_codes"])

        # Clock rollback rejected conservatively (cannot extend validity by rewinding UTC clock)
        approval_rb = session.issue_synthetic_approval(plan, policy, ttl_seconds=60, approval_id="appr-rb-1")
        clock.utc = clock.utc - timedelta(seconds=10)
        ev_rb = session.simulate_gate_and_consume(plan=plan, policy=policy, approval_doc=approval_rb)
        self.assertEqual(ev_rb["execution_kind"], "blocked")
        self.assertIn("CLOCK_ROLLBACK_DETECTED", ev_rb["reason_codes"])
        clock.utc = clock.utc + timedelta(seconds=10)  # restore UTC

        # Cross-session / restarted session cannot accept prior approval
        restarted_session = ApprovalSession(
            session_id="sess-test-01",  # Even with same session_id, new private nonce & empty registry
            clock_utc=clock.get_utc,
            clock_monotonic=clock.get_mono,
        )
        restarted_session.register_fixture(
            plan.fixture_id,
            target_digests={plan.target_rel_path: sha256_bytes(b'{"enabled": false}\n')},
            source_digests={"manifest.yaml": sha256_bytes(b"version: 1\n")},
        )
        ev_cross = restarted_session.simulate_gate_and_consume(plan=plan, policy=policy, approval_doc=approval_rb)
        self.assertEqual(ev_cross["execution_kind"], "blocked")
        self.assertIn("APPROVAL_NOT_REGISTERED_IN_SESSION", ev_cross["reason_codes"])

        # Closing session invalidates remaining approvals immediately
        session.close()
        self.assertTrue(session.is_closed)
        ev_closed = session.simulate_gate_and_consume(plan=plan, policy=policy, approval_doc=approval_rb)
        self.assertEqual(ev_closed["execution_kind"], "blocked")
        self.assertIn("SESSION_CLOSED", ev_closed["reason_codes"])

    def test_concurrent_consumption_is_atomic_single_use(self) -> None:
        policy, _, session, plan = _make_valid_setup()
        approval = session.issue_synthetic_approval(plan, policy, ttl_seconds=60, approval_id="appr-race-1")
        results: List[Dict[str, Any]] = []
        barrier = threading.Barrier(6)

        def _worker() -> None:
            barrier.wait()
            results.append(session.simulate_gate_and_consume(plan=plan, policy=policy, approval_doc=approval))

        threads = [threading.Thread(target=_worker) for _ in range(6)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        succeeded = [r for r in results if r["execution_kind"] == "simulated"]
        blocked = [r for r in results if r["execution_kind"] == "blocked"]
        self.assertEqual(len(succeeded), 1)
        self.assertEqual(len(blocked), 5)
        for b in blocked:
            self.assertIn("APPROVAL_ALREADY_CONSUMED", b["reason_codes"])


class TestEvidenceSanitizationAndZeroRealSideEffects(unittest.TestCase):
    """Group 8: Evidence sanitization, no secret/nonce/content leak, zero OS side-effect calls."""

    def test_evidence_never_leaks_content_nonce_or_invalid_user_input_and_zero_os_calls(self) -> None:
        secret_content = "SUPER_SECRET_FIXTURE_PAYLOAD_DO_NOT_LEAK_12345"
        policy, _, session, plan = _make_valid_setup(new_content=secret_content)
        private_nonce = session._session_nonce

        # Spy on filesystem write, subprocess, and socket calls to verify zero invocations
        with (
            mock.patch.object(os, "replace", side_effect=AssertionError("os.replace must not be called")),
            mock.patch.object(Path, "write_bytes", side_effect=AssertionError("write_bytes must not be called")),
            mock.patch.object(Path, "write_text", side_effect=AssertionError("write_text must not be called")),
            mock.patch.object(subprocess, "run", side_effect=AssertionError("subprocess.run must not be called")),
            mock.patch.object(subprocess, "Popen", side_effect=AssertionError("subprocess.Popen must not be called")),
            mock.patch.object(socket, "create_connection", side_effect=AssertionError("network must not be called")),
        ):
            approval = session.issue_synthetic_approval(plan, policy, approval_id="appr-safe-1")
            ev = session.simulate_gate_and_consume(plan=plan, policy=policy, approval_doc=approval)

        serialized_approval = json.dumps(approval)
        serialized_ev = json.dumps(ev)
        self.assertNotIn(secret_content, serialized_approval)
        self.assertNotIn(secret_content, serialized_ev)
        self.assertNotIn(private_nonce, serialized_approval)
        self.assertNotIn(private_nonce, serialized_ev)
        self.assertFalse(ev["operational_authorized"])
        self.assertEqual(ev["dispatch_count"], 0)
        self.assertFalse(ev["real_side_effects"])

        # Invalid untrusted approval_id is never echoed in evidence
        ev_bad = session.simulate_gate_and_consume(
            plan="not-a-plan",
            policy=policy,
            approval_doc={"approval_id": "../evil-bearer-token-echo"},
        )
        self.assertIsNone(ev_bad["approval_id"])
        self.assertIsNone(ev_bad["task_id"])
        self.assertNotIn("evil-bearer-token-echo", json.dumps(ev_bad))


if __name__ == "__main__":
    unittest.main()
