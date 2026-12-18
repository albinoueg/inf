#!/usr/bin/env python3
"""
INF Harness — Agent Runtime Foundation Contracts, Integrity & Security Controls.

Offline, deterministic, redact-by-default contract loading, Draft 2020-12 JSON Schema
validation, canonical SHA-256 hashing, safe relative path validation, and semantic
consistency checks for v0.5.0 (Prompt 33).

This module is intentionally self-contained to avoid namespace collisions with
other Harness tool modules (e.g., dependency-intelligence/common.py) and to keep
runtime schema_version independent from historical tool version constants.
"""

from __future__ import annotations

import functools
import hashlib
import hmac
import json
import math
import os
import re
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

import yaml
from jsonschema import Draft202012Validator, SchemaError
from referencing import Registry, Resource
from referencing.exceptions import NoSuchResource


RUNTIME_SCHEMA_VERSION = 1
MAX_INPUT_BYTES = 262_144  # 256 KiB proportional limit for runtime contract payloads

SCHEMAS_DIR = Path(__file__).resolve().parents[2] / "runtime" / "schemas"

CONTRACT_SCHEMA_FILES: Dict[str, str] = {
    "task_request": "task-request.schema.json",
    "task_context": "task-context.schema.json",
    "task_plan": "task-plan.schema.json",
    "task_state": "task-state.schema.json",
    "task_result": "task-result.schema.json",
    "authorization_decision": "authorization-decision.schema.json",
}

# Only self-referential plan_hash and explicitly non-authoritative volatile_metadata
# are excluded from plan hash computation. All scope-defining fields are included.
PLAN_HASH_EXCLUDED_FIELDS = frozenset({"plan_hash", "volatile_metadata"})

# Closed capability allowlist for v0.5.0 (Prompts 34-35).
IMPLEMENTED_LOCAL_CAPABILITIES = frozenset({"plan_only"})
OPERATIONAL_TOOL_CAPABILITIES = frozenset(
    {
        "context.validate",
        "skills.validate",
        "deps.validate",
        "deps.query",
    }
)
PROSPECTIVE_READ_ONLY_CAPABILITIES = (
    OPERATIONAL_TOOL_CAPABILITIES
    | frozenset({"read_context", "read_dependencies"})
)
KNOWN_MVP_CAPABILITIES = (
    IMPLEMENTED_LOCAL_CAPABILITIES
    | PROSPECTIVE_READ_ONLY_CAPABILITIES
    | frozenset({"propose_controlled_write"})
)

# Capabilities that are NEVER executable in v0.5.0 Foundation/Coordination (Prompts 33-34).
UNIMPLEMENTED_CAPABILITIES = frozenset(
    {
        "controlled_write_execute",
        "external_handoff",
    }
)

# Closed consistency matrix for TaskResult: final_state -> allowed execution_kind -> allowed outcomes
RESULT_CONSISTENCY_MATRIX: Dict[str, Dict[str, frozenset[str]]] = {
    "completed": {
        "plan_only": frozenset({"plan_ready"}),
        "deterministic_read_only": frozenset({"read_only_completed", "read_only_fallback_completed"}),
        "simulated": frozenset({"simulation_completed"}),
    },
    "blocked": {
        "blocked": frozenset(
            {
                "blocked_by_policy",
                "blocked_by_integrity",
                "blocked_by_capability",
            }
        ),
    },
    "awaiting_approval": {
        "pending_approval": frozenset({"awaiting_human_approval"}),
    },
    "failed": {
        "not_executed": frozenset({"failed_validation", "failed_internal"}),
        "plan_only": frozenset({"failed_validation", "failed_internal"}),
        "deterministic_read_only": frozenset({"failed_validation", "failed_internal"}),
        "simulated": frozenset({"failed_validation", "failed_internal"}),
    },
}

# Closed state-machine transition table (shared reference for TaskState semantic validation)
ALLOWED_TRANSITIONS: Dict[str, frozenset[str]] = {
    "received": frozenset({"planned", "blocked", "failed"}),
    "planned": frozenset({"awaiting_approval", "running", "blocked"}),
    "awaiting_approval": frozenset({"running", "blocked"}),
    "running": frozenset({"completed", "blocked", "failed"}),
    "completed": frozenset(),
    "blocked": frozenset(),
    "failed": frozenset(),
}

TERMINAL_STATES = frozenset({"completed", "blocked", "failed"})
STATES_REQUIRING_PLAN_HASH = frozenset({"planned", "awaiting_approval", "running", "completed"})

WINDOWS_DRIVE_RE = re.compile(r"^[A-Za-z]:")
WINDOWS_RESERVED_DEVICE_RE = re.compile(
    r"^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(\..*)?$",
    re.IGNORECASE,
)
SHA256_HEX_RE = re.compile(r"^[0-9a-f]{64}$")
UTC_TIMESTAMP_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")

SENSITIVE_KEY_RE = re.compile(
    r"(pass|passwd|password|secret|token|apikey|api[_-]?key|auth|authorization|"
    r"cred|credential|private[_-]?key|keytab|jaas|bearer|client[_-]?secret|cookie|session[_-]?id)",
    re.IGNORECASE,
)

# Known secret/credential string patterns for redact-by-default output sanitization.
# Note: heuristic pattern redaction is defense-in-depth and does NOT guarantee universal secret detection.
_SECRET_STRING_PATTERNS: Tuple[Tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"(?i)\b(Bearer|Basic)\s+[A-Za-z0-9._~+/=-]{6,}"), r"\1 [REDACTED]"),
    (re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b"), "[REDACTED_JWT]"),
    (re.compile(r"(?i)([a-z][a-z0-9+.-]*://)([^/\s:@]+):([^/\s@]+)@"), r"\1[REDACTED]@"),
    (
        re.compile(
            r"(?i)\b(password|passwd|secret|token|api[_-]?key|client[_-]?secret|authorization)\s*[:=]\s*([^\s,;\"']+)"
        ),
        r"\1=[REDACTED]",
    ),
)


