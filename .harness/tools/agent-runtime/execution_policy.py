#!/usr/bin/env python3
"""
INF Harness — Controlled Execution Policies & Authorization Foundation
(v0.6.0 / Prompt 38 — Alternative A: synthetic fixtures only).

Implements the minimal offline, deterministic, in-memory foundation for:
1. Canonical, immutable FixtureActionPlan (`fixture.file.replace` candidate only).
2. Static default-deny ExecutionPolicy loaded from a fixed Harness path and
   checked against compiled invariants.
3. Policy eligibility evaluation (eligibility != operational authorization).
4. Trusted in-memory ApprovalSession boundary with synthetic approval issuance,
   full binding verification, monotonic + UTC expiration, and atomic single-use
   simulated consumption (zero filesystem writes, zero subprocesses, zero network).
5. Minimal sanitized ExecutionEvidence (`operational_authorized: False`,
   `dispatch_count: 0`, `real_side_effects: False`).

Security boundaries (explicitly declared):
- Does NOT implement physical filesystem confinement, TOCTOU elimination,
  atomic file replacement, rollback, or subprocess execution (reserved for P39/P40).
- Does NOT provide cryptographically authenticated human identity, OS privilege
  separation, or protection against a same-privilege local process or compromised host.
- Does NOT modify or connect to v0.5.0 CLI/coordinator/state_machine/tool_adapter
  and preserves `runtime_enabled: false` and `executor_enabled: false`.
"""

from __future__ import annotations

import copy
import functools
import hmac
import re
import secrets
import threading
import time
import unicodedata
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Dict, FrozenSet, List, Mapping, Optional, Sequence, Tuple

from jsonschema import Draft202012Validator, SchemaError
from referencing import Registry, Resource
from referencing.exceptions import NoSuchResource

from contracts import (
    MAX_INPUT_BYTES,
    SHA256_HEX_RE,
    UTC_TIMESTAMP_RE,
    ContractError,
    SchemaValidationError,
    StrictParseError,
    _collect_schema_property_names,
    _format_safe_json_path,
    canonical_json_bytes,
    parse_json_strict,
    parse_yaml_strict,
    sha256_bytes,
)


# ---------------------------------------------------------------------------
# Compiled Constants & Hard-Coded Policy Invariants (cannot be relaxed by YAML)
# ---------------------------------------------------------------------------

CONTROLLED_EXECUTION_SCHEMA_VERSION = 1

CONTROLLED_EXECUTION_SCHEMAS_DIR = (
    Path(__file__).resolve().parents[2] / "runtime" / "controlled-execution" / "schemas"
)

STATIC_POLICY_PATH = (
    Path(__file__).resolve().parents[2] / "policies" / "controlled-execution-policy.yaml"
)

CONTROLLED_EXECUTION_SCHEMA_FILES: Dict[str, str] = {
    "fixture_action_plan": "fixture-action-plan.schema.json",
    "execution_policy": "execution-policy.schema.json",
    "execution_approval": "execution-approval.schema.json",
    "execution_evidence": "execution-evidence.schema.json",
}

COMPILED_EXECUTION_ENVIRONMENT = "synthetic_fixture_only"
COMPILED_CANDIDATE_CAPABILITIES: FrozenSet[str] = frozenset({"fixture.file.replace"})
COMPILED_ALLOWED_EFFECTS: FrozenSet[str] = frozenset(
    {
        "replace_single_existing_regular_file",
        "create_and_remove_same_dir_temp_file",
    }
)
COMPILED_MAX_TARGET_FILES = 1
COMPILED_MAX_CONTENT_BYTES = 65_536  # 64 KiB exact UTF-8 byte ceiling
COMPILED_MAX_REL_PATH_LEN = 260
COMPILED_MAX_APPROVAL_TTL_SECONDS = 300

SAFE_ID_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9._-]{1,63}$")
SAFE_SLUG_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,63}$")
CODE_TOKEN_RE = re.compile(r"^[A-Z][A-Z0-9_]{1,63}$")
WINDOWS_DRIVE_RE = re.compile(r"^[A-Za-z]:")
WINDOWS_RESERVED_DEVICE_RE = re.compile(
    r"^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(\..*)?$",
    re.IGNORECASE,
)
WINDOWS_FORBIDDEN_CHARS_RE = re.compile(r'[*?"<>|]')

UNTRUSTED_PRIVILEGED_KEYS: FrozenSet[str] = frozenset(
    {
        "approval",
        "approval_decision",
        "execution_approval",
        "approval_id",
        "session_id",
        "session_nonce",
        "session_context_digest",
        "trusted_snapshot",
        "fixture_root",
        "policy_override",
        "operational_authorized",
        "authorized_capabilities",
        "clock",
    }
)

UtcClockFn = Callable[[], datetime]
MonotonicClockFn = Callable[[], float]


class ControlledExecutionError(ContractError):
    """Fail-closed error for Controlled Execution foundation operations."""


def _default_utc_clock() -> datetime:
    return datetime.now(timezone.utc)


def _default_monotonic_clock() -> float:
    return time.monotonic()


def _format_utc(dt: datetime) -> str:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse_utc(ts: str) -> datetime:
    if not isinstance(ts, str) or not UTC_TIMESTAMP_RE.match(ts):
        raise ControlledExecutionError("INVALID_UTC_TIMESTAMP", "validation")
    return datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


# ---------------------------------------------------------------------------
# Offline Draft 2020-12 Schema Registry (strictly separated from v0.5.0)
# ---------------------------------------------------------------------------

def _offline_retrieve_blocker(uri: str) -> Resource[Any]:
    raise NoSuchResource(ref=uri)


@functools.lru_cache(maxsize=4)
def load_controlled_execution_schemas(
    schemas_dir: Path = CONTROLLED_EXECUTION_SCHEMAS_DIR,
) -> Tuple[Dict[str, Dict[str, Any]], Registry[Any]]:
    """
    Load and check the 4 Controlled Execution Draft 2020-12 JSON Schemas offline.
    Fail-closed on any remote or unregistered $ref URI.
    """
    schemas: Dict[str, Dict[str, Any]] = {}
    registry: Registry[Any] = Registry(retrieve=_offline_retrieve_blocker)
    resolved_dir = schemas_dir.resolve()

    for contract_name, filename in CONTROLLED_EXECUTION_SCHEMA_FILES.items():
        schema_path = (resolved_dir / filename).resolve()
        try:
            schema_path.relative_to(resolved_dir)
        except ValueError as exc:
            raise SchemaValidationError("SCHEMA_PATH_ESCAPES_ROOT", "policy") from exc
        if not schema_path.is_file():
            raise SchemaValidationError("SCHEMA_FILE_MISSING", "validation")
        raw = schema_path.read_bytes()
        schema_obj = parse_json_strict(raw, max_bytes=MAX_INPUT_BYTES)
        if not isinstance(schema_obj, dict):
            raise SchemaValidationError("SCHEMA_NOT_OBJECT", "validation")
        try:
            Draft202012Validator.check_schema(schema_obj)
        except SchemaError as exc:
            raise SchemaValidationError("INVALID_JSON_SCHEMA", "validation") from exc
        schema_id = schema_obj.get("$id")
        if not isinstance(schema_id, str) or not schema_id:
            raise SchemaValidationError("SCHEMA_MISSING_ID", "validation")
        resource = Resource.from_contents(schema_obj)
        registry = registry.with_resource(uri=schema_id, resource=resource)
        schemas[contract_name] = schema_obj

    return schemas, registry


