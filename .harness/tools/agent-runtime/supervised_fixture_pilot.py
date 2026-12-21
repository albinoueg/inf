#!/usr/bin/env python3
"""
INF Harness — Supervised Controlled Execution Pilot (v0.6.0 / Prompt 41).

Implements ONLY Alternative A (write-only) for the strictly fixed scenario:
  - pilot_id: `fixture_01_controlled_replace`
  - capability_id: `fixture.file.replace`
  - execution_environment: `synthetic_fixture_only`
  - authorization_scope: `p41_supervised_fixture_pilot_only`
  - operational_authorized: False
  - human_identity_verified: False

Security & Governance Invariants:
- Requires an interactive local console (`stdin.isatty()` and `stdout.isatty()`) BEFORE
  creating any disposable synthetic fixture on disk.
- Verifies `.harness/config.yaml` invariants (`runtime_enabled: false`,
  `default_mode: read-only`, `outside_workspace: denied`, `production_access: denied`)
  and P38 static execution policy (`executor_enabled: false`,
  `operational_execution_enabled: false`).
- Uses an ephemeral in-memory session (`SupervisedFixturePilotSession`) with a private
  nonce, per-session interactive challenge (`APROVAR <challenge>` / `NEGAR`), short TTL
  (180s <= 300s) checked with UTC + monotonic clock, and single-use atomic consumption
  protected by a lock.
- Rejects P38 approvals, P39 dev-test grants, P40 grants, forged JSON dicts, and plan
  previews as pilot approval tokens.
- Reuses `FixtureConfinementGuard` and `FixtureWriteAdapter._execute_physical_replace_core`
  from P39 (`fixture_executor.py`) for staging, preflight, single `os.replace`, and
  independent post-verification.
- NEVER invokes subprocesses, shell commands, P40 test runner, `command.execute`,
  network APIs, or corporate repositories.
- Emits sanitized evidence validated offline against
  `supervised-fixture-pilot-evidence.schema.json`.
"""

from __future__ import annotations

import hmac
import json
import re
import secrets
import shutil
import sys
import tempfile
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, TextIO, Tuple

import yaml
from jsonschema import Draft202012Validator
from referencing import Registry, Resource

from contracts import ContractError, sha256_bytes
from execution_policy import (
    ControlledExecutionError,
    CanonicalFixturePlan,
    LoadedExecutionPolicy,
    TrustedFixtureRecord,
    build_fixture_action_plan,
    evaluate_policy_eligibility,
    load_static_execution_policy,
    validate_fixture_action_plan,
)
from fixture_executor import (
    ConfinementError,
    FileIdentity,
    FixtureConfinementGuard,
    FixtureWriteAdapter,
    RegisteredPhysicalFixture,
    _PhysicalReplaceOutcome,
)


# ---------------------------------------------------------------------------
# Closed Scenario Constants (Alternative A — Write-Only)
# ---------------------------------------------------------------------------

PILOT_ID = "fixture_01_controlled_replace"
ALLOWED_PILOT_IDS = frozenset({PILOT_ID})

PILOT_CAPABILITY_ID = "fixture.file.replace"
PILOT_EXECUTION_ENVIRONMENT = "synthetic_fixture_only"
PILOT_AUTH_SCOPE = "p41_supervised_fixture_pilot_only"
PILOT_APPROVAL_ORIGIN = "local_interactive_console"

TARGET_REL_PATH = "data/settings.txt"
MANIFEST_REL_PATH = "manifest.txt"
SENTINEL_REL_PATH = "sentinel.txt"

BEFORE_TEXT = "mode=initial\n"
AFTER_TEXT = "mode=verified\n"
BEFORE_BYTES = BEFORE_TEXT.encode("utf-8")
AFTER_BYTES = AFTER_TEXT.encode("utf-8")
MANIFEST_TEXT = "fixture=fixture_01_controlled_replace\nkind=synthetic_disposable\nversion=1\n"
SENTINEL_TEXT = "sentinel=immutable_synthetic_guard\n"

APPROVAL_TTL_SECONDS = 180
MAX_APPROVAL_TTL_SECONDS = 300

PILOT_EVIDENCE_SCHEMA_FILE = (
    Path(__file__).resolve().parents[2]
    / "runtime"
    / "controlled-execution"
    / "schemas"
    / "supervised-fixture-pilot-evidence.schema.json"
)

SAFE_ID_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9._-]{1,63}$")
SAFE_SLUG_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,63}$")
SHA256_HEX_RE = re.compile(r"^[0-9a-f]{64}$")
CODE_TOKEN_RE = re.compile(r"^[A-Z][A-Z0-9_]{1,63}$")
ABS_PATH_LEAK_RE = re.compile(
    r"(?:[A-Za-z]:\\|[A-Za-z]:/|\\\\|/Users/|/home/|/tmp/|AppData\\Local\\Temp)",
    re.IGNORECASE,
)

EXIT_PILOT_OK = 0
EXIT_PILOT_BLOCKED_OR_FAILED = 1


# ---------------------------------------------------------------------------
# Offline Schema Loader & Semantic Validator
# ---------------------------------------------------------------------------

def _default_utc_clock() -> datetime:
    return datetime.now(timezone.utc)


def _format_utc(dt: datetime) -> str:
    if dt.tzinfo is None:
        raise ControlledExecutionError("NAIVE_DATETIME_FORBIDDEN", "validation")
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _load_pilot_evidence_schema() -> Dict[str, Any]:
    if not PILOT_EVIDENCE_SCHEMA_FILE.is_file():
        raise ControlledExecutionError("P41_EVIDENCE_SCHEMA_MISSING", "schema")
    return json.loads(PILOT_EVIDENCE_SCHEMA_FILE.read_text(encoding="utf-8"))


def _build_offline_validator(schema: Dict[str, Any]) -> Draft202012Validator:
    def _reject_remote_retrieve(uri: str) -> Resource[Any]:
        raise ControlledExecutionError("REMOTE_SCHEMA_REF_FORBIDDEN", "schema")

    registry: Registry[Any] = Registry(retrieve=_reject_remote_retrieve)
    if "$id" in schema:
        registry = registry.with_resource(schema["$id"], Resource.from_contents(schema))
    return Draft202012Validator(schema, registry=registry)