class ContractError(ValueError):
    """Base error for runtime contract operations with sanitized error code and category."""

    def __init__(self, code: str, category: str = "validation", detail_code: Optional[str] = None) -> None:
        self.code = code
        self.category = category
        self.detail_code = detail_code
        super().__init__(code)

    def to_sanitized_dict(self) -> Dict[str, str]:
        payload = {"code": self.code, "category": self.category}
        if self.detail_code:
            payload["detail_code"] = self.detail_code
        return payload


class StrictParseError(ContractError):
    """Raised when JSON or YAML input fails strict parsing or size/type checks."""


class PathSecurityError(ContractError):
    """Raised when a path violates relative-path, confinement, or reparse-point controls."""


class SchemaValidationError(ContractError):
    """Raised when a JSON Schema is invalid or offline resolution fails."""


def sanitize_string(text: str, *, max_length: int = 256) -> str:
    """
    Redact known secret/credential patterns and control characters from a string.
    Defense-in-depth only: does not claim universal secret detection.
    """
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)
    for pattern, replacement in _SECRET_STRING_PATTERNS:
        cleaned = pattern.sub(replacement, cleaned)
    if len(cleaned) > max_length:
        return cleaned[:max_length] + "...[TRUNCATED]"
    return cleaned


def redact_structure(value: Any, *, max_string_length: int = 256) -> Any:
    """
    Recursively redact sensitive keys and known secret patterns in structured data.
    Prefers returning allowlisted/coded values without propagating raw secrets.
    """
    if isinstance(value, Mapping):
        sanitized: Dict[str, Any] = {}
        for k, v in value.items():
            key_str = str(k)
            if SENSITIVE_KEY_RE.search(key_str):
                sanitized[key_str] = "[REDACTED]"
            else:
                sanitized[key_str] = redact_structure(v, max_string_length=max_string_length)
        return sanitized
    if isinstance(value, list):
        return [redact_structure(item, max_string_length=max_string_length) for item in value]
    if isinstance(value, str):
        return sanitize_string(value, max_length=max_string_length)
    return value


def sanitize_error(code: str, category: str = "validation") -> Dict[str, str]:
    """Return a minimal coded error structure without raw exception text or input values."""
    safe_code = code if re.match(r"^[A-Z][A-Z0-9_]{1,63}$", code) else "INTERNAL_ERROR"
    safe_category = category if category in {
        "validation",
        "integrity",
        "authorization",
        "capability",
        "policy",
        "mode_restriction",
        "runtime_foundation",
        "state_machine",
    } else "validation"
    return {"code": safe_code, "category": safe_category}


def _check_no_non_finite_floats(obj: Any) -> None:
    """Reject NaN, Infinity, and -Infinity anywhere in a parsed structure."""
    if isinstance(obj, float):
        if math.isnan(obj) or math.isinf(obj):
            raise StrictParseError("NON_FINITE_NUMBER_REJECTED", "validation")
    elif isinstance(obj, Mapping):
        for v in obj.values():
            _check_no_non_finite_floats(v)
    elif isinstance(obj, list):
        for item in obj:
            _check_no_non_finite_floats(item)


def parse_json_strict(raw: str | bytes, *, max_bytes: int = MAX_INPUT_BYTES) -> Any:
    """
    Strictly parse UTF-8 JSON rejecting duplicate object keys, NaN/Infinity,
    and payloads exceeding max_bytes. Never leaks raw input content in errors.
    """
    if isinstance(raw, bytes):
        if len(raw) > max_bytes:
            raise StrictParseError("INPUT_SIZE_EXCEEDED", "validation")
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise StrictParseError("INVALID_UTF8_ENCODING", "validation") from exc
    elif isinstance(raw, str):
        encoded_len = len(raw.encode("utf-8"))
        if encoded_len > max_bytes:
            raise StrictParseError("INPUT_SIZE_EXCEEDED", "validation")
        text = raw
    else:
        raise StrictParseError("INVALID_INPUT_TYPE", "validation")

    def _reject_duplicate_keys(pairs: List[Tuple[str, Any]]) -> Dict[str, Any]:
        result: Dict[str, Any] = {}
        for k, v in pairs:
            if k in result:
                raise StrictParseError("DUPLICATE_JSON_KEY", "validation")
            result[k] = v
        return result

    def _reject_non_finite(constant: str) -> Any:
        raise StrictParseError("NON_FINITE_NUMBER_REJECTED", "validation")

    try:
        parsed = json.loads(
            text,
            object_pairs_hook=_reject_duplicate_keys,
            parse_constant=_reject_non_finite,
        )
    except StrictParseError:
        raise
    except json.JSONDecodeError as exc:
        raise StrictParseError("MALFORMED_JSON", "validation") from exc

    _check_no_non_finite_floats(parsed)
    return parsed


class _StrictSafeYAMLLoader(yaml.SafeLoader):
    """YAML SafeLoader subclass rejecting duplicate keys and non-string mapping keys."""


def _construct_strict_mapping(
    loader: _StrictSafeYAMLLoader,
    node: yaml.nodes.MappingNode,
    deep: bool = False,
) -> Dict[str, Any]:
    mapping: Dict[str, Any] = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if not isinstance(key, str):
            raise StrictParseError("NON_STRING_YAML_KEY", "validation")
        if key in mapping:
            raise StrictParseError("DUPLICATE_YAML_KEY", "validation")
        mapping[key] = loader.construct_object(value_node, deep=deep)
    return mapping


_StrictSafeYAMLLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG,
    _construct_strict_mapping,
)