def validate_controlled_contract(
    contract_name: str,
    instance: Any,
    *,
    schemas_dir: Path = CONTROLLED_EXECUTION_SCHEMAS_DIR,
) -> List[Dict[str, str]]:
    """
    Validate an instance against one of the 4 Controlled Execution schemas offline.
    Redacts any untrusted/user-controlled keys in field_path as [REDACTED_KEY].
    """
    if contract_name not in CONTROLLED_EXECUTION_SCHEMA_FILES:
        raise SchemaValidationError("UNKNOWN_CONTRACT_NAME", "validation")

    schemas, registry = load_controlled_execution_schemas(schemas_dir=schemas_dir)
    schema = schemas[contract_name]
    allowed_keys = _collect_schema_property_names(schema)
    validator = Draft202012Validator(schema, registry=registry)

    errors: List[Dict[str, str]] = []
    for err in sorted(validator.iter_errors(instance), key=lambda e: (list(e.absolute_path), e.validator)):
        rule_name = str(err.validator).upper()
        errors.append(
            {
                "code": f"SCHEMA_{rule_name}_VIOLATION",
                "category": "validation",
                "field_path": _format_safe_json_path(err.absolute_path, allowed_keys=allowed_keys),
            }
        )
    return errors


# ---------------------------------------------------------------------------
# Syntactic Path Guard (syntactic ONLY — does NOT prove filesystem confinement)
# ---------------------------------------------------------------------------

def validate_fixture_target_rel_path(
    path_str: Any,
    *,
    max_length: int = COMPILED_MAX_REL_PATH_LEN,
) -> bool:
    """
    Strictly validate syntactic safety of a relative POSIX fixture target path.

    Boundary note: passing this check proves ONLY syntactic well-formedness.
    Physical filesystem confinement, symlink/junction/hard-link rejection, and
    TOCTOU mitigation belong to P39 (FixtureConfinementGuard).
    """
    if not isinstance(path_str, str) or not path_str:
        return False
    if len(path_str) > max_length or len(path_str) > COMPILED_MAX_REL_PATH_LEN:
        return False
    # Reject non-NFC or invisible/control/bidi Unicode characters
    if unicodedata.normalize("NFC", path_str) != path_str:
        return False
    for ch in path_str:
        code = ord(ch)
        if code < 32 or code == 127:
            return False
        if unicodedata.category(ch) in {"Cc", "Cf", "Cs", "Zl", "Zp"}:
            return False
    if path_str.startswith("/") or path_str.startswith("\\"):
        return False
    if "\\" in path_str:
        return False
    if WINDOWS_DRIVE_RE.match(path_str):
        return False
    if WINDOWS_FORBIDDEN_CHARS_RE.search(path_str):
        return False

    parts = path_str.split("/")
    for part in parts:
        if part in ("", ".", ".."):
            return False
        if ":" in part:
            return False
        if part.startswith(" ") or part.endswith(" ") or part.endswith("."):
            return False
        if WINDOWS_RESERVED_DEVICE_RE.match(part):
            return False
    return True


# ---------------------------------------------------------------------------
# ExecutionPolicy (static, default-deny, compiled invariants)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class LoadedExecutionPolicy:
    """Immutable validated ExecutionPolicy with its canonical SHA-256 policy_digest."""

    policy_id: str
    policy_digest: str
    execution_environment: str
    corporate_repositories_writable: bool
    operational_execution_enabled: bool
    candidate_capabilities: FrozenSet[str]
    enabled_operational_capabilities: FrozenSet[str]
    forbidden_capabilities: FrozenSet[str]
    max_target_files: int
    max_content_bytes: int
    max_rel_path_length: int
    max_approval_ttl_seconds: int
    single_use_approval_required: bool
    allowed_effects: FrozenSet[str]
    required_preconditions: FrozenSet[str]
    _canonical_bytes: bytes

    def to_dict(self) -> Dict[str, Any]:
        return parse_json_strict(self._canonical_bytes, max_bytes=MAX_INPUT_BYTES)


def validate_execution_policy(
    policy_data: Any,
    *,
    schemas_dir: Path = CONTROLLED_EXECUTION_SCHEMAS_DIR,
) -> LoadedExecutionPolicy:
    """
    Validate an ExecutionPolicy mapping against Draft 2020-12 schema AND compiled
    hard-coded invariants. Raises ControlledExecutionError fail-closed on any violation.
    """
    if not isinstance(policy_data, Mapping):
        raise ControlledExecutionError("POLICY_INVALID_TYPE", "policy")

    schema_errors = validate_controlled_contract("execution_policy", policy_data, schemas_dir=schemas_dir)
    if schema_errors:
        raise ControlledExecutionError("POLICY_SCHEMA_INVALID", "policy", detail_code=schema_errors[0]["code"])

    # Compiled invariants (defense-in-depth beyond JSON Schema)
    if policy_data.get("default_decision") != "deny":
        raise ControlledExecutionError("POLICY_DEFAULT_NOT_DENY", "policy")
    if policy_data.get("execution_environment") != COMPILED_EXECUTION_ENVIRONMENT:
        raise ControlledExecutionError("POLICY_ENVIRONMENT_FORBIDDEN", "policy")
    if policy_data.get("corporate_repositories_writable") is not False:
        raise ControlledExecutionError("POLICY_CORPORATE_WRITE_FORBIDDEN", "policy")
    if policy_data.get("operational_execution_enabled") is not False:
        raise ControlledExecutionError("POLICY_OPERATIONAL_EXECUTION_FORBIDDEN_IN_P38", "policy")

    enabled_ops = frozenset(policy_data.get("enabled_operational_capabilities", []))
    if enabled_ops:
        raise ControlledExecutionError("POLICY_OPERATIONAL_CAPABILITIES_FORBIDDEN_IN_P38", "policy")

    cand_caps = frozenset(policy_data.get("candidate_capabilities", []))
    if not cand_caps or not cand_caps.issubset(COMPILED_CANDIDATE_CAPABILITIES):
        raise ControlledExecutionError("POLICY_CANDIDATE_CAPABILITY_OUT_OF_BOUNDS", "policy")

    forb_caps = frozenset(policy_data.get("forbidden_capabilities", []))
    if cand_caps & forb_caps:
        raise ControlledExecutionError("POLICY_CAPABILITY_CONFLICT", "policy")

    limits = policy_data["limits"]
    if (
        type(limits["max_target_files"]) is not int
        or limits["max_target_files"] != COMPILED_MAX_TARGET_FILES
        or type(limits["max_content_bytes"]) is not int
        or not (1 <= limits["max_content_bytes"] <= COMPILED_MAX_CONTENT_BYTES)
        or type(limits["max_rel_path_length"]) is not int
        or not (1 <= limits["max_rel_path_length"] <= COMPILED_MAX_REL_PATH_LEN)
        or type(limits["max_approval_ttl_seconds"]) is not int
        or not (1 <= limits["max_approval_ttl_seconds"] <= COMPILED_MAX_APPROVAL_TTL_SECONDS)
        or limits["single_use_approval_required"] is not True
    ):
        raise ControlledExecutionError("POLICY_LIMITS_OUT_OF_BOUNDS", "policy")

    allowed_effs = frozenset(policy_data.get("allowed_effects", []))
    if not allowed_effs or not allowed_effs.issubset(COMPILED_ALLOWED_EFFECTS):
        raise ControlledExecutionError("POLICY_ALLOWED_EFFECTS_OUT_OF_BOUNDS", "policy")

    req_preconds = frozenset(policy_data.get("required_preconditions", []))
    if not req_preconds:
        raise ControlledExecutionError("POLICY_PRECONDITIONS_MISSING", "policy")

    canonical_bytes = canonical_json_bytes(dict(policy_data))
    policy_digest = sha256_bytes(canonical_bytes)

    return LoadedExecutionPolicy(
        policy_id=str(policy_data["policy_id"]),
        policy_digest=policy_digest,
        execution_environment=str(policy_data["execution_environment"]),
        corporate_repositories_writable=False,
        operational_execution_enabled=False,
        candidate_capabilities=cand_caps,
        enabled_operational_capabilities=frozenset(),
        forbidden_capabilities=forb_caps,
        max_target_files=limits["max_target_files"],
        max_content_bytes=limits["max_content_bytes"],
        max_rel_path_length=limits["max_rel_path_length"],
        max_approval_ttl_seconds=limits["max_approval_ttl_seconds"],
        single_use_approval_required=True,
        allowed_effects=allowed_effs,
        required_preconditions=req_preconds,
        _canonical_bytes=canonical_bytes,
    )