def validate_supervised_pilot_evidence(instance: Any) -> List[Dict[str, str]]:
    """
    Validate a P41 supervised fixture pilot evidence payload offline against
    `supervised-fixture-pilot-evidence.schema.json` plus strict semantic invariants.
    """
    errors: List[Dict[str, str]] = []
    if not isinstance(instance, dict):
        return [{"code": "EVIDENCE_NOT_OBJECT", "category": "validation"}]

    schema = _load_pilot_evidence_schema()
    validator = _build_offline_validator(schema)
    for err in sorted(validator.iter_errors(instance), key=lambda e: list(e.path)):
        path_str = ".".join(str(p) for p in err.path) or "root"
        errors.append(
            {
                "code": f"SCHEMA_VIOLATION:{path_str}",
                "category": "schema",
            }
        )
    if errors:
        return errors

    # Mandatory non-escalation and non-isolation constants
    if instance["operational_authorized"] is not False:
        errors.append({"code": "OPERATIONAL_AUTHORIZED_MUST_BE_FALSE", "category": "security"})
    if instance["human_identity_verified"] is not False:
        errors.append({"code": "HUMAN_IDENTITY_VERIFIED_MUST_BE_FALSE", "category": "security"})
    if (
        instance["network_isolation_verified"] is not False
        or instance["filesystem_sandbox_verified"] is not False
        or instance["full_host_isolation_verified"] is not False
    ):
        errors.append({"code": "UNVERIFIED_ISOLATION_CLAIM_FORBIDDEN", "category": "security"})

    final_state = instance["final_state"]
    outcome = instance["outcome"]
    exec_kind = instance["execution_kind"]
    auth_scope = instance["authorization_scope"]
    app_origin = instance["approval_origin"]
    decision = instance["pilot_approval_decision"]
    consumed = instance["pilot_approval_consumed"]
    dispatch_count = instance["dispatch_count"]
    effect_status = instance["effect_status"]
    fixture_created = instance["fixture_created"]
    staging_created = instance["staging_created"]
    staging_cleaned = instance["staging_cleaned"]
    partial_effects = instance["partial_effects_detected"]
    verif_status = instance["verification_status"]
    recovery_status = instance["recovery_status"]
    cleanup_ok = instance["fixture_cleanup_verified"]
    before_sha = instance["before_sha256"]
    exp_after_sha = instance["expected_after_sha256"]
    obs_after_sha = instance["observed_after_sha256"]

    # Sanitization check: no absolute filesystem paths anywhere in string fields
    for k, v in instance.items():
        if isinstance(v, str) and ABS_PATH_LEAK_RE.search(v):
            errors.append({"code": f"ABSOLUTE_PATH_LEAK:{k}", "category": "sanitization"})

    # Global invariant for unchanged_verified (read-only negative postcondition)
    if verif_status == "unchanged_verified":
        if (
            not fixture_created
            or dispatch_count != 0
            or staging_created
            or staging_cleaned
            or consumed
            or auth_scope != "none"
            or exec_kind != "blocked"
            or before_sha is None
            or obs_after_sha is None
            or obs_after_sha != before_sha
            or not instance["sentinel_preserved"]
            or not instance["manifest_unchanged_except_target"]
        ):
            errors.append({"code": "UNCHANGED_VERIFIED_INVARIANT_VIOLATION", "category": "semantic"})

    if final_state == "completed":
        if outcome != "fixture_write_verified":
            errors.append({"code": "COMPLETED_REQUIRES_VERIFIED_OUTCOME", "category": "semantic"})
        if exec_kind != "controlled_fixture_write":
            errors.append({"code": "COMPLETED_REQUIRES_CONTROLLED_WRITE_KIND", "category": "semantic"})
        if auth_scope != PILOT_AUTH_SCOPE:
            errors.append({"code": "COMPLETED_REQUIRES_P41_AUTH_SCOPE", "category": "semantic"})
        if app_origin != PILOT_APPROVAL_ORIGIN:
            errors.append({"code": "COMPLETED_REQUIRES_LOCAL_CONSOLE_ORIGIN", "category": "semantic"})
        if not instance["interactive_console_verified"] or not instance["operator_confirmation_recorded"]:
            errors.append({"code": "COMPLETED_REQUIRES_INTERACTIVE_CONFIRMATION", "category": "semantic"})
        if not instance["policy_eligible"] or decision != "approved" or not consumed:
            errors.append({"code": "COMPLETED_REQUIRES_CONSUMED_APPROVAL", "category": "semantic"})
        if dispatch_count != 1 or effect_status != "observed":
            errors.append({"code": "COMPLETED_REQUIRES_SINGLE_OBSERVED_DISPATCH", "category": "semantic"})
        if not fixture_created or not staging_created or not staging_cleaned or partial_effects:
            errors.append({"code": "COMPLETED_REQUIRES_CLEAN_STAGING_AND_FIXTURE", "category": "semantic"})
        if verif_status != "passed" or recovery_status != "fixture_discarded_verified" or not cleanup_ok:
            errors.append({"code": "COMPLETED_REQUIRES_PASSED_VERIFY_AND_CLEANUP", "category": "semantic"})
        if not instance["sentinel_preserved"] or not instance["manifest_unchanged_except_target"]:
            errors.append({"code": "COMPLETED_REQUIRES_SENTINEL_AND_MANIFEST_INTACT", "category": "semantic"})
        if not (before_sha and exp_after_sha and obs_after_sha):
            errors.append({"code": "COMPLETED_REQUIRES_ALL_DIGESTS", "category": "semantic"})
        elif obs_after_sha != exp_after_sha or obs_after_sha == before_sha:
            errors.append({"code": "COMPLETED_DIGEST_INVARIANT_VIOLATION", "category": "semantic"})
        for req_non_null in (
            "task_id",
            "plan_id",
            "plan_hash",
            "policy_digest",
            "fixture_id",
            "session_id",
            "approval_id",
            "target_rel_path",
            "capability_id",
        ):
            if instance[req_non_null] is None:
                errors.append({"code": f"COMPLETED_NULL_FIELD:{req_non_null}", "category": "semantic"})

    elif final_state == "blocked":
        if exec_kind != "blocked":
            errors.append({"code": "BLOCKED_REQUIRES_BLOCKED_KIND", "category": "semantic"})
        if not outcome.startswith("blocked_"):
            errors.append({"code": "BLOCKED_REQUIRES_BLOCKED_OUTCOME", "category": "semantic"})
        if dispatch_count != 0 or effect_status != "none":
            errors.append({"code": "BLOCKED_MUST_HAVE_ZERO_DISPATCH_AND_EFFECT", "category": "semantic"})
        if staging_created or staging_cleaned or partial_effects:
            errors.append({"code": "BLOCKED_MUST_NOT_CREATE_STAGING", "category": "semantic"})
        if consumed:
            errors.append({"code": "BLOCKED_MUST_NOT_CONSUME_APPROVAL", "category": "semantic"})
        if auth_scope != "none":
            errors.append({"code": "BLOCKED_REQUIRES_NONE_AUTH_SCOPE", "category": "semantic"})
        if not fixture_created:
            if verif_status != "not_run" or obs_after_sha is not None or instance["manifest_unchanged_except_target"] or instance["sentinel_preserved"]:
                errors.append({"code": "NO_FIXTURE_MUST_NOT_CLAIM_VERIFICATION", "category": "semantic"})
        else:
            if outcome in {
                "blocked_by_operator_denial",
                "blocked_by_expiration",
                "blocked_by_invalid_confirmation",
                "blocked_by_policy",
            }:
                if verif_status != "unchanged_verified":
                    errors.append({"code": "NEGATIVE_POST_SETUP_REQUIRES_UNCHANGED_VERIFIED", "category": "semantic"})
                if not cleanup_ok or recovery_status != "fixture_discarded_verified":
                    errors.append({"code": "BLOCKED_POST_SETUP_REQUIRES_VERIFIED_CLEANUP", "category": "semantic"})
            elif verif_status not in {"not_run", "unchanged_verified"}:
                errors.append({"code": "BLOCKED_INVALID_VERIFICATION_STATUS", "category": "semantic"})
        if outcome == "blocked_non_interactive_console":
            if (
                instance["interactive_console_verified"]
                or fixture_created
                or instance["operator_confirmation_recorded"]
                or decision != "not_requested"
            ):
                errors.append({"code": "NON_INTERACTIVE_BLOCK_INVARIANT_VIOLATION", "category": "semantic"})
        if outcome == "blocked_by_operator_denial" and decision != "denied":
            errors.append({"code": "OPERATOR_DENIAL_REQUIRES_DENIED_DECISION", "category": "semantic"})
        if outcome == "blocked_by_invalid_confirmation" and decision != "invalid":
            errors.append({"code": "INVALID_CONFIRMATION_REQUIRES_INVALID_DECISION", "category": "semantic"})
        if outcome == "blocked_by_expiration" and decision != "expired":
            errors.append({"code": "EXPIRATION_BLOCK_REQUIRES_EXPIRED_DECISION", "category": "semantic"})
        if fixture_created and cleanup_ok and recovery_status != "fixture_discarded_verified":
            errors.append({"code": "BLOCKED_CLEANED_FIXTURE_RECOVERY_MISMATCH", "category": "semantic"})

    elif final_state == "failed":
        if not outcome.startswith("failed_"):
            errors.append({"code": "FAILED_REQUIRES_FAILED_OUTCOME", "category": "semantic"})
        if exec_kind == "blocked":
            if dispatch_count != 0 or staging_created or staging_cleaned or consumed or auth_scope != "none":
                errors.append({"code": "FAILED_BLOCKED_PATH_MUST_HAVE_ZERO_ADAPTER_EFFECTS", "category": "semantic"})
            if outcome not in {"failed_post_verification", "failed_cleanup_unverified", "failed_unknown_effect"}:
                errors.append({"code": "FAILED_BLOCKED_PATH_INVALID_OUTCOME", "category": "semantic"})
        elif exec_kind != "controlled_fixture_write":
            errors.append({"code": "FAILED_REQUIRES_VALID_EXECUTION_KIND", "category": "semantic"})

    return errors


# ---------------------------------------------------------------------------
# Workspace Config Invariant Check (Read-Only)
# ---------------------------------------------------------------------------