def parse_yaml_strict(raw: str | bytes, *, max_bytes: int = MAX_INPUT_BYTES) -> Any:
    """
    Strictly parse UTF-8 YAML using SafeLoader (no executable deserialization),
    rejecting duplicate keys, non-string keys, NaN/Infinity, and excessive size.
    """
    if isinstance(raw, bytes):
        if len(raw) > max_bytes:
            raise StrictParseError("INPUT_SIZE_EXCEEDED", "validation")
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise StrictParseError("INVALID_UTF8_ENCODING", "validation") from exc
    elif isinstance(raw, str):
        if len(raw.encode("utf-8")) > max_bytes:
            raise StrictParseError("INPUT_SIZE_EXCEEDED", "validation")
        text = raw
    else:
        raise StrictParseError("INVALID_INPUT_TYPE", "validation")

    try:
        parsed = yaml.load(text, Loader=_StrictSafeYAMLLoader)
    except StrictParseError:
        raise
    except yaml.YAMLError as exc:
        raise StrictParseError("MALFORMED_YAML", "validation") from exc

    _check_no_non_finite_floats(parsed)
    return parsed


def load_json_strict(path: Path, *, max_bytes: int = MAX_INPUT_BYTES) -> Any:
    """Load and strictly parse a UTF-8 JSON file with size enforcement before reading all bytes."""
    try:
        st = path.stat()
    except OSError as exc:
        raise StrictParseError("FILE_UNREADABLE", "validation") from exc
    if st.st_size > max_bytes:
        raise StrictParseError("INPUT_SIZE_EXCEEDED", "validation")
    try:
        data = path.read_bytes()
    except OSError as exc:
        raise StrictParseError("FILE_UNREADABLE", "validation") from exc
    return parse_json_strict(data, max_bytes=max_bytes)


def load_yaml_strict(path: Path, *, max_bytes: int = MAX_INPUT_BYTES) -> Any:
    """Load and strictly parse a UTF-8 YAML file with size enforcement."""
    try:
        st = path.stat()
    except OSError as exc:
        raise StrictParseError("FILE_UNREADABLE", "validation") from exc
    if st.st_size > max_bytes:
        raise StrictParseError("INPUT_SIZE_EXCEEDED", "validation")
    try:
        data = path.read_bytes()
    except OSError as exc:
        raise StrictParseError("FILE_UNREADABLE", "validation") from exc
    return parse_yaml_strict(data, max_bytes=max_bytes)


def validate_relative_path(path_str: str) -> bool:
    """
    Validate that path_str is a safe portable relative POSIX path.

    Rejects:
    - empty strings, null bytes, ASCII control chars
    - POSIX absolute (/...) and backslash-prefixed (\\...) or UNC (//..., \\\\...)
    - Windows drive-qualified or drive-relative paths (C:\\..., C:/..., C:foo)
    - backslashes anywhere in the path
    - traversal segments ('..'), current-dir segments ('.'), empty segments ('a//b')
    - trailing dots/spaces in path segments (Windows ambiguity)
    - Windows reserved device names (CON, PRN, AUX, NUL, COM1-9, LPT1-9)
    - colons in segments (ADS / drive ambiguity)
    """
    if not isinstance(path_str, str) or not path_str:
        return False
    if len(path_str) > 260:
        return False
    if "\x00" in path_str or any(ord(ch) < 32 for ch in path_str):
        return False
    if path_str.startswith("/") or path_str.startswith("\\"):
        return False
    if "\\" in path_str:
        return False
    if WINDOWS_DRIVE_RE.match(path_str):
        return False

    parts = path_str.split("/")
    for part in parts:
        if part in ("", ".", ".."):
            return False
        if ":" in part:
            return False
        if part.endswith(".") or part.endswith(" "):
            return False
        if WINDOWS_RESERVED_DEVICE_RE.match(part):
            return False
    return True


def is_reparse_point_or_symlink(path: Path) -> bool:
    """Detect POSIX/Windows symlinks and Windows junctions/reparse points."""
    try:
        if path.is_symlink():
            return True
        st = os.lstat(path)
        file_attrs = getattr(st, "st_file_attributes", 0)
        return bool(file_attrs & 0x0400)  # FILE_ATTRIBUTE_REPARSE_POINT
    except OSError:
        return False


def resolve_confined_path(
    root: Path,
    relative_path: str,
    *,
    allow_missing: bool = False,
) -> Path:
    """
    Validate relative_path and resolve it strictly inside root, rejecting symlinks,
    Windows junctions/reparse points, and confinement escapes via Path.relative_to().

    Security boundary note: this is a deterministic local path guard and does NOT
    claim OS-level sandboxing or protection against hostile concurrent TOCTOU races.
    """
    if not validate_relative_path(relative_path):
        raise PathSecurityError("UNSAFE_RELATIVE_PATH", "policy")

    root_resolved = root.resolve()
    if is_reparse_point_or_symlink(root):
        raise PathSecurityError("ROOT_IS_REPARSE_POINT", "policy")

    curr = root_resolved
    for part in relative_path.split("/"):
        curr = curr / part
        if curr.exists() or curr.is_symlink():
            if is_reparse_point_or_symlink(curr):
                raise PathSecurityError("REPARSE_POINT_OR_SYMLINK_REJECTED", "policy")

    resolved = curr.resolve()
    try:
        resolved.relative_to(root_resolved)
    except ValueError as exc:
        raise PathSecurityError("PATH_ESCAPES_ALLOWED_ROOT", "policy") from exc

    if not allow_missing and not resolved.exists():
        raise PathSecurityError("CONFINED_TARGET_NOT_FOUND", "validation")

    return resolved


def canonical_json_bytes(data: Any) -> bytes:
    """
    Serialize data to deterministic canonical UTF-8 JSON bytes:
    - sorted keys
    - fixed compact separators (",", ":")
    - explicit Unicode preservation (ensure_ascii=False)
    - NaN/Infinity forbidden (allow_nan=False)
    """
    _check_no_non_finite_floats(data)
    try:
        text = json.dumps(
            data,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        )
    except (TypeError, ValueError) as exc:
        raise StrictParseError("CANONICAL_SERIALIZATION_FAILED", "integrity") from exc
    return text.encode("utf-8")


def sha256_bytes(data: bytes) -> str:
    """Return lowercase hex SHA-256 digest of bytes."""
    return hashlib.sha256(data).hexdigest()