def load_static_execution_policy(
    *,
    schemas_dir: Path = CONTROLLED_EXECUTION_SCHEMAS_DIR,
) -> LoadedExecutionPolicy:
    """
    Load the static ExecutionPolicy exclusively from the fixed Harness path
    `.harness/policies/controlled-execution-policy.yaml`.
    Never accepts a user-supplied, CLI, or env-var path.
    """
    policy_path = STATIC_POLICY_PATH.resolve()
    if not policy_path.is_file():
        raise ControlledExecutionError("POLICY_FILE_MISSING", "policy")
    try:
        st = policy_path.stat()
        if st.st_size > MAX_INPUT_BYTES:
            raise ControlledExecutionError("POLICY_SIZE_EXCEEDED", "policy")
        raw = policy_path.read_bytes()
    except OSError as exc:
        raise ControlledExecutionError("POLICY_FILE_UNREADABLE", "policy") from exc
    try:
        parsed = parse_yaml_strict(raw, max_bytes=MAX_INPUT_BYTES)
    except StrictParseError as exc:
        raise ControlledExecutionError("POLICY_PARSE_FAILED", "policy", detail_code=exc.code) from exc
    return validate_execution_policy(parsed, schemas_dir=schemas_dir)


# ---------------------------------------------------------------------------
# Canonical Immutable FixtureActionPlan
# ---------------------------------------------------------------------------

def compute_fixture_plan_hash(plan_data: Mapping[str, Any]) -> str:
    """
    Compute canonical SHA-256 plan_hash over the full FixtureActionPlan,
    excluding ONLY the self-referential 'plan_hash' field.
    All material fields (ids, environment, fixture_id, capability, target,
    arguments/content/digests, preconditions, allowed_effects, policy_digest,
    source_digests) are included.
    """
    if not isinstance(plan_data, Mapping):
        raise ControlledExecutionError("PLAN_INVALID_TYPE", "validation")
    material = {k: v for k, v in plan_data.items() if k != "plan_hash"}
    return sha256_bytes(canonical_json_bytes(material))


def _compute_component_digest(value: Any) -> str:
    return sha256_bytes(canonical_json_bytes(value))


@dataclass(frozen=True)
class CanonicalFixturePlan:
    """
    Immutable wrapper holding the validated canonical bytes of a FixtureActionPlan.
    Mutations to dictionaries returned by `to_dict()` never alter internal state.
    """

    plan_id: str
    task_id: str
    plan_hash: str
    policy_digest: str
    execution_environment: str
    fixture_id: str
    capability_id: str
    target_rel_path: str
    expected_before_sha256: str
    expected_after_sha256: str
    content_byte_length: int
    arguments_digest: str
    preconditions_digest: str
    allowed_effects_digest: str
    source_digests_digest: str
    _canonical_bytes: bytes

    def to_dict(self) -> Dict[str, Any]:
        return parse_json_strict(self._canonical_bytes, max_bytes=MAX_INPUT_BYTES)