def _verify_harness_config_invariants(workspace_root: Path) -> Optional[str]:
    """
    Verify `.harness/config.yaml` preserves global disabled/read-only invariants.
    Returns None when valid, or a sanitized error code when violated.
    """
    cfg_path = workspace_root / ".harness" / "config.yaml"
    if not cfg_path.is_file():
        return "HARNESS_CONFIG_MISSING"
    try:
        data = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    except Exception:
        return "HARNESS_CONFIG_PARSE_ERROR"
    if not isinstance(data, dict):
        return "HARNESS_CONFIG_INVALID_ROOT"
    harness = data.get("harness")
    perms = data.get("permissions")
    if not isinstance(harness, dict) or not isinstance(perms, dict):
        return "HARNESS_CONFIG_MISSING_SECTIONS"
    if harness.get("runtime_enabled") is not False:
        return "HARNESS_RUNTIME_ENABLED_DRIFT"
    if perms.get("default_mode") != "read-only":
        return "HARNESS_DEFAULT_MODE_DRIFT"
    fs = perms.get("filesystem")
    net = perms.get("network")
    if not isinstance(fs, dict) or fs.get("outside_workspace") != "denied":
        return "HARNESS_OUTSIDE_WORKSPACE_DRIFT"
    if not isinstance(net, dict) or net.get("production_access") != "denied":
        return "HARNESS_PRODUCTION_ACCESS_DRIFT"
    return None


def _is_interactive_console(stdin: Optional[TextIO], stdout: Optional[TextIO]) -> bool:
    """Return True strictly when both stdin and stdout are open interactive TTYs."""
    if stdin is None or stdout is None:
        return False
    if getattr(stdin, "closed", False) or getattr(stdout, "closed", False):
        return False
    in_isatty = getattr(stdin, "isatty", None)
    out_isatty = getattr(stdout, "isatty", None)
    if not callable(in_isatty) or not callable(out_isatty):
        return False
    try:
        return bool(in_isatty()) and bool(out_isatty())
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Internal Non-Transferable P41 Approval Entry & Ephemeral Session
# ---------------------------------------------------------------------------

@dataclass
class _P41ApprovalEntry:
    """Private in-memory single-use approval bound to a live SupervisedFixturePilotSession."""

    approval_id: str
    session_id: str
    _session_nonce: str
    pilot_id: str
    fixture_id: str
    target_rel_path: str
    plan_hash: str
    policy_digest: str
    expected_before_sha256: str
    expected_after_sha256: str
    root_identity: FileIdentity
    target_identity: FileIdentity
    issued_at_utc: datetime
    expires_at_utc: datetime
    issued_mono: float
    expires_mono: float
    consumed: bool = False
    revoked: bool = False


class SupervisedFixturePilotSession:
    """
    Ephemeral in-memory session for Prompt 41 supervised fixture pilot.

    - Owns a private `_session_nonce` that is never serialized or emitted.
    - Serializes approval registration, validation, atomic single-use consumption,
      and physical replace dispatch under `self._lock`.
    - Rejects any foreign approval/grant (P38 approval dict, P39 grant id, P40 grant,
      forged JSON, preview dict, or entry from another session).
    """

    def __init__(
        self,
        *,
        clock_utc: Optional[Callable[[], datetime]] = None,
        clock_monotonic: Optional[Callable[[], float]] = None,
        adapter: Optional[FixtureWriteAdapter] = None,
    ) -> None:
        self._session_nonce: str = secrets.token_hex(16)
        self.session_id: str = f"p41-sess-{secrets.token_hex(6)}"
        self._clock_utc: Callable[[], datetime] = clock_utc or _default_utc_clock
        self._clock_monotonic: Callable[[], float] = clock_monotonic or time.monotonic
        self._adapter: FixtureWriteAdapter = adapter or FixtureWriteAdapter()
        self._lock = threading.Lock()
        self._entries: Dict[str, _P41ApprovalEntry] = {}
        self._closed: bool = False
        self._evidence_seq: int = 0

    @property
    def is_closed(self) -> bool:
        with self._lock:
            return self._closed

    def close(self) -> None:
        with self._lock:
            self._closed = True
            for entry in self._entries.values():
                entry.revoked = True

    def now_utc_safe(self) -> datetime:
        dt = self._clock_utc()
        if not isinstance(dt, datetime) or dt.tzinfo is None:
            raise ControlledExecutionError("INVALID_CLOCK_VALUE", "validation")
        return dt.astimezone(timezone.utc)

    def now_mono_safe(self) -> float:
        return float(self._clock_monotonic())

    def next_evidence_id(self) -> str:
        with self._lock:
            self._evidence_seq += 1
            return f"p41-ev-{self._evidence_seq:04d}-{secrets.token_hex(4)}"

    def _register_interactive_approval(
        self,
        *,
        pilot_id: str,
        plan: CanonicalFixturePlan,
        policy: LoadedExecutionPolicy,
        reg: RegisteredPhysicalFixture,
        target_identity: FileIdentity,
        issued_at_utc: datetime,
        expires_at_utc: datetime,
        issued_mono: float,
        expires_mono: float,
    ) -> _P41ApprovalEntry:
        with self._lock:
            if self._closed:
                raise ControlledExecutionError("SESSION_CLOSED", "session")
            approval_id = f"p41-app-{secrets.token_hex(6)}"
            entry = _P41ApprovalEntry(
                approval_id=approval_id,
                session_id=self.session_id,
                _session_nonce=self._session_nonce,
                pilot_id=pilot_id,
                fixture_id=reg.fixture_id,
                target_rel_path=plan.target_rel_path,
                plan_hash=plan.plan_hash,
                policy_digest=policy.policy_digest,
                expected_before_sha256=plan.expected_before_sha256,
                expected_after_sha256=plan.expected_after_sha256,
                root_identity=reg.root_identity,
                target_identity=target_identity,
                issued_at_utc=issued_at_utc,
                expires_at_utc=expires_at_utc,
                issued_mono=issued_mono,
                expires_mono=expires_mono,
                consumed=False,
                revoked=False,
            )
            self._entries[approval_id] = entry
            return entry

    def dispatch_with_approval(
        self,
        approval_token: Any,
        *,
        plan: Any,
        policy: Any,
        reg: RegisteredPhysicalFixture,
        guard: FixtureConfinementGuard,
        live_policy_provider: Optional[Callable[[], LoadedExecutionPolicy]] = None,
        hooks: Optional[Mapping[str, Callable[..., Any]]] = None,
    ) -> Tuple[Optional[_PhysicalReplaceOutcome], Optional[Tuple[str, List[str], bool]]]:
        """
        Strict single-use dispatch gate for P41.

        Returns:
          - `(core_outcome, None)` when approval was atomically consumed and
            `_execute_physical_replace_core` ran.
          - `(None, (blocked_outcome, reason_codes, consumed_flag))` when blocked
            prior to physical staging/replace (zero writes, zero dispatches).
        """
        with self._lock:
            if self._closed:
                return None, ("blocked_by_session", ["SESSION_CLOSED"], False)

            if not isinstance(policy, LoadedExecutionPolicy):
                return None, ("blocked_by_policy", ["VALIDATED_POLICY_REQUIRED"], False)

            try:
                live_policy = (
                    live_policy_provider() if live_policy_provider is not None else load_static_execution_policy()
                )
            except ControlledExecutionError as exc:
                return None, ("blocked_by_policy", [exc.code], False)

            if not hmac.compare_digest(live_policy.policy_digest, policy.policy_digest):
                return None, ("blocked_by_drift", ["POLICY_DIGEST_DRIFT"], False)

            if isinstance(plan, Mapping) and "redacted_preview" in plan:
                return None, ("blocked_by_approval", ["PLAN_PREVIEW_NOT_CANONICAL_PLAN"], False)
            if not isinstance(plan, CanonicalFixturePlan):
                return None, ("blocked_by_approval", ["CANONICAL_PLAN_REQUIRED"], False)
            try:
                validate_fixture_action_plan(plan.to_dict())
            except ControlledExecutionError as exc:
                return None, ("blocked_by_approval", [exc.code], False)

            # Reject foreign approvals/grants (P38 dicts, P39/P40 grant IDs, forged objects)
            if not isinstance(approval_token, _P41ApprovalEntry):
                return None, ("blocked_by_approval", ["P41_INTERNAL_APPROVAL_REQUIRED"], False)

            registered = self._entries.get(approval_token.approval_id)
            if (
                registered is None
                or registered is not approval_token
                or registered.session_id != self.session_id
                or not hmac.compare_digest(registered._session_nonce, self._session_nonce)
            ):
                return None, ("blocked_by_approval", ["P41_APPROVAL_SESSION_MISMATCH"], False)

            if registered.revoked:
                return None, ("blocked_by_approval", ["P41_APPROVAL_REVOKED"], False)
            if registered.consumed:
                return None, ("blocked_by_approval", ["P41_APPROVAL_ALREADY_CONSUMED"], False)

            try:
                now_utc = self.now_utc_safe()
                now_mono = self.now_mono_safe()
            except (ControlledExecutionError, TypeError, ValueError):
                return None, ("blocked_by_session", ["INVALID_CLOCK_VALUE"], False)

            if now_utc < registered.issued_at_utc or now_mono < registered.issued_mono:
                return None, ("blocked_by_expiration", ["CLOCK_ROLLBACK_DETECTED"], False)
            if now_utc >= registered.expires_at_utc or now_mono >= registered.expires_mono:
                return None, ("blocked_by_expiration", ["P41_APPROVAL_EXPIRED"], False)

            # Revalidate confinement & live manifest before consumption
            if reg.fixture_id != plan.fixture_id or plan.target_rel_path not in reg.allowed_targets:
                return None, ("blocked_by_confinement", ["FIXTURE_TARGET_BINDING_MISMATCH"], False)

            try:
                pre_manifest = guard.snapshot_manifest(reg.root_path, reg.root_identity)
            except ConfinementError as exc:
                return None, ("blocked_by_confinement", [exc.code], False)

            m_err = self._adapter._verify_manifest_unchanged_except_target(
                reg.baseline_manifest, pre_manifest, allowed_target_rel_path=plan.target_rel_path
            )
            if m_err is not None:
                return None, ("blocked_by_drift", [m_err], False)

            if plan.target_rel_path not in pre_manifest.files:
                return None, ("blocked_by_confinement", ["TARGET_MISSING_IN_FIXTURE"], False)
            live_target = pre_manifest.files[plan.target_rel_path]
            if not hmac.compare_digest(live_target.sha256, plan.expected_before_sha256):
                return None, ("blocked_by_drift", ["TARGET_DRIFT_DETECTED"], False)

            plan_dict = plan.to_dict()
            for src in plan_dict["source_digests"]:
                sp = src["path"]
                if sp not in pre_manifest.files or not hmac.compare_digest(
                    pre_manifest.files[sp].sha256, src["sha256"]
                ):
                    return None, ("blocked_by_drift", ["SOURCE_DRIFT_DETECTED"], False)

            trusted_live = TrustedFixtureRecord(
                fixture_id=reg.fixture_id,
                target_digests={t: pre_manifest.files[t].sha256 for t in reg.allowed_targets if t in pre_manifest.files},
                source_digests={s: pre_manifest.files[s].sha256 for s in reg.source_rel_paths if s in pre_manifest.files},
            )
            elig = evaluate_policy_eligibility(plan, live_policy, trusted_fixture=trusted_live)
            if not elig.eligible:
                return None, ("blocked_by_policy", list(elig.reason_codes), False)

            # Strict binding verification
            if (
                registered.pilot_id != PILOT_ID
                or registered.fixture_id != plan.fixture_id
                or registered.target_rel_path != plan.target_rel_path
                or not hmac.compare_digest(registered.plan_hash, plan.plan_hash)
                or not hmac.compare_digest(registered.policy_digest, live_policy.policy_digest)
                or not hmac.compare_digest(registered.expected_before_sha256, plan.expected_before_sha256)
                or not hmac.compare_digest(registered.expected_after_sha256, plan.expected_after_sha256)
                or not registered.root_identity.matches_same_object(pre_manifest.root_identity)
                or not registered.target_identity.matches_same_object(live_target.identity)
            ):
                return None, ("blocked_by_drift", ["P41_APPROVAL_BINDING_OR_IDENTITY_MISMATCH"], False)

            # Atomic irrevocable single-use consumption BEFORE physical staging/replace
            registered.consumed = True

            core_outcome = self._adapter._execute_physical_replace_core(
                guard=guard,
                reg=reg,
                plan=plan,
                target_identity=registered.target_identity,
                live_policy=live_policy,
                issued_at_utc=registered.issued_at_utc,
                expires_at_utc=registered.expires_at_utc,
                issued_mono=registered.issued_mono,
                expires_mono=registered.expires_mono,
                now_utc_fn=self.now_utc_safe,
                clock_monotonic=self.now_mono_safe,
                live_policy_provider=live_policy_provider,
                expired_reason_code="P41_APPROVAL_EXPIRED",
                success_reason_code="FIXTURE_WRITE_VERIFIED_P41_SUPERVISED_PILOT",
                success_disclaimer=(
                    "P41 supervised fixture pilot write verified in disposable synthetic fixture "
                    "and discarded; operational_authorized=false; human_identity_verified=false; "
                    "global runtime remains disabled."
                ),
                hooks=hooks,
            )
            return core_outcome, None