def compute_context_digest(task_context: Mapping[str, Any]) -> str:
    """Compute deterministic SHA-256 digest of a canonical TaskContext payload."""
    return sha256_bytes(canonical_json_bytes(task_context))


def compute_plan_hash(task_plan: Mapping[str, Any]) -> str:
    """
    Compute deterministic SHA-256 plan_hash over canonical JSON of TaskPlan,
    excluding ONLY the self-referential 'plan_hash' field and explicitly
    non-authoritative 'volatile_metadata'.

    Invariance: independent of dict key order.
    Sensitivity: changes to objective (via context_digest), scope, mode,
    constraints, context_sources/digests, selected_skills, eligibility_decisions,
    capabilities, or planned_steps (including step order) change the digest.
    """
    if not isinstance(task_plan, Mapping):
        raise StrictParseError("INVALID_PLAN_TYPE", "integrity")
    material = {
        k: v
        for k, v in task_plan.items()
        if k not in PLAN_HASH_EXCLUDED_FIELDS
    }
    return sha256_bytes(canonical_json_bytes(material))


def verify_plan_hash(task_plan: Mapping[str, Any]) -> bool:
    """Recalculate plan_hash and verify constant-time equality with declared plan_hash."""
    declared = task_plan.get("plan_hash")
    if not isinstance(declared, str) or not SHA256_HEX_RE.match(declared):
        return False
    expected = compute_plan_hash(task_plan)
    return hmac.compare_digest(declared, expected)


def _offline_retrieve_blocker(uri: str) -> Resource[Any]:
    """Fail-closed retriever blocking any remote or unregistered $ref URI."""
    raise NoSuchResource(ref=uri)


@functools.lru_cache(maxsize=4)
def load_offline_schema_registry(
    schemas_dir: Path = SCHEMAS_DIR,
) -> Tuple[Dict[str, Dict[str, Any]], Registry[Any]]:
    """
    Load all 5 runtime Draft 2020-12 JSON Schemas from local disk, run check_schema
    on each, and construct an offline fail-closed referencing.Registry (no HTTP).
    """
    schemas: Dict[str, Dict[str, Any]] = {}
    registry: Registry[Any] = Registry(retrieve=_offline_retrieve_blocker)

    for contract_name, filename in CONTRACT_SCHEMA_FILES.items():
        schema_path = resolve_confined_path(schemas_dir, filename, allow_missing=False)
        schema_obj = load_json_strict(schema_path)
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


def _collect_schema_property_names(schema_obj: Any) -> frozenset[str]:
    """Recursively collect known property names declared in a trusted JSON Schema."""
    names: set[str] = set()
    if isinstance(schema_obj, Mapping):
        props = schema_obj.get("properties")
        if isinstance(props, Mapping):
            for k in props.keys():
                if isinstance(k, str):
                    names.add(k)
        for v in schema_obj.values():
            names.update(_collect_schema_property_names(v))
    elif isinstance(schema_obj, list):
        for item in schema_obj:
            names.update(_collect_schema_property_names(item))
    return frozenset(names)


def _format_safe_json_path(
    path_parts: Iterable[Any],
    *,
    allowed_keys: Optional[frozenset[str]] = None,
) -> str:
    """
    Format a jsonschema error path safely without exposing instance values or
    user-controlled/untrusted object keys. Only integer indices and trusted
    schema property names are emitted verbatim; all other segments are redacted.
    """
    safe_parts: List[str] = []
    for p in path_parts:
        if isinstance(p, int) and not isinstance(p, bool) and p >= 0:
            safe_parts.append(str(p))
        elif isinstance(p, str):
            if p.isdigit():
                safe_parts.append(p)
            elif (
                allowed_keys is not None
                and p in allowed_keys
                and not SENSITIVE_KEY_RE.search(p)
            ):
                safe_parts.append(p)
            else:
                safe_parts.append("[REDACTED_KEY]")
        else:
            safe_parts.append("[REDACTED_KEY]")
    return "/" + "/".join(safe_parts) if safe_parts else "/"


def validate_against_schema(
    contract_name: str,
    instance: Any,
    *,
    schemas_dir: Path = SCHEMAS_DIR,
) -> List[Dict[str, str]]:
    """
    Validate an instance against one of the offline runtime JSON Schemas.
    Returns a list of sanitized error dicts (never echoing raw instance values
    or untrusted user-controlled keys).
    """
    if contract_name not in CONTRACT_SCHEMA_FILES:
        raise SchemaValidationError("UNKNOWN_CONTRACT_NAME", "validation")

    schemas, registry = load_offline_schema_registry(schemas_dir=schemas_dir)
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


def validate_task_request(
    data: Any,
    *,
    schemas_dir: Path = SCHEMAS_DIR,
) -> List[Dict[str, str]]:
    """Structural and local semantic validation for TaskRequest."""
    return validate_against_schema("task_request", data, schemas_dir=schemas_dir)


def validate_task_context(
    data: Any,
    *,
    schemas_dir: Path = SCHEMAS_DIR,
) -> List[Dict[str, str]]:
    """Structural and local semantic validation for TaskContext."""
    errors = validate_against_schema("task_context", data, schemas_dir=schemas_dir)
    if errors:
        return errors

    seen_paths: set[str] = set()
    for idx, ref in enumerate(data["context_references"]):
        rel_path = ref["path"]
        if not validate_relative_path(rel_path):
            errors.append(
                {
                    "code": "UNSAFE_CONTEXT_REFERENCE_PATH",
                    "category": "policy",
                    "field_path": f"/context_references/{idx}/path",
                }
            )
        if rel_path in seen_paths:
            errors.append(
                {
                    "code": "DUPLICATE_CONTEXT_REFERENCE_PATH",
                    "category": "validation",
                    "field_path": f"/context_references/{idx}/path",
                }
            )
        seen_paths.add(rel_path)

    return errors


