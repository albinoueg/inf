#!/usr/bin/env python3
"""
INF Harness — Controlled Change & Workspace Isolation (v0.6.0 / Prompt 39).

Implements the first deterministic filesystem-change adapter strictly confined to
disposable synthetic test fixtures under Alternative A:
1. FixtureConfinementGuard — fail-closed physical identity, ancestry, regular-file,
   reparse-point/symlink, hard-link (`st_nlink == 1`), post-open `fstat` verification,
   and bounded manifest inspection.
2. FixtureTestSession — trusted in-memory P39 development-test authorization boundary,
   physically separated from P38 synthetic approval (`ApprovalSession`) and from
   untrusted task inputs; both independent controls must be validated and consumed
   before any staging or replacement occurs.
3. FixtureWriteAdapter — read-only preview/snapshot, exclusive same-directory staging,
   final preflight, single `os.replace`, independent post-verification, safe own-staging
   cleanup, and sanitized `fixture-change-evidence.schema.json` output.

Security boundaries (explicitly declared):
- `runtime_enabled: false`, legacy `executor_enabled: false`, P38
  `operational_execution_enabled: false`, and `operational_authorized: false` are
  preserved unconditionally.
- Does NOT provide OS sandboxing, cryptographic human identity, network isolation,
  or elimination of OS-level TOCTOU races between the final check and `os.replace`
  against a same-privilege concurrent process.
- Strictly limited to disposable synthetic test fixtures outside the Harness and
  corporate repositories; zero subprocesses, zero shell, zero network, zero Git writes.
"""

from __future__ import annotations

import copy
import functools
import hmac
import os
import secrets
import stat
import tempfile
import threading
import time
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
    ContractError,
    SchemaValidationError,
    _collect_schema_property_names,
    _format_safe_json_path,
    parse_json_strict,
    sha256_bytes,
)
from execution_policy import (
    CODE_TOKEN_RE,
    COMPILED_CANDIDATE_CAPABILITIES,
    COMPILED_EXECUTION_ENVIRONMENT,
    COMPILED_MAX_CONTENT_BYTES,
    SAFE_ID_RE,
    SAFE_SLUG_ID_RE,
    ApprovalSession,
    CanonicalFixturePlan,
    ControlledExecutionError,
    LoadedExecutionPolicy,
    MonotonicClockFn,
    UtcClockFn,
    build_fixture_action_plan,
    build_sanitized_plan_preview,
    evaluate_policy_eligibility,
    load_static_execution_policy,
    validate_controlled_contract,
    validate_fixture_action_plan,
    validate_fixture_target_rel_path,
)


# ---------------------------------------------------------------------------
# Constants & Conservative Bounds
# ---------------------------------------------------------------------------

FIXTURE_CHANGE_EVIDENCE_SCHEMA_PATH = (
    Path(__file__).resolve().parents[2]
    / "runtime"
    / "controlled-execution"
    / "schemas"
    / "fixture-change-evidence.schema.json"
)

WORKSPACE_ROOT_CANONICAL = Path(__file__).resolve().parents[3].resolve()
HARNESS_DIR_CANONICAL = (WORKSPACE_ROOT_CANONICAL / ".harness").resolve()
PROJECTS_DIR_CANONICAL = (WORKSPACE_ROOT_CANONICAL / "projects").resolve()

FILE_ATTRIBUTE_REPARSE_POINT = 0x0400

MAX_MANIFEST_ENTRIES = 16
MAX_FIXTURE_FILE_BYTES = COMPILED_MAX_CONTENT_BYTES  # 64 KiB
MAX_TOTAL_MANIFEST_BYTES = 1_048_576  # 1 MiB total examined bytes across manifest
STAGING_PREFIX = ".inf-p39-stage-"
STAGING_SUFFIX = ".tmp"


class ConfinementError(ContractError):
    """Fail-closed error raised by FixtureConfinementGuard on any confinement/identity violation."""


def _default_utc_clock() -> datetime:
    return datetime.now(timezone.utc)


def _default_monotonic_clock() -> float:
    return time.monotonic()


def _format_utc(dt: datetime) -> str:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse_utc(ts: str) -> datetime:
    return datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


# ---------------------------------------------------------------------------
# Offline Schema Validation for P39 Evidence (strictly separate from v0.5.0/P38)
# ---------------------------------------------------------------------------

def _offline_retrieve_blocker(uri: str) -> Resource[Any]:
    raise NoSuchResource(ref=uri)


@functools.lru_cache(maxsize=2)
def load_fixture_change_evidence_schema(
    schema_path: Path = FIXTURE_CHANGE_EVIDENCE_SCHEMA_PATH,
) -> Tuple[Dict[str, Any], Registry[Any]]:
    resolved = schema_path.resolve()
    if not resolved.is_file():
        raise SchemaValidationError("P39_EVIDENCE_SCHEMA_MISSING", "validation")
    raw = resolved.read_bytes()
    schema_obj = parse_json_strict(raw, max_bytes=MAX_INPUT_BYTES)
    if not isinstance(schema_obj, dict):
        raise SchemaValidationError("P39_EVIDENCE_SCHEMA_NOT_OBJECT", "validation")
    try:
        Draft202012Validator.check_schema(schema_obj)
    except SchemaError as exc:
        raise SchemaValidationError("INVALID_JSON_SCHEMA", "validation") from exc
    schema_id = schema_obj.get("$id")
    if not isinstance(schema_id, str) or not schema_id:
        raise SchemaValidationError("SCHEMA_MISSING_ID", "validation")
    registry: Registry[Any] = Registry(retrieve=_offline_retrieve_blocker).with_resource(
        uri=schema_id, resource=Resource.from_contents(schema_obj)
    )
    return schema_obj, registry


def validate_fixture_change_evidence(
    instance: Any,
    *,
    schema_path: Path = FIXTURE_CHANGE_EVIDENCE_SCHEMA_PATH,
) -> List[Dict[str, str]]:
    """
    Validate a P39 FixtureChangeEvidence dict against Draft 2020-12 schema AND
    strict cross-field semantic invariants. Returns list of sanitized error dicts.
    """
    schema_obj, registry = load_fixture_change_evidence_schema(schema_path=schema_path)
    allowed_keys = _collect_schema_property_names(schema_obj)
    validator = Draft202012Validator(schema_obj, registry=registry)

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
    if errors:
        return errors

    # Semantic cross-field invariants
    state = instance["final_state"]
    kind = instance["execution_kind"]
    outcome = instance["outcome"]

    if instance["operational_authorized"] is not False:
        errors.append({"code": "OPERATIONAL_AUTHORIZED_MUST_BE_FALSE", "category": "policy", "field_path": "/operational_authorized"})

    if instance["target_rel_path"] is not None and not validate_fixture_target_rel_path(instance["target_rel_path"]):
        errors.append({"code": "UNSAFE_EVIDENCE_TARGET_PATH", "category": "policy", "field_path": "/target_rel_path"})

    if state == "completed":
        if kind != "controlled_fixture_write" or outcome != "fixture_write_verified":
            errors.append({"code": "COMPLETED_REQUIRES_VERIFIED_WRITE", "category": "validation", "field_path": "/outcome"})
        if instance["authorization_scope"] != "p39_development_test_only":
            errors.append({"code": "COMPLETED_REQUIRES_P39_TEST_SCOPE", "category": "authorization", "field_path": "/authorization_scope"})
        if not (
            instance["p38_eligibility"]
            and instance["p38_approval_valid"]
            and instance["p38_simulated_consumption"]
            and instance["p39_grant_valid"]
            and instance["p39_grant_consumed"]
        ):
            errors.append({"code": "COMPLETED_REQUIRES_BOTH_CONTROLS_CONSUMED", "category": "authorization", "field_path": "/final_state"})
        if not instance["action_started"] or instance["dispatch_count"] != 1:
            errors.append({"code": "COMPLETED_REQUIRES_SINGLE_DISPATCH", "category": "validation", "field_path": "/dispatch_count"})
        if instance["effect_status"] != "observed" or instance["partial_effects_detected"]:
            errors.append({"code": "COMPLETED_REQUIRES_CLEAN_OBSERVED_EFFECT", "category": "validation", "field_path": "/effect_status"})
        if instance["verification_status"] != "passed":
            errors.append({"code": "COMPLETED_REQUIRES_PASSED_VERIFICATION", "category": "validation", "field_path": "/verification_status"})
        if (
            instance["expected_after_sha256"] is None
            or instance["observed_after_sha256"] is None
            or not hmac.compare_digest(instance["expected_after_sha256"], instance["observed_after_sha256"])
        ):
            errors.append({"code": "COMPLETED_DIGEST_MISMATCH", "category": "integrity", "field_path": "/observed_after_sha256"})

    elif state == "blocked":
        if kind != "blocked" or instance["action_started"] or instance["dispatch_count"] != 0:
            errors.append({"code": "BLOCKED_CANNOT_HAVE_STARTED_OR_DISPATCHED", "category": "validation", "field_path": "/final_state"})
        if instance["effect_status"] != "none" or instance["staging_created"] or instance["partial_effects_detected"]:
            errors.append({"code": "BLOCKED_CANNOT_HAVE_EFFECTS", "category": "validation", "field_path": "/effect_status"})
        if instance["verification_status"] != "not_run":
            errors.append({"code": "BLOCKED_CANNOT_RUN_VERIFICATION", "category": "validation", "field_path": "/verification_status"})
        if outcome == "fixture_write_verified" or outcome.startswith("failed_"):
            errors.append({"code": "BLOCKED_INCONSISTENT_OUTCOME", "category": "validation", "field_path": "/outcome"})

    elif state == "failed":
        if outcome == "fixture_write_verified":
            errors.append({"code": "FAILED_CANNOT_HAVE_SUCCESS_OUTCOME", "category": "validation", "field_path": "/outcome"})

    return errors