# ---------------------------------------------------------------------------
# Disposable Fixture Provisioning & Safe Cleanup
# ---------------------------------------------------------------------------

def _create_disposable_pilot_fixture(
    guard: FixtureConfinementGuard,
    fixture_id: str,
) -> Tuple[Path, RegisteredPhysicalFixture, FileIdentity, str, str]:
    """
    Create a fresh disposable synthetic fixture directory outside Harness and
    corporate repositories, validate confinement, and return its manifest & digests.
    """
    tmp_dir_str = tempfile.mkdtemp(prefix="inf_p41_pilot_")
    root_path = Path(tmp_dir_str)
    try:
        root_path, root_identity = guard.validate_fixture_root(root_path)
        data_dir = root_path / "data"
        data_dir.mkdir(parents=False, exist_ok=False)

        (root_path / MANIFEST_REL_PATH).write_bytes(MANIFEST_TEXT.encode("utf-8"))
        (root_path / SENTINEL_REL_PATH).write_bytes(SENTINEL_TEXT.encode("utf-8"))
        (data_dir / "settings.txt").write_bytes(BEFORE_BYTES)

        baseline = guard.snapshot_manifest(root_path, root_identity)
        target_entry = baseline.files[TARGET_REL_PATH]
        manifest_sha = baseline.files[MANIFEST_REL_PATH].sha256
        sentinel_sha = baseline.files[SENTINEL_REL_PATH].sha256

        reg = RegisteredPhysicalFixture(
            fixture_id=fixture_id,
            root_path=root_path,
            root_identity=root_identity,
            allowed_targets=frozenset({TARGET_REL_PATH}),
            source_rel_paths=frozenset({MANIFEST_REL_PATH, SENTINEL_REL_PATH}),
            baseline_manifest=baseline,
        )
        return root_path, reg, target_entry.identity, manifest_sha, sentinel_sha
    except Exception:
        shutil.rmtree(root_path, ignore_errors=True)
        raise


def _safe_discard_own_fixture(
    guard: FixtureConfinementGuard,
    root_path: Optional[Path],
    root_identity: Optional[FileIdentity],
) -> bool:
    """
    Safely discard ONLY our own disposable fixture directory after verifying
    its physical root identity still matches. Never follows symlinks/junctions.
    """
    if root_path is None:
        return True
    try:
        if not root_path.exists():
            return True
        if root_identity is not None:
            live_ident = guard.lstat_fail_closed(root_path)
            if not live_ident.matches_same_object(root_identity):
                return False
        shutil.rmtree(root_path)
        return not root_path.exists()
    except Exception:
        return False


@dataclass(frozen=True)
class _NegativePostconditionResult:
    """Result of independent read-only target + full-manifest verification on a negative path."""

    verified: bool
    status: str  # "unchanged_verified" | "failed" | "inconclusive"
    observed_after_sha256: Optional[str]
    sentinel_preserved: bool
    manifest_unchanged: bool
    reason_codes: Tuple[str, ...]