def validate_task_plan(
    data: Any,
    *,
    task_context: Optional[Mapping[str, Any]] = None,
    task_request: Optional[Mapping[str, Any]] = None,
    schemas_dir: Path = SCHEMAS_DIR,
) -> List[Dict[str, str]]:
    """
    Structural, integrity, and local semantic validation for TaskPlan.

    Checks:
    - Draft 2020-12 schema conformance
    - plan_hash recalculation matches declared plan_hash
    - authorized_capabilities MUST be empty in v0.5.0 Foundation
    - context_sources have safe, non-duplicate relative paths
    - every selected_skill has a matching eligible=True decision (no duplicate decision skill_ids)
    - planned_steps have unique step_ids, strict sequential order 1..N, safe target_ref,
      step skill_id in selected_skills, and all step required_capabilities declared at top level
    - when task_context is provided: task_id, project_id, requested_mode, and context_digest match
    """
    errors = validate_against_schema("task_plan", data, schemas_dir=schemas_dir)
    if errors:
        return errors

    if not verify_plan_hash(data):
        errors.append(
            {
                "code": "PLAN_HASH_MISMATCH",
                "category": "integrity",
                "field_path": "/plan_hash",
            }
        )

    if data["authorized_capabilities"]:
        errors.append(
            {
                "code": "IMPLICIT_AUTHORIZATION_FORBIDDEN",
                "category": "authorization",
                "field_path": "/authorized_capabilities",
            }
        )

    seen_sources: set[str] = set()
    for idx, src in enumerate(data["context_sources"]):
        rel_path = src["path"]
        if not validate_relative_path(rel_path):
            errors.append(
                {
                    "code": "UNSAFE_CONTEXT_SOURCE_PATH",
                    "category": "policy",
                    "field_path": f"/context_sources/{idx}/path",
                }
            )
        if rel_path in seen_sources:
            errors.append(
                {
                    "code": "DUPLICATE_CONTEXT_SOURCE_PATH",
                    "category": "validation",
                    "field_path": f"/context_sources/{idx}/path",
                }
            )
        seen_sources.add(rel_path)

    decisions_by_skill: Dict[str, Dict[str, Any]] = {}
    for idx, dec in enumerate(data["eligibility_decisions"]):
        sid = dec["skill_id"]
        if sid in decisions_by_skill:
            errors.append(
                {
                    "code": "DUPLICATE_ELIGIBILITY_DECISION",
                    "category": "validation",
                    "field_path": f"/eligibility_decisions/{idx}/skill_id",
                }
            )
        decisions_by_skill[sid] = dec

    selected_set = set(data["selected_skills"])
    for idx, sid in enumerate(data["selected_skills"]):
        dec = decisions_by_skill.get(sid)
        if dec is None:
            errors.append(
                {
                    "code": "SELECTED_SKILL_MISSING_ELIGIBILITY_DECISION",
                    "category": "validation",
                    "field_path": f"/selected_skills/{idx}",
                }
            )
        elif not dec["eligible"]:
            errors.append(
                {
                    "code": "SELECTED_SKILL_NOT_ELIGIBLE",
                    "category": "policy",
                    "field_path": f"/selected_skills/{idx}",
                }
            )

    seen_step_ids: set[str] = set()
    top_required_caps = set(data["required_capabilities"])
    for idx, step in enumerate(data["planned_steps"]):
        step_id = step["step_id"]
        if step_id in seen_step_ids:
            errors.append(
                {
                    "code": "DUPLICATE_STEP_ID",
                    "category": "validation",
                    "field_path": f"/planned_steps/{idx}/step_id",
                }
            )
        seen_step_ids.add(step_id)

        expected_order = idx + 1
        if step["order"] != expected_order:
            errors.append(
                {
                    "code": "NON_SEQUENTIAL_STEP_ORDER",
                    "category": "validation",
                    "field_path": f"/planned_steps/{idx}/order",
                }
            )

        if not validate_relative_path(step["target_ref"]):
            errors.append(
                {
                    "code": "UNSAFE_STEP_TARGET_REF",
                    "category": "policy",
                    "field_path": f"/planned_steps/{idx}/target_ref",
                }
            )

        step_skill = step.get("skill_id")
        if step_skill is not None and step_skill not in selected_set:
            errors.append(
                {
                    "code": "STEP_SKILL_NOT_SELECTED",
                    "category": "validation",
                    "field_path": f"/planned_steps/{idx}/skill_id",
                }
            )

        for cap in step["required_capabilities"]:
            if cap not in top_required_caps:
                errors.append(
                    {
                        "code": "UNDECLARED_STEP_REQUIRED_CAPABILITY",
                        "category": "validation",
                        "field_path": f"/planned_steps/{idx}/required_capabilities",
                    }
                )
                break

    if task_context is not None:
        if data["task_id"] != task_context.get("task_id"):
            errors.append(
                {
                    "code": "TASK_ID_MISMATCH_WITH_CONTEXT",
                    "category": "integrity",
                    "field_path": "/task_id",
                }
            )
        if data["project_id"] != task_context.get("project_id"):
            errors.append(
                {
                    "code": "PROJECT_ID_MISMATCH_WITH_CONTEXT",
                    "category": "integrity",
                    "field_path": "/project_id",
                }
            )
        if data["requested_mode"] != task_context.get("requested_mode"):
            errors.append(
                {
                    "code": "REQUESTED_MODE_MISMATCH_WITH_CONTEXT",
                    "category": "integrity",
                    "field_path": "/requested_mode",
                }
            )
        if data["constraints"] != list(task_context.get("constraints", [])):
            errors.append(
                {
                    "code": "CONSTRAINTS_MISMATCH_WITH_CONTEXT",
                    "category": "integrity",
                    "field_path": "/constraints",
                }
            )
        expected_ctx_digest = compute_context_digest(task_context)
        if not hmac.compare_digest(data["context_digest"], expected_ctx_digest):
            errors.append(
                {
                    "code": "CONTEXT_DIGEST_MISMATCH",
                    "category": "integrity",
                    "field_path": "/context_digest",
                }
            )

    if task_request is not None:
        if data["task_id"] != task_request.get("task_id"):
            errors.append(
                {
                    "code": "TASK_ID_MISMATCH_WITH_REQUEST",
                    "category": "integrity",
                    "field_path": "/task_id",
                }
            )
        if data["project_id"] != task_request.get("project_id"):
            errors.append(
                {
                    "code": "PROJECT_ID_MISMATCH_WITH_REQUEST",
                    "category": "integrity",
                    "field_path": "/project_id",
                }
            )
        if data["requested_mode"] != task_request.get("requested_mode"):
            errors.append(
                {
                    "code": "REQUESTED_MODE_MISMATCH_WITH_REQUEST",
                    "category": "integrity",
                    "field_path": "/requested_mode",
                }
            )
        if data["constraints"] != list(task_request.get("constraints", [])):
            errors.append(
                {
                    "code": "CONSTRAINTS_MISMATCH_WITH_REQUEST",
                    "category": "integrity",
                    "field_path": "/constraints",
                }
            )

    return errors