# ---------------------------------------------------------------------------
# Physical Identity & FixtureConfinementGuard (fail-closed)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class FileIdentity:
    """Stable physical file/directory identity snapshot from lstat/fstat."""

    st_dev: int
    st_ino: int
    st_mode: int
    st_nlink: int
    st_size: int
    file_attributes: int

    def matches_same_object(self, other: "FileIdentity") -> bool:
        return (
            self.st_dev == other.st_dev
            and self.st_ino == other.st_ino
            and stat.S_IFMT(self.st_mode) == stat.S_IFMT(other.st_mode)
        )


@dataclass(frozen=True)
class ManifestFileEntry:
    """Verified regular file entry within a confined fixture manifest."""

    rel_path: str
    identity: FileIdentity
    sha256: str
    byte_length: int


@dataclass(frozen=True)
class ManifestSnapshot:
    """Complete bounded snapshot of a disposable synthetic fixture."""

    root_identity: FileIdentity
    files: Mapping[str, ManifestFileEntry]
    directories: FrozenSet[str]
    total_bytes: int


@dataclass(frozen=True)
class RegisteredPhysicalFixture:
    """Physical fixture registered exclusively by trusted test infrastructure."""

    fixture_id: str
    root_path: Path
    root_identity: FileIdentity
    allowed_targets: FrozenSet[str]
    source_rel_paths: FrozenSet[str]
    baseline_manifest: ManifestSnapshot


def _extract_identity(st: os.stat_result) -> FileIdentity:
    st_dev = getattr(st, "st_dev", None)
    st_ino = getattr(st, "st_ino", None)
    st_nlink = getattr(st, "st_nlink", None)
    st_mode = getattr(st, "st_mode", None)
    st_size = getattr(st, "st_size", None)
    file_attrs = getattr(st, "st_file_attributes", 0)

    if (
        type(st_dev) is not int
        or type(st_ino) is not int
        or type(st_nlink) is not int
        or type(st_mode) is not int
        or type(st_size) is not int
        or st_ino <= 0
    ):
        raise ConfinementError("INSUFFICIENT_FILE_IDENTITY_METADATA", "confinement")

    return FileIdentity(
        st_dev=st_dev,
        st_ino=st_ino,
        st_mode=st_mode,
        st_nlink=st_nlink,
        st_size=st_size,
        file_attributes=int(file_attrs) if isinstance(file_attrs, int) else 0,
    )


def _is_reparse_or_link(ident: FileIdentity) -> bool:
    return bool(stat.S_ISLNK(ident.st_mode) or (ident.file_attributes & FILE_ATTRIBUTE_REPARSE_POINT))