def _verify_negative_postcondition_read_only(
    guard: FixtureConfinementGuard,
    reg: RegisteredPhysicalFixture,
    target_identity: FileIdentity,
    expected_before_sha256: str,
    expected_sentinel_sha256: str,
) -> _NegativePostconditionResult:
    """
    Independently verify (read-only, via existing public P39 FixtureConfinementGuard APIs)
    that BOTH the target file (bytes + physical identity) AND the entire fixture manifest
    (directories, file set, every file's physical identity, byte length, and SHA-256)
    remain completely unchanged relative to `reg.baseline_manifest` before fixture discard.
    """
    obs_target_sha: Optional[str] = None
    obs_target_ident: Optional[FileIdentity] = None
    try:
        _, obs_target_sha, obs_target_ident, _ = guard.read_confined_file(reg, TARGET_REL_PATH)
    except (ConfinementError, OSError) as exc:
        err_code = exc.code if isinstance(exc, ConfinementError) else "NEGATIVE_TARGET_READ_OS_ERROR"
        return _NegativePostconditionResult(
            verified=False,
            status="inconclusive",
            observed_after_sha256=None,
            sentinel_preserved=False,
            manifest_unchanged=False,
            reason_codes=("P41_NEGATIVE_POSTCONDITION_UNVERIFIED", err_code),
        )

    try:
        live_manifest = guard.snapshot_manifest(reg.root_path, reg.root_identity)
    except (ConfinementError, OSError) as exc:
        err_code = exc.code if isinstance(exc, ConfinementError) else "NEGATIVE_MANIFEST_SNAPSHOT_OS_ERROR"
        return _NegativePostconditionResult(
            verified=False,
            status="inconclusive",
            observed_after_sha256=obs_target_sha,
            sentinel_preserved=False,
            manifest_unchanged=False,
            reason_codes=("P41_NEGATIVE_POSTCONDITION_UNVERIFIED", err_code),
        )

    base = reg.baseline_manifest
    mismatch_codes: List[str] = []

    # 1. Root identity & directory set
    if not live_manifest.root_identity.matches_same_object(base.root_identity):
        mismatch_codes.append("FIXTURE_ROOT_IDENTITY_CHANGED")
    if live_manifest.directories != base.directories:
        mismatch_codes.append("MANIFEST_DIRECTORY_SET_CHANGED")

    # 2. Exact file set (no extra, no missing, no leftover staging)
    base_keys = set(base.files.keys())
    live_keys = set(live_manifest.files.keys())
    if live_keys != base_keys:
        if live_keys - base_keys:
            mismatch_codes.append("UNEXPECTED_FILE_CREATED_IN_FIXTURE")
        if base_keys - live_keys:
            mismatch_codes.append("BASELINE_FILE_MISSING_IN_FIXTURE")

    # 3. Target bytes & physical identity
    if not obs_target_ident.matches_same_object(target_identity):
        mismatch_codes.append("NEGATIVE_TARGET_IDENTITY_MISMATCH")
    if not hmac.compare_digest(obs_target_sha, expected_before_sha256):
        mismatch_codes.append("NEGATIVE_TARGET_DIGEST_MISMATCH")
    if TARGET_REL_PATH in live_manifest.files:
        live_t = live_manifest.files[TARGET_REL_PATH]
        if not live_t.identity.matches_same_object(target_identity):
            mismatch_codes.append("NEGATIVE_TARGET_IDENTITY_MISMATCH")
        if not hmac.compare_digest(live_t.sha256, obs_target_sha):
            mismatch_codes.append("NEGATIVE_TARGET_DIGEST_MISMATCH")

    # 4. Sentinel preservation check
    sentinel_ok = False
    if SENTINEL_REL_PATH in live_manifest.files and SENTINEL_REL_PATH in base.files:
        live_s = live_manifest.files[SENTINEL_REL_PATH]
        base_s = base.files[SENTINEL_REL_PATH]
        sentinel_ok = (
            live_s.identity.matches_same_object(base_s.identity)
            and live_s.byte_length == base_s.byte_length
            and hmac.compare_digest(live_s.sha256, expected_sentinel_sha256)
        )
    if not sentinel_ok:
        mismatch_codes.append("SENTINEL_MODIFIED_OR_MISSING")

    # 5. Every baseline file unchanged (identity + byte_length + sha256)
    for rel_path, base_entry in base.files.items():
        if rel_path not in live_manifest.files:
            continue
        live_entry = live_manifest.files[rel_path]
        if (
            not live_entry.identity.matches_same_object(base_entry.identity)
            or live_entry.byte_length != base_entry.byte_length
            or not hmac.compare_digest(live_entry.sha256, base_entry.sha256)
        ):
            mismatch_codes.append("MANIFEST_ENTRY_MUTATED")
            break

    if mismatch_codes:
        dedup = tuple(dict.fromkeys(["P41_NEGATIVE_POSTCONDITION_MISMATCH", *mismatch_codes]))
        return _NegativePostconditionResult(
            verified=False,
            status="failed",
            observed_after_sha256=obs_target_sha,
            sentinel_preserved=sentinel_ok,
            manifest_unchanged=False,
            reason_codes=dedup,
        )

    return _NegativePostconditionResult(
        verified=True,
        status="unchanged_verified",
        observed_after_sha256=obs_target_sha,
        sentinel_preserved=True,
        manifest_unchanged=True,
        reason_codes=(),
    )


def _check_sentinel_preserved(
    guard: FixtureConfinementGuard,
    reg: Optional[RegisteredPhysicalFixture],
    expected_sentinel_sha: Optional[str],
) -> bool:
    if reg is None or expected_sentinel_sha is None:
        return False
    try:
        _, live_sha, _, _ = guard.read_confined_file(reg, SENTINEL_REL_PATH)
        return hmac.compare_digest(live_sha, expected_sentinel_sha)
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Clear Portuguese Interactive Preview
# ---------------------------------------------------------------------------

def _render_interactive_preview(
    *,
    plan: CanonicalFixturePlan,
    policy: LoadedExecutionPolicy,
    session_id: str,
    fixture_id: str,
    ttl_seconds: int,
    challenge: str,
) -> str:
    lines = [
        "========================================================================",
        "INF HARNESS v0.6.0 — PILOTO SUPERVISIONADO DE ESCRITA EM FIXTURE (P41)",
        "========================================================================",
        f"Cenario fixo         : {PILOT_ID}",
        f"Capacidade           : {PILOT_CAPABILITY_ID}",
        f"Escopo               : {PILOT_AUTH_SCOPE}",
        f"Ambiente             : {PILOT_EXECUTION_ENVIRONMENT} (diretorio temporario descartavel)",
        f"Session ID           : {session_id}",
        f"Fixture ID           : {fixture_id}",
        "Repositorios alvo    : NENHUM repositorio corporativo (9 repos intocados) e NENHUM arquivo do Harness central.",
        "",
        "--- ALVO E CONTEUDO EXATO (UTF-8 / LF) ---",
        f"Arquivo alvo relativo: {TARGET_REL_PATH}",
        f"Antes  ({len(BEFORE_BYTES)} bytes)     : {BEFORE_TEXT!r}",
        f"  before_sha256      : {plan.expected_before_sha256}",
        f"Depois ({len(AFTER_BYTES)} bytes)     : {AFTER_TEXT!r}",
        f"  expected_after     : {plan.expected_after_sha256}",
        f"Arquivos intocados   : {MANIFEST_REL_PATH}, {SENTINEL_REL_PATH}",
        "",
        "--- EFEITOS, GUARDRAILS E RISCOS RESIDUAIS ---",
        "Efeitos              : staging exclusivo no mesmo diretorio -> 1 os.replace -> pos-verificacao -> descarte do fixture.",
        "Guardrails ativos    : runtime_enabled=false | executor_enabled=false | operational_execution_enabled=false",
        "Bloqueios ativos     : command.execute BLOQUEADO | fixture.test.run (P40) FORA DE ESCOPO | 0 subprocessos.",
        "Riscos residuais     : janela residual de TOCTOU do SO; host local sem sandbox de SO; human_identity_verified=false.",
        "",
        "--- VINCULO CRIPTOGRAFICO E JANELA ---",
        f"plan_hash            : {plan.plan_hash}",
        f"policy_digest        : {policy.policy_digest}",
        f"Janela de aprovacao  : {ttl_seconds}s (uso unico, nao transferivel, expira em UTC + relogio monotonico)",
        "",
        "--- CONFIRMACAO INTERATIVA LOCAL ---",
        f"Para AUTORIZAR esta unica substituicao no fixture sintetico, digite exatamente:",
        f"  APROVAR {challenge}",
        "Para NEGAR sem qualquer escrita em disco, digite NEGAR (ou Enter / Ctrl+C).",
        "========================================================================",
        "Decisao do operador> ",
    ]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Main Supervised Pilot Entrypoint
# ---------------------------------------------------------------------------