def validate_fixture_action_plan(
    plan_data: Any,
    *,
    schemas_dir: Path = CONTROLLED_EXECUTION_SCHEMAS_DIR,
) -> CanonicalFixturePlan:
    """
    Strictly validate a FixtureActionPlan (schema + canonical plan_hash +
    exact UTF-8 byte ceiling + exact content digest + syntactic path +
    unique source_digests). Never re-hashes a tampered plan to make it valid.
    Rejects redacted plan_preview objects.
    """
    if not isinstance(plan_data, Mapping):
        raise ControlledExecutionError("PLAN_INVALID_TYPE", "validation")
    if "redacted_preview" in plan_data:
        raise ControlledExecutionError("PLAN_PREVIEW_NOT_CANONICAL_PLAN", "integrity")

    schema_errors = validate_controlled_contract("fixture_action_plan", plan_data, schemas_dir=schemas_dir)
    if schema_errors:
        raise ControlledExecutionError("PLAN_SCHEMA_INVALID", "validation", detail_code=schema_errors[0]["code"])

    # Deep copy immediately so concurrent caller mutations cannot race validation
    frozen_copy = copy.deepcopy(dict(plan_data))

    if not validate_fixture_target_rel_path(frozen_copy["target_rel_path"]):
        raise ControlledExecutionError("UNSAFE_TARGET_REL_PATH", "policy")

    args = frozen_copy["arguments"]
    new_content = args["new_content"]
    try:
        content_bytes = new_content.encode("utf-8", errors="strict")
    except UnicodeEncodeError as exc:
        raise ControlledExecutionError("INVALID_UTF8_CONTENT", "validation") from exc

    if len(content_bytes) > COMPILED_MAX_CONTENT_BYTES:
        raise ControlledExecutionError("CONTENT_BYTE_LIMIT_EXCEEDED", "policy")

    actual_after_sha256 = sha256_bytes(content_bytes)
    if not hmac.compare_digest(actual_after_sha256, args["expected_after_sha256"]):
        raise ControlledExecutionError("CONTENT_DIGEST_MISMATCH", "integrity")

    seen_src: set[str] = set()
    for src in frozen_copy["source_digests"]:
        spath = src["path"]
        if not validate_fixture_target_rel_path(spath):
            raise ControlledExecutionError("UNSAFE_SOURCE_DIGEST_PATH", "policy")
        if spath in seen_src:
            raise ControlledExecutionError("DUPLICATE_SOURCE_DIGEST_PATH", "validation")
        seen_src.add(spath)

    recomputed_hash = compute_fixture_plan_hash(frozen_copy)
    declared_hash = frozen_copy["plan_hash"]
    if not hmac.compare_digest(declared_hash, recomputed_hash):
        raise ControlledExecutionError("PLAN_HASH_MISMATCH", "integrity")

    canonical_bytes = canonical_json_bytes(frozen_copy)
    return CanonicalFixturePlan(
        plan_id=str(frozen_copy["plan_id"]),
        task_id=str(frozen_copy["task_id"]),
        plan_hash=declared_hash,
        policy_digest=str(frozen_copy["policy_digest"]),
        execution_environment=str(frozen_copy["execution_environment"]),
        fixture_id=str(frozen_copy["fixture_id"]),
        capability_id=str(frozen_copy["capability_id"]),
        target_rel_path=str(frozen_copy["target_rel_path"]),
        expected_before_sha256=str(args["expected_before_sha256"]),
        expected_after_sha256=actual_after_sha256,
        content_byte_length=len(content_bytes),
        arguments_digest=_compute_component_digest(args),
        preconditions_digest=_compute_component_digest(frozen_copy["preconditions"]),
        allowed_effects_digest=_compute_component_digest(frozen_copy["allowed_effects"]),
        source_digests_digest=_compute_component_digest(frozen_copy["source_digests"]),
        _canonical_bytes=canonical_bytes,
    )


def build_fixture_action_plan(
    *,
    plan_id: str,
    task_id: str,
    fixture_id: str,
    capability_id: str,
    target_rel_path: str,
    new_content: str,
    expected_before_sha256: str,
    policy_digest: str,
    preconditions: Sequence[str],
    allowed_effects: Sequence[str],
    source_digests: Sequence[Mapping[str, str]] = (),
    schemas_dir: Path = CONTROLLED_EXECUTION_SCHEMAS_DIR,
) -> CanonicalFixturePlan:
    """
    Build, canonicalize, hash, and validate an immutable FixtureActionPlan in memory.
    Building a plan NEVER grants policy eligibility or operational authorization.
    """
    if not isinstance(new_content, str):
        raise ControlledExecutionError("INVALID_CONTENT_TYPE", "validation")
    try:
        content_bytes = new_content.encode("utf-8", errors="strict")
    except UnicodeEncodeError as exc:
        raise ControlledExecutionError("INVALID_UTF8_CONTENT", "validation") from exc
    if len(content_bytes) > COMPILED_MAX_CONTENT_BYTES:
        raise ControlledExecutionError("CONTENT_BYTE_LIMIT_EXCEEDED", "policy")

    expected_after_sha256 = sha256_bytes(content_bytes)
    normalized_sources = sorted(
        [{"path": str(s["path"]), "sha256": str(s["sha256"])} for s in source_digests],
        key=lambda item: item["path"],
    )

    draft: Dict[str, Any] = {
        "schema_version": CONTROLLED_EXECUTION_SCHEMA_VERSION,
        "plan_id": plan_id,
        "task_id": task_id,
        "execution_environment": COMPILED_EXECUTION_ENVIRONMENT,
        "fixture_id": fixture_id,
        "capability_id": capability_id,
        "target_rel_path": target_rel_path,
        "arguments": {
            "new_content": new_content,
            "expected_before_sha256": expected_before_sha256,
            "expected_after_sha256": expected_after_sha256,
        },
        "preconditions": list(preconditions),
        "allowed_effects": list(allowed_effects),
        "policy_digest": policy_digest,
        "source_digests": normalized_sources,
        "plan_hash": "0" * 64,
    }
    draft["plan_hash"] = compute_fixture_plan_hash(draft)
    return validate_fixture_action_plan(draft, schemas_dir=schemas_dir)


def build_sanitized_plan_preview(plan: CanonicalFixturePlan) -> Dict[str, Any]:
    """
    Produce a minimized, redacted preview for human review without exposing raw
    new_content. Explicitly tagged `redacted_preview: True` so it can NEVER be
    accepted as a canonical FixtureActionPlan.
    """
    data = plan.to_dict()
    return {
        "redacted_preview": True,
        "plan_id": plan.plan_id,
        "task_id": plan.task_id,
        "canonical_plan_hash": plan.plan_hash,
        "policy_digest": plan.policy_digest,
        "execution_environment": plan.execution_environment,
        "fixture_id": plan.fixture_id,
        "capability_id": plan.capability_id,
        "target_rel_path": plan.target_rel_path,
        "expected_before_sha256": plan.expected_before_sha256,
        "expected_after_sha256": plan.expected_after_sha256,
        "content_byte_length": plan.content_byte_length,
        "preconditions": data["preconditions"],
        "allowed_effects": data["allowed_effects"],
        "source_digests": data["source_digests"],
    }


# ---------------------------------------------------------------------------
# Untrusted Task Payload Parser (strict boundary against privilege injection)
# ---------------------------------------------------------------------------

def parse_untrusted_task_action_request(raw_json: str | bytes) -> Dict[str, Any]:
    """
    Parse untrusted JSON input describing a proposed fixture action.
    Strictly rejects any embedded approval, session, snapshot, fixture_root,
    policy override, or unknown key. Never registers fixtures or issues grants.
    """
    parsed = parse_json_strict(raw_json, max_bytes=MAX_INPUT_BYTES)
    if not isinstance(parsed, dict):
        raise ControlledExecutionError("TASK_INPUT_NOT_OBJECT", "validation")

    for key in parsed.keys():
        if key in UNTRUSTED_PRIVILEGED_KEYS:
            raise ControlledExecutionError("UNTRUSTED_PRIVILEGED_FIELD_REJECTED", "authorization")

    allowed_input_keys = frozenset(
        {
            "task_id",
            "plan_id",
            "fixture_id",
            "capability_id",
            "target_rel_path",
            "new_content",
            "expected_before_sha256",
            "preconditions",
            "allowed_effects",
        }
    )
    extra = set(parsed.keys()) - allowed_input_keys
    if extra:
        raise ControlledExecutionError("UNTRUSTED_UNEXPECTED_INPUT_FIELD", "validation")

    missing = allowed_input_keys - set(parsed.keys())
    if missing:
        raise ControlledExecutionError("TASK_INPUT_MISSING_REQUIRED_FIELD", "validation")

    return copy.deepcopy(parsed)