class FixtureConfinementGuard:
    """
    Fail-closed physical filesystem guard for disposable synthetic fixtures.

    Does NOT reuse legacy `is_reparse_point_or_symlink` (which returned False on
    OSError). Every stat/lstat/fstat/open failure raises ConfinementError.
    """

    def __init__(
        self,
        *,
        allowed_temp_parent: Path,
        forbidden_roots: Sequence[Path] = (
            WORKSPACE_ROOT_CANONICAL,
            HARNESS_DIR_CANONICAL,
            PROJECTS_DIR_CANONICAL,
        ),
    ) -> None:
        self._forbidden_roots = tuple(r.resolve() for r in forbidden_roots)
        self._allowed_temp_parent = self._validate_temp_parent(allowed_temp_parent)

    @property
    def allowed_temp_parent(self) -> Path:
        return self._allowed_temp_parent

    def lstat_fail_closed(self, path: Path) -> FileIdentity:
        try:
            st = os.lstat(path)
        except OSError as exc:
            raise ConfinementError("LSTAT_FAILED_FAIL_CLOSED", "confinement") from exc
        ident = _extract_identity(st)
        if _is_reparse_or_link(ident):
            raise ConfinementError("REPARSE_POINT_OR_SYMLINK_REJECTED", "confinement")
        return ident

    def assert_regular_single_link(self, ident: FileIdentity) -> None:
        if _is_reparse_or_link(ident):
            raise ConfinementError("REPARSE_POINT_OR_SYMLINK_REJECTED", "confinement")
        if not stat.S_ISREG(ident.st_mode):
            raise ConfinementError("TARGET_NOT_REGULAR_FILE", "confinement")
        if ident.st_nlink > 1:
            raise ConfinementError("HARD_LINK_REJECTED", "confinement")
        if ident.st_nlink != 1:
            raise ConfinementError("INVALID_LINK_COUNT", "confinement")

    def assert_directory(self, ident: FileIdentity) -> None:
        if _is_reparse_or_link(ident):
            raise ConfinementError("REPARSE_POINT_OR_SYMLINK_REJECTED", "confinement")
        if not stat.S_ISDIR(ident.st_mode):
            raise ConfinementError("EXPECTED_DIRECTORY_NOT_DIR", "confinement")

    def _reject_path_overlap(self, candidate: Path, forbidden: Path) -> None:
        cand_res = candidate.resolve()
        forb_res = forbidden.resolve()
        # Reject if candidate is inside forbidden OR forbidden is inside candidate OR equal
        try:
            cand_res.relative_to(forb_res)
            raise ConfinementError("FIXTURE_ROOT_OVERLAPS_FORBIDDEN_TREE", "confinement")
        except ValueError:
            pass
        try:
            forb_res.relative_to(cand_res)
            raise ConfinementError("FIXTURE_ROOT_OVERLAPS_FORBIDDEN_TREE", "confinement")
        except ValueError:
            pass

    def _check_raw_path_prefix(self, path: Path) -> None:
        raw = str(path)
        if not raw or raw.startswith("\\\\") or raw.startswith("//"):
            raise ConfinementError("UNC_OR_SPECIAL_NAMESPACE_REJECTED", "confinement")
        if path.parent == path:
            raise ConfinementError("DRIVE_OR_VOLUME_ROOT_REJECTED", "confinement")

    def _validate_temp_parent(self, parent: Path) -> Path:
        if not isinstance(parent, Path):
            raise ConfinementError("INVALID_TEMP_PARENT_TYPE", "confinement")
        self._check_raw_path_prefix(parent)
        ident = self.lstat_fail_closed(parent)
        self.assert_directory(ident)
        resolved = parent.resolve()
        for forb in self._forbidden_roots:
            self._reject_path_overlap(resolved, forb)
        return resolved

    def validate_fixture_root(self, root_path: Path) -> Tuple[Path, FileIdentity]:
        """Validate that a newly created disposable fixture root is local, confined, and non-overlapping."""
        if not isinstance(root_path, Path):
            raise ConfinementError("INVALID_FIXTURE_ROOT_TYPE", "confinement")
        self._check_raw_path_prefix(root_path)
        ident = self.lstat_fail_closed(root_path)
        self.assert_directory(ident)

        resolved = root_path.resolve()
        # Must be strictly inside allowed_temp_parent (not equal to it)
        try:
            rel_to_temp = resolved.relative_to(self._allowed_temp_parent)
        except ValueError as exc:
            raise ConfinementError("FIXTURE_ROOT_OUTSIDE_ALLOWED_TEMP_PARENT", "confinement") from exc
        if not rel_to_temp.parts:
            raise ConfinementError("FIXTURE_ROOT_CANNOT_BE_TEMP_PARENT", "confinement")

        # Walk every component from allowed_temp_parent down to root_path checking no reparse points
        curr = self._allowed_temp_parent
        self.assert_directory(self.lstat_fail_closed(curr))
        for part in rel_to_temp.parts:
            curr = curr / part
            self.assert_directory(self.lstat_fail_closed(curr))

        for forb in self._forbidden_roots:
            self._reject_path_overlap(resolved, forb)

        return resolved, ident

    def resolve_and_verify_target_ancestry(
        self,
        fixture: RegisteredPhysicalFixture,
        rel_path: str,
        *,
        expect_existing_file: bool = True,
    ) -> Tuple[Path, FileIdentity, Path, FileIdentity]:
        """
        Walk every path component from registered fixture root down to rel_path using
        lstat and exact directory-entry name matching (preventing case/alias redirection
        on Windows and blocking any intermediate symlink/junction/reparse point).
        Returns (parent_path, parent_ident, target_path, target_ident_or_parent_if_missing).
        """
        if not validate_fixture_target_rel_path(rel_path):
            raise ConfinementError("UNSAFE_TARGET_REL_PATH", "policy")

        live_root_ident = self.lstat_fail_closed(fixture.root_path)
        self.assert_directory(live_root_ident)
        if not live_root_ident.matches_same_object(fixture.root_identity):
            raise ConfinementError("FIXTURE_ROOT_IDENTITY_CHANGED", "confinement")

        parts = rel_path.split("/")
        curr = fixture.root_path
        curr_ident = live_root_ident

        for idx, part in enumerate(parts):
            is_last = idx == len(parts) - 1
            # Verify exact case-sensitive child name in current directory via os.scandir
            try:
                with os.scandir(curr) as it:
                    exact_names = {entry.name for entry in it}
            except OSError as exc:
                raise ConfinementError("DIRECTORY_SCAN_FAILED", "confinement") from exc

            if part not in exact_names:
                if is_last and not expect_existing_file:
                    return curr, curr_ident, curr / part, curr_ident
                raise ConfinementError("EXACT_PATH_COMPONENT_NOT_FOUND", "confinement")

            nxt = curr / part
            nxt_ident = self.lstat_fail_closed(nxt)
            if not is_last:
                self.assert_directory(nxt_ident)
                curr = nxt
                curr_ident = nxt_ident
            else:
                self.assert_regular_single_link(nxt_ident)
                return curr, curr_ident, nxt, nxt_ident

        raise ConfinementError("UNREACHABLE_PATH_RESOLUTION", "confinement")  # pragma: no cover

    def read_confined_file(
        self,
        fixture: RegisteredPhysicalFixture,
        rel_path: str,
        *,
        max_bytes: int = MAX_FIXTURE_FILE_BYTES,
    ) -> Tuple[bytes, str, FileIdentity, FileIdentity]:
        """
        Open a confined regular file with post-open fstat identity verification,
        bounded read (max_bytes + 1), exact SHA-256, and post-read lstat revalidation.
        Returns (raw_bytes, sha256_hex, target_identity, parent_identity).
        """
        _, parent_ident, target_path, pre_ident = self.resolve_and_verify_target_ancestry(
            fixture, rel_path, expect_existing_file=True
        )
        if pre_ident.st_size > max_bytes:
            raise ConfinementError("FILE_BYTE_LIMIT_EXCEEDED", "policy")

        flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
        fd: Optional[int] = None
        try:
            try:
                fd = os.open(str(target_path), flags)
            except OSError as exc:
                raise ConfinementError("FILE_OPEN_FAILED_FAIL_CLOSED", "confinement") from exc

            try:
                fst = os.fstat(fd)
            except OSError as exc:
                raise ConfinementError("FSTAT_FAILED_FAIL_CLOSED", "confinement") from exc

            fd_ident = _extract_identity(fst)
            self.assert_regular_single_link(fd_ident)
            if not fd_ident.matches_same_object(pre_ident):
                raise ConfinementError("POST_OPEN_IDENTITY_MISMATCH", "confinement")
            if fd_ident.st_size > max_bytes:
                raise ConfinementError("FILE_BYTE_LIMIT_EXCEEDED", "policy")

            chunks: List[bytes] = []
            total = 0
            while True:
                chunk = os.read(fd, min(8192, (max_bytes + 1) - total))
                if not chunk:
                    break
                chunks.append(chunk)
                total += len(chunk)
                if total > max_bytes:
                    raise ConfinementError("FILE_BYTE_LIMIT_EXCEEDED", "policy")
            raw = b"".join(chunks)
        finally:
            if fd is not None:
                try:
                    os.close(fd)
                except OSError:
                    pass

        # Post-read lstat revalidation of root and target
        post_root_ident = self.lstat_fail_closed(fixture.root_path)
        if not post_root_ident.matches_same_object(fixture.root_identity):
            raise ConfinementError("FIXTURE_ROOT_IDENTITY_CHANGED", "confinement")
        post_ident = self.lstat_fail_closed(target_path)
        self.assert_regular_single_link(post_ident)
        if not post_ident.matches_same_object(fd_ident):
            raise ConfinementError("POST_READ_IDENTITY_MISMATCH", "confinement")

        return raw, sha256_bytes(raw), fd_ident, parent_ident

    def snapshot_manifest(
        self,
        root_path: Path,
        expected_root_identity: FileIdentity,
        *,
        allowed_staging_rel_path: Optional[str] = None,
    ) -> ManifestSnapshot:
        """
        Walk the fixture directory tree without following any links, enforcing
        entry count and byte ceilings and hashing every regular file via bounded
        post-open fstat reads.
        """
        live_root_ident = self.lstat_fail_closed(root_path)
        self.assert_directory(live_root_ident)
        if not live_root_ident.matches_same_object(expected_root_identity):
            raise ConfinementError("FIXTURE_ROOT_IDENTITY_CHANGED", "confinement")

        files: Dict[str, ManifestFileEntry] = {}
        dirs: set[str] = set()
        total_entries = 0
        total_bytes = 0

        # Temporary shim fixture for calling read_confined_file
        shim = RegisteredPhysicalFixture(
            fixture_id="snapshot-shim",
            root_path=root_path,
            root_identity=expected_root_identity,
            allowed_targets=frozenset(),
            source_rel_paths=frozenset(),
            baseline_manifest=ManifestSnapshot(
                root_identity=expected_root_identity,
                files={},
                directories=frozenset(),
                total_bytes=0,
            ),
        )

        def _walk(curr_dir: Path, rel_prefix: str) -> None:
            nonlocal total_entries, total_bytes
            try:
                entries = sorted(os.scandir(curr_dir), key=lambda e: e.name)
            except OSError as exc:
                raise ConfinementError("DIRECTORY_SCAN_FAILED", "confinement") from exc

            for entry in entries:
                total_entries += 1
                if total_entries > MAX_MANIFEST_ENTRIES:
                    raise ConfinementError("MANIFEST_ENTRY_LIMIT_EXCEEDED", "policy")

                child_path = curr_dir / entry.name
                rel = f"{rel_prefix}/{entry.name}" if rel_prefix else entry.name
                if not validate_fixture_target_rel_path(rel):
                    raise ConfinementError("UNSAFE_MANIFEST_ENTRY_PATH", "confinement")

                ident = self.lstat_fail_closed(child_path)
                if stat.S_ISDIR(ident.st_mode):
                    dirs.add(rel)
                    _walk(child_path, rel)
                elif stat.S_ISREG(ident.st_mode):
                    self.assert_regular_single_link(ident)
                    if allowed_staging_rel_path is not None and rel == allowed_staging_rel_path:
                        # Record staging entry without counting as unexpected
                        raw, digest, verified_ident, _ = self.read_confined_file(shim, rel)
                    else:
                        raw, digest, verified_ident, _ = self.read_confined_file(shim, rel)
                    total_bytes += len(raw)
                    if total_bytes > MAX_TOTAL_MANIFEST_BYTES:
                        raise ConfinementError("MANIFEST_TOTAL_BYTES_EXCEEDED", "policy")
                    files[rel] = ManifestFileEntry(
                        rel_path=rel,
                        identity=verified_ident,
                        sha256=digest,
                        byte_length=len(raw),
                    )
                else:
                    raise ConfinementError("NON_REGULAR_MANIFEST_ENTRY_REJECTED", "confinement")

        _walk(root_path, "")
        return ManifestSnapshot(
            root_identity=live_root_ident,
            files=files,
            directories=frozenset(dirs),
            total_bytes=total_bytes,
        )


# ---------------------------------------------------------------------------
# Trusted P39 Development Test Session (separate from P38 ApprovalSession)
# ---------------------------------------------------------------------------

@dataclass
class _P39TestGrantEntry:
    """Private internal record of a single-use P39 development test write grant."""

    grant_id: str
    test_session_id: str
    p38_session_id: str
    approval_id: str
    fixture_id: str
    root_identity: FileIdentity
    target_rel_path: str
    target_identity: FileIdentity
    plan_hash: str
    policy_digest: str
    expected_before_sha256: str
    expected_after_sha256: str
    issued_at_utc: datetime
    expires_at_utc: datetime
    issued_mono: float
    expires_mono: float
    consumed: bool = False
    revoked: bool = False