def validate_task_state(
    data: Any,
    *,
    task_plan: Optional[Mapping[str, Any]] = None,
    schemas_dir: Path = SCHEMAS_DIR,
) -> List[Dict[str, str]]:
    """
    Structural and semantic validation for TaskState:
    - Draft 2020-12 schema conformance
    - plan_hash nullability invariants (null in received; non-null in planned..completed)
    - chained transition history starting from received, closed transition table,
      monotonic UTC timestamps, and final transition matching current_state
    - approval_decision hash consistency when present
    - cross-artifact task_id and plan_hash check when task_plan is provided
    """
    errors = validate_against_schema("task_state", data, schemas_dir=schemas_dir)
    if errors:
        return errors

    current_state = data["current_state"]
    plan_hash = data["plan_hash"]
    transitions = data["transitions"]

    if current_state == "received" and plan_hash is not None:
        errors.append(
            {
                "code": "PLAN_HASH_MUST_BE_NULL_IN_RECEIVED",
                "category": "state_machine",
                "field_path": "/plan_hash",
            }
        )
    if current_state in STATES_REQUIRING_PLAN_HASH and plan_hash is None:
        errors.append(
            {
                "code": "PLAN_HASH_REQUIRED_FOR_STATE",
                "category": "state_machine",
                "field_path": "/plan_hash",
            }
        )

    if not transitions:
        if current_state != "received":
            errors.append(
                {
                    "code": "MISSING_TRANSITION_HISTORY",
                    "category": "state_machine",
                    "field_path": "/transitions",
                }
            )
    else:
        expected_from = "received"
        prev_ts: Optional[str] = None
        for idx, tr in enumerate(transitions):
            frm = tr["from_state"]
            to = tr["to_state"]
            ts = tr["timestamp_utc"]
            if frm != expected_from:
                errors.append(
                    {
                        "code": "BROKEN_TRANSITION_CHAIN",
                        "category": "state_machine",
                        "field_path": f"/transitions/{idx}/from_state",
                    }
                )
            if to not in ALLOWED_TRANSITIONS.get(frm, frozenset()):
                errors.append(
                    {
                        "code": "INVALID_STATE_TRANSITION",
                        "category": "state_machine",
                        "field_path": f"/transitions/{idx}/to_state",
                    }
                )
            if prev_ts is not None and ts < prev_ts:
                errors.append(
                    {
                        "code": "NON_MONOTONIC_TRANSITION_TIMESTAMP",
                        "category": "state_machine",
                        "field_path": f"/transitions/{idx}/timestamp_utc",
                    }
                )
            expected_from = to
            prev_ts = ts

        if transitions[-1]["to_state"] != current_state:
            errors.append(
                {
                    "code": "CURRENT_STATE_MISMATCH_WITH_HISTORY",
                    "category": "state_machine",
                    "field_path": "/current_state",
                }
            )

    approval = data.get("approval_decision")
    if approval is not None and plan_hash is not None:
        if approval["decision"] == "approved" and current_state in {"running", "completed"}:
            if not hmac.compare_digest(approval["approved_plan_hash"], plan_hash):
                errors.append(
                    {
                        "code": "APPROVAL_PLAN_HASH_MISMATCH",
                        "category": "integrity",
                        "field_path": "/approval_decision/approved_plan_hash",
                    }
                )

    if task_plan is not None:
        if data["task_id"] != task_plan.get("task_id"):
            errors.append(
                {
                    "code": "TASK_ID_MISMATCH_WITH_PLAN",
                    "category": "integrity",
                    "field_path": "/task_id",
                }
            )
        if plan_hash is not None and task_plan.get("plan_hash") is not None:
            if not hmac.compare_digest(plan_hash, str(task_plan["plan_hash"])):
                errors.append(
                    {
                        "code": "STATE_PLAN_HASH_MISMATCH",
                        "category": "integrity",
                        "field_path": "/plan_hash",
                    }
                )

    return errors