# ---------------------------------------------------------------------------
# Trusted Fixture Snapshot & Policy Eligibility Evaluation
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class TrustedFixtureRecord:
    """
    Synthetic fixture identity registered exclusively by the trusted session layer.
    In P38 this is strictly an in-memory synthetic identity and snapshot; it does
    NOT assert physical directory existence or OS filesystem isolation (P39).
    """

    fixture_id: str
    target_digests: Mapping[str, str]
    source_digests: Mapping[str, str]


@dataclass(frozen=True)
class PolicyEvaluationResult:
    """
    Result of deterministic policy eligibility evaluation.
    `eligible == True` means ONLY that the plan satisfies policy invariants and
    may be presented for trusted approval; `operational_authorized` is ALWAYS False.
    """

    eligible: bool
    reason_codes: Tuple[str, ...]
    policy_digest: str
    operational_authorized: bool = False


def evaluate_policy_eligibility(
    plan: CanonicalFixturePlan,
    policy: LoadedExecutionPolicy,
    *,
    trusted_fixture: Optional[TrustedFixtureRecord],
) -> PolicyEvaluationResult:
    """
    Deterministically evaluate whether a CanonicalFixturePlan is eligible under
    a validated LoadedExecutionPolicy and a trusted fixture snapshot.
    Default-deny, fail-closed, zero side effects, NEVER grants operational execution.
    """
    reasons: List[str] = []
    plan_dict = plan.to_dict()

    # 1. Policy digest binding
    if not hmac.compare_digest(plan.policy_digest, policy.policy_digest):
        reasons.append("POLICY_DIGEST_DRIFT")

    # 2. Environment and capability checks
    if plan.execution_environment != policy.execution_environment:
        reasons.append("ENVIRONMENT_NOT_ALLOWED")

    if plan.capability_id in policy.forbidden_capabilities:
        reasons.append("CAPABILITY_FORBIDDEN_BY_POLICY")
    elif plan.capability_id not in policy.candidate_capabilities:
        reasons.append("CAPABILITY_NOT_IN_CANDIDATE_ALLOWLIST")

    # 3. Syntactic path & byte limits
    if not validate_fixture_target_rel_path(plan.target_rel_path, max_length=policy.max_rel_path_length):
        reasons.append("TARGET_PATH_POLICY_VIOLATION")

    if plan.content_byte_length > policy.max_content_bytes:
        reasons.append("CONTENT_BYTE_LIMIT_EXCEEDED")

    # 4. Effects and preconditions
    plan_effects = set(plan_dict["allowed_effects"])
    if not plan_effects.issubset(policy.allowed_effects):
        reasons.append("ALLOWED_EFFECTS_EXCEED_POLICY")

    plan_preconds = set(plan_dict["preconditions"])
    if not policy.required_preconditions.issubset(plan_preconds):
        reasons.append("REQUIRED_PRECONDITIONS_MISSING")

    # 5. Trusted fixture registration & snapshot drift checks
    if trusted_fixture is None or trusted_fixture.fixture_id != plan.fixture_id:
        reasons.append("FIXTURE_NOT_REGISTERED_IN_TRUSTED_SESSION")
    else:
        live_target_digest = trusted_fixture.target_digests.get(plan.target_rel_path)
        if live_target_digest is None:
            reasons.append("TARGET_NOT_IN_TRUSTED_FIXTURE_SCOPE")
        elif not hmac.compare_digest(live_target_digest, plan.expected_before_sha256):
            reasons.append("TARGET_DRIFT_DETECTED")

        # Reconcile every declared source digest against trusted snapshot
        for src in plan_dict["source_digests"]:
            spath = src["path"]
            expected_sha = src["sha256"]
            live_src_sha = trusted_fixture.source_digests.get(spath)
            if live_src_sha is None or not hmac.compare_digest(live_src_sha, expected_sha):
                reasons.append("SOURCE_DRIFT_DETECTED")
                break

    if reasons:
        return PolicyEvaluationResult(
            eligible=False,
            reason_codes=tuple(sorted(set(reasons))),
            policy_digest=policy.policy_digest,
            operational_authorized=False,
        )

    return PolicyEvaluationResult(
        eligible=True,
        reason_codes=("POLICY_ELIGIBLE_AWAITING_APPROVAL",),
        policy_digest=policy.policy_digest,
        operational_authorized=False,
    )


# ---------------------------------------------------------------------------
# Trusted ApprovalSession (in-memory only, synthetic origin for P38)
# ---------------------------------------------------------------------------

@dataclass
class _SessionApprovalEntry:
    """Internal trusted record inside ApprovalSession (never exposed externally)."""

    approval_id: str
    decision: str
    issued_at_utc: datetime
    expires_at_utc: datetime
    issued_mono: float
    expires_mono: float
    plan_hash: str
    policy_digest: str
    approval_canonical_bytes: bytes
    consumed: bool = False
    revoked: bool = False