class FixtureTestSession:
    """
    Trusted in-memory P39 development-test authorization boundary.

    Holds:
    - A concrete P38 `ApprovalSession`
    - A `FixtureConfinementGuard` rooted in a validated local disposable temp parent
    - Physical fixtures registered ONLY by trusted test infrastructure
    - Single-use P39 development-test grants strictly bound to physical identity,
      P38 approval, canonical plan, and policy.

    Does NOT represent operational runtime authority or human P41 approval.
    """

    def __init__(
        self,
        *,
        p38_session: ApprovalSession,
        guard: FixtureConfinementGuard,
        test_session_id: Optional[str] = None,
        clock_utc: Optional[UtcClockFn] = None,
        clock_monotonic: Optional[MonotonicClockFn] = None,
    ) -> None:
        if not isinstance(p38_session, ApprovalSession):
            raise ControlledExecutionError("P38_APPROVAL_SESSION_REQUIRED", "authorization")
        if not isinstance(guard, FixtureConfinementGuard):
            raise ConfinementError("CONFINEMENT_GUARD_REQUIRED", "confinement")

        tsid = test_session_id or f"p39-test-{secrets.token_hex(6)}"
        if not isinstance(tsid, str) or not SAFE_ID_RE.match(tsid):
            raise ControlledExecutionError("INVALID_TEST_SESSION_ID", "validation")

        self._test_session_id = tsid
        self._p38_session = p38_session
        self._guard = guard
        self._clock_utc: UtcClockFn = clock_utc or _default_utc_clock
        self._clock_monotonic: MonotonicClockFn = clock_monotonic or _default_monotonic_clock
        self._lock = threading.Lock()
        self._closed = False
        self._fixtures: Dict[str, RegisteredPhysicalFixture] = {}
        self._grants: Dict[str, _P39TestGrantEntry] = {}
        self._evidence_counter = 0

    @property
    def test_session_id(self) -> str:
        return self._test_session_id

    @property
    def p38_session(self) -> ApprovalSession:
        return self._p38_session

    @property
    def guard(self) -> FixtureConfinementGuard:
        return self._guard

    @property
    def is_closed(self) -> bool:
        with self._lock:
            return self._closed

    def close(self) -> None:
        with self._lock:
            self._closed = True
            for g in self._grants.values():
                g.revoked = True

    def _now_utc_safe(self) -> datetime:
        now = self._clock_utc()
        if not isinstance(now, datetime):
            raise ControlledExecutionError("INVALID_CLOCK_VALUE", "validation")
        if now.tzinfo is None:
            now = now.replace(tzinfo=timezone.utc)
        return now.astimezone(timezone.utc)

    def _next_evidence_id(self) -> str:
        self._evidence_counter += 1
        return f"p39ev-{self._test_session_id[:14]}-{self._evidence_counter:04d}"

    def register_physical_fixture(
        self,
        fixture_id: str,
        root_path: Path,
        *,
        allowed_targets: Sequence[str],
        source_rel_paths: Sequence[str] = (),
    ) -> RegisteredPhysicalFixture:
        """
        Validate and register a newly created disposable synthetic fixture.
        Callable ONLY by trusted test infrastructure (never by untrusted task input).
        """
        if not isinstance(fixture_id, str) or not SAFE_SLUG_ID_RE.match(fixture_id):
            raise ControlledExecutionError("INVALID_FIXTURE_ID", "validation")

        resolved_root, root_ident = self._guard.validate_fixture_root(root_path)
        manifest = self._guard.snapshot_manifest(resolved_root, root_ident)

        targets_set = frozenset(allowed_targets)
        sources_set = frozenset(source_rel_paths)
        if not targets_set:
            raise ConfinementError("ALLOWED_TARGETS_REQUIRED", "confinement")

        for t in targets_set:
            if not validate_fixture_target_rel_path(t) or t not in manifest.files:
                raise ConfinementError("REGISTERED_TARGET_MISSING_IN_MANIFEST", "confinement")
        for s in sources_set:
            if not validate_fixture_target_rel_path(s) or s not in manifest.files:
                raise ConfinementError("REGISTERED_SOURCE_MISSING_IN_MANIFEST", "confinement")

        with self._lock:
            if self._closed:
                raise ControlledExecutionError("TEST_SESSION_CLOSED", "authorization")
            reg = RegisteredPhysicalFixture(
                fixture_id=fixture_id,
                root_path=resolved_root,
                root_identity=root_ident,
                allowed_targets=targets_set,
                source_rel_paths=sources_set,
                baseline_manifest=manifest,
            )
            self._fixtures[fixture_id] = reg

        # Sync trusted digests into P38 ApprovalSession via its public API
        self._p38_session.register_fixture(
            fixture_id,
            target_digests={t: manifest.files[t].sha256 for t in targets_set},
            source_digests={s: manifest.files[s].sha256 for s in sources_set},
        )
        return reg

    def get_physical_fixture(self, fixture_id: str) -> Optional[RegisteredPhysicalFixture]:
        with self._lock:
            return self._fixtures.get(fixture_id)

    def preview_and_build_plan(
        self,
        *,
        fixture_id: str,
        plan_id: str,
        task_id: str,
        target_rel_path: str,
        new_content: str,
        policy: LoadedExecutionPolicy,
    ) -> Tuple[CanonicalFixturePlan, Dict[str, Any], ManifestSnapshot]:
        """
        Read-only preview & canonical plan builder over a registered physical fixture.
        Reads real target/source digests via FixtureConfinementGuard (never trusts
        caller-supplied digests) and never writes or grants authorization.
        """
        reg = self.get_physical_fixture(fixture_id)
        if reg is None:
            raise ConfinementError("FIXTURE_NOT_REGISTERED_IN_TEST_SESSION", "confinement")
        if target_rel_path not in reg.allowed_targets:
            raise ConfinementError("TARGET_NOT_IN_REGISTERED_FIXTURE_TARGETS", "confinement")

        manifest = self._guard.snapshot_manifest(reg.root_path, reg.root_identity)
        if target_rel_path not in manifest.files:
            raise ConfinementError("TARGET_MISSING_IN_FIXTURE", "confinement")

        before_sha = manifest.files[target_rel_path].sha256
        source_digests_list = [
            {"path": s, "sha256": manifest.files[s].sha256}
            for s in sorted(reg.source_rel_paths)
            if s in manifest.files
        ]
        if len(source_digests_list) != len(reg.source_rel_paths):
            raise ConfinementError("SOURCE_MISSING_IN_FIXTURE", "confinement")

        plan = build_fixture_action_plan(
            plan_id=plan_id,
            task_id=task_id,
            fixture_id=fixture_id,
            capability_id="fixture.file.replace",
            target_rel_path=target_rel_path,
            new_content=new_content,
            expected_before_sha256=before_sha,
            policy_digest=policy.policy_digest,
            preconditions=sorted(policy.required_preconditions),
            allowed_effects=sorted(policy.allowed_effects),
            source_digests=source_digests_list,
        )
        preview = build_sanitized_plan_preview(plan)
        return plan, preview, manifest

    def issue_p39_test_grant(
        self,
        *,
        fixture_id: str,
        plan: CanonicalFixturePlan,
        policy: LoadedExecutionPolicy,
        p38_approval_doc: Mapping[str, Any],
        ttl_seconds: int = 60,
        grant_id: Optional[str] = None,
    ) -> str:
        """
        Issue a single-use P39 development-test write grant strictly bound to a
        registered physical fixture, its live physical identity, a validated
        CanonicalFixturePlan, policy, and a valid P38 synthetic approval.
        Returns an opaque grant_id (never a reusable external token).
        """
        if not isinstance(plan, CanonicalFixturePlan):
            raise ControlledExecutionError("CANONICAL_PLAN_REQUIRED", "integrity")
        if not isinstance(policy, LoadedExecutionPolicy):
            raise ControlledExecutionError("VALIDATED_POLICY_REQUIRED", "policy")
        if type(ttl_seconds) is not int or not (1 <= ttl_seconds <= policy.max_approval_ttl_seconds):
            raise ControlledExecutionError("INVALID_TEST_GRANT_TTL", "policy")

        app_errs = validate_controlled_contract("execution_approval", p38_approval_doc)
        if app_errs:
            raise ControlledExecutionError("APPROVAL_SCHEMA_INVALID", "authorization")
        if p38_approval_doc.get("decision") != "approved":
            raise ControlledExecutionError("APPROVAL_NOT_APPROVED", "authorization")
        if p38_approval_doc.get("session_id") != self._p38_session.session_id:
            raise ControlledExecutionError("APPROVAL_SESSION_MISMATCH", "authorization")
        if not hmac.compare_digest(str(p38_approval_doc["plan_hash"]), plan.plan_hash):
            raise ControlledExecutionError("APPROVAL_PLAN_HASH_MISMATCH", "integrity")
        if not hmac.compare_digest(str(p38_approval_doc["policy_digest"]), policy.policy_digest):
            raise ControlledExecutionError("APPROVAL_POLICY_DIGEST_MISMATCH", "integrity")
        if self._p38_session.is_approval_consumed(str(p38_approval_doc["approval_id"])):
            raise ControlledExecutionError("APPROVAL_ALREADY_CONSUMED", "authorization")

        gid = grant_id or f"p39grant-{secrets.token_hex(8)}"
        if not isinstance(gid, str) or not SAFE_ID_RE.match(gid):
            raise ControlledExecutionError("INVALID_TEST_GRANT_ID", "validation")

        with self._lock:
            if self._closed:
                raise ControlledExecutionError("TEST_SESSION_CLOSED", "authorization")
            if gid in self._grants:
                raise ControlledExecutionError("DUPLICATE_TEST_GRANT_ID", "integrity")

            reg = self._fixtures.get(fixture_id)
            if reg is None or fixture_id != plan.fixture_id:
                raise ConfinementError("FIXTURE_NOT_REGISTERED_IN_TEST_SESSION", "confinement")
            if plan.target_rel_path not in reg.allowed_targets:
                raise ConfinementError("TARGET_NOT_IN_REGISTERED_FIXTURE_TARGETS", "confinement")

            # Verify live physical target & eligibility before issuing P39 grant
            manifest = self._guard.snapshot_manifest(reg.root_path, reg.root_identity)
            if plan.target_rel_path not in manifest.files:
                raise ConfinementError("TARGET_MISSING_IN_FIXTURE", "confinement")
            target_entry = manifest.files[plan.target_rel_path]
            if not hmac.compare_digest(target_entry.sha256, plan.expected_before_sha256):
                raise ConfinementError("TARGET_DRIFT_DETECTED", "confinement")

            elig = evaluate_policy_eligibility(
                plan, policy, trusted_fixture=self._p38_session.get_trusted_fixture(fixture_id)
            )
            if not elig.eligible:
                raise ControlledExecutionError("PLAN_NOT_ELIGIBLE_FOR_TEST_GRANT", "policy")

            now_utc = self._now_utc_safe()
            p38_exp_utc = _parse_utc(str(p38_approval_doc["expires_at_utc"]))
            cand_exp_utc = now_utc + timedelta(seconds=ttl_seconds)
            effective_exp_utc = min(cand_exp_utc, p38_exp_utc)
            if effective_exp_utc <= now_utc:
                raise ControlledExecutionError("APPROVAL_EXPIRED", "authorization")

            eff_ttl_secs = (effective_exp_utc - now_utc).total_seconds()
            now_mono = float(self._clock_monotonic())

            self._grants[gid] = _P39TestGrantEntry(
                grant_id=gid,
                test_session_id=self._test_session_id,
                p38_session_id=self._p38_session.session_id,
                approval_id=str(p38_approval_doc["approval_id"]),
                fixture_id=fixture_id,
                root_identity=reg.root_identity,
                target_rel_path=plan.target_rel_path,
                target_identity=target_entry.identity,
                plan_hash=plan.plan_hash,
                policy_digest=policy.policy_digest,
                expected_before_sha256=plan.expected_before_sha256,
                expected_after_sha256=plan.expected_after_sha256,
                issued_at_utc=now_utc,
                expires_at_utc=effective_exp_utc,
                issued_mono=now_mono,
                expires_mono=now_mono + eff_ttl_secs,
                consumed=False,
                revoked=False,
            )
            return gid

    def revoke_test_grant(self, grant_id: str) -> bool:
        with self._lock:
            entry = self._grants.get(grant_id)
            if entry is None:
                return False
            entry.revoked = True
            return True

    def is_grant_consumed(self, grant_id: str) -> bool:
        with self._lock:
            entry = self._grants.get(grant_id)
            return bool(entry is not None and entry.consumed)