def validate_task_result(
    data: Any,
    *,
    task_plan: Optional[Mapping[str, Any]] = None,
    task_state: Optional[Mapping[str, Any]] = None,
    schemas_dir: Path = SCHEMAS_DIR,
) -> List[Dict[str, str]]:
    """
    Structural and semantic validation for TaskResult:
    - Draft 2020-12 schema conformance
    - final_state / execution_kind / outcome consistency matrix
    - evidence_references safe relative paths and task_id consistency
    - error/pending_action invariants by final_state
    - cross-artifact task_id and plan_hash checks when provided
    """
    errors = validate_against_schema("task_result", data, schemas_dir=schemas_dir)
    if errors:
        return errors

    final_state = data["final_state"]
    execution_kind = data["execution_kind"]
    outcome = data["outcome"]

    allowed_kinds = RESULT_CONSISTENCY_MATRIX.get(final_state, {})
    if execution_kind not in allowed_kinds:
        errors.append(
            {
                "code": "INCONSISTENT_RESULT_EXECUTION_KIND",
                "category": "validation",
                "field_path": "/execution_kind",
            }
        )
    elif outcome not in allowed_kinds[execution_kind]:
        errors.append(
            {
                "code": "INCONSISTENT_RESULT_OUTCOME",
                "category": "validation",
                "field_path": "/outcome",
            }
        )

    if final_state == "completed":
        if data["plan_hash"] is None:
            errors.append(
                {
                    "code": "COMPLETED_RESULT_REQUIRES_PLAN_HASH",
                    "category": "integrity",
                    "field_path": "/plan_hash",
                }
            )
        if data["errors"]:
            errors.append(
                {
                    "code": "COMPLETED_RESULT_CANNOT_HAVE_ERRORS",
                    "category": "validation",
                    "field_path": "/errors",
                }
            )

    if final_state == "failed" and not data["errors"]:
        errors.append(
            {
                "code": "FAILED_RESULT_REQUIRES_ERRORS",
                "category": "validation",
                "field_path": "/errors",
            }
        )

    if final_state == "awaiting_approval":
        if data["plan_hash"] is None:
            errors.append(
                {
                    "code": "AWAITING_APPROVAL_REQUIRES_PLAN_HASH",
                    "category": "integrity",
                    "field_path": "/plan_hash",
                }
            )
        if not any(pa.get("blocking") for pa in data["pending_actions"]):
            errors.append(
                {
                    "code": "AWAITING_APPROVAL_REQUIRES_BLOCKING_PENDING_ACTION",
                    "category": "validation",
                    "field_path": "/pending_actions",
                }
            )

    for idx, ev in enumerate(data["evidence_references"]):
        if not validate_relative_path(ev["source_path"]):
            errors.append(
                {
                    "code": "UNSAFE_EVIDENCE_SOURCE_PATH",
                    "category": "policy",
                    "field_path": f"/evidence_references/{idx}/source_path",
                }
            )
        if ev["task_id"] != data["task_id"]:
            errors.append(
                {
                    "code": "EVIDENCE_TASK_ID_MISMATCH",
                    "category": "integrity",
                    "field_path": f"/evidence_references/{idx}/task_id",
                }
            )

    if task_plan is not None:
        if data["task_id"] != task_plan.get("task_id"):
            errors.append(
                {
                    "code": "RESULT_TASK_ID_MISMATCH_WITH_PLAN",
                    "category": "integrity",
                    "field_path": "/task_id",
                }
            )
        if data["plan_hash"] is not None and task_plan.get("plan_hash") is not None:
            if not hmac.compare_digest(data["plan_hash"], str(task_plan["plan_hash"])):
                errors.append(
                    {
                        "code": "RESULT_PLAN_HASH_MISMATCH",
                        "category": "integrity",
                        "field_path": "/plan_hash",
                    }
                )

    if task_state is not None:
        if data["task_id"] != task_state.get("task_id"):
            errors.append(
                {
                    "code": "RESULT_TASK_ID_MISMATCH_WITH_STATE",
                    "category": "integrity",
                    "field_path": "/task_id",
                }
            )
        if data["final_state"] != task_state.get("current_state"):
            errors.append(
                {
                    "code": "RESULT_STATE_MISMATCH_WITH_TASK_STATE",
                    "category": "integrity",
                    "field_path": "/final_state",
                }
            )

    return errors