class ApprovalSession:
    """
    Trusted in-memory session boundary controlling synthetic fixture registration,
    approval issuance, revocation, revalidation, and atomic single-use consumption.

    Trust model (Alternative A — P38 Foundation):
    - Operated strictly by trusted runtime/test-harness code, physically separated
      from untrusted task payload parsing.
    - A valid ExecutionApproval JSON document is ONLY a representation; it carries
      ZERO authority unless it matches an active, unconsumed, non-revoked entry
      issued inside THIS exact session instance.
    - Closing or restarting the session invalidates all grants immediately.
    - Does NOT provide cryptographic human identity or protect against a
      same-privilege local process or compromised host.
    """

    def __init__(
        self,
        *,
        session_id: Optional[str] = None,
        clock_utc: Optional[UtcClockFn] = None,
        clock_monotonic: Optional[MonotonicClockFn] = None,
        schemas_dir: Path = CONTROLLED_EXECUTION_SCHEMAS_DIR,
    ) -> None:
        sid = session_id or f"sess-{secrets.token_hex(8)}"
        if not isinstance(sid, str) or not SAFE_ID_RE.match(sid):
            raise ControlledExecutionError("INVALID_SESSION_ID", "validation")
        self._session_id: str = sid
        self._session_nonce: str = secrets.token_hex(32)  # Private; never exported
        self._session_context_digest: str = sha256_bytes(
            f"{self._session_id}:{self._session_nonce}".encode("utf-8")
        )
        self._clock_utc: UtcClockFn = clock_utc or _default_utc_clock
        self._clock_monotonic: MonotonicClockFn = clock_monotonic or _default_monotonic_clock
        self._schemas_dir: Path = schemas_dir
        self._lock = threading.Lock()
        self._closed: bool = False
        self._fixtures: Dict[str, TrustedFixtureRecord] = {}
        self._approvals: Dict[str, _SessionApprovalEntry] = {}
        self._evidence_counter: int = 0

    @property
    def session_id(self) -> str:
        return self._session_id

    @property
    def is_closed(self) -> bool:
        with self._lock:
            return self._closed

    def close(self) -> None:
        """Close the session and immediately invalidate all registered approvals."""
        with self._lock:
            self._closed = True
            for entry in self._approvals.values():
                entry.revoked = True

    def register_fixture(
        self,
        fixture_id: str,
        *,
        target_digests: Mapping[str, str],
        source_digests: Optional[Mapping[str, str]] = None,
    ) -> TrustedFixtureRecord:
        """
        Register or update a synthetic fixture identity and its trusted digest
        snapshot inside this session. Callable ONLY by trusted host/test code.
        """
        if not isinstance(fixture_id, str) or not SAFE_SLUG_ID_RE.match(fixture_id):
            raise ControlledExecutionError("INVALID_FIXTURE_ID", "validation")
        clean_targets: Dict[str, str] = {}
        for rel, digest in target_digests.items():
            if not validate_fixture_target_rel_path(rel):
                raise ControlledExecutionError("UNSAFE_FIXTURE_TARGET_PATH", "policy")
            if not isinstance(digest, str) or not SHA256_HEX_RE.match(digest):
                raise ControlledExecutionError("INVALID_TARGET_DIGEST", "validation")
            clean_targets[rel] = digest

        clean_sources: Dict[str, str] = {}
        for rel, digest in (source_digests or {}).items():
            if not validate_fixture_target_rel_path(rel):
                raise ControlledExecutionError("UNSAFE_SOURCE_DIGEST_PATH", "policy")
            if not isinstance(digest, str) or not SHA256_HEX_RE.match(digest):
                raise ControlledExecutionError("INVALID_SOURCE_DIGEST", "validation")
            clean_sources[rel] = digest

        with self._lock:
            if self._closed:
                raise ControlledExecutionError("SESSION_CLOSED", "authorization")
            record = TrustedFixtureRecord(
                fixture_id=fixture_id,
                target_digests=dict(clean_targets),
                source_digests=dict(clean_sources),
            )
            self._fixtures[fixture_id] = record
            return record

    def get_trusted_fixture(self, fixture_id: str) -> Optional[TrustedFixtureRecord]:
        with self._lock:
            return self._fixtures.get(fixture_id)

    def _next_evidence_id(self) -> str:
        self._evidence_counter += 1
        return f"ev-{self._session_id[:16]}-{self._evidence_counter:04d}"

    def _now_utc_safe(self) -> datetime:
        now = self._clock_utc()
        if not isinstance(now, datetime):
            raise ControlledExecutionError("INVALID_CLOCK_VALUE", "validation")
        if now.tzinfo is None:
            now = now.replace(tzinfo=timezone.utc)
        return now.astimezone(timezone.utc)

    def issue_synthetic_approval(
        self,
        plan: CanonicalFixturePlan,
        policy: LoadedExecutionPolicy,
        *,
        ttl_seconds: int = 60,
        decision: str = "approved",
        approval_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Issue a synthetic ExecutionApproval representation inside this trusted
        session after verifying policy eligibility.

        NOTE: Exclusively synthetic for P38 foundation testing; does NOT represent
        cryptographically authenticated human approval or grant operational execution.
        """
        if not isinstance(plan, CanonicalFixturePlan):
            raise ControlledExecutionError("CANONICAL_PLAN_REQUIRED", "integrity")
        if not isinstance(policy, LoadedExecutionPolicy):
            raise ControlledExecutionError("VALIDATED_POLICY_REQUIRED", "policy")
        if decision not in {"approved", "denied"}:
            raise ControlledExecutionError("INVALID_APPROVAL_DECISION_KIND", "validation")
        if type(ttl_seconds) is not int or not (1 <= ttl_seconds <= policy.max_approval_ttl_seconds):
            raise ControlledExecutionError("INVALID_APPROVAL_TTL", "policy")

        aid = approval_id or f"appr-{secrets.token_hex(8)}"
        if not isinstance(aid, str) or not SAFE_ID_RE.match(aid):
            raise ControlledExecutionError("INVALID_APPROVAL_ID", "validation")

        with self._lock:
            if self._closed:
                raise ControlledExecutionError("SESSION_CLOSED", "authorization")
            if aid in self._approvals:
                raise ControlledExecutionError("DUPLICATE_APPROVAL_ID", "integrity")

            trusted_fixture = self._fixtures.get(plan.fixture_id)
            if decision == "approved":
                elig = evaluate_policy_eligibility(plan, policy, trusted_fixture=trusted_fixture)
                if not elig.eligible:
                    raise ControlledExecutionError(
                        "CANNOT_APPROVE_INELIGIBLE_PLAN",
                        "policy",
                        detail_code=elig.reason_codes[0],
                    )

            issued_utc = self._now_utc_safe()
            expires_utc = issued_utc + timedelta(seconds=ttl_seconds)
            issued_mono = float(self._clock_monotonic())
            expires_mono = issued_mono + float(ttl_seconds)

            approval_doc: Dict[str, Any] = {
                "schema_version": CONTROLLED_EXECUTION_SCHEMA_VERSION,
                "approval_id": aid,
                "session_id": self._session_id,
                "session_context_digest": self._session_context_digest,
                "task_id": plan.task_id,
                "plan_id": plan.plan_id,
                "plan_hash": plan.plan_hash,
                "policy_digest": policy.policy_digest,
                "execution_environment": plan.execution_environment,
                "fixture_id": plan.fixture_id,
                "capability_id": plan.capability_id,
                "target_rel_path": plan.target_rel_path,
                "expected_before_sha256": plan.expected_before_sha256,
                "expected_after_sha256": plan.expected_after_sha256,
                "arguments_digest": plan.arguments_digest,
                "preconditions_digest": plan.preconditions_digest,
                "allowed_effects_digest": plan.allowed_effects_digest,
                "source_digests_digest": plan.source_digests_digest,
                "decision": decision,
                "approval_origin": "synthetic_trusted_session",
                "single_use": True,
                "issued_at_utc": _format_utc(issued_utc),
                "expires_at_utc": _format_utc(expires_utc),
            }

            schema_errs = validate_controlled_contract(
                "execution_approval", approval_doc, schemas_dir=self._schemas_dir
            )
            if schema_errs:
                raise ControlledExecutionError(
                    "APPROVAL_SCHEMA_INVALID", "validation", detail_code=schema_errs[0]["code"]
                )

            self._approvals[aid] = _SessionApprovalEntry(
                approval_id=aid,
                decision=decision,
                issued_at_utc=issued_utc,
                expires_at_utc=expires_utc,
                issued_mono=issued_mono,
                expires_mono=expires_mono,
                plan_hash=plan.plan_hash,
                policy_digest=policy.policy_digest,
                approval_canonical_bytes=canonical_json_bytes(approval_doc),
                consumed=False,
                revoked=(decision != "approved"),
            )
            return copy.deepcopy(approval_doc)

    def revoke_approval(self, approval_id: str) -> bool:
        """Revoke an approval issued in this session (in-memory only, irreversible)."""
        with self._lock:
            entry = self._approvals.get(approval_id)
            if entry is None:
                return False
            entry.revoked = True
            return True

    def is_approval_consumed(self, approval_id: str) -> bool:
        with self._lock:
            entry = self._approvals.get(approval_id)
            return bool(entry is not None and entry.consumed)

    def _build_evidence(
        self,
        *,
        task_id: Optional[str],
        plan_id: Optional[str],
        plan_hash: Optional[str],
        policy_digest: Optional[str],
        approval_id: Optional[str],
        fixture_id: Optional[str],
        capability_id: Optional[str],
        execution_kind: str,
        outcome: str,
        eligibility: bool,
        approval_valid: bool,
        simulated_consumption: bool,
        reason_codes: Sequence[str],
        disclaimer: str,
    ) -> Dict[str, Any]:
        # Sanitize all optional IDs/hashes: never echo untrusted invalid strings
        safe_task_id = task_id if isinstance(task_id, str) and SAFE_ID_RE.match(task_id) else None
        safe_plan_id = plan_id if isinstance(plan_id, str) and SAFE_ID_RE.match(plan_id) else None
        safe_plan_hash = plan_hash if isinstance(plan_hash, str) and SHA256_HEX_RE.match(plan_hash) else None
        safe_policy_digest = (
            policy_digest if isinstance(policy_digest, str) and SHA256_HEX_RE.match(policy_digest) else None
        )
        safe_approval_id = (
            approval_id if isinstance(approval_id, str) and SAFE_ID_RE.match(approval_id) else None
        )
        safe_fixture_id = (
            fixture_id if isinstance(fixture_id, str) and SAFE_SLUG_ID_RE.match(fixture_id) else None
        )
        safe_cap = capability_id if capability_id in COMPILED_CANDIDATE_CAPABILITIES else None
        safe_codes = sorted(
            {c for c in reason_codes if isinstance(c, str) and CODE_TOKEN_RE.match(c)}
        ) or ["INTERNAL_BLOCK"]

        try:
            recorded_at = _format_utc(self._now_utc_safe())
        except ControlledExecutionError:
            recorded_at = "1970-01-01T00:00:00Z"

        evidence: Dict[str, Any] = {
            "schema_version": CONTROLLED_EXECUTION_SCHEMA_VERSION,
            "evidence_id": self._next_evidence_id(),
            "task_id": safe_task_id,
            "plan_id": safe_plan_id,
            "plan_hash": safe_plan_hash,
            "policy_digest": safe_policy_digest,
            "session_id": self._session_id,
            "approval_id": safe_approval_id,
            "fixture_id": safe_fixture_id,
            "capability_id": safe_cap,
            "execution_kind": execution_kind,
            "outcome": outcome,
            "eligibility": bool(eligibility),
            "approval_valid": bool(approval_valid),
            "simulated_consumption": bool(simulated_consumption),
            "operational_authorized": False,
            "dispatch_count": 0,
            "real_side_effects": False,
            "reason_codes": safe_codes,
            "recorded_at_utc": recorded_at,
            "disclaimer": disclaimer[:256],
        }
        errs = validate_controlled_contract("execution_evidence", evidence, schemas_dir=self._schemas_dir)
        if errs:
            raise ControlledExecutionError("EVIDENCE_CONTRACT_VIOLATION", "validation", detail_code=errs[0]["code"])
        return evidence

    def simulate_gate_and_consume(
        self,
        *,
        plan: Any,
        policy: Any,
        approval_doc: Any,
        post_consume_hook: Optional[Callable[[], None]] = None,
    ) -> Dict[str, Any]:
        """
        Full P38 foundation gate:
        1. Revalidate policy, canonical plan, and trusted session state.
        2. Revalidate ExecutionApproval schema, session registry origin,
           non-revocation, non-consumption, UTC + monotonic expiration,
           and full binding to canonical plan & policy.
        3. Revalidate live policy eligibility against trusted session snapshot.
        4. Atomically consume the single-use approval BEFORE any simulated
           post-consumption step (if `post_consume_hook` raises, fail closed
           and keep the approval permanently consumed).
        5. Return a sanitized ExecutionEvidence with `operational_authorized: False`,
           `dispatch_count: 0`, and `real_side_effects: False`.
        """
        with self._lock:
            # Extract safe metadata opportunistically for evidence without trusting input
            p_task = plan.task_id if isinstance(plan, CanonicalFixturePlan) else None
            p_plan_id = plan.plan_id if isinstance(plan, CanonicalFixturePlan) else None
            p_hash = plan.plan_hash if isinstance(plan, CanonicalFixturePlan) else None
            p_fix = plan.fixture_id if isinstance(plan, CanonicalFixturePlan) else None
            p_cap = plan.capability_id if isinstance(plan, CanonicalFixturePlan) else None
            pol_dig = policy.policy_digest if isinstance(policy, LoadedExecutionPolicy) else None
            app_id = approval_doc.get("approval_id") if isinstance(approval_doc, Mapping) else None

            def _blocked(
                outcome: str,
                codes: Sequence[str],
                *,
                elig: bool = False,
                app_ok: bool = False,
                consumed: bool = False,
            ) -> Dict[str, Any]:
                return self._build_evidence(
                    task_id=p_task,
                    plan_id=p_plan_id,
                    plan_hash=p_hash,
                    policy_digest=pol_dig,
                    approval_id=app_id,
                    fixture_id=p_fix,
                    capability_id=p_cap,
                    execution_kind="blocked",
                    outcome=outcome,
                    eligibility=elig,
                    approval_valid=app_ok,
                    simulated_consumption=consumed,
                    reason_codes=codes,
                    disclaimer="P38 foundation gate blocked: zero dispatches and zero real side effects.",
                )

            # 1. Session active check
            if self._closed:
                return _blocked("blocked_by_session", ["SESSION_CLOSED"])

            # 2. Validate policy & canonical plan types (never accept plan_preview or raw dict)
            if not isinstance(policy, LoadedExecutionPolicy):
                return _blocked("blocked_by_policy", ["VALIDATED_POLICY_REQUIRED"])

            if isinstance(plan, Mapping) and "redacted_preview" in plan:
                return _blocked("blocked_by_integrity", ["PLAN_PREVIEW_NOT_CANONICAL_PLAN"])

            if not isinstance(plan, CanonicalFixturePlan):
                return _blocked("blocked_by_validation", ["CANONICAL_PLAN_REQUIRED"])

            # Re-verify canonical plan integrity (fail-closed)
            try:
                validate_fixture_action_plan(plan.to_dict(), schemas_dir=self._schemas_dir)
            except ControlledExecutionError as exc:
                return _blocked("blocked_by_integrity", [exc.code])

            # 3. Live policy eligibility check against trusted fixture snapshot
            trusted_fixture = self._fixtures.get(plan.fixture_id)
            elig_res = evaluate_policy_eligibility(plan, policy, trusted_fixture=trusted_fixture)
            if not elig_res.eligible:
                drift_codes = {"POLICY_DIGEST_DRIFT", "TARGET_DRIFT_DETECTED", "SOURCE_DRIFT_DETECTED"}
                out = "blocked_by_drift" if (set(elig_res.reason_codes) & drift_codes) else "blocked_by_policy"
                return _blocked(out, elig_res.reason_codes, elig=False)

            # 4. Approval presence & schema validation
            if approval_doc is None:
                return _blocked("blocked_by_approval", ["APPROVAL_MISSING"], elig=True)
            if not isinstance(approval_doc, Mapping):
                return _blocked("blocked_by_approval", ["APPROVAL_INVALID_TYPE"], elig=True)

            app_errs = validate_controlled_contract(
                "execution_approval", approval_doc, schemas_dir=self._schemas_dir
            )
            if app_errs:
                return _blocked(
                    "blocked_by_approval",
                    ["APPROVAL_SCHEMA_INVALID", app_errs[0]["code"]],
                    elig=True,
                )

            # 5. Trusted session registry verification (JSON possession != authority)
            aid = str(approval_doc["approval_id"])
            entry = self._approvals.get(aid)
            if entry is None:
                return _blocked("blocked_by_approval", ["APPROVAL_NOT_REGISTERED_IN_SESSION"], elig=True)

            # Session binding
            if (
                approval_doc["session_id"] != self._session_id
                or not hmac.compare_digest(
                    str(approval_doc["session_context_digest"]), self._session_context_digest
                )
            ):
                return _blocked("blocked_by_session", ["APPROVAL_SESSION_MISMATCH"], elig=True)

            # Exact canonical match against what the trusted session issued
            presented_bytes = canonical_json_bytes(dict(approval_doc))
            if not hmac.compare_digest(presented_bytes, entry.approval_canonical_bytes):
                return _blocked("blocked_by_integrity", ["APPROVAL_TAMPERED_AFTER_ISSUANCE"], elig=True)

            # Decision & revocation checks
            if entry.decision != "approved" or entry.revoked or approval_doc["decision"] != "approved":
                return _blocked("blocked_by_approval", ["APPROVAL_DENIED_OR_REVOKED"], elig=True)

            # Single-use check
            if entry.consumed:
                return _blocked("blocked_by_approval", ["APPROVAL_ALREADY_CONSUMED"], elig=True)

            # 6. Temporal validity (UTC + monotonic; clock rollback rejected conservatively)
            try:
                now_utc = self._now_utc_safe()
                now_mono = float(self._clock_monotonic())
            except (ControlledExecutionError, TypeError, ValueError):
                return _blocked("blocked_by_validation", ["INVALID_CLOCK_VALUE"], elig=True)

            if now_utc < entry.issued_at_utc or now_mono < entry.issued_mono:
                return _blocked("blocked_by_approval", ["CLOCK_ROLLBACK_DETECTED"], elig=True)
            if now_utc >= entry.expires_at_utc or now_mono >= entry.expires_mono:
                return _blocked("blocked_by_approval", ["APPROVAL_EXPIRED"], elig=True)

            # 7. Complete binding verification against canonical plan & policy
            binding_mismatches: List[str] = []
            if approval_doc["task_id"] != plan.task_id:
                binding_mismatches.append("APPROVAL_TASK_ID_MISMATCH")
            if approval_doc["plan_id"] != plan.plan_id:
                binding_mismatches.append("APPROVAL_PLAN_ID_MISMATCH")
            if not hmac.compare_digest(str(approval_doc["plan_hash"]), plan.plan_hash):
                binding_mismatches.append("APPROVAL_PLAN_HASH_MISMATCH")
            if not hmac.compare_digest(str(approval_doc["policy_digest"]), policy.policy_digest):
                binding_mismatches.append("APPROVAL_POLICY_DIGEST_MISMATCH")
            if approval_doc["execution_environment"] != plan.execution_environment:
                binding_mismatches.append("APPROVAL_ENVIRONMENT_MISMATCH")
            if approval_doc["fixture_id"] != plan.fixture_id:
                binding_mismatches.append("APPROVAL_FIXTURE_MISMATCH")
            if approval_doc["capability_id"] != plan.capability_id:
                binding_mismatches.append("APPROVAL_CAPABILITY_MISMATCH")
            if approval_doc["target_rel_path"] != plan.target_rel_path:
                binding_mismatches.append("APPROVAL_TARGET_PATH_MISMATCH")
            if not hmac.compare_digest(
                str(approval_doc["expected_before_sha256"]), plan.expected_before_sha256
            ):
                binding_mismatches.append("APPROVAL_BEFORE_DIGEST_MISMATCH")
            if not hmac.compare_digest(
                str(approval_doc["expected_after_sha256"]), plan.expected_after_sha256
            ):
                binding_mismatches.append("APPROVAL_AFTER_DIGEST_MISMATCH")
            if not hmac.compare_digest(str(approval_doc["arguments_digest"]), plan.arguments_digest):
                binding_mismatches.append("APPROVAL_ARGUMENTS_DIGEST_MISMATCH")
            if not hmac.compare_digest(
                str(approval_doc["preconditions_digest"]), plan.preconditions_digest
            ):
                binding_mismatches.append("APPROVAL_PRECONDITIONS_DIGEST_MISMATCH")
            if not hmac.compare_digest(
                str(approval_doc["allowed_effects_digest"]), plan.allowed_effects_digest
            ):
                binding_mismatches.append("APPROVAL_EFFECTS_DIGEST_MISMATCH")
            if not hmac.compare_digest(
                str(approval_doc["source_digests_digest"]), plan.source_digests_digest
            ):
                binding_mismatches.append("APPROVAL_SOURCE_DIGESTS_MISMATCH")

            if binding_mismatches:
                return _blocked("blocked_by_drift", binding_mismatches, elig=True)

            # 8. Atomic single-use consumption BEFORE any post-consumption step
            entry.consumed = True

            if post_consume_hook is not None:
                try:
                    post_consume_hook()
                except Exception:
                    # Fail-closed: approval remains permanently consumed; zero retry
                    return _blocked(
                        "blocked_by_foundation_limit",
                        ["POST_CONSUME_ERROR_APPROVAL_REMAINS_CONSUMED"],
                        elig=True,
                        app_ok=True,
                        consumed=True,
                    )

            # 9. Emit simulated-only evidence (operational_authorized ALWAYS False)
            return self._build_evidence(
                task_id=plan.task_id,
                plan_id=plan.plan_id,
                plan_hash=plan.plan_hash,
                policy_digest=policy.policy_digest,
                approval_id=aid,
                fixture_id=plan.fixture_id,
                capability_id=plan.capability_id,
                execution_kind="simulated",
                outcome="simulated_consumption_completed",
                eligibility=True,
                approval_valid=True,
                simulated_consumption=True,
                reason_codes=["SIMULATED_CONSUMPTION_OK", "OPERATIONAL_EXECUTION_DISABLED_IN_P38"],
                disclaimer=(
                    "Synthetic P38 foundation validation and single-use consumption only; "
                    "operational_authorized=false, dispatch_count=0, real_side_effects=false."
                ),
            )