# ---------------------------------------------------------------------------
# FixtureWriteAdapter — Deterministic Controlled File Replace & Verification
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class _PhysicalReplaceOutcome:
    """Internal result of the shared P39/P41 physical staging + os.replace + verify core."""

    final_state: str
    outcome: str
    dispatch_count: int
    effect_status: str
    partial_effects: bool
    staging_created: bool
    staging_cleaned: bool
    verification_status: str
    recovery_status: str
    observed_after_sha256: Optional[str]
    manifest_unchanged_except_target: bool
    effects: Tuple[str, ...]
    reason_codes: Tuple[str, ...]
    disclaimer: str


class FixtureWriteAdapter:
    """
    Deterministic single-file replacement adapter strictly confined to registered
    disposable synthetic test fixtures inside a FixtureTestSession.

    Consumption order (serialized under `test_session._lock`):
    1. Validate session, policy, canonical plan, physical fixture, and live disk snapshot.
    2. Validate P39 grant (registered, unconsumed, unexpired, bound to plan/policy/identities).
    3. Atomically mark P39 grant `consumed = True` (never reopened on downstream failure).
    4. Refresh real disk digests into P38 `ApprovalSession` and invoke
       `p38_session.simulate_gate_and_consume(...)`. If P38 blocks/fails, abort with
       zero disk writes (P39 grant stays permanently consumed).
    5. Create exclusive staging file in same directory & volume, write exact UTF-8 bytes,
       fsync, close, and verify staging digest/identity.
    6. Execute final preflight (re-check expiry, policy, root/parent/target identity,
       target/source digests, and manifest). On failure, safely remove ONLY own staging.
    7. Execute single `os.replace(staging_path, target_path)` (`dispatch_count = 1`).
    8. Execute independent post-verification (`fixture.change.verify`) of target bytes
       and full manifest preservation.
    """

    def _safe_remove_own_staging(
        self,
        guard: FixtureConfinementGuard,
        fixture: RegisteredPhysicalFixture,
        staging_path: Path,
        staging_ident: FileIdentity,
    ) -> Tuple[bool, Optional[str]]:
        """
        Remove ONLY our own staging file after confirming root, parent, and
        staging physical identity still match. Never follows reparse points.
        """
        try:
            live_root = guard.lstat_fail_closed(fixture.root_path)
            if not live_root.matches_same_object(fixture.root_identity):
                return False, "CLEANUP_SKIPPED_ROOT_IDENTITY_CHANGED"
            live_stage = guard.lstat_fail_closed(staging_path)
            guard.assert_regular_single_link(live_stage)
            if not live_stage.matches_same_object(staging_ident):
                return False, "CLEANUP_SKIPPED_STAGING_IDENTITY_MISMATCH"
            os.unlink(staging_path)
            return True, None
        except (ConfinementError, OSError):
            return False, "CLEANUP_FAILED_OR_UNSAFE_IDENTITY"

    def _verify_manifest_unchanged_except_target(
        self,
        baseline: ManifestSnapshot,
        live: ManifestSnapshot,
        *,
        allowed_target_rel_path: str,
        allowed_extra_rel_path: Optional[str] = None,
    ) -> Optional[str]:
        if live.directories != baseline.directories:
            return "MANIFEST_DIRECTORIES_DRIFT_DETECTED"
        expected_files = set(baseline.files.keys())
        if allowed_extra_rel_path is not None:
            expected_files.add(allowed_extra_rel_path)
        live_files = set(live.files.keys())
        if live_files != expected_files:
            return "MANIFEST_FILES_DRIFT_DETECTED"

        for rel, base_entry in baseline.files.items():
            if rel == allowed_target_rel_path:
                continue
            live_entry = live.files.get(rel)
            if live_entry is None:
                return "MANIFEST_NON_TARGET_MISSING"
            if not live_entry.identity.matches_same_object(base_entry.identity):
                return "MANIFEST_NON_TARGET_IDENTITY_CHANGED"
            if not hmac.compare_digest(live_entry.sha256, base_entry.sha256):
                return "MANIFEST_NON_TARGET_CONTENT_CHANGED"
        return None

    def execute_controlled_replace(
        self,
        *,
        test_session: FixtureTestSession,
        fixture_id: str,
        plan: Any,
        policy: Any,
        p38_approval_doc: Any,
        test_grant_id: Any,
        live_policy_provider: Optional[Callable[[], LoadedExecutionPolicy]] = None,
        _test_hooks: Optional[Mapping[str, Callable[..., None]]] = None,
    ) -> Dict[str, Any]:
        """
        Execute the full P39 controlled single-file replacement gate & workflow.
        `_test_hooks` is strictly for deterministic race/fault injection in tests
        (never supplied by untrusted task payloads).
        """
        if not isinstance(test_session, FixtureTestSession):
            raise ControlledExecutionError("FIXTURE_TEST_SESSION_REQUIRED", "authorization")

        hooks = _test_hooks or {}
        guard = test_session.guard

        with test_session._lock:
            p_task = plan.task_id if isinstance(plan, CanonicalFixturePlan) else None
            p_plan_id = plan.plan_id if isinstance(plan, CanonicalFixturePlan) else None
            p_hash = plan.plan_hash if isinstance(plan, CanonicalFixturePlan) else None
            p_cap = plan.capability_id if isinstance(plan, CanonicalFixturePlan) else None
            p_target = plan.target_rel_path if isinstance(plan, CanonicalFixturePlan) else None
            p_before = plan.expected_before_sha256 if isinstance(plan, CanonicalFixturePlan) else None
            p_after = plan.expected_after_sha256 if isinstance(plan, CanonicalFixturePlan) else None
            pol_dig = policy.policy_digest if isinstance(policy, LoadedExecutionPolicy) else None
            app_id = p38_approval_doc.get("approval_id") if isinstance(p38_approval_doc, Mapping) else None
            gid_safe = test_grant_id if isinstance(test_grant_id, str) and SAFE_ID_RE.match(test_grant_id) else None
            fix_safe = fixture_id if isinstance(fixture_id, str) and SAFE_SLUG_ID_RE.match(fixture_id) else None

            def _emit(
                *,
                final_state: str,
                execution_kind: str,
                outcome: str,
                auth_scope: str,
                p38_elig: bool,
                p38_app_ok: bool,
                p38_consumed: bool,
                p39_ok: bool,
                p39_consumed: bool,
                action_started: bool,
                dispatch_count: int,
                effect_status: str,
                partial_effects: bool,
                staging_created: bool,
                staging_cleaned: bool,
                verification_status: str,
                recovery_status: str,
                observed_after: Optional[str],
                effects: Sequence[str],
                reason_codes: Sequence[str],
                disclaimer: str,
            ) -> Dict[str, Any]:
                safe_codes = sorted(
                    {c for c in reason_codes if isinstance(c, str) and CODE_TOKEN_RE.match(c)}
                ) or ["INTERNAL_BLOCK"]
                try:
                    recorded = _format_utc(test_session._now_utc_safe())
                except ControlledExecutionError:
                    recorded = "1970-01-01T00:00:00Z"

                ev: Dict[str, Any] = {
                    "schema_version": 1,
                    "evidence_id": test_session._next_evidence_id(),
                    "task_id": p_task if isinstance(p_task, str) and SAFE_ID_RE.match(p_task) else None,
                    "plan_id": p_plan_id if isinstance(p_plan_id, str) and SAFE_ID_RE.match(p_plan_id) else None,
                    "plan_hash": p_hash if isinstance(p_hash, str) and SHA256_HEX_RE.match(p_hash) else None,
                    "policy_digest": pol_dig if isinstance(pol_dig, str) and SHA256_HEX_RE.match(pol_dig) else None,
                    "session_id": test_session.p38_session.session_id,
                    "test_session_id": test_session.test_session_id,
                    "approval_id": app_id if isinstance(app_id, str) and SAFE_ID_RE.match(app_id) else None,
                    "test_grant_id": gid_safe,
                    "fixture_id": fix_safe,
                    "capability_id": p_cap if p_cap in COMPILED_CANDIDATE_CAPABILITIES else None,
                    "target_rel_path": (
                        p_target if isinstance(p_target, str) and validate_fixture_target_rel_path(p_target) else None
                    ),
                    "execution_environment": COMPILED_EXECUTION_ENVIRONMENT,
                    "authorization_scope": auth_scope,
                    "operational_authorized": False,
                    "execution_kind": execution_kind,
                    "final_state": final_state,
                    "outcome": outcome,
                    "p38_eligibility": bool(p38_elig),
                    "p38_approval_valid": bool(p38_app_ok),
                    "p38_simulated_consumption": bool(p38_consumed),
                    "p39_grant_valid": bool(p39_ok),
                    "p39_grant_consumed": bool(p39_consumed),
                    "action_started": bool(action_started),
                    "dispatch_count": int(dispatch_count),
                    "effect_status": effect_status,
                    "partial_effects_detected": bool(partial_effects),
                    "staging_created": bool(staging_created),
                    "staging_cleaned": bool(staging_cleaned),
                    "verification_status": verification_status,
                    "recovery_status": recovery_status,
                    "expected_before_sha256": p_before if isinstance(p_before, str) and SHA256_HEX_RE.match(p_before) else None,
                    "expected_after_sha256": p_after if isinstance(p_after, str) and SHA256_HEX_RE.match(p_after) else None,
                    "observed_after_sha256": observed_after if isinstance(observed_after, str) and SHA256_HEX_RE.match(observed_after) else None,
                    "effects": list(dict.fromkeys(effects)),
                    "reason_codes": safe_codes,
                    "recorded_at_utc": recorded,
                    "disclaimer": disclaimer[:256],
                }
                errs = validate_fixture_change_evidence(ev)
                if errs:
                    raise ControlledExecutionError("P39_EVIDENCE_CONTRACT_VIOLATION", "validation", detail_code=errs[0]["code"])
                return ev

            def _blocked(
                outcome: str,
                codes: Sequence[str],
                *,
                p38_elig: bool = False,
                p38_app_ok: bool = False,
                p38_consumed: bool = False,
                p39_ok: bool = False,
                p39_consumed: bool = False,
            ) -> Dict[str, Any]:
                return _emit(
                    final_state="blocked",
                    execution_kind="blocked",
                    outcome=outcome,
                    auth_scope="none",
                    p38_elig=p38_elig,
                    p38_app_ok=p38_app_ok,
                    p38_consumed=p38_consumed,
                    p39_ok=p39_ok,
                    p39_consumed=p39_consumed,
                    action_started=False,
                    dispatch_count=0,
                    effect_status="none",
                    partial_effects=False,
                    staging_created=False,
                    staging_cleaned=False,
                    verification_status="not_run",
                    recovery_status="not_needed",
                    observed_after=None,
                    effects=[],
                    reason_codes=codes,
                    disclaimer="P39 gate blocked prior to action start: zero filesystem writes and zero dispatches.",
                )

            # 1. Session & basic contract checks
            if test_session._closed or test_session.p38_session.is_closed:
                return _blocked("blocked_by_session", ["SESSION_CLOSED"])

            if not isinstance(policy, LoadedExecutionPolicy):
                return _blocked("blocked_by_policy", ["VALIDATED_POLICY_REQUIRED"])

            # Reload live static policy (or test provider) to detect policy drift
            try:
                live_policy = live_policy_provider() if live_policy_provider is not None else load_static_execution_policy()
            except ControlledExecutionError as exc:
                return _blocked("blocked_by_policy", [exc.code])

            if not hmac.compare_digest(live_policy.policy_digest, policy.policy_digest):
                return _blocked("blocked_by_drift", ["POLICY_DIGEST_DRIFT"])

            if isinstance(plan, Mapping) and "redacted_preview" in plan:
                return _blocked("blocked_by_integrity", ["PLAN_PREVIEW_NOT_CANONICAL_PLAN"])
            if not isinstance(plan, CanonicalFixturePlan):
                return _blocked("blocked_by_validation", ["CANONICAL_PLAN_REQUIRED"])
            try:
                validate_fixture_action_plan(plan.to_dict())
            except ControlledExecutionError as exc:
                return _blocked("blocked_by_integrity", [exc.code])

            # 2. Registered physical fixture & confinement preflight
            reg = test_session._fixtures.get(fixture_id) if isinstance(fixture_id, str) else None
            if reg is None or reg.fixture_id != plan.fixture_id:
                return _blocked("blocked_by_confinement", ["FIXTURE_NOT_REGISTERED_IN_TEST_SESSION"])
            if plan.target_rel_path not in reg.allowed_targets:
                return _blocked("blocked_by_confinement", ["TARGET_NOT_IN_REGISTERED_FIXTURE_TARGETS"])

            if "before_preflight" in hooks:
                hooks["before_preflight"]()

            try:
                pre_manifest = guard.snapshot_manifest(reg.root_path, reg.root_identity)
            except ConfinementError as exc:
                return _blocked("blocked_by_confinement", [exc.code])

            manifest_err = self._verify_manifest_unchanged_except_target(
                reg.baseline_manifest, pre_manifest, allowed_target_rel_path=plan.target_rel_path
            )
            if manifest_err is not None:
                return _blocked("blocked_by_drift", [manifest_err])

            if plan.target_rel_path not in pre_manifest.files:
                return _blocked("blocked_by_confinement", ["TARGET_MISSING_IN_FIXTURE"])
            live_target_entry = pre_manifest.files[plan.target_rel_path]
            if not hmac.compare_digest(live_target_entry.sha256, plan.expected_before_sha256):
                return _blocked("blocked_by_drift", ["TARGET_DRIFT_DETECTED"])

            # Verify live source digests against plan
            plan_dict = plan.to_dict()
            for src in plan_dict["source_digests"]:
                spath = src["path"]
                if spath not in pre_manifest.files or not hmac.compare_digest(
                    pre_manifest.files[spath].sha256, src["sha256"]
                ):
                    return _blocked("blocked_by_drift", ["SOURCE_DRIFT_DETECTED"])

            # 3. Validate P39 development test grant (independent of P38 approval)
            if not isinstance(test_grant_id, str) or test_grant_id not in test_session._grants:
                return _blocked("blocked_by_test_grant", ["P39_TEST_GRANT_MISSING_OR_UNREGISTERED"])

            grant = test_session._grants[test_grant_id]
            if grant.revoked:
                return _blocked("blocked_by_test_grant", ["P39_TEST_GRANT_REVOKED"])
            if grant.consumed:
                return _blocked("blocked_by_test_grant", ["P39_TEST_GRANT_ALREADY_CONSUMED"])

            try:
                now_utc = test_session._now_utc_safe()
                now_mono = float(test_session._clock_monotonic())
            except (ControlledExecutionError, TypeError, ValueError):
                return _blocked("blocked_by_validation", ["INVALID_CLOCK_VALUE"])

            if now_utc < grant.issued_at_utc or now_mono < grant.issued_mono:
                return _blocked("blocked_by_test_grant", ["CLOCK_ROLLBACK_DETECTED"])
            if now_utc >= grant.expires_at_utc or now_mono >= grant.expires_mono:
                return _blocked("blocked_by_test_grant", ["P39_TEST_GRANT_EXPIRED"])

            # Strict physical & logical binding of P39 grant
            if (
                grant.fixture_id != plan.fixture_id
                or grant.target_rel_path != plan.target_rel_path
                or not hmac.compare_digest(grant.plan_hash, plan.plan_hash)
                or not hmac.compare_digest(grant.policy_digest, live_policy.policy_digest)
                or not hmac.compare_digest(grant.expected_before_sha256, plan.expected_before_sha256)
                or not hmac.compare_digest(grant.expected_after_sha256, plan.expected_after_sha256)
                or not grant.root_identity.matches_same_object(pre_manifest.root_identity)
                or not grant.target_identity.matches_same_object(live_target_entry.identity)
            ):
                return _blocked("blocked_by_drift", ["P39_TEST_GRANT_BINDING_OR_IDENTITY_MISMATCH"])

            if not isinstance(p38_approval_doc, Mapping) or p38_approval_doc.get("approval_id") != grant.approval_id:
                return _blocked("blocked_by_approval", ["P39_GRANT_APPROVAL_ID_MISMATCH"], p39_ok=True)

            # 4. Refresh real disk digests into P38 ApprovalSession & consume BOTH controls conservatively
            test_session.p38_session.register_fixture(
                fixture_id,
                target_digests={t: pre_manifest.files[t].sha256 for t in reg.allowed_targets if t in pre_manifest.files},
                source_digests={s: pre_manifest.files[s].sha256 for s in reg.source_rel_paths if s in pre_manifest.files},
            )

            # Consume P39 grant atomically FIRST; if P38 subsequently rejects, P39 remains consumed (never reopened)
            grant.consumed = True

            if "between_consumptions" in hooks:
                hooks["between_consumptions"]()

            p38_ev = test_session.p38_session.simulate_gate_and_consume(
                plan=plan,
                policy=live_policy,
                approval_doc=p38_approval_doc,
            )
            if p38_ev["execution_kind"] != "simulated" or not p38_ev["simulated_consumption"]:
                return _blocked(
                    "blocked_by_approval",
                    ["P38_APPROVAL_CONSUMPTION_FAILED", *p38_ev["reason_codes"]],
                    p38_elig=bool(p38_ev["eligibility"]),
                    p38_app_ok=bool(p38_ev["approval_valid"]),
                    p38_consumed=bool(p38_ev["simulated_consumption"]),
                    p39_ok=True,
                    p39_consumed=True,
                )

            # Both independent controls are now irrevocably consumed!
            if "after_consumption_before_staging" in hooks:
                hooks["after_consumption_before_staging"]()

            core_res = self._execute_physical_replace_core(
                guard=guard,
                reg=reg,
                plan=plan,
                target_identity=grant.target_identity,
                live_policy=live_policy,
                issued_at_utc=grant.issued_at_utc,
                expires_at_utc=grant.expires_at_utc,
                issued_mono=grant.issued_mono,
                expires_mono=grant.expires_mono,
                now_utc_fn=test_session._now_utc_safe,
                clock_monotonic=test_session._clock_monotonic,
                live_policy_provider=live_policy_provider,
                expired_reason_code="P39_TEST_GRANT_EXPIRED",
                success_reason_code="FIXTURE_WRITE_VERIFIED_P39_TEST_ONLY",
                success_disclaimer=(
                    "P39 development-test physical write verified in disposable synthetic fixture; "
                    "operational_authorized=false; global runtime remains disabled."
                ),
                hooks=hooks,
            )

            return _emit(
                final_state=core_res.final_state,
                execution_kind="controlled_fixture_write",
                outcome=core_res.outcome,
                auth_scope="p39_development_test_only",
                p38_elig=True,
                p38_app_ok=True,
                p38_consumed=True,
                p39_ok=True,
                p39_consumed=True,
                action_started=True,
                dispatch_count=core_res.dispatch_count,
                effect_status=core_res.effect_status,
                partial_effects=core_res.partial_effects,
                staging_created=core_res.staging_created,
                staging_cleaned=core_res.staging_cleaned,
                verification_status=core_res.verification_status,
                recovery_status=core_res.recovery_status,
                observed_after=core_res.observed_after_sha256,
                effects=core_res.effects,
                reason_codes=core_res.reason_codes,
                disclaimer=core_res.disclaimer,
            )

    def _execute_physical_replace_core(
        self,
        *,
        guard: FixtureConfinementGuard,
        reg: RegisteredPhysicalFixture,
        plan: CanonicalFixturePlan,
        target_identity: FileIdentity,
        live_policy: LoadedExecutionPolicy,
        issued_at_utc: datetime,
        expires_at_utc: datetime,
        issued_mono: float,
        expires_mono: float,
        now_utc_fn: Callable[[], datetime],
        clock_monotonic: Callable[[], float],
        live_policy_provider: Optional[Callable[[], LoadedExecutionPolicy]] = None,
        expired_reason_code: str = "P39_TEST_GRANT_EXPIRED",
        success_reason_code: str = "FIXTURE_WRITE_VERIFIED_P39_TEST_ONLY",
        success_disclaimer: str = (
            "P39 development-test physical write verified in disposable synthetic fixture; "
            "operational_authorized=false; global runtime remains disabled."
        ),
        hooks: Optional[Mapping[str, Callable[..., Any]]] = None,
    ) -> _PhysicalReplaceOutcome:
        """
        Private physical staging + final preflight + single os.replace + independent
        post-verification core shared between P39 (after P38+P39 grant consumption)
        and P41 (after local interactive supervised approval consumption).

        Callers MUST hold their session lock and MUST have already validated policy,
        confinement, drift, and irrevocably consumed their single-use approval/grant.
        """
        active_hooks = dict(hooks or {})
        plan_dict = plan.to_dict()

        # 5. Stage exclusive temp file in same directory & volume
        effects: List[str] = []
        staging_created = False
        staging_cleaned = False
        staging_path: Optional[Path] = None
        staging_rel_path: Optional[str] = None
        staging_ident: Optional[FileIdentity] = None

        try:
            parent_path, parent_ident, target_path, target_pre_ident = guard.resolve_and_verify_target_ancestry(
                reg, plan.target_rel_path, expect_existing_file=True
            )
            if not target_pre_ident.matches_same_object(target_identity):
                return _PhysicalReplaceOutcome(
                    final_state="failed",
                    outcome="failed_staging",
                    dispatch_count=0,
                    effect_status="none",
                    partial_effects=False,
                    staging_created=False,
                    staging_cleaned=False,
                    verification_status="not_run",
                    recovery_status="not_needed",
                    observed_after_sha256=None,
                    manifest_unchanged_except_target=False,
                    effects=(),
                    reason_codes=("TARGET_IDENTITY_CHANGED_BEFORE_STAGING",),
                    disclaimer="Action aborted before staging due to target identity drift; grants remain consumed.",
                )

            stage_name = f"{STAGING_PREFIX}{secrets.token_hex(8)}{STAGING_SUFFIX}"
            if "override_staging_name" in active_hooks:
                stage_name = str(active_hooks["override_staging_name"]())
            staging_path = parent_path / stage_name
            rel_parent = "/".join(plan.target_rel_path.split("/")[:-1])
            staging_rel_path = f"{rel_parent}/{stage_name}" if rel_parent else stage_name

            new_bytes = plan_dict["arguments"]["new_content"].encode("utf-8", errors="strict")
            open_flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
            fd: Optional[int] = None
            try:
                fd = os.open(str(staging_path), open_flags, 0o600)
                staging_created = True
                effects.append("staging_file_created")

                fst = os.fstat(fd)
                staging_ident = _extract_identity(fst)
                guard.assert_regular_single_link(staging_ident)
                if staging_ident.st_dev != parent_ident.st_dev:
                    raise ConfinementError("STAGING_VOLUME_MISMATCH", "confinement")

                if "during_staging_write" in active_hooks:
                    active_hooks["during_staging_write"]()

                written = 0
                while written < len(new_bytes):
                    n = os.write(fd, new_bytes[written:])
                    if n <= 0:
                        raise OSError("short_write")
                    written += n
                os.fsync(fd)
                effects.append("staging_file_written")
            finally:
                if fd is not None:
                    try:
                        os.close(fd)
                    except OSError:
                        pass

            # Verify staging file digest & identity via guard
            _, stage_sha, stage_ver_ident, _ = guard.read_confined_file(reg, staging_rel_path)
            if not hmac.compare_digest(stage_sha, plan.expected_after_sha256) or not stage_ver_ident.matches_same_object(staging_ident):
                raise ConfinementError("STAGING_VERIFICATION_MISMATCH", "integrity")
        except (ConfinementError, OSError) as exc:
            reason = exc.code if isinstance(exc, ConfinementError) else "STAGING_IO_ERROR"
            rec_status = "not_needed"
            if staging_created and staging_path is not None and staging_ident is not None:
                cleaned, clean_err = self._safe_remove_own_staging(guard, reg, staging_path, staging_ident)
                staging_cleaned = cleaned
                if cleaned:
                    effects.append("staging_file_removed")
                    rec_status = "staging_cleaned_verified"
                else:
                    effects.append("cleanup_skipped_unsafe_identity")
                    rec_status = "manual_inspection_required"
                    if clean_err:
                        reason = clean_err
            return _PhysicalReplaceOutcome(
                final_state="failed",
                outcome="failed_staging",
                dispatch_count=0,
                effect_status="observed" if staging_created else "none",
                partial_effects=bool(staging_created and not staging_cleaned),
                staging_created=staging_created,
                staging_cleaned=staging_cleaned,
                verification_status="not_run",
                recovery_status=rec_status,
                observed_after_sha256=None,
                manifest_unchanged_except_target=False,
                effects=tuple(effects),
                reason_codes=(reason,),
                disclaimer="Staging failed prior to replace; target untouched; grants remain consumed.",
            )

        # 6. Final preflight immediately before os.replace
        if "after_staging_before_replace" in active_hooks:
            active_hooks["after_staging_before_replace"]()

        preflight_err: Optional[str] = None
        try:
            now_utc_pre = now_utc_fn()
            now_mono_pre = float(clock_monotonic())
            if now_utc_pre < issued_at_utc or now_mono_pre < issued_mono:
                preflight_err = "CLOCK_ROLLBACK_DETECTED"
            elif now_utc_pre >= expires_at_utc or now_mono_pre >= expires_mono:
                preflight_err = expired_reason_code

            if preflight_err is None:
                live_pol_2 = live_policy_provider() if live_policy_provider is not None else load_static_execution_policy()
                if not hmac.compare_digest(live_pol_2.policy_digest, live_policy.policy_digest):
                    preflight_err = "POLICY_DIGEST_DRIFT"

            if preflight_err is None:
                final_manifest = guard.snapshot_manifest(
                    reg.root_path, reg.root_identity, allowed_staging_rel_path=staging_rel_path
                )
                m_err = self._verify_manifest_unchanged_except_target(
                    reg.baseline_manifest,
                    final_manifest,
                    allowed_target_rel_path=plan.target_rel_path,
                    allowed_extra_rel_path=staging_rel_path,
                )
                if m_err is not None:
                    preflight_err = m_err
                elif plan.target_rel_path not in final_manifest.files:
                    preflight_err = "TARGET_MISSING_BEFORE_REPLACE"
                else:
                    t_entry = final_manifest.files[plan.target_rel_path]
                    if not t_entry.identity.matches_same_object(target_identity):
                        preflight_err = "TARGET_IDENTITY_DRIFT_BEFORE_REPLACE"
                    elif not hmac.compare_digest(t_entry.sha256, plan.expected_before_sha256):
                        preflight_err = "TARGET_DRIFT_DETECTED"
                    for src in plan_dict["source_digests"]:
                        sp = src["path"]
                        if sp not in final_manifest.files or not hmac.compare_digest(
                            final_manifest.files[sp].sha256, src["sha256"]
                        ):
                            preflight_err = "SOURCE_DRIFT_DETECTED"
                            break
        except (ConfinementError, ControlledExecutionError, OSError) as exc:
            preflight_err = exc.code if isinstance(exc, ContractError) else "FINAL_PREFLIGHT_IO_ERROR"

        if preflight_err is not None:
            cleaned, clean_err = self._safe_remove_own_staging(guard, reg, staging_path, staging_ident)
            staging_cleaned = cleaned
            codes = [preflight_err]
            if cleaned:
                effects.append("staging_file_removed")
                rec_status = "staging_cleaned_verified"
            else:
                effects.append("cleanup_skipped_unsafe_identity")
                rec_status = "manual_inspection_required"
                if clean_err:
                    codes.append(clean_err)
            return _PhysicalReplaceOutcome(
                final_state="failed",
                outcome="failed_preflight_after_staging",
                dispatch_count=0,
                effect_status="observed",
                partial_effects=not staging_cleaned,
                staging_created=True,
                staging_cleaned=staging_cleaned,
                verification_status="not_run",
                recovery_status=rec_status,
                observed_after_sha256=None,
                manifest_unchanged_except_target=False,
                effects=tuple(effects),
                reason_codes=tuple(codes),
                disclaimer="Final preflight detected drift/expiry after staging; os.replace not called; grants remain consumed.",
            )

        # 7. Single os.replace (dispatch_count = 1)
        dispatch_count = 1
        try:
            if "replace_override" in active_hooks:
                active_hooks["replace_override"](staging_path, target_path)
            else:
                os.replace(staging_path, target_path)
            effects.append("target_file_replaced")
        except OSError:
            cleaned, clean_err = self._safe_remove_own_staging(guard, reg, staging_path, staging_ident)
            staging_cleaned = cleaned
            codes = ["OS_REPLACE_FAILED"]
            if cleaned:
                effects.append("staging_file_removed")
            elif staging_path.exists():
                effects.append("cleanup_skipped_unsafe_identity")
                if clean_err:
                    codes.append(clean_err)
            try:
                _, obs_sha, _, _ = guard.read_confined_file(reg, plan.target_rel_path)
                eff_status = "observed"
                out = "failed_replace"
                rec = "staging_cleaned_verified" if staging_cleaned else "manual_inspection_required"
            except ConfinementError:
                obs_sha = None
                eff_status = "unknown"
                out = "failed_unknown_effect"
                effects.append("effect_state_unknown")
                rec = "manual_inspection_required"
            return _PhysicalReplaceOutcome(
                final_state="failed",
                outcome=out,
                dispatch_count=dispatch_count,
                effect_status=eff_status,
                partial_effects=True,
                staging_created=True,
                staging_cleaned=staging_cleaned,
                verification_status="failed",
                recovery_status=rec,
                observed_after_sha256=obs_sha,
                manifest_unchanged_except_target=False,
                effects=tuple(effects),
                reason_codes=tuple(codes),
                disclaimer="os.replace failed; no retry or blind rollback performed; inspect fixture or discard.",
            )

        # 8. Independent post-verification (`fixture.change.verify`)
        if "after_replace_before_verify" in active_hooks:
            active_hooks["after_replace_before_verify"]()

        try:
            post_manifest = guard.snapshot_manifest(reg.root_path, reg.root_identity)
            if plan.target_rel_path not in post_manifest.files:
                raise ConfinementError("TARGET_MISSING_AFTER_REPLACE", "confinement")
            obs_entry = post_manifest.files[plan.target_rel_path]
            obs_after_sha = obs_entry.sha256

            if not hmac.compare_digest(obs_after_sha, plan.expected_after_sha256):
                return _PhysicalReplaceOutcome(
                    final_state="failed",
                    outcome="failed_post_verification",
                    dispatch_count=dispatch_count,
                    effect_status="observed",
                    partial_effects=True,
                    staging_created=True,
                    staging_cleaned=True,
                    verification_status="failed",
                    recovery_status="fixture_discard_recommended",
                    observed_after_sha256=obs_after_sha,
                    manifest_unchanged_except_target=False,
                    effects=tuple(effects),
                    reason_codes=("POST_VERIFY_DIGEST_MISMATCH",),
                    disclaimer="Independent post-verification detected digest mismatch; no blind rollback performed.",
                )

            effects.append("target_verified_after_replace")
            post_m_err = self._verify_manifest_unchanged_except_target(
                reg.baseline_manifest, post_manifest, allowed_target_rel_path=plan.target_rel_path
            )
            if post_m_err is not None:
                return _PhysicalReplaceOutcome(
                    final_state="failed",
                    outcome="failed_post_verification",
                    dispatch_count=dispatch_count,
                    effect_status="observed",
                    partial_effects=True,
                    staging_created=True,
                    staging_cleaned=True,
                    verification_status="failed",
                    recovery_status="fixture_discard_recommended",
                    observed_after_sha256=obs_after_sha,
                    manifest_unchanged_except_target=False,
                    effects=tuple(effects),
                    reason_codes=(post_m_err,),
                    disclaimer="Post-verification detected unexpected fixture manifest drift; discard fixture.",
                )
            effects.append("manifest_verified_unchanged_except_target")
        except ConfinementError as exc:
            effects.append("effect_state_unknown")
            return _PhysicalReplaceOutcome(
                final_state="failed",
                outcome="failed_unknown_effect",
                dispatch_count=dispatch_count,
                effect_status="unknown",
                partial_effects=True,
                staging_created=True,
                staging_cleaned=False,
                verification_status="inconclusive",
                recovery_status="manual_inspection_required",
                observed_after_sha256=None,
                manifest_unchanged_except_target=False,
                effects=tuple(effects),
                reason_codes=(exc.code,),
                disclaimer="Post-verification failed with confinement error; effect state unknown; manual inspection required.",
            )

        return _PhysicalReplaceOutcome(
            final_state="completed",
            outcome="fixture_write_verified",
            dispatch_count=dispatch_count,
            effect_status="observed",
            partial_effects=False,
            staging_created=True,
            staging_cleaned=True,
            verification_status="passed",
            recovery_status="not_needed",
            observed_after_sha256=obs_after_sha,
            manifest_unchanged_except_target=True,
            effects=tuple(effects),
            reason_codes=(success_reason_code,),
            disclaimer=success_disclaimer,
        )