def validate_authorization_decision(
    data: Any,
    *,
    task_request: Optional[Mapping[str, Any]] = None,
    task_context: Optional[Mapping[str, Any]] = None,
    task_plan: Optional[Mapping[str, Any]] = None,
    task_state: Optional[Mapping[str, Any]] = None,
    schemas_dir: Path = SCHEMAS_DIR,
) -> List[Dict[str, str]]:
    """
    Structural, policy, and cross-artifact validation for AuthorizationDecision.

    Enforces:
    - Draft 2020-12 schema conformance
    - executor_enabled MUST be False in Prompt 34
    - authorized_capabilities MUST be a subset of IMPLEMENTED_LOCAL_CAPABILITIES
      and MUST be empty unless decision == 'authorized_plan_only'
    - allowed_mode MUST be None unless decision == 'authorized_plan_only'
    - source_digests have safe, non-duplicate relative paths
    - cross-artifact coherence against TaskRequest, TaskContext, TaskPlan, TaskState
    """
    errors = validate_against_schema("authorization_decision", data, schemas_dir=schemas_dir)
    if errors:
        return errors

    decision = data["decision"]
    auth_caps = set(data["authorized_capabilities"])
    allowed_mode = data["allowed_mode"]

    if data.get("executor_enabled") is not False:
        errors.append(
            {
                "code": "EXECUTOR_MUST_BE_DISABLED",
                "category": "policy",
                "field_path": "/executor_enabled",
            }
        )

    if decision == "authorized_plan_only":
        if not auth_caps.issubset(IMPLEMENTED_LOCAL_CAPABILITIES):
            errors.append(
                {
                    "code": "UNIMPLEMENTED_CAPABILITY_AUTHORIZED",
                    "category": "authorization",
                    "field_path": "/authorized_capabilities",
                }
            )
        if allowed_mode != "plan_only" or data["requested_mode"] != "plan_only":
            errors.append(
                {
                    "code": "INVALID_ALLOWED_MODE_FOR_DECISION",
                    "category": "authorization",
                    "field_path": "/allowed_mode",
                }
            )
        if data["plan_hash"] is None:
            errors.append(
                {
                    "code": "AUTHORIZED_DECISION_REQUIRES_PLAN_HASH",
                    "category": "integrity",
                    "field_path": "/plan_hash",
                }
            )
    elif decision == "authorized_supervised_pilot":
        if not auth_caps or not auth_caps.issubset(OPERATIONAL_TOOL_CAPABILITIES):
            errors.append(
                {
                    "code": "UNIMPLEMENTED_CAPABILITY_AUTHORIZED",
                    "category": "authorization",
                    "field_path": "/authorized_capabilities",
                }
            )
        if allowed_mode != "read_only" or data["requested_mode"] != "read_only":
            errors.append(
                {
                    "code": "INVALID_ALLOWED_MODE_FOR_DECISION",
                    "category": "authorization",
                    "field_path": "/allowed_mode",
                }
            )
        if not data.get("pilot_id"):
            errors.append(
                {
                    "code": "PILOT_ID_REQUIRED_FOR_SUPERVISED_PILOT",
                    "category": "authorization",
                    "field_path": "/pilot_id",
                }
            )
        if data["plan_hash"] is None:
            errors.append(
                {
                    "code": "AUTHORIZED_DECISION_REQUIRES_PLAN_HASH",
                    "category": "integrity",
                    "field_path": "/plan_hash",
                }
            )
    elif decision == "authorized_simulated":
        if not auth_caps.issubset(frozenset({"simulate_execution"})):
            errors.append(
                {
                    "code": "UNIMPLEMENTED_CAPABILITY_AUTHORIZED",
                    "category": "authorization",
                    "field_path": "/authorized_capabilities",
                }
            )
        if allowed_mode not in {"plan_only", "read_only"}:
            errors.append(
                {
                    "code": "INVALID_ALLOWED_MODE_FOR_DECISION",
                    "category": "authorization",
                    "field_path": "/allowed_mode",
                }
            )
        if data["plan_hash"] is None:
            errors.append(
                {
                    "code": "AUTHORIZED_DECISION_REQUIRES_PLAN_HASH",
                    "category": "integrity",
                    "field_path": "/plan_hash",
                }
            )
    else:
        if auth_caps:
            errors.append(
                {
                    "code": "NON_AUTHORIZED_DECISION_CANNOT_GRANT_CAPABILITIES",
                    "category": "authorization",
                    "field_path": "/authorized_capabilities",
                }
            )
        if allowed_mode is not None:
            errors.append(
                {
                    "code": "NON_AUTHORIZED_DECISION_MUST_HAVE_NULL_ALLOWED_MODE",
                    "category": "authorization",
                    "field_path": "/allowed_mode",
                }
            )

    seen_src: set[str] = set()
    for idx, src in enumerate(data["source_digests"]):
        rel_path = src["path"]
        if not validate_relative_path(rel_path):
            errors.append(
                {
                    "code": "UNSAFE_SOURCE_DIGEST_PATH",
                    "category": "policy",
                    "field_path": f"/source_digests/{idx}/path",
                }
            )
        if rel_path in seen_src:
            errors.append(
                {
                    "code": "DUPLICATE_SOURCE_DIGEST_PATH",
                    "category": "validation",
                    "field_path": f"/source_digests/{idx}/path",
                }
            )
        seen_src.add(rel_path)

    if task_request is not None:
        if data["task_id"] != task_request.get("task_id"):
            errors.append(
                {
                    "code": "DECISION_TASK_ID_MISMATCH_WITH_REQUEST",
                    "category": "integrity",
                    "field_path": "/task_id",
                }
            )
        if data["project_id"] != task_request.get("project_id"):
            errors.append(
                {
                    "code": "DECISION_PROJECT_ID_MISMATCH_WITH_REQUEST",
                    "category": "integrity",
                    "field_path": "/project_id",
                }
            )
        if data["requested_mode"] != task_request.get("requested_mode"):
            errors.append(
                {
                    "code": "DECISION_MODE_MISMATCH_WITH_REQUEST",
                    "category": "integrity",
                    "field_path": "/requested_mode",
                }
            )

    if task_context is not None:
        if data["task_id"] != task_context.get("task_id"):
            errors.append(
                {
                    "code": "DECISION_TASK_ID_MISMATCH_WITH_CONTEXT",
                    "category": "integrity",
                    "field_path": "/task_id",
                }
            )
        if data["project_id"] != task_context.get("project_id"):
            errors.append(
                {
                    "code": "DECISION_PROJECT_ID_MISMATCH_WITH_CONTEXT",
                    "category": "integrity",
                    "field_path": "/project_id",
                }
            )

    if task_plan is not None:
        if data["task_id"] != task_plan.get("task_id"):
            errors.append(
                {
                    "code": "DECISION_TASK_ID_MISMATCH_WITH_PLAN",
                    "category": "integrity",
                    "field_path": "/task_id",
                }
            )
        if data["project_id"] != task_plan.get("project_id"):
            errors.append(
                {
                    "code": "DECISION_PROJECT_ID_MISMATCH_WITH_PLAN",
                    "category": "integrity",
                    "field_path": "/project_id",
                }
            )
        if data["requested_mode"] != task_plan.get("requested_mode"):
            errors.append(
                {
                    "code": "DECISION_MODE_MISMATCH_WITH_PLAN",
                    "category": "integrity",
                    "field_path": "/requested_mode",
                }
            )
        if data["plan_hash"] is None or not hmac.compare_digest(
            str(data["plan_hash"]), str(task_plan.get("plan_hash", ""))
        ):
            errors.append(
                {
                    "code": "DECISION_PLAN_HASH_MISMATCH",
                    "category": "integrity",
                    "field_path": "/plan_hash",
                }
            )
        if set(data["required_capabilities"]) != set(task_plan.get("required_capabilities", [])):
            errors.append(
                {
                    "code": "DECISION_CAPABILITIES_MISMATCH_WITH_PLAN",
                    "category": "integrity",
                    "field_path": "/required_capabilities",
                }
            )

    if task_state is not None:
        if data["task_id"] != task_state.get("task_id"):
            errors.append(
                {
                    "code": "DECISION_TASK_ID_MISMATCH_WITH_STATE",
                    "category": "integrity",
                    "field_path": "/task_id",
                }
            )
        if data["plan_hash"] is not None and task_state.get("plan_hash") is not None:
            if not hmac.compare_digest(str(data["plan_hash"]), str(task_state["plan_hash"])):
                errors.append(
                    {
                        "code": "DECISION_PLAN_HASH_MISMATCH_WITH_STATE",
                        "category": "integrity",
                        "field_path": "/plan_hash",
                    }
                )

    return errors