def run_supervised_fixture_pilot(
    pilot_id: str,
    *,
    workspace_root: Optional[Path] = None,
    stdin: Optional[TextIO] = None,
    stdout: Optional[TextIO] = None,
    clock_utc: Optional[Callable[[], datetime]] = None,
    clock_monotonic: Optional[Callable[[], float]] = None,
    adapter: Optional[FixtureWriteAdapter] = None,
    live_policy_provider: Optional[Callable[[], LoadedExecutionPolicy]] = None,
    approval_ttl_seconds: int = APPROVAL_TTL_SECONDS,
    hooks: Optional[Mapping[str, Callable[..., Any]]] = None,
) -> Tuple[Dict[str, Any], int]:
    """
    Execute the strictly closed P41 supervised fixture pilot (`fixture_01_controlled_replace`).

    Returns `(validated_evidence_dict, exit_code)`.
    Exit code is `0` ONLY when `final_state == "completed"` and `outcome == "fixture_write_verified"`.
    """
    ws_root = (workspace_root or Path(__file__).resolve().parents[3]).resolve()
    in_stream = sys.stdin if stdin is None else stdin
    out_stream = sys.stdout if stdout is None else stdout

    session = SupervisedFixturePilotSession(
        clock_utc=clock_utc,
        clock_monotonic=clock_monotonic,
        adapter=adapter,
    )
    guard = FixtureConfinementGuard(allowed_temp_parent=Path(tempfile.gettempdir()))

    def _emit_evidence(
        *,
        task_id: Optional[str] = None,
        plan_id: Optional[str] = None,
        plan_hash: Optional[str] = None,
        policy_digest: Optional[str] = None,
        fixture_id: Optional[str] = None,
        approval_id: Optional[str] = None,
        target_rel_path: Optional[str] = None,
        capability_id: Optional[str] = None,
        auth_scope: str = "none",
        approval_origin: str = "none",
        interactive_verified: bool = False,
        operator_confirmation_recorded: bool = False,
        policy_eligible: bool = False,
        decision: str = "not_requested",
        consumed: bool = False,
        execution_kind: str = "blocked",
        final_state: str = "blocked",
        outcome: str = "blocked_by_policy",
        dispatch_count: int = 0,
        effect_status: str = "none",
        fixture_created: bool = False,
        staging_created: bool = False,
        staging_cleaned: bool = False,
        partial_effects: bool = False,
        verification_status: str = "not_run",
        recovery_status: str = "not_needed",
        fixture_cleanup_verified: bool = True,
        before_sha: Optional[str] = None,
        expected_after_sha: Optional[str] = None,
        observed_after_sha: Optional[str] = None,
        sentinel_preserved: bool = False,
        manifest_unchanged: bool = False,
        reason_codes: Sequence[str] = ("INTERNAL_BLOCK",),
        disclaimer: str = (
            "P41 supervised fixture pilot evidence; operational_authorized=false; "
            "human_identity_verified=false; global runtime remains disabled."
        ),
    ) -> Tuple[Dict[str, Any], int]:
        safe_codes = sorted(
            {c for c in reason_codes if isinstance(c, str) and CODE_TOKEN_RE.match(c)}
        ) or ["INTERNAL_BLOCK"]
        try:
            recorded = _format_utc(session.now_utc_safe())
        except Exception:
            recorded = "1970-01-01T00:00:00Z"

        ev: Dict[str, Any] = {
            "schema_version": 1,
            "evidence_id": session.next_evidence_id(),
            "pilot_id": PILOT_ID,
            "task_id": task_id if isinstance(task_id, str) and SAFE_ID_RE.match(task_id) else None,
            "plan_id": plan_id if isinstance(plan_id, str) and SAFE_ID_RE.match(plan_id) else None,
            "plan_hash": plan_hash if isinstance(plan_hash, str) and SHA256_HEX_RE.match(plan_hash) else None,
            "policy_digest": policy_digest if isinstance(policy_digest, str) and SHA256_HEX_RE.match(policy_digest) else None,
            "fixture_id": fixture_id if isinstance(fixture_id, str) and SAFE_SLUG_ID_RE.match(fixture_id) else None,
            "session_id": session.session_id,
            "approval_id": approval_id if isinstance(approval_id, str) and SAFE_ID_RE.match(approval_id) else None,
            "target_rel_path": target_rel_path,
            "capability_id": capability_id,
            "execution_environment": PILOT_EXECUTION_ENVIRONMENT,
            "authorization_scope": auth_scope,
            "approval_origin": approval_origin,
            "interactive_console_verified": bool(interactive_verified),
            "operator_confirmation_recorded": bool(operator_confirmation_recorded),
            "human_identity_verified": False,
            "policy_eligible": bool(policy_eligible),
            "pilot_approval_decision": decision,
            "pilot_approval_consumed": bool(consumed),
            "operational_authorized": False,
            "execution_kind": execution_kind,
            "final_state": final_state,
            "outcome": outcome,
            "dispatch_count": int(dispatch_count),
            "effect_status": effect_status,
            "fixture_created": bool(fixture_created),
            "staging_created": bool(staging_created),
            "staging_cleaned": bool(staging_cleaned),
            "partial_effects_detected": bool(partial_effects),
            "verification_status": verification_status,
            "recovery_status": recovery_status,
            "fixture_cleanup_verified": bool(fixture_cleanup_verified),
            "before_sha256": before_sha if isinstance(before_sha, str) and SHA256_HEX_RE.match(before_sha) else None,
            "expected_after_sha256": expected_after_sha if isinstance(expected_after_sha, str) and SHA256_HEX_RE.match(expected_after_sha) else None,
            "observed_after_sha256": observed_after_sha if isinstance(observed_after_sha, str) and SHA256_HEX_RE.match(observed_after_sha) else None,
            "sentinel_preserved": bool(sentinel_preserved),
            "manifest_unchanged_except_target": bool(manifest_unchanged),
            "network_isolation_verified": False,
            "filesystem_sandbox_verified": False,
            "full_host_isolation_verified": False,
            "reason_codes": safe_codes,
            "recorded_at_utc": recorded,
            "disclaimer": disclaimer[:256],
        }
        errs = validate_supervised_pilot_evidence(ev)
        if errs:
            raise ControlledExecutionError(
                "P41_EVIDENCE_CONTRACT_VIOLATION",
                "validation",
                detail_code=errs[0]["code"],
            )
        code = EXIT_PILOT_OK if (final_state == "completed" and outcome == "fixture_write_verified") else EXIT_PILOT_BLOCKED_OR_FAILED
        return ev, code

    root_path: Optional[Path] = None
    root_identity: Optional[FileIdentity] = None
    reg: Optional[RegisteredPhysicalFixture] = None
    sentinel_sha: Optional[str] = None
    fixture_created = False
    allow_finally_cleanup = True

    def _finalize_negative_post_setup(
        *,
        task_id: str,
        plan: CanonicalFixturePlan,
        policy: LoadedExecutionPolicy,
        fixture_id: str,
        reg_obj: RegisteredPhysicalFixture,
        target_ident: FileIdentity,
        sentinel_digest: str,
        approval_origin: str,
        policy_eligible: bool,
        decision: str,
        blocked_outcome: str,
        base_reason_codes: Sequence[str],
        verified_disclaimer: str,
    ) -> Tuple[Dict[str, Any], int]:
        nonlocal root_path, allow_finally_cleanup
        if hooks and "before_negative_postcondition_verify" in hooks:
            hooks["before_negative_postcondition_verify"](reg_obj)

        post = _verify_negative_postcondition_read_only(
            guard,
            reg_obj,
            target_ident,
            plan.expected_before_sha256,
            sentinel_digest,
        )

        if not post.verified:
            # Fail-closed: do NOT blindly discard fixture with unexpected drift or uncertain identity
            allow_finally_cleanup = False
            root_path = None
            fail_outcome = "failed_unknown_effect" if post.status == "inconclusive" else "failed_post_verification"
            eff_status = "unknown" if post.status == "inconclusive" else "observed"
            return _emit_evidence(
                task_id=task_id,
                plan_id=plan.plan_id,
                plan_hash=plan.plan_hash,
                policy_digest=policy.policy_digest,
                fixture_id=fixture_id,
                target_rel_path=TARGET_REL_PATH,
                capability_id=PILOT_CAPABILITY_ID,
                auth_scope="none",
                approval_origin=approval_origin,
                interactive_verified=True,
                operator_confirmation_recorded=False,
                policy_eligible=policy_eligible,
                decision=decision,
                consumed=False,
                execution_kind="blocked",
                final_state="failed",
                outcome=fail_outcome,
                dispatch_count=0,
                effect_status=eff_status,
                fixture_created=True,
                staging_created=False,
                staging_cleaned=False,
                partial_effects=False,
                verification_status=post.status,
                recovery_status="manual_inspection_required",
                fixture_cleanup_verified=False,
                before_sha=plan.expected_before_sha256,
                expected_after_sha=plan.expected_after_sha256,
                observed_after_sha=post.observed_after_sha256,
                sentinel_preserved=post.sentinel_preserved,
                manifest_unchanged=post.manifest_unchanged,
                reason_codes=[*base_reason_codes, *post.reason_codes],
                disclaimer=(
                    "Negative postcondition verification failed or was inconclusive; adapter did not dispatch; "
                    "no overwrite or blind cleanup performed; manual inspection required."
                ),
            )

        # Postcondition verified unchanged -> now safely discard own disposable fixture
        cleaned = _safe_discard_own_fixture(guard, root_path, root_identity)
        root_path = None
        if not cleaned:
            allow_finally_cleanup = False
            return _emit_evidence(
                task_id=task_id,
                plan_id=plan.plan_id,
                plan_hash=plan.plan_hash,
                policy_digest=policy.policy_digest,
                fixture_id=fixture_id,
                target_rel_path=TARGET_REL_PATH,
                capability_id=PILOT_CAPABILITY_ID,
                auth_scope="none",
                approval_origin=approval_origin,
                interactive_verified=True,
                operator_confirmation_recorded=False,
                policy_eligible=policy_eligible,
                decision=decision,
                consumed=False,
                execution_kind="blocked",
                final_state="failed",
                outcome="failed_cleanup_unverified",
                dispatch_count=0,
                effect_status="none",
                fixture_created=True,
                staging_created=False,
                staging_cleaned=False,
                partial_effects=False,
                verification_status="unchanged_verified",
                recovery_status="manual_inspection_required",
                fixture_cleanup_verified=False,
                before_sha=plan.expected_before_sha256,
                expected_after_sha=plan.expected_after_sha256,
                observed_after_sha=post.observed_after_sha256,
                sentinel_preserved=True,
                manifest_unchanged=True,
                reason_codes=[*base_reason_codes, "FIXTURE_CLEANUP_UNVERIFIED"],
                disclaimer=(
                    "Negative postcondition verified unchanged with zero adapter dispatches, "
                    "but disposable fixture cleanup could not be verified; manual inspection required."
                ),
            )

        return _emit_evidence(
            task_id=task_id,
            plan_id=plan.plan_id,
            plan_hash=plan.plan_hash,
            policy_digest=policy.policy_digest,
            fixture_id=fixture_id,
            target_rel_path=TARGET_REL_PATH,
            capability_id=PILOT_CAPABILITY_ID,
            auth_scope="none",
            approval_origin=approval_origin,
            interactive_verified=True,
            operator_confirmation_recorded=False,
            policy_eligible=policy_eligible,
            decision=decision,
            consumed=False,
            execution_kind="blocked",
            final_state="blocked",
            outcome=blocked_outcome,
            dispatch_count=0,
            effect_status="none",
            fixture_created=True,
            staging_created=False,
            staging_cleaned=False,
            partial_effects=False,
            verification_status="unchanged_verified",
            recovery_status="fixture_discarded_verified",
            fixture_cleanup_verified=True,
            before_sha=plan.expected_before_sha256,
            expected_after_sha=plan.expected_after_sha256,
            observed_after_sha=post.observed_after_sha256,
            sentinel_preserved=True,
            manifest_unchanged=True,
            reason_codes=list(base_reason_codes),
            disclaimer=verified_disclaimer,
        )

    try:
        # 1. Closed pilot_id validation
        if pilot_id not in ALLOWED_PILOT_IDS:
            return _emit_evidence(
                outcome="blocked_by_policy",
                reason_codes=["UNKNOWN_PILOT_ID"],
                disclaimer="Pilot ID rejected prior to console or fixture creation; zero disk effects.",
            )

        if not isinstance(approval_ttl_seconds, int) or approval_ttl_seconds <= 0 or approval_ttl_seconds > MAX_APPROVAL_TTL_SECONDS:
            return _emit_evidence(
                outcome="blocked_by_policy",
                reason_codes=["INVALID_APPROVAL_TTL"],
                disclaimer="Approval TTL out of allowed range (1..300s); zero disk effects.",
            )

        # 2. Verify interactive local console BEFORE creating any fixture on disk
        if not _is_interactive_console(in_stream, out_stream):
            return _emit_evidence(
                interactive_verified=False,
                fixture_created=False,
                outcome="blocked_non_interactive_console",
                reason_codes=["NON_INTERACTIVE_CONSOLE_BLOCKED"],
                disclaimer=(
                    "Interactive local TTY required for P41 supervised fixture pilot; "
                    "blocked before fixture creation; zero writes."
                ),
            )

        # 3. Verify Harness config invariants & P38 static policy
        cfg_err = _verify_harness_config_invariants(ws_root)
        if cfg_err is not None:
            return _emit_evidence(
                interactive_verified=True,
                outcome="blocked_by_policy",
                reason_codes=[cfg_err],
                disclaimer="Global Harness config invariant check failed; blocked prior to fixture creation.",
            )

        try:
            policy = live_policy_provider() if live_policy_provider is not None else load_static_execution_policy()
        except ControlledExecutionError as exc:
            return _emit_evidence(
                interactive_verified=True,
                outcome="blocked_by_policy",
                reason_codes=[exc.code],
                disclaimer="Static P38 execution policy failed validation; blocked prior to fixture creation.",
            )

        # 4. Provision fresh disposable synthetic fixture outside Harness & corporate repos
        task_id = f"p41-task-{secrets.token_hex(4)}"
        plan_id = f"p41-plan-{secrets.token_hex(4)}"
        fixture_id = f"p41_fix_{secrets.token_hex(4)}"
        try:
            root_path, reg, target_identity, manifest_sha, sentinel_sha = _create_disposable_pilot_fixture(
                guard, fixture_id
            )
            root_identity = reg.root_identity
            fixture_created = True
        except (ConfinementError, OSError) as exc:
            code = exc.code if isinstance(exc, ConfinementError) else "FIXTURE_PROVISIONING_ERROR"
            return _emit_evidence(
                task_id=task_id,
                plan_id=plan_id,
                policy_digest=policy.policy_digest,
                fixture_id=fixture_id,
                target_rel_path=TARGET_REL_PATH,
                capability_id=PILOT_CAPABILITY_ID,
                interactive_verified=True,
                outcome="blocked_by_confinement",
                reason_codes=[code],
                disclaimer="Disposable fixture failed confinement validation; zero writes.",
            )

        # 5. Build canonical plan & evaluate P38 policy eligibility
        now_utc = session.now_utc_safe()
        plan = build_fixture_action_plan(
            plan_id=plan_id,
            task_id=task_id,
            fixture_id=fixture_id,
            capability_id=PILOT_CAPABILITY_ID,
            target_rel_path=TARGET_REL_PATH,
            new_content=AFTER_TEXT,
            expected_before_sha256=sha256_bytes(BEFORE_BYTES),
            policy_digest=policy.policy_digest,
            preconditions=sorted(policy.required_preconditions),
            allowed_effects=[
                "replace_single_existing_regular_file",
                "create_and_remove_same_dir_temp_file",
            ],
            source_digests=[
                {"path": MANIFEST_REL_PATH, "sha256": manifest_sha},
                {"path": SENTINEL_REL_PATH, "sha256": sentinel_sha},
            ],
        )

        trusted_baseline = TrustedFixtureRecord(
            fixture_id=reg.fixture_id,
            target_digests={TARGET_REL_PATH: sha256_bytes(BEFORE_BYTES)},
            source_digests={
                MANIFEST_REL_PATH: manifest_sha,
                SENTINEL_REL_PATH: sentinel_sha,
            },
        )
        elig = evaluate_policy_eligibility(plan, policy, trusted_fixture=trusted_baseline)
        if not elig.eligible:
            return _finalize_negative_post_setup(
                task_id=task_id,
                plan=plan,
                policy=policy,
                fixture_id=fixture_id,
                reg_obj=reg,
                target_ident=target_identity,
                sentinel_digest=sentinel_sha,
                approval_origin="none",
                policy_eligible=False,
                decision="not_requested",
                blocked_outcome="blocked_by_policy",
                base_reason_codes=list(elig.reason_codes),
                verified_disclaimer=(
                    "P38 policy eligibility rejected canonical plan; no adapter write occurred; "
                    "target and full manifest verified unchanged before discarding disposable fixture."
                ),
            )

        # 6. Present clear Portuguese preview & capture interactive operator decision
        challenge = secrets.token_hex(4).upper()
        expected_phrase = f"APROVAR {challenge}"
        issued_at_utc = session.now_utc_safe()
        issued_mono = session.now_mono_safe()
        expires_at_utc = issued_at_utc + timedelta(seconds=approval_ttl_seconds)
        expires_mono = issued_mono + float(approval_ttl_seconds)

        preview_text = _render_interactive_preview(
            plan=plan,
            policy=policy,
            session_id=session.session_id,
            fixture_id=fixture_id,
            ttl_seconds=approval_ttl_seconds,
            challenge=challenge,
        )
        out_stream.write(preview_text)
        out_stream.flush()

        interrupted = False
        raw_response = ""
        try:
            line = in_stream.readline()
            if line == "":
                # EOF on interactive stream -> invalid/aborted confirmation
                raw_response = ""
            else:
                raw_response = line.rstrip("\r\n")
        except (KeyboardInterrupt, EOFError):
            interrupted = True
            raw_response = ""

        # Check expiration / clock rollback immediately after interactive read
        decided_utc = session.now_utc_safe()
        decided_mono = session.now_mono_safe()

        if decided_utc < issued_at_utc or decided_mono < issued_mono:
            return _finalize_negative_post_setup(
                task_id=task_id,
                plan=plan,
                policy=policy,
                fixture_id=fixture_id,
                reg_obj=reg,
                target_ident=target_identity,
                sentinel_digest=sentinel_sha,
                approval_origin=PILOT_APPROVAL_ORIGIN,
                policy_eligible=True,
                decision="expired",
                blocked_outcome="blocked_by_expiration",
                base_reason_codes=["CLOCK_ROLLBACK_DETECTED"],
                verified_disclaimer=(
                    "Clock rollback detected during interactive confirmation; no adapter write occurred; "
                    "target and full manifest verified unchanged before discarding disposable fixture."
                ),
            )

        if decided_utc >= expires_at_utc or decided_mono >= expires_mono:
            return _finalize_negative_post_setup(
                task_id=task_id,
                plan=plan,
                policy=policy,
                fixture_id=fixture_id,
                reg_obj=reg,
                target_ident=target_identity,
                sentinel_digest=sentinel_sha,
                approval_origin=PILOT_APPROVAL_ORIGIN,
                policy_eligible=True,
                decision="expired",
                blocked_outcome="blocked_by_expiration",
                base_reason_codes=["P41_APPROVAL_EXPIRED"],
                verified_disclaimer=(
                    "Interactive confirmation window expired; no adapter write occurred; "
                    "target and full manifest verified unchanged before discarding disposable fixture."
                ),
            )

        trimmed = raw_response.strip()
        if interrupted or trimmed == "NEGAR":
            return _finalize_negative_post_setup(
                task_id=task_id,
                plan=plan,
                policy=policy,
                fixture_id=fixture_id,
                reg_obj=reg,
                target_ident=target_identity,
                sentinel_digest=sentinel_sha,
                approval_origin=PILOT_APPROVAL_ORIGIN,
                policy_eligible=True,
                decision="denied",
                blocked_outcome="blocked_by_operator_denial",
                base_reason_codes=["OPERATOR_INTERRUPTED_PILOT" if interrupted else "OPERATOR_DENIED_PILOT"],
                verified_disclaimer=(
                    "Operator denied supervised pilot interactively; no adapter write occurred; "
                    "target and full manifest verified unchanged before discarding disposable fixture."
                ),
            )

        if not hmac.compare_digest(trimmed, expected_phrase):
            return _finalize_negative_post_setup(
                task_id=task_id,
                plan=plan,
                policy=policy,
                fixture_id=fixture_id,
                reg_obj=reg,
                target_ident=target_identity,
                sentinel_digest=sentinel_sha,
                approval_origin=PILOT_APPROVAL_ORIGIN,
                policy_eligible=True,
                decision="invalid",
                blocked_outcome="blocked_by_invalid_confirmation",
                base_reason_codes=["INVALID_OPERATOR_CONFIRMATION"],
                verified_disclaimer=(
                    "Operator input did not match interactive challenge; no adapter write occurred; "
                    "target and full manifest verified unchanged before discarding disposable fixture."
                ),
            )

        # 7. Register internal single-use approval and dispatch via P39 physical core
        approval_entry = session._register_interactive_approval(
            pilot_id=PILOT_ID,
            plan=plan,
            policy=policy,
            reg=reg,
            target_identity=target_identity,
            issued_at_utc=issued_at_utc,
            expires_at_utc=expires_at_utc,
            issued_mono=issued_mono,
            expires_mono=expires_mono,
        )

        if hooks and "after_approval_before_dispatch" in hooks:
            hooks["after_approval_before_dispatch"](reg, approval_entry)

        core_res, blocked_info = session.dispatch_with_approval(
            approval_entry,
            plan=plan,
            policy=policy,
            reg=reg,
            guard=guard,
            live_policy_provider=live_policy_provider,
            hooks=hooks,
        )

        if blocked_info is not None:
            blk_outcome, blk_codes, blk_consumed = blocked_info
            sentinel_ok = _check_sentinel_preserved(guard, reg, sentinel_sha)
            cleaned = _safe_discard_own_fixture(guard, root_path, root_identity)
            root_path = None
            return _emit_evidence(
                task_id=task_id,
                plan_id=plan_id,
                plan_hash=plan.plan_hash,
                policy_digest=policy.policy_digest,
                fixture_id=fixture_id,
                approval_id=approval_entry.approval_id,
                target_rel_path=TARGET_REL_PATH,
                capability_id=PILOT_CAPABILITY_ID,
                approval_origin=PILOT_APPROVAL_ORIGIN,
                interactive_verified=True,
                operator_confirmation_recorded=True,
                policy_eligible=True,
                decision="expired" if blk_outcome == "blocked_by_expiration" else "approved",
                consumed=blk_consumed,
                fixture_created=True,
                recovery_status="fixture_discarded_verified" if cleaned else "manual_inspection_required",
                fixture_cleanup_verified=cleaned,
                before_sha=plan.expected_before_sha256,
                expected_after_sha=plan.expected_after_sha256,
                sentinel_preserved=sentinel_ok,
                outcome=blk_outcome,
                reason_codes=blk_codes,
                disclaimer="Dispatch gate blocked prior to staging/replace; zero writes; fixture discarded.",
            )

        assert core_res is not None
        sentinel_ok = _check_sentinel_preserved(guard, reg, sentinel_sha)
        cleaned = _safe_discard_own_fixture(guard, root_path, root_identity)
        root_path = None

        final_state = core_res.final_state
        outcome = core_res.outcome
        recovery_status = "fixture_discarded_verified" if cleaned else "manual_inspection_required"
        reason_codes = list(core_res.reason_codes)
        disclaimer = core_res.disclaimer

        if not cleaned:
            reason_codes.append("FIXTURE_CLEANUP_UNVERIFIED")
            if final_state == "completed":
                final_state = "failed"
                outcome = "failed_cleanup_unverified"
                disclaimer = (
                    "Physical replace verified but disposable fixture cleanup could not be verified; "
                    "manual inspection required."
                )

        return _emit_evidence(
            task_id=task_id,
            plan_id=plan_id,
            plan_hash=plan.plan_hash,
            policy_digest=policy.policy_digest,
            fixture_id=fixture_id,
            approval_id=approval_entry.approval_id,
            target_rel_path=TARGET_REL_PATH,
            capability_id=PILOT_CAPABILITY_ID,
            auth_scope=PILOT_AUTH_SCOPE,
            approval_origin=PILOT_APPROVAL_ORIGIN,
            interactive_verified=True,
            operator_confirmation_recorded=True,
            policy_eligible=True,
            decision="approved",
            consumed=True,
            execution_kind="controlled_fixture_write",
            final_state=final_state,
            outcome=outcome,
            dispatch_count=core_res.dispatch_count,
            effect_status=core_res.effect_status,
            fixture_created=True,
            staging_created=core_res.staging_created,
            staging_cleaned=core_res.staging_cleaned,
            partial_effects=core_res.partial_effects,
            verification_status=core_res.verification_status,
            recovery_status=recovery_status,
            fixture_cleanup_verified=cleaned,
            before_sha=plan.expected_before_sha256,
            expected_after_sha=plan.expected_after_sha256,
            observed_after_sha=core_res.observed_after_sha256,
            sentinel_preserved=sentinel_ok,
            manifest_unchanged=core_res.manifest_unchanged_except_target,
            reason_codes=reason_codes,
            disclaimer=disclaimer,
        )
    finally:
        session.close()
        if allow_finally_cleanup and root_path is not None:
            _safe_discard_own_fixture(guard, root_path, root_identity)
