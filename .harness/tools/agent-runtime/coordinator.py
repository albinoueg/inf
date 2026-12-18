#!/usr/bin/env python3
"""
INF Harness — Agent Runtime Skill & Context Coordinator + Local Authorization Gate
(v0.5.0 / Prompt 34).

Offline, deterministic coordination layer connecting the Prompt 33 foundation to
canonical INF Harness sources:
- workspace.yaml (canonical project identity, domain, language)
- .harness/config.yaml (trusted harness configuration and permission policy)
- .harness/context/index.yaml & PROFILE.yaml (progressive context & quality states)
- .harness/skills/registry.yaml (skill eligibility, supervision & composition)

Strict Prompt 34 boundaries:
- NO LLM/semantic reasoning, NO SKILL.md body execution
- NO calls to query_dependencies.py, validate_dependencies.py, or extract_dependencies.py
- NO reading of .harness/dependencies/graph.json or projects/*.json
- NO corporate repository builds, tests, writes, or external handoffs
- TaskPlan is immutable after plan_hash calculation; AuthorizationDecision is separate.
"""

from __future__ import annotations

import copy
import hmac
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Set, Tuple

from contracts import (
    IMPLEMENTED_LOCAL_CAPABILITIES,
    KNOWN_MVP_CAPABILITIES,
    MAX_INPUT_BYTES,
    OPERATIONAL_TOOL_CAPABILITIES,
    PROSPECTIVE_READ_ONLY_CAPABILITIES,
    SCHEMAS_DIR,
    UNIMPLEMENTED_CAPABILITIES,
    ContractError,
    PathSecurityError,
    StrictParseError,
    compute_context_digest,
    compute_plan_hash,
    parse_yaml_strict,
    resolve_confined_path,
    sanitize_error,
    sha256_bytes,
    validate_authorization_decision,
    validate_relative_path,
    validate_task_context,
    validate_task_plan,
    validate_task_request,
    validate_task_result,
    validate_task_state,
    verify_plan_hash,
)
from state_machine import ClockFn, MODE_COMPATIBLE_APPROVAL_SCOPES, StateTransitionError, TaskStateMachine
from tool_adapter import (
    ALLOWED_FIXED_PILOT_IDS,
    NoOpHandoffAdapter,
    SimulatedExecutorAdapter,
    ToolAdapter,
    ToolAdapterError,
    compute_dependency_artifact_digests,
)


WORKSPACE_MANIFEST_PATH = "workspace.yaml"
HARNESS_CONFIG_PATH = ".harness/config.yaml"
CONTEXT_INDEX_PATH = ".harness/context/index.yaml"
SKILL_REGISTRY_PATH = ".harness/skills/registry.yaml"
GLOBAL_AGENTS_PATH = "AGENTS.md"
SECURITY_RULE_PATH = ".harness/rules/security.md"
GIT_RULE_PATH = ".harness/rules/git.md"
CROSS_PROJECT_RULE_PATH = ".harness/rules/cross-project.md"
CONTEXT_QUALITY_RULE_PATH = ".harness/rules/context-quality.md"
SKILL_QUALITY_RULE_PATH = ".harness/rules/skill-quality.md"
DEPENDENCY_USAGE_CONTRACT_PATH = ".harness/dependencies/USAGE-CONTRACT.md"
DEPENDENCIES_DOC_PATH = "docs/DEPENDENCIES.md"

VALID_DISCOVERY_STATES = frozenset({"not-started", "in-progress", "completed", "partial"})
VALID_HUMAN_REVIEW_STATES = frozenset({"pending", "in-review", "approved", "changes-requested"})
VALID_SCHEMA_VALIDATION_STATES = frozenset({"not-run", "passed", "failed"})
VALID_FRESHNESS_STATES = frozenset({"current", "needs-revalidation", "stale", "unknown"})

VALID_SKILL_STATUSES = frozenset({"draft", "experimental", "active", "deprecated"})
VALID_SECURITY_REVIEW_STATES = frozenset(
    {"pending", "in-review", "approved", "rejected", "needs-revalidation"}
)
VALID_SKILL_EXECUTION_MODES = frozenset({"read-only", "planning", "controlled-write", "validation"})

SKILL_MODE_TO_REQUESTED_MODE: Dict[str, str] = {
    "read-only": "read_only",
    "validation": "read_only",
    "planning": "plan_only",
    "controlled-write": "controlled_write",
}

CROSS_PROJECT_CONSTRAINT_TOKENS = frozenset(
    {
        "cross-project",
        "cross_project",
        "inter-project",
        "inter_project",
        "contract-change",
        "rest-contract-change",
        "shared-library-change",
    }
)

GIT_RELATED_CONSTRAINT_TOKENS = frozenset({"git-diff", "git-review", "branch-scope", "commit-range"})
CONTEXT_MANAGEMENT_SKILLS = frozenset({"workspace-analysis", "project-discovery", "context-reconciliation"})
META_SKILLS = frozenset({"skill-audit", "skill-authoring", "skill-selection"})

# Canonical deterministic composition rule:
# Real .harness/skills/registry.yaml only declares `references_skills` without
# distinguishing mandatory dependencies from documentary/optional references.
# Conservatively, ONLY `context-selection` (declared as context.selection_skill
# in config.yaml and auxiliary in skill-selection/SKILL.md) is treated as a
# mandatory transitive dependency when referenced by a skill; all other entries
# in `references_skills` are preserved as documentary references unless an
# explicit mandatory_dependencies map is provided by the caller (e.g. tests).
DEFAULT_MANDATORY_AUXILIARY_SKILLS = frozenset({"context-selection"})


class CoordinationError(ContractError):
    """Raised when canonical resolution, context assembly, or policy checks fail closed."""


@dataclass
class WorkspaceSnapshot:
    """In-memory snapshot of canonical Harness files and their exact SHA-256 digests."""

    workspace_root: Path
    workspace_data: Dict[str, Any]
    config_data: Dict[str, Any]
    context_index_data: Dict[str, Any]
    registry_data: Dict[str, Any]
    file_digests: Dict[str, str] = field(default_factory=dict)

    def record_file(self, rel_path: str, digest: str) -> None:
        self.file_digests[rel_path] = digest

    def read_file_bytes_and_hash(self, rel_path: str, *, allow_missing: bool = False) -> Optional[Tuple[bytes, str]]:
        """Read a confined workspace file once, hash its bytes, and record in snapshot."""
        resolved = resolve_confined_path(self.workspace_root, rel_path, allow_missing=allow_missing)
        if not resolved.exists():
            return None
        try:
            st = resolved.stat()
        except OSError as exc:
            raise CoordinationError("FILE_UNREADABLE", "validation") from exc
        if st.st_size > MAX_INPUT_BYTES:
            raise StrictParseError("INPUT_SIZE_EXCEEDED", "validation")
        try:
            raw = resolved.read_bytes()
        except OSError as exc:
            raise CoordinationError("FILE_UNREADABLE", "validation") from exc
        digest = sha256_bytes(raw)
        self.record_file(rel_path, digest)
        return raw, digest

    def read_yaml_and_hash(self, rel_path: str, *, allow_missing: bool = False) -> Optional[Tuple[Any, str]]:
        result = self.read_file_bytes_and_hash(rel_path, allow_missing=allow_missing)
        if result is None:
            return None
        raw, digest = result
        parsed = parse_yaml_strict(raw, max_bytes=MAX_INPUT_BYTES)
        return parsed, digest


@dataclass
class ResolvedProjectIdentity:
    """Canonical project identity resolved from workspace.yaml and context/index.yaml."""

    project_id: str
    name: str
    domain: str
    language: str
    project_type: str
    repo_rel_path: str
    domain_instructions_path: str
    profile_rel_path: str
    project_agents_rel_path: str
    context_quality_states: Dict[str, Any]
    direct_dependencies: List[str]
    direct_consumers: List[str]
    warnings: List[Dict[str, str]] = field(default_factory=list)


def discover_workspace_root(start_dir: Optional[Path] = None) -> Path:
    """
    Reliably locate the INF Harness workspace root from this module's canonical
    location (.harness/tools/agent-runtime/coordinator.py -> parents[3]).
    Validates presence of workspace.yaml and .harness/config.yaml.
    """
    candidate = (start_dir or Path(__file__).resolve().parents[3]).resolve()
    ws_file = resolve_confined_path(candidate, WORKSPACE_MANIFEST_PATH, allow_missing=False)
    cfg_file = resolve_confined_path(candidate, HARNESS_CONFIG_PATH, allow_missing=False)
    if not ws_file.is_file() or not cfg_file.is_file():
        raise CoordinationError("WORKSPACE_ROOT_INVALID", "validation")
    return candidate


def load_workspace_snapshot(workspace_root: Path) -> WorkspaceSnapshot:
    """Load the four canonical Harness YAML sources into a consistent in-memory snapshot."""
    root = workspace_root.resolve()
    digests: Dict[str, str] = {}

    def _load_required_yaml(rel_path: str, missing_code: str) -> Dict[str, Any]:
        try:
            resolved = resolve_confined_path(root, rel_path, allow_missing=False)
        except PathSecurityError as exc:
            if exc.code == "CONFINED_TARGET_NOT_FOUND":
                raise CoordinationError(missing_code, "validation") from exc
            raise
        try:
            st = resolved.stat()
            if st.st_size > MAX_INPUT_BYTES:
                raise StrictParseError("INPUT_SIZE_EXCEEDED", "validation")
            raw = resolved.read_bytes()
        except StrictParseError:
            raise
        except OSError as exc:
            raise CoordinationError(missing_code, "validation") from exc
        digests[rel_path] = sha256_bytes(raw)
        parsed = parse_yaml_strict(raw, max_bytes=MAX_INPUT_BYTES)
        if not isinstance(parsed, dict):
            raise CoordinationError("CANONICAL_SOURCE_NOT_MAPPING", "validation")
        return parsed

    workspace_data = _load_required_yaml(WORKSPACE_MANIFEST_PATH, "WORKSPACE_MANIFEST_MISSING")
    config_data = _load_required_yaml(HARNESS_CONFIG_PATH, "HARNESS_CONFIG_MISSING")
    context_index_data = _load_required_yaml(CONTEXT_INDEX_PATH, "CONTEXT_INDEX_MISSING")
    registry_data = _load_required_yaml(SKILL_REGISTRY_PATH, "SKILL_REGISTRY_MISSING")

    if workspace_data.get("schema_version") != 1:
        raise CoordinationError("UNSUPPORTED_WORKSPACE_SCHEMA_VERSION", "validation")
    if config_data.get("schema_version") != 1:
        raise CoordinationError("UNSUPPORTED_CONFIG_SCHEMA_VERSION", "validation")
    if context_index_data.get("schema_version") != 1:
        raise CoordinationError("UNSUPPORTED_CONTEXT_INDEX_SCHEMA_VERSION", "validation")
    if registry_data.get("schema_version") != 1:
        raise CoordinationError("UNSUPPORTED_REGISTRY_SCHEMA_VERSION", "validation")

    return WorkspaceSnapshot(
        workspace_root=root,
        workspace_data=workspace_data,
        config_data=config_data,
        context_index_data=context_index_data,
        registry_data=registry_data,
        file_digests=digests,
    )


def reconcile_snapshot_digests(
    workspace_root: Path,
    source_digests: Sequence[Mapping[str, str]],
) -> List[str]:
    """
    Re-hash every material source file on disk and compare in constant time with
    the snapshot digests captured during planning. Returns a list of drifted or
    missing relative paths.

    Security boundary note: this detects post-snapshot drift deterministically
    at decision time; it does NOT claim OS-level TOCTOU protection or sandboxing.
    """
    drifted: List[str] = []
    root = workspace_root.resolve()
    for item in source_digests:
        rel_path = item.get("path", "")
        expected = item.get("sha256", "")
        if not validate_relative_path(rel_path) or not expected:
            drifted.append(rel_path or "<invalid>")
            continue
        try:
            resolved = resolve_confined_path(root, rel_path, allow_missing=False)
            st = resolved.stat()
            if st.st_size > MAX_INPUT_BYTES:
                drifted.append(rel_path)
                continue
            current = sha256_bytes(resolved.read_bytes())
        except (ContractError, OSError):
            drifted.append(rel_path)
            continue
        if not hmac.compare_digest(current, expected):
            drifted.append(rel_path)
    return drifted


def _join_rel_path(base: str, sub: str) -> str:
    base_clean = base.strip("/")
    sub_clean = sub.strip("/")
    if not base_clean or base_clean == ".":
        return sub_clean
    if not sub_clean:
        return base_clean
    return f"{base_clean}/{sub_clean}"


def resolve_project_identity(
    snapshot: WorkspaceSnapshot,
    project_id: str,
) -> ResolvedProjectIdentity:
    """
    Resolve canonical project identity strictly from workspace.yaml and
    .harness/context/index.yaml (with cross-check against PROFILE.yaml if present).
    Rejects unknown IDs, duplicate definitions, domain/path/language mismatches,
    and malformed catalogs.
    """
    domains_map = snapshot.workspace_data.get("domains")
    if not isinstance(domains_map, dict) or not domains_map:
        raise CoordinationError("MALFORMED_WORKSPACE_CATALOG", "validation")

    projects_by_id: Dict[str, Tuple[str, str, Dict[str, Any]]] = {}
    consumers_by_id: Dict[str, List[str]] = {}

    for dom_id, dom_obj in domains_map.items():
        if not isinstance(dom_id, str) or not isinstance(dom_obj, dict):
            raise CoordinationError("MALFORMED_WORKSPACE_CATALOG", "validation")
        dom_path = dom_obj.get("path")
        proj_list = dom_obj.get("projects")
        if not isinstance(dom_path, str) or not validate_relative_path(dom_path):
            raise CoordinationError("MALFORMED_WORKSPACE_CATALOG", "validation")
        if not isinstance(proj_list, list):
            raise CoordinationError("MALFORMED_WORKSPACE_CATALOG", "validation")
        for proj in proj_list:
            if not isinstance(proj, dict):
                raise CoordinationError("MALFORMED_WORKSPACE_CATALOG", "validation")
            pid = proj.get("id")
            ppath = proj.get("path")
            plang = proj.get("language")
            if not isinstance(pid, str) or not isinstance(ppath, str) or not isinstance(plang, str):
                raise CoordinationError("MALFORMED_WORKSPACE_CATALOG", "validation")
            if not validate_relative_path(ppath):
                raise CoordinationError("UNSAFE_PROJECT_PATH_IN_CATALOG", "policy")
            if pid in projects_by_id:
                raise CoordinationError("DUPLICATE_PROJECT_ID", "validation")
            projects_by_id[pid] = (dom_id, dom_path, proj)
            consumers_by_id.setdefault(pid, [])

    # Build reverse direct-consumer map from workspace.yaml only (no graph.json read)
    for pid, (_, _, proj) in projects_by_id.items():
        deps = proj.get("dependencies", [])
        if not isinstance(deps, list):
            raise CoordinationError("MALFORMED_WORKSPACE_CATALOG", "validation")
        for dep in deps:
            if isinstance(dep, dict) and isinstance(dep.get("project"), str):
                target = dep["project"]
                if target in consumers_by_id and pid not in consumers_by_id[target]:
                    consumers_by_id[target].append(pid)

    if project_id not in projects_by_id:
        raise CoordinationError("UNKNOWN_PROJECT_ID", "validation")

    dom_id, dom_path, proj_entry = projects_by_id[project_id]
    repo_rel_path = _join_rel_path(dom_path, str(proj_entry["path"]))
    if not validate_relative_path(repo_rel_path):
        raise CoordinationError("UNSAFE_PROJECT_PATH_IN_CATALOG", "policy")

    ws_language = str(proj_entry["language"])
    if ws_language not in {"java", "dart", "python", "unknown"}:
        raise CoordinationError("UNSUPPORTED_PROJECT_LANGUAGE", "validation")

    direct_deps = sorted(
        {
            str(d["project"])
            for d in proj_entry.get("dependencies", [])
            if isinstance(d, dict) and isinstance(d.get("project"), str)
        }
    )
    direct_consumers = sorted(consumers_by_id.get(project_id, []))

    # Cross-check with .harness/context/index.yaml
    idx_domains = snapshot.context_index_data.get("domains")
    idx_projects_block = snapshot.context_index_data.get("projects")
    path_conv = snapshot.context_index_data.get("path_conventions", {})
    context_root = str(path_conv.get("context_root", ".harness/context"))
    if not validate_relative_path(context_root):
        raise CoordinationError("UNSAFE_CONTEXT_ROOT", "policy")

    if not isinstance(idx_domains, dict) or dom_id not in idx_domains:
        raise CoordinationError("DOMAIN_MISSING_IN_CONTEXT_INDEX", "validation")
    dom_idx_entry = idx_domains[dom_id]
    if not isinstance(dom_idx_entry, dict):
        raise CoordinationError("MALFORMED_CONTEXT_INDEX", "validation")
    dom_instr = dom_idx_entry.get("instructions")
    if not isinstance(dom_instr, dict) or not isinstance(dom_instr.get("path"), str):
        raise CoordinationError("MALFORMED_CONTEXT_INDEX", "validation")
    domain_instructions_path = str(dom_instr["path"])
    if not validate_relative_path(domain_instructions_path):
        raise CoordinationError("UNSAFE_DOMAIN_INSTRUCTIONS_PATH", "policy")

    if not isinstance(idx_projects_block, dict) or not isinstance(idx_projects_block.get("entries"), list):
        raise CoordinationError("MALFORMED_CONTEXT_INDEX", "validation")

    matching_entries: List[Dict[str, Any]] = []
    seen_idx_ids: Set[str] = set()
    for entry in idx_projects_block["entries"]:
        if not isinstance(entry, dict) or not isinstance(entry.get("id"), str):
            raise CoordinationError("MALFORMED_CONTEXT_INDEX", "validation")
        eid = entry["id"]
        if eid in seen_idx_ids:
            raise CoordinationError("DUPLICATE_CONTEXT_INDEX_ENTRY", "validation")
        seen_idx_ids.add(eid)
        if eid == project_id:
            matching_entries.append(entry)

    if not matching_entries:
        raise CoordinationError("PROJECT_MISSING_IN_CONTEXT_INDEX", "validation")
    idx_entry = matching_entries[0]

    if idx_entry.get("domain") != dom_id:
        raise CoordinationError("PROJECT_DOMAIN_MISMATCH", "integrity")

    idx_repo_obj = idx_entry.get("repository_path")
    if isinstance(idx_repo_obj, dict) and isinstance(idx_repo_obj.get("path"), str):
        if idx_repo_obj["path"] != repo_rel_path:
            raise CoordinationError("PROJECT_PATH_MISMATCH", "integrity")

    # Validate the four context quality states from index.yaml
    disc_state = str(idx_entry.get("discovery_state", ""))
    rev_state = str(idx_entry.get("human_review_state", ""))
    sch_state = str(idx_entry.get("schema_validation_state", ""))
    fresh_state = str(idx_entry.get("freshness_state", ""))

    if (
        disc_state not in VALID_DISCOVERY_STATES
        or rev_state not in VALID_HUMAN_REVIEW_STATES
        or sch_state not in VALID_SCHEMA_VALIDATION_STATES
        or fresh_state not in VALID_FRESHNESS_STATES
    ):
        raise CoordinationError("INVALID_CONTEXT_QUALITY_STATE", "validation")

    warnings: List[Dict[str, str]] = []
    if disc_state != "completed":
        warnings.append(sanitize_error("CONTEXT_DISCOVERY_INCOMPLETE", "policy"))
    if rev_state != "approved":
        warnings.append(sanitize_error("CONTEXT_NOT_APPROVED", "policy"))
    if sch_state != "passed":
        warnings.append(sanitize_error("CONTEXT_SCHEMA_UNVALIDATED", "policy"))
    if fresh_state != "current":
        warnings.append(sanitize_error("CONTEXT_NOT_CURRENT", "policy"))

    is_ready = (
        disc_state == "completed"
        and rev_state == "approved"
        and sch_state == "passed"
        and fresh_state == "current"
    )
    quality_states: Dict[str, Any] = {
        "discovery_state": disc_state,
        "human_review_state": rev_state,
        "schema_validation_state": sch_state,
        "freshness_state": fresh_state,
        "is_ready": is_ready,
    }

    profile_sub = idx_entry.get("profile")
    docs_map = idx_entry.get("documents", {})
    agents_sub = docs_map.get("agents") if isinstance(docs_map, dict) else None
    if not isinstance(profile_sub, str) or not isinstance(agents_sub, str):
        raise CoordinationError("MALFORMED_CONTEXT_INDEX", "validation")

    profile_rel_path = _join_rel_path(context_root, profile_sub)
    project_agents_rel_path = _join_rel_path(context_root, agents_sub)
    if not validate_relative_path(profile_rel_path) or not validate_relative_path(project_agents_rel_path):
        raise CoordinationError("UNSAFE_PROJECT_CONTEXT_PATH", "policy")

    # Cross-check PROFILE.yaml if present
    profile_loaded = snapshot.read_yaml_and_hash(profile_rel_path, allow_missing=True)
    if profile_loaded is not None:
        profile_obj, _ = profile_loaded
        if not isinstance(profile_obj, dict):
            raise CoordinationError("MALFORMED_PROJECT_PROFILE", "validation")
        prof_proj = profile_obj.get("project")
        if isinstance(prof_proj, dict):
            if prof_proj.get("id") is not None and prof_proj.get("id") != project_id:
                raise CoordinationError("PROFILE_IDENTITY_MISMATCH", "integrity")
            if prof_proj.get("domain") is not None and prof_proj.get("domain") != dom_id:
                raise CoordinationError("PROFILE_DOMAIN_MISMATCH", "integrity")
        prof_lang = profile_obj.get("language")
        if isinstance(prof_lang, dict) and isinstance(prof_lang.get("primary"), str):
            if prof_lang["primary"].lower() != ws_language.lower():
                raise CoordinationError("PROFILE_LANGUAGE_MISMATCH", "integrity")

    return ResolvedProjectIdentity(
        project_id=project_id,
        name=str(proj_entry.get("name", project_id)),
        domain=dom_id,
        language=ws_language,
        project_type=str(proj_entry.get("type", "unknown")),
        repo_rel_path=repo_rel_path,
        domain_instructions_path=domain_instructions_path,
        profile_rel_path=profile_rel_path,
        project_agents_rel_path=project_agents_rel_path,
        context_quality_states=quality_states,
        direct_dependencies=direct_deps,
        direct_consumers=direct_consumers,
        warnings=warnings,
    )


def _determine_dependency_check(
    task_request: Mapping[str, Any],
    identity: ResolvedProjectIdentity,
) -> Tuple[bool, List[Dict[str, str]]]:
    """
    Determine whether Dependency Intelligence planning is required.
    Never allows explicit False to bypass declared cross-project policy scope.
    """
    warnings: List[Dict[str, str]] = []
    explicit_flag = task_request.get("requires_dependency_check")
    candidates = set(task_request.get("candidate_skills", []))
    constraints_lower = {str(c).strip().lower() for c in task_request.get("constraints", [])}

    policy_requires = (
        "impact-analysis" in candidates
        or bool(constraints_lower & CROSS_PROJECT_CONSTRAINT_TOKENS)
    )

    if explicit_flag is True:
        return True, warnings
    if policy_requires:
        if explicit_flag is False:
            warnings.append(sanitize_error("DEPENDENCY_CHECK_REQUIRED_BY_POLICY", "policy"))
        return True, warnings
    return False, warnings


def build_task_context(
    snapshot: WorkspaceSnapshot,
    task_request: Mapping[str, Any],
    identity: ResolvedProjectIdentity,
    *,
    effective_requires_dependency_check: bool,
    schemas_dir: Path = SCHEMAS_DIR,
) -> Tuple[Dict[str, Any], List[Dict[str, str]]]:
    """
    Assemble minimal progressive TaskContext in deterministic order:
    global -> domain -> project -> rules/on_demand.
    Deduplicates references while preserving semantic order and never loads
    corporate source code, manifests, or dependency inventories.
    """
    refs: List[Dict[str, Any]] = []
    seen_paths: Set[str] = set()
    warnings: List[Dict[str, str]] = list(identity.warnings)

    def _add_ref(
        rel_path: str,
        kind: str,
        layer: str,
        *,
        required: bool = True,
        status: str = "confirmed",
    ) -> None:
        if rel_path in seen_paths:
            return
        if rel_path in snapshot.file_digests:
            digest = snapshot.file_digests[rel_path]
        else:
            loaded = snapshot.read_file_bytes_and_hash(rel_path, allow_missing=not required)
            if loaded is None:
                return
            _, digest = loaded
        seen_paths.add(rel_path)
        refs.append(
            {
                "path": rel_path,
                "kind": kind,
                "sha256": digest,
                "layer": layer,
                "status": status,
            }
        )

    # 1. Global minimum layer
    _add_ref(GLOBAL_AGENTS_PATH, "global_instructions", "global", required=True)
    _add_ref(WORKSPACE_MANIFEST_PATH, "workspace_manifest", "global", required=True)
    _add_ref(HARNESS_CONFIG_PATH, "harness_config", "global", required=True)
    _add_ref(CONTEXT_INDEX_PATH, "context_index", "global", required=True)
    _add_ref(SECURITY_RULE_PATH, "rule", "rule", required=True)

    # 2. Domain layer
    _add_ref(identity.domain_instructions_path, "domain_instructions", "domain", required=True)

    # 3. Project layer (Context Repository)
    proj_status = "confirmed" if identity.context_quality_states["is_ready"] else (
        "stale" if identity.context_quality_states["freshness_state"] == "stale" else "pending-verification"
    )
    _add_ref(identity.profile_rel_path, "project_profile", "project", required=True, status=proj_status)
    _add_ref(identity.project_agents_rel_path, "project_instructions", "project", required=False, status=proj_status)

    # 4. Skill registry (canonical source for eligibility)
    _add_ref(SKILL_REGISTRY_PATH, "skill_registry", "global", required=True)

    # 5. Selective on-demand rules & docs (never indiscriminate)
    candidates = set(task_request.get("candidate_skills", []))
    constraints_lower = {str(c).strip().lower() for c in task_request.get("constraints", [])}

    if effective_requires_dependency_check:
        _add_ref(CROSS_PROJECT_RULE_PATH, "rule", "rule", required=False)
        _add_ref(DEPENDENCY_USAGE_CONTRACT_PATH, "documentation", "on_demand", required=False)
        _add_ref(DEPENDENCIES_DOC_PATH, "documentation", "on_demand", required=False)

    if task_request["requested_mode"] == "controlled_write" or (constraints_lower & GIT_RELATED_CONSTRAINT_TOKENS):
        _add_ref(GIT_RULE_PATH, "rule", "rule", required=False)

    if not identity.context_quality_states["is_ready"] or (candidates & CONTEXT_MANAGEMENT_SKILLS):
        _add_ref(CONTEXT_QUALITY_RULE_PATH, "rule", "rule", required=False)

    if candidates & META_SKILLS:
        _add_ref(SKILL_QUALITY_RULE_PATH, "rule", "rule", required=False)

    related_projects = sorted(set(identity.direct_dependencies) | set(identity.direct_consumers))
    dep_status = "required_pending" if effective_requires_dependency_check else "not_required"

    task_context: Dict[str, Any] = {
        "schema_version": 1,
        "task_id": str(task_request["task_id"]),
        "project_id": identity.project_id,
        "domain": identity.domain,
        "language": identity.language,
        "objective": str(task_request["objective"]),
        "requested_mode": str(task_request["requested_mode"]),
        "context_references": refs,
        "requires_dependency_check": effective_requires_dependency_check,
        "constraints": list(task_request.get("constraints", [])),
        "candidate_skills": list(task_request.get("candidate_skills", [])),
        "context_quality_states": dict(identity.context_quality_states),
        "dependency_check_status": dep_status,
    }
    if effective_requires_dependency_check and related_projects:
        task_context["related_projects"] = related_projects

    ctx_errors = validate_task_context(task_context, schemas_dir=schemas_dir)
    if ctx_errors:
        raise CoordinationError(ctx_errors[0]["code"], ctx_errors[0]["category"])

    return task_context, warnings


def _load_registry_index(snapshot: WorkspaceSnapshot) -> Dict[str, Dict[str, Any]]:
    skills_list = snapshot.registry_data.get("skills")
    if not isinstance(skills_list, list):
        raise CoordinationError("MALFORMED_SKILL_REGISTRY", "validation")

    index: Dict[str, Dict[str, Any]] = {}
    for entry in skills_list:
        if not isinstance(entry, dict) or not isinstance(entry.get("id"), str):
            raise CoordinationError("MALFORMED_SKILL_REGISTRY", "validation")
        sid = entry["id"]
        if sid in index:
            raise CoordinationError("DUPLICATE_SKILL_ID", "validation")
        index[sid] = entry
    return index


def _detect_reference_cycle(
    start_skill: str,
    registry_index: Mapping[str, Dict[str, Any]],
    mandatory_overrides: Optional[Mapping[str, Sequence[str]]] = None,
) -> Optional[List[str]]:
    """Detect any cycle reachable from start_skill via references_skills or mandatory_overrides."""
    visiting: List[str] = []
    visited: Set[str] = set()

    def _dfs(node: str) -> Optional[List[str]]:
        if node in visiting:
            return visiting[visiting.index(node):] + [node]
        if node in visited:
            return None
        entry = registry_index.get(node)
        if entry is None:
            return None
        visiting.append(node)
        refs: List[str] = []
        raw_refs = entry.get("references_skills", [])
        if isinstance(raw_refs, list):
            refs.extend(str(r) for r in raw_refs if isinstance(r, str))
        if mandatory_overrides and node in mandatory_overrides:
            for r in mandatory_overrides[node]:
                if r not in refs:
                    refs.append(r)
        for nxt in refs:
            cyc = _dfs(nxt)
            if cyc is not None:
                return cyc
        visiting.pop()
        visited.add(node)
        return None

    return _dfs(start_skill)


def _evaluate_single_skill_base(
    snapshot: WorkspaceSnapshot,
    skill_id: str,
    registry_index: Mapping[str, Dict[str, Any]],
    *,
    project_language: str,
    requested_mode: str,
) -> Tuple[Dict[str, Any], List[Dict[str, str]], Optional[str]]:
    """
    Evaluate cumulative eligibility for a single skill against registry metadata
    and artifact existence (without interpreting SKILL.md body).
    Returns (decision_dict, warnings, skill_md_path_or_None).
    """
    warnings: List[Dict[str, str]] = []
    entry = registry_index.get(skill_id)
    if entry is None:
        return (
            {
                "skill_id": skill_id,
                "eligible": False,
                "reason_code": "SKILL_NOT_FOUND",
                "declared_mode": "read_only",
                "registry_status": "unknown",
                "security_review_state": "unknown",
                "language_compatible": False,
                "requires_supervision": False,
                "planning_eligible": False,
                "operational_eligible": False,
                "selection_role": "blocked_required",
                "dependencies_considered": [],
                "documentary_references": [],
            },
            warnings,
            None,
        )

    status = str(entry.get("status", "unknown"))
    sec_state = str(entry.get("security_review_state", "unknown"))
    exec_mode = str(entry.get("execution_mode", "unknown"))
    langs = entry.get("languages", [])
    skill_path = entry.get("path")

    declared_mode = SKILL_MODE_TO_REQUESTED_MODE.get(exec_mode, "read_only")
    lang_compat = isinstance(langs, list) and ("any" in langs or project_language in langs)
    requires_supervision = status == "experimental" or exec_mode == "controlled-write"

    decision: Dict[str, Any] = {
        "skill_id": skill_id,
        "eligible": False,
        "reason_code": "ELIGIBLE",
        "declared_mode": declared_mode,
        "registry_status": status if status in VALID_SKILL_STATUSES else "unknown",
        "security_review_state": sec_state if sec_state in VALID_SECURITY_REVIEW_STATES else "unknown",
        "language_compatible": lang_compat,
        "requires_supervision": requires_supervision,
        "planning_eligible": False,
        "operational_eligible": False,
        "selection_role": "candidate",
        "dependencies_considered": [],
        "documentary_references": [],
    }

    # Verify SKILL.md canonical confined path & presence (never interpret body)
    if not isinstance(skill_path, str) or not validate_relative_path(skill_path):
        decision["reason_code"] = "UNSAFE_SKILL_PATH"
        return decision, warnings, None
    try:
        loaded = snapshot.read_file_bytes_and_hash(skill_path, allow_missing=False)
    except PathSecurityError as exc:
        decision["reason_code"] = (
            "SKILL_ARTIFACT_MISSING" if exc.code == "CONFINED_TARGET_NOT_FOUND" else exc.code
        )
        return decision, warnings, None
    if loaded is None:
        decision["reason_code"] = "SKILL_ARTIFACT_MISSING"
        return decision, warnings, None

    # Validate enums fail-closed
    if sec_state not in VALID_SECURITY_REVIEW_STATES:
        decision["reason_code"] = "UNKNOWN_SECURITY_REVIEW_STATE"
        return decision, warnings, skill_path
    if status not in VALID_SKILL_STATUSES:
        decision["reason_code"] = "UNKNOWN_SKILL_STATUS"
        return decision, warnings, skill_path
    if exec_mode not in VALID_SKILL_EXECUTION_MODES:
        decision["reason_code"] = "UNKNOWN_EXECUTION_MODE"
        return decision, warnings, skill_path

    # Security review ALWAYS prevails over lifecycle status
    if sec_state != "approved":
        code_map = {
            "pending": "SECURITY_REVIEW_PENDING",
            "in-review": "SECURITY_REVIEW_IN_REVIEW",
            "rejected": "SECURITY_REVIEW_REJECTED",
            "needs-revalidation": "SECURITY_REVIEW_NEEDS_REVALIDATION",
        }
        decision["reason_code"] = code_map.get(sec_state, "SECURITY_REVIEW_NOT_APPROVED")
        return decision, warnings, skill_path

    # Lifecycle status blocks
    if status == "draft":
        decision["reason_code"] = "SKILL_STATUS_DRAFT"
        return decision, warnings, skill_path
    if status == "deprecated":
        decision["reason_code"] = "SKILL_STATUS_DEPRECATED"
        return decision, warnings, skill_path

    # Language compatibility
    if not lang_compat:
        decision["reason_code"] = "LANGUAGE_INCOMPATIBLE"
        return decision, warnings, skill_path

    if status == "experimental":
        warnings.append(sanitize_error("EXPERIMENTAL_SKILL_REQUIRES_SUPERVISION", "policy"))

    # Execution mode compatibility (separate planning eligibility from operational eligibility)
    if exec_mode == "controlled-write":
        decision["planning_eligible"] = True
        decision["operational_eligible"] = False
        if requested_mode == "plan_only":
            decision["eligible"] = True
            decision["reason_code"] = "ELIGIBLE_FOR_PLANNING_ONLY"
            warnings.append(sanitize_error("CONTROLLED_WRITE_SKILL_PLANNING_ONLY", "mode_restriction"))
        elif requested_mode == "controlled_write":
            decision["eligible"] = True
            decision["reason_code"] = "ELIGIBLE_FOR_PROPOSAL_PLANNING_ONLY"
            warnings.append(sanitize_error("CONTROLLED_WRITE_SKILL_NOT_EXECUTABLE", "mode_restriction"))
        else:
            decision["eligible"] = False
            decision["reason_code"] = "EXECUTION_MODE_INCOMPATIBLE"
        return decision, warnings, skill_path

    # read-only / planning / validation skills
    decision["planning_eligible"] = True
    decision["operational_eligible"] = True
    decision["eligible"] = True
    decision["reason_code"] = (
        "ELIGIBLE_EXPERIMENTAL_SUPERVISED" if status == "experimental" else "ELIGIBLE_ACTIVE"
    )
    return decision, warnings, skill_path


def evaluate_skills_and_compose(
    snapshot: WorkspaceSnapshot,
    candidate_skills: Sequence[str],
    *,
    project_language: str,
    requested_mode: str,
    mandatory_dependencies: Optional[Mapping[str, Sequence[str]]] = None,
) -> Dict[str, Any]:
    """
    Evaluate candidate skills and compose mandatory transitive dependencies
    deterministically from .harness/skills/registry.yaml.

    Returns dict with:
    - selected_skills: List[str] (dependencies before dependents, deduplicated)
    - eligibility_decisions: List[Dict[str, Any]]
    - skill_source_paths: List[str]
    - warnings: List[Dict[str, str]]
    - blocking_reasons: List[str]
    - selection_guidance_required: bool
    """
    registry_index = _load_registry_index(snapshot)
    warnings: List[Dict[str, str]] = []
    blocking_reasons: List[str] = []

    if not candidate_skills:
        return {
            "selected_skills": [],
            "eligibility_decisions": [],
            "skill_source_paths": [],
            "warnings": [sanitize_error("NO_CANDIDATE_SKILLS_SPECIFIED", "validation")],
            "blocking_reasons": [],
            "selection_guidance_required": True,
        }

    decisions_by_id: Dict[str, Dict[str, Any]] = {}
    skill_paths_by_id: Dict[str, str] = {}
    selected_order: List[str] = []
    evaluation_order: List[str] = []

    def _classify_references(sid: str) -> Tuple[List[str], List[str]]:
        entry = registry_index.get(sid, {})
        raw_refs = entry.get("references_skills", [])
        if not isinstance(raw_refs, list):
            raise CoordinationError("MALFORMED_SKILL_REGISTRY", "validation")
        ref_list = [str(r) for r in raw_refs if isinstance(r, str)]

        explicit_mandatory = set(mandatory_dependencies.get(sid, [])) if mandatory_dependencies else set()
        mandatory: List[str] = []
        documentary: List[str] = []

        for ref in ref_list:
            if ref in explicit_mandatory or ref in DEFAULT_MANDATORY_AUXILIARY_SKILLS:
                if ref not in mandatory:
                    mandatory.append(ref)
            else:
                if ref not in documentary:
                    documentary.append(ref)
        for ref in (mandatory_dependencies.get(sid, []) if mandatory_dependencies else []):
            if ref not in mandatory:
                mandatory.append(ref)
        return mandatory, documentary

    def _resolve_skill(sid: str, *, is_dependency: bool) -> bool:
        if sid in decisions_by_id:
            return bool(decisions_by_id[sid]["eligible"])

        if is_dependency and sid == "skill-selection":
            # Prevent recursive self-selection of skill-selection
            decisions_by_id[sid] = {
                "skill_id": sid,
                "eligible": False,
                "reason_code": "RECURSIVE_SKILL_SELECTION_FORBIDDEN",
                "declared_mode": "read_only",
                "registry_status": "experimental",
                "security_review_state": "approved",
                "language_compatible": True,
                "requires_supervision": True,
                "planning_eligible": False,
                "operational_eligible": False,
                "selection_role": "blocked_required",
                "dependencies_considered": [],
                "documentary_references": [],
            }
            evaluation_order.append(sid)
            return False

        # Cycle check across references_skills / mandatory_dependencies (fail-closed)
        cycle = _detect_reference_cycle(sid, registry_index, mandatory_dependencies)
        decision, skill_warns, skill_path = _evaluate_single_skill_base(
            snapshot,
            sid,
            registry_index,
            project_language=project_language,
            requested_mode=requested_mode,
        )
        warnings.extend(skill_warns)
        if skill_path is not None:
            skill_paths_by_id[sid] = skill_path

        if cycle is not None:
            decision["eligible"] = False
            decision["planning_eligible"] = False
            decision["operational_eligible"] = False
            decision["reason_code"] = "SKILL_DEPENDENCY_CYCLE"
            decision["selection_role"] = "blocked_required"
            decisions_by_id[sid] = decision
            evaluation_order.append(sid)
            blocking_reasons.append("SKILL_DEPENDENCY_CYCLE")
            return False

        mandatory_deps, doc_refs = _classify_references(sid)
        decision["dependencies_considered"] = list(mandatory_deps)
        decision["documentary_references"] = list(doc_refs)

        # Verify referential integrity of documentary references (must exist in registry)
        for dref in doc_refs:
            if dref not in registry_index:
                decision["eligible"] = False
                decision["planning_eligible"] = False
                decision["operational_eligible"] = False
                decision["reason_code"] = "REFERENCED_SKILL_MISSING"
                decision["selection_role"] = "blocked_required"
                decisions_by_id[sid] = decision
                evaluation_order.append(sid)
                blocking_reasons.append("REFERENCED_SKILL_MISSING")
                return False

        # Base check failed -> record blocked decision without selecting
        if not decision["eligible"]:
            decision["selection_role"] = "blocked_required"
            decisions_by_id[sid] = decision
            evaluation_order.append(sid)
            blocking_reasons.append(decision["reason_code"])
            return False

        # Record placeholder to guard against re-entry, then resolve mandatory deps first
        decisions_by_id[sid] = decision
        for dep_id in mandatory_deps:
            if dep_id not in registry_index:
                decision["eligible"] = False
                decision["planning_eligible"] = False
                decision["operational_eligible"] = False
                decision["reason_code"] = "REQUIRED_DEPENDENCY_MISSING"
                decision["selection_role"] = "blocked_required"
                evaluation_order.append(sid)
                blocking_reasons.append("REQUIRED_DEPENDENCY_MISSING")
                return False
            dep_ok = _resolve_skill(dep_id, is_dependency=True)
            if not dep_ok:
                decision["eligible"] = False
                decision["planning_eligible"] = False
                decision["operational_eligible"] = False
                decision["reason_code"] = "REQUIRED_DEPENDENCY_INELIGIBLE"
                decision["selection_role"] = "blocked_required"
                evaluation_order.append(sid)
                blocking_reasons.append("REQUIRED_DEPENDENCY_INELIGIBLE")
                return False

        decision["selection_role"] = "selected_dependency" if is_dependency else "selected_primary"
        evaluation_order.append(sid)
        if sid not in selected_order:
            selected_order.append(sid)
        return True

    for cid in candidate_skills:
        _resolve_skill(str(cid), is_dependency=False)

    # Deduplicate warnings preserving order
    dedup_warnings: List[Dict[str, str]] = []
    seen_warn_codes: Set[str] = set()
    for w in warnings:
        if w["code"] not in seen_warn_codes:
            seen_warn_codes.add(w["code"])
            dedup_warnings.append(w)

    ordered_decisions = [decisions_by_id[sid] for sid in evaluation_order if sid in decisions_by_id]
    selected_paths = [skill_paths_by_id[sid] for sid in selected_order if sid in skill_paths_by_id]

    return {
        "selected_skills": selected_order,
        "eligibility_decisions": ordered_decisions,
        "skill_source_paths": selected_paths,
        "warnings": dedup_warnings,
        "blocking_reasons": sorted(set(blocking_reasons)),
        "selection_guidance_required": False,
    }


def build_task_plan(
    snapshot: WorkspaceSnapshot,
    task_request: Mapping[str, Any],
    task_context: Mapping[str, Any],
    identity: ResolvedProjectIdentity,
    skill_eval: Mapping[str, Any],
    *,
    extra_tool_steps: Optional[Sequence[Mapping[str, Any]]] = None,
    deps_query_spec: Optional[Mapping[str, Any]] = None,
    schemas_dir: Path = SCHEMAS_DIR,
) -> Dict[str, Any]:
    """
    Build a deterministic, immutable TaskPlan with context_digest, context_sources,
    eligibility_decisions, declarative planned_steps, and canonical SHA-256 plan_hash.
    authorized_capabilities is ALWAYS [] (permissions belong strictly to AuthorizationDecision).
    """
    requested_mode = str(task_context["requested_mode"])
    effective_dep_check = bool(task_context["requires_dependency_check"])
    selected_skills: List[str] = list(skill_eval["selected_skills"])
    eligibility_decisions: List[Dict[str, Any]] = copy.deepcopy(list(skill_eval["eligibility_decisions"]))

    # Assemble context_sources: all context_references + selected SKILL.md files (deduplicated)
    context_sources: List[Dict[str, str]] = []
    seen_src: Set[str] = set()
    for ref in task_context["context_references"]:
        p = ref["path"]
        if p not in seen_src and "sha256" in ref:
            seen_src.add(p)
            context_sources.append({"path": p, "kind": ref["kind"], "sha256": ref["sha256"]})

    for spath in skill_eval.get("skill_source_paths", []):
        if spath not in seen_src and spath in snapshot.file_digests:
            seen_src.add(spath)
            context_sources.append(
                {"path": spath, "kind": "skill_definition", "sha256": snapshot.file_digests[spath]}
            )

    # Build deterministic declarative planned_steps
    steps: List[Dict[str, Any]] = []

    def _append_step(
        action_kind: str,
        target_ref: str,
        req_caps: List[str],
        requires_approval: bool,
        *,
        skill_id: Optional[str] = None,
        preconditions: Optional[List[str]] = None,
        arguments: Optional[Dict[str, Any]] = None,
    ) -> None:
        order = len(steps) + 1
        step: Dict[str, Any] = {
            "step_id": f"step-{order:02d}",
            "order": order,
            "action_kind": action_kind,
            "target_ref": target_ref,
            "required_capabilities": list(req_caps),
            "requires_approval": requires_approval,
        }
        if skill_id is not None:
            step["skill_id"] = skill_id
        if preconditions:
            step["preconditions"] = list(preconditions)
        if arguments:
            step["arguments"] = dict(arguments)
        steps.append(step)

    # Step 1: Canonical identity and plan integrity validation
    _append_step(
        "plan_validation",
        WORKSPACE_MANIFEST_PATH,
        ["plan_only"],
        False,
        preconditions=["CANONICAL_IDENTITY_VERIFIED", "CONTEXT_SNAPSHOT_HASHED"],
        arguments={"project_id": identity.project_id},
    )

    # Step 2: Context profile inspection (declarative)
    ctx_cap = "plan_only" if requested_mode == "plan_only" else "read_context"
    _append_step(
        "context_read",
        identity.profile_rel_path,
        [ctx_cap],
        False,
        preconditions=["PROGRESSIVE_DISCLOSURE_MINIMAL_SCOPE"],
        arguments={"project_id": identity.project_id},
    )

    # Step 3 & 4 (conditional): Dependency Intelligence planning ONLY (never executed in Prompt 34)
    if effective_dep_check:
        dep_target = (
            DEPENDENCY_USAGE_CONTRACT_PATH
            if DEPENDENCY_USAGE_CONTRACT_PATH in snapshot.file_digests
            else WORKSPACE_MANIFEST_PATH
        )
        _append_step(
            "dependency_validate",
            dep_target,
            ["deps.validate"],
            False,
            preconditions=[
                "OFFLINE_ONLY",
                "NO_AUTO_REGENERATE",
                "FAIL_OR_STALE_TRIGGERS_FALLBACK",
            ],
            arguments={
                "project_id": identity.project_id,
                "dependency_scope": "validate_before_query",
            },
        )
        q_kind = str(deps_query_spec.get("query_kind", "consumers_and_deps")) if deps_query_spec else "consumers_and_deps"
        q_args: Dict[str, Any] = {
            "project_id": identity.project_id,
            "query_kind": q_kind,
        }
        if deps_query_spec and isinstance(deps_query_spec.get("transitive"), bool):
            q_args["transitive"] = deps_query_spec["transitive"]
        _append_step(
            "dependency_query",
            dep_target,
            ["deps.query"],
            False,
            preconditions=[
                "REQUIRES_DEPS_VALIDATE_PASS_NO_STALE",
                "QUALITY_WARNINGS_LIMIT_INTERPRETATION",
                "STATIC_ONLY_NO_RUNTIME_PROOF",
            ],
            arguments=q_args,
        )

    if extra_tool_steps:
        for tstep in extra_tool_steps:
            _append_step(
                str(tstep["action_kind"]),
                str(tstep["target_ref"]),
                list(tstep["required_capabilities"]),
                bool(tstep.get("requires_approval", False)),
                preconditions=list(tstep.get("preconditions", [])),
                arguments=dict(tstep["arguments"]) if tstep.get("arguments") else None,
            )

    # Skill steps
    registry_index = _load_registry_index(snapshot)
    for sid in selected_skills:
        entry = registry_index[sid]
        spath = str(entry["path"])
        exec_mode = str(entry["execution_mode"])
        if requested_mode == "controlled_write" and exec_mode == "controlled-write":
            _append_step(
                "controlled_write_proposal",
                spath,
                ["propose_controlled_write"],
                True,
                skill_id=sid,
                preconditions=["HUMAN_APPROVAL_REQUIRED", "NO_DIRECT_WRITE_IN_V050"],
                arguments={"project_id": identity.project_id, "target_skill_id": sid},
            )
        else:
            step_cap = "plan_only" if requested_mode == "plan_only" else "read_context"
            _append_step(
                "skill_guidance",
                spath,
                [step_cap],
                False,
                skill_id=sid,
                preconditions=["SKILL_ELIGIBILITY_VERIFIED", "NO_SKILL_BODY_EXECUTION"],
                arguments={"project_id": identity.project_id, "target_skill_id": sid},
            )

    if requested_mode == "controlled_write" and not any(
        s["action_kind"] == "controlled_write_proposal" for s in steps
    ):
        _append_step(
            "controlled_write_proposal",
            identity.profile_rel_path,
            ["propose_controlled_write"],
            True,
            preconditions=["HUMAN_APPROVAL_REQUIRED", "NO_DIRECT_WRITE_IN_V050"],
            arguments={"project_id": identity.project_id},
        )

    top_required_caps = sorted({cap for s in steps for cap in s["required_capabilities"]})
    context_digest = compute_context_digest(task_context)

    plan: Dict[str, Any] = {
        "schema_version": 1,
        "task_id": str(task_context["task_id"]),
        "plan_hash": "0" * 64,
        "context_digest": context_digest,
        "project_id": identity.project_id,
        "requested_mode": requested_mode,
        "constraints": list(task_context.get("constraints", [])),
        "context_sources": context_sources,
        "selected_skills": selected_skills,
        "eligibility_decisions": eligibility_decisions,
        "authorized_capabilities": [],  # Immutable: NEVER populated inside TaskPlan
        "required_capabilities": top_required_caps,
        "planned_steps": steps,
        "dependency_check_status": str(task_context.get("dependency_check_status", "not_required")),
        "selection_guidance_required": bool(skill_eval.get("selection_guidance_required", False)),
    }
    plan["plan_hash"] = compute_plan_hash(plan)

    plan_errors = validate_task_plan(
        plan,
        task_context=task_context,
        task_request=task_request,
        schemas_dir=schemas_dir,
    )
    if plan_errors:
        raise CoordinationError(plan_errors[0]["code"], plan_errors[0]["category"])

    return plan


def _check_config_policy(config_data: Mapping[str, Any]) -> List[str]:
    """Verify required trusted policy invariants in .harness/config.yaml (fail-closed)."""
    reasons: List[str] = []
    perms = config_data.get("permissions")
    if not isinstance(perms, Mapping):
        return ["POLICY_PERMISSIONS_MISSING"]
    fs = perms.get("filesystem")
    if not isinstance(fs, Mapping) or fs.get("outside_workspace") != "denied":
        reasons.append("POLICY_OUTSIDE_WORKSPACE_NOT_DENIED")
    net = perms.get("network")
    if not isinstance(net, Mapping) or net.get("production_access") != "denied":
        reasons.append("POLICY_PRODUCTION_ACCESS_NOT_DENIED")
    return reasons


def evaluate_authorization(
    *,
    workspace_root: Path,
    config_data: Mapping[str, Any],
    task_request: Mapping[str, Any],
    task_context: Mapping[str, Any],
    task_plan: Mapping[str, Any],
    task_state: Optional[Mapping[str, Any]] = None,
    approval_decision: Optional[Mapping[str, Any]] = None,
    trust_synthetic_approval: bool = False,
    blocking_skill_reasons: Sequence[str] = (),
    schemas_dir: Path = SCHEMAS_DIR,
) -> Dict[str, Any]:
    """
    Deterministic local Authorization Gate (Prompt 34).
    Produces a standalone, validatable AuthorizationDecision WITHOUT mutating
    TaskPlan and WITHOUT enabling any operational tool executor.
    """
    source_digests = [
        {"path": src["path"], "sha256": src["sha256"]}
        for src in task_plan.get("context_sources", [])
        if isinstance(src, Mapping) and isinstance(src.get("path"), str) and isinstance(src.get("sha256"), str)
    ]
    req_caps = list(task_plan.get("required_capabilities", []))
    requested_mode = str(task_plan.get("requested_mode", task_request.get("requested_mode", "plan_only")))
    dep_status = str(task_plan.get("dependency_check_status", "not_required"))
    scope_projects = [str(task_plan.get("project_id", task_request.get("project_id", "")))]
    for rp in task_context.get("related_projects", []):
        if rp not in scope_projects:
            scope_projects.append(str(rp))

    def _make_decision(
        *,
        decision: str,
        allowed_mode: Optional[str],
        authorized_caps: List[str],
        prospective_caps: List[str],
        reason_codes: List[str],
        approval_status: str,
        pending_actions: List[Dict[str, Any]],
        plan_hash: Optional[str],
    ) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "schema_version": 1,
            "task_id": str(task_request["task_id"]),
            "project_id": str(task_request["project_id"]),
            "plan_hash": plan_hash,
            "requested_mode": requested_mode,
            "allowed_mode": allowed_mode,
            "decision": decision,
            "executor_enabled": False,
            "scope": {
                "projects": scope_projects,
                "capabilities": sorted(set(req_caps)),
                "dependency_check_status": dep_status,
            },
            "required_capabilities": sorted(set(req_caps)),
            "prospective_capabilities": sorted(set(prospective_caps)),
            "authorized_capabilities": sorted(set(authorized_caps)),
            "reason_codes": sorted(set(reason_codes)),
            "approval_status": approval_status,
            "source_digests": source_digests,
            "pending_actions": pending_actions,
        }
        return payload

    plan_hash = task_plan.get("plan_hash") if isinstance(task_plan.get("plan_hash"), str) else None

    # 1. Cross-artifact integrity checks: Request <-> Context <-> Plan <-> State
    cross_errors = validate_task_plan(
        task_plan,
        task_context=task_context,
        task_request=task_request,
        schemas_dir=schemas_dir,
    )
    if task_state is not None:
        cross_errors.extend(validate_task_state(task_state, task_plan=task_plan, schemas_dir=schemas_dir))
    if cross_errors:
        return _make_decision(
            decision="denied",
            allowed_mode=None,
            authorized_caps=[],
            prospective_caps=[],
            reason_codes=[e["code"] for e in cross_errors],
            approval_status="invalid" if approval_decision is not None else "not_required",
            pending_actions=[
                {
                    "action_code": "REPLAN_REQUIRED_AFTER_INTEGRITY_FAILURE",
                    "required_role": "human_coordinator",
                    "blocking": True,
                }
            ],
            plan_hash=plan_hash if verify_plan_hash(task_plan) else None,
        )

    # 2. Source & policy drift reconciliation against disk
    drifted = reconcile_snapshot_digests(workspace_root, source_digests)
    if drifted:
        return _make_decision(
            decision="denied",
            allowed_mode=None,
            authorized_caps=[],
            prospective_caps=[],
            reason_codes=["SOURCE_DRIFT_DETECTED"],
            approval_status="invalid" if approval_decision is not None else "not_required",
            pending_actions=[
                {
                    "action_code": "REPLAN_REQUIRED_AFTER_SOURCE_DRIFT",
                    "required_role": "human_coordinator",
                    "blocking": True,
                }
            ],
            plan_hash=plan_hash,
        )

    # 3. Trusted config policy check (fail-closed)
    policy_reasons = _check_config_policy(config_data)
    if policy_reasons:
        return _make_decision(
            decision="denied",
            allowed_mode=None,
            authorized_caps=[],
            prospective_caps=[],
            reason_codes=policy_reasons,
            approval_status="not_required",
            pending_actions=[
                {
                    "action_code": "POLICY_REMEDIATION_REQUIRED",
                    "required_role": "security_reviewer",
                    "blocking": True,
                }
            ],
            plan_hash=plan_hash,
        )

    # 4. Closed capability allowlist check (fail-closed for unknown or unimplemented)
    req_caps_set = set(req_caps)
    if req_caps_set & UNIMPLEMENTED_CAPABILITIES:
        return _make_decision(
            decision="blocked_capability",
            allowed_mode=None,
            authorized_caps=[],
            prospective_caps=[],
            reason_codes=["CAPABILITY_NOT_IMPLEMENTED"],
            approval_status="not_required",
            pending_actions=[
                {
                    "action_code": "EXTERNAL_HANDOFF_NOT_IMPLEMENTED",
                    "required_role": "external_executor",
                    "blocking": True,
                }
            ],
            plan_hash=plan_hash,
        )

    unknown_caps = req_caps_set - KNOWN_MVP_CAPABILITIES
    if unknown_caps:
        return _make_decision(
            decision="denied",
            allowed_mode=None,
            authorized_caps=[],
            prospective_caps=[],
            reason_codes=["UNKNOWN_OR_FORBIDDEN_CAPABILITY"],
            approval_status="not_required",
            pending_actions=[
                {
                    "action_code": "REMOVE_FORBIDDEN_CAPABILITY",
                    "required_role": "security_reviewer",
                    "blocking": True,
                }
            ],
            plan_hash=plan_hash,
        )

    # 5. Blocking skill eligibility failures
    if blocking_skill_reasons:
        return _make_decision(
            decision="denied",
            allowed_mode=None,
            authorized_caps=[],
            prospective_caps=[],
            reason_codes=["SKILL_ELIGIBILITY_BLOCKED", *list(blocking_skill_reasons)],
            approval_status="not_required",
            pending_actions=[
                {
                    "action_code": "RESOLVE_SKILL_ELIGIBILITY_BLOCK",
                    "required_role": "human_coordinator",
                    "blocking": True,
                }
            ],
            plan_hash=plan_hash,
        )

    # 6. Evaluate approval_decision input (never trust self-declared approvals)
    approval_status = "not_required"
    approval_block_codes: List[str] = []
    if approval_decision is not None:
        is_syn = approval_decision.get("is_synthetic")
        if is_syn is not True or not trust_synthetic_approval:
            return _make_decision(
                decision="denied",
                allowed_mode=None,
                authorized_caps=[],
                prospective_caps=[],
                reason_codes=["UNTRUSTED_SELF_DECLARED_APPROVAL"],
                approval_status="untrusted_self_declared",
                pending_actions=[
                    {
                        "action_code": "AUTHENTICATED_HUMAN_APPROVAL_CHANNEL_UNAVAILABLE",
                        "required_role": "human_coordinator",
                        "blocking": True,
                    }
                ],
                plan_hash=plan_hash,
            )

        dec_val = approval_decision.get("decision")
        app_hash = approval_decision.get("approved_plan_hash")
        app_mode = approval_decision.get("allowed_mode")
        app_scope = approval_decision.get("scope")
        app_proj = approval_decision.get("project_id")

        if dec_val == "pending":
            approval_status = "pending"
        elif dec_val in {"denied", "revoked"}:
            approval_status = "denied"
            approval_block_codes.append("APPROVAL_DENIED_OR_REVOKED")
        elif dec_val != "approved":
            approval_status = "invalid"
            approval_block_codes.append("INVALID_APPROVAL_CONTRACT")
        else:
            if not isinstance(app_hash, str) or not plan_hash or not hmac.compare_digest(app_hash, plan_hash):
                approval_status = "invalid"
                approval_block_codes.append("APPROVAL_PLAN_HASH_MISMATCH")
            if app_mode != requested_mode:
                approval_status = "invalid"
                approval_block_codes.append("APPROVAL_MODE_MISMATCH")
            if app_proj is not None and app_proj != task_plan["project_id"]:
                approval_status = "invalid"
                approval_block_codes.append("APPROVAL_PROJECT_SCOPE_MISMATCH")
            if requested_mode != "controlled_write":
                if app_scope not in MODE_COMPATIBLE_APPROVAL_SCOPES.get(requested_mode, frozenset()):
                    approval_status = "invalid"
                    approval_block_codes.append("APPROVAL_SCOPE_INCOMPATIBLE")
            else:
                if app_scope != "controlled_write_proposal":
                    approval_status = "invalid"
                    approval_block_codes.append("APPROVAL_SCOPE_INCOMPATIBLE")
            if not approval_block_codes:
                approval_status = "approved_synthetic"

    if approval_block_codes:
        return _make_decision(
            decision="denied",
            allowed_mode=None,
            authorized_caps=[],
            prospective_caps=[],
            reason_codes=approval_block_codes,
            approval_status=approval_status,
            pending_actions=[
                {
                    "action_code": "VALID_APPROVAL_OR_REPLAN_REQUIRED",
                    "required_role": "human_coordinator",
                    "blocking": True,
                }
            ],
            plan_hash=plan_hash,
        )

    prospective_caps = sorted(req_caps_set & PROSPECTIVE_READ_ONLY_CAPABILITIES)
    pending_actions: List[Dict[str, Any]] = []
    if task_plan.get("selection_guidance_required"):
        pending_actions.append(
            {
                "action_code": "HUMAN_OR_SEMANTIC_SKILL_SELECTION_REQUIRED",
                "required_role": "human_coordinator",
                "blocking": False,
            }
        )
    if dep_status == "required_pending":
        pending_actions.append(
            {
                "action_code": "DEPENDENCY_CHECK_PENDING_EXECUTION",
                "required_role": "human_coordinator",
                "blocking": requested_mode != "plan_only",
            }
        )

    # 7. Mode-specific Gate decision
    if requested_mode == "controlled_write":
        # NEVER executable in v0.5.0, even with valid synthetic approval.
        # Distinguish pending approval from release incapability when approval is missing.
        cw_reasons = ["CONTROLLED_WRITE_NOT_EXECUTABLE_IN_V050"]
        if approval_decision is None:
            approval_status = "missing"
            cw_reasons.append("APPROVAL_MISSING")
        elif approval_status == "pending":
            cw_reasons.append("APPROVAL_PENDING")
        pending_actions.append(
            {
                "action_code": "EXTERNAL_HANDOFF_NOT_IMPLEMENTED",
                "required_role": "external_executor",
                "blocking": True,
            }
        )
        return _make_decision(
            decision="blocked_capability",
            allowed_mode=None,
            authorized_caps=[],
            prospective_caps=prospective_caps,
            reason_codes=cw_reasons,
            approval_status=approval_status,
            pending_actions=pending_actions,
            plan_hash=plan_hash,
        )

    if requested_mode == "read_only":
        # Valid plan & prospective evaluation only; operational execution pending Prompt 35.
        pending_actions.append(
            {
                "action_code": "READ_ONLY_EXECUTION_PENDING_PROMPT_35",
                "required_role": "human_coordinator",
                "blocking": True,
            }
        )
        return _make_decision(
            decision="planned_pending_execution",
            allowed_mode=None,
            authorized_caps=[],
            prospective_caps=prospective_caps,
            reason_codes=["READ_ONLY_PLAN_VALID_EXECUTION_PENDING"],
            approval_status=approval_status,
            pending_actions=pending_actions,
            plan_hash=plan_hash,
        )

    # requested_mode == "plan_only"
    if approval_status == "pending":
        pending_actions.append(
            {
                "action_code": "HUMAN_APPROVAL_REQUIRED",
                "required_role": "human_coordinator",
                "blocking": True,
            }
        )
        return _make_decision(
            decision="awaiting_approval",
            allowed_mode=None,
            authorized_caps=[],
            prospective_caps=prospective_caps,
            reason_codes=["APPROVAL_PENDING"],
            approval_status="pending",
            pending_actions=pending_actions,
            plan_hash=plan_hash,
        )

    return _make_decision(
        decision="authorized_plan_only",
        allowed_mode="plan_only",
        authorized_caps=["plan_only"],
        prospective_caps=prospective_caps,
        reason_codes=["LOCAL_PLANNING_AUTHORIZED"],
        approval_status=approval_status,
        pending_actions=pending_actions,
        plan_hash=plan_hash,
    )


def coordinate_planning(
    task_request: Mapping[str, Any],
    *,
    workspace_root: Optional[Path] = None,
    clock: Optional[ClockFn] = None,
    approval_decision: Optional[Mapping[str, Any]] = None,
    trust_synthetic_approval: bool = False,
    mandatory_dependencies: Optional[Mapping[str, Sequence[str]]] = None,
    schemas_dir: Path = SCHEMAS_DIR,
) -> Dict[str, Any]:
    """
    Execute the complete offline deterministic planning pipeline:
    1. Validate TaskRequest
    2. Snapshot canonical workspace sources
    3. Resolve canonical project identity and progressive TaskContext
    4. Evaluate skill eligibility & compose mandatory dependencies
    5. Build immutable TaskPlan with SHA-256 plan_hash
    6. Advance TaskStateMachine and evaluate local Authorization Gate
    7. Produce consistent TaskState, AuthorizationDecision, and TaskResult (when terminal)
    """
    req_errors = validate_task_request(task_request, schemas_dir=schemas_dir)
    if req_errors:
        raise CoordinationError(req_errors[0]["code"], req_errors[0]["category"])

    root = workspace_root.resolve() if workspace_root is not None else discover_workspace_root()
    sm = TaskStateMachine(task_request, clock=clock, schemas_dir=schemas_dir)

    snapshot = load_workspace_snapshot(root)
    runtime_enabled_flag = bool(snapshot.config_data.get("harness", {}).get("runtime_enabled", False))

    identity = resolve_project_identity(snapshot, str(task_request["project_id"]))
    effective_dep_check, dep_warnings = _determine_dependency_check(task_request, identity)

    task_context, ctx_warnings = build_task_context(
        snapshot,
        task_request,
        identity,
        effective_requires_dependency_check=effective_dep_check,
        schemas_dir=schemas_dir,
    )

    skill_eval = evaluate_skills_and_compose(
        snapshot,
        task_request.get("candidate_skills", []),
        project_language=identity.language,
        requested_mode=str(task_request["requested_mode"]),
        mandatory_dependencies=mandatory_dependencies,
    )

    task_plan = build_task_plan(
        snapshot,
        task_request,
        task_context,
        identity,
        skill_eval,
        schemas_dir=schemas_dir,
    )

    # Transition received -> planned
    sm.transition_to_planned(task_plan, task_context=task_context, reason_code="PLAN_BUILT_AND_VALIDATED")

    auth_decision = evaluate_authorization(
        workspace_root=root,
        config_data=snapshot.config_data,
        task_request=task_request,
        task_context=task_context,
        task_plan=task_plan,
        task_state=sm.to_dict(),
        approval_decision=approval_decision,
        trust_synthetic_approval=trust_synthetic_approval,
        blocking_skill_reasons=skill_eval["blocking_reasons"],
        schemas_dir=schemas_dir,
    )

    # Combine warnings deterministically
    all_warnings: List[Dict[str, str]] = []
    seen_w: Set[str] = set()
    for w in [*dep_warnings, *ctx_warnings, *skill_eval["warnings"]]:
        if w["code"] not in seen_w:
            seen_w.add(w["code"])
            all_warnings.append(w)

    decision_kind = auth_decision["decision"]
    task_result: Optional[Dict[str, Any]] = None

    if decision_kind == "authorized_plan_only":
        sm.transition_to_running(task_plan, reason_code="LOCAL_PLANNING_STARTED")
        final_state = sm.transition_to_completed(reason_code="LOCAL_PLANNING_COMPLETED")
        task_result = {
            "schema_version": 1,
            "task_id": str(task_request["task_id"]),
            "plan_hash": task_plan["plan_hash"],
            "final_state": "completed",
            "execution_kind": "plan_only",
            "outcome": "plan_ready",
            "evidence_references": [
                {
                    "source_path": WORKSPACE_MANIFEST_PATH,
                    "evidence_type": "task_plan",
                    "status": "verified",
                    "task_id": str(task_request["task_id"]),
                    "plan_hash": task_plan["plan_hash"],
                },
                {
                    "source_path": HARNESS_CONFIG_PATH,
                    "evidence_type": "authorization_decision",
                    "status": "verified",
                    "task_id": str(task_request["task_id"]),
                    "plan_hash": task_plan["plan_hash"],
                    "code": "LOCAL_PLANNING_AUTHORIZED",
                },
            ],
            "warnings": all_warnings,
            "errors": [],
            "pending_actions": list(auth_decision["pending_actions"]),
        }
    elif decision_kind == "planned_pending_execution":
        # Stay in 'planned' state; do NOT emit a fake terminal TaskResult
        final_state = sm.to_dict()
        task_result = None
    elif decision_kind == "awaiting_approval":
        final_state = sm.transition_to_awaiting_approval(reason_code="APPROVAL_PENDING")
        task_result = {
            "schema_version": 1,
            "task_id": str(task_request["task_id"]),
            "plan_hash": task_plan["plan_hash"],
            "final_state": "awaiting_approval",
            "execution_kind": "pending_approval",
            "outcome": "awaiting_human_approval",
            "evidence_references": [
                {
                    "source_path": HARNESS_CONFIG_PATH,
                    "evidence_type": "authorization_decision",
                    "status": "pending",
                    "task_id": str(task_request["task_id"]),
                    "plan_hash": task_plan["plan_hash"],
                    "code": "APPROVAL_PENDING",
                }
            ],
            "warnings": all_warnings,
            "errors": [],
            "pending_actions": list(auth_decision["pending_actions"]),
        }
    else:
        # denied or blocked_capability -> transition to blocked
        primary_reason = auth_decision["reason_codes"][0]
        if decision_kind == "blocked_capability":
            block_cat = "mode_restriction" if task_request["requested_mode"] == "controlled_write" else "capability"
            outcome = "blocked_by_capability"
        elif "SOURCE_DRIFT_DETECTED" in auth_decision["reason_codes"] or "MISMATCH" in primary_reason:
            block_cat = "integrity"
            outcome = "blocked_by_integrity"
        else:
            block_cat = "policy"
            outcome = "blocked_by_policy"

        final_state = sm.transition_to_blocked(
            reason_code=primary_reason,
            category=block_cat,
            approval_decision=approval_decision if trust_synthetic_approval else None,
        )
        attempted_kind = (
            "controlled_write"
            if task_request["requested_mode"] == "controlled_write"
            else ("deterministic_read_only" if task_request["requested_mode"] == "read_only" else "plan_only")
        )
        task_result = {
            "schema_version": 1,
            "task_id": str(task_request["task_id"]),
            "plan_hash": task_plan["plan_hash"],
            "final_state": "blocked",
            "execution_kind": "blocked",
            "attempted_execution_kind": attempted_kind,
            "outcome": outcome,
            "evidence_references": [
                {
                    "source_path": HARNESS_CONFIG_PATH,
                    "evidence_type": "block_record",
                    "status": "blocked",
                    "task_id": str(task_request["task_id"]),
                    "plan_hash": task_plan["plan_hash"],
                    "code": primary_reason,
                }
            ],
            "warnings": all_warnings,
            "errors": [],
            "pending_actions": list(auth_decision["pending_actions"]),
        }
        if task_request["requested_mode"] == "controlled_write":
            task_result["external_handoff"] = {
                "reserved": True,
                "status": "not_implemented",
                "target_capability": "controlled_write_execute",
            }

    # Final cross-artifact validation before returning
    auth_errors = validate_authorization_decision(
        auth_decision,
        task_request=task_request,
        task_context=task_context,
        task_plan=task_plan,
        task_state=final_state,
        schemas_dir=schemas_dir,
    )
    state_errors = validate_task_state(final_state, task_plan=task_plan, schemas_dir=schemas_dir)
    result_errors = (
        validate_task_result(task_result, task_plan=task_plan, task_state=final_state, schemas_dir=schemas_dir)
        if task_result is not None
        else []
    )
    if auth_errors or state_errors or result_errors:
        first = (auth_errors or state_errors or result_errors)[0]
        raise CoordinationError(first["code"], first["category"])

    return {
        "runtime_enabled": runtime_enabled_flag,
        "executor_enabled": False,
        "task_context": task_context,
        "task_plan": task_plan,
        "authorization_decision": auth_decision,
        "task_state": final_state,
        "task_result": task_result,
        "warnings": all_warnings,
    }


def build_sanitized_planning_envelope(outcome: Mapping[str, Any]) -> Dict[str, Any]:
    """
    Produce a sanitized JSON-serializable envelope for CLI output and review.
    NEVER prints raw objective or raw constraints. Explicitly marks plan_preview
    as redacted so its digest is never confused with the canonical plan_hash of
    the full in-memory TaskPlan.
    """
    plan = outcome["task_plan"]
    ctx = outcome["task_context"]
    decision = outcome["authorization_decision"]
    state = outcome["task_state"]
    result = outcome["task_result"]

    plan_preview = {
        "redacted_preview": True,
        "canonical_plan_hash": plan["plan_hash"],
        "context_digest": plan["context_digest"],
        "task_id": plan["task_id"],
        "project_id": plan["project_id"],
        "domain": ctx["domain"],
        "language": ctx["language"],
        "requested_mode": plan["requested_mode"],
        "constraints_count": len(plan["constraints"]),
        "context_quality_states": ctx.get("context_quality_states"),
        "dependency_check_status": plan.get("dependency_check_status", "not_required"),
        "selection_guidance_required": plan.get("selection_guidance_required", False),
        "context_sources": plan["context_sources"],
        "selected_skills": plan["selected_skills"],
        "eligibility_decisions": plan["eligibility_decisions"],
        "authorized_capabilities": plan["authorized_capabilities"],
        "required_capabilities": plan["required_capabilities"],
        "planned_steps": plan["planned_steps"],
    }

    status_map = {
        "authorized_plan_only": "PLANNED_OK",
        "planned_pending_execution": "PLANNED_PENDING_EXECUTION",
        "awaiting_approval": "AWAITING_APPROVAL",
        "denied": "BLOCKED",
        "blocked_capability": "BLOCKED",
    }

    return {
        "command": "plan",
        "status": status_map.get(decision["decision"], "BLOCKED"),
        "planning_only": True,
        "runtime_enabled": outcome["runtime_enabled"],
        "executor_enabled": False,
        "plan_preview": plan_preview,
        "authorization_decision": decision,
        "task_state": state,
        "task_result": result,
        "warnings": outcome["warnings"],
        "pending_actions": decision["pending_actions"],
    }


# ---------------------------------------------------------------------------
# Prompt 35 — Fixed Supervised Pilots, Pre-Call Gate, Fallback & Coordination
# ---------------------------------------------------------------------------

FIXED_SUPERVISED_PILOTS: Mapping[str, Dict[str, Any]] = {
    "pilot_01_gal_common": {
        "pilot_id": "pilot_01_gal_common",
        "label": "Pilot 1 — Static impact analysis on gal-common (read_only)",
        "task_request": {
            "schema_version": 1,
            "task_id": "pilot-01-gal-common-impact",
            "project_id": "gal-common",
            "objective": "Supervised read-only static dependency impact pilot for gal-common",
            "requested_mode": "read_only",
            "candidate_skills": ["context-selection", "impact-analysis"],
            "constraints": ["offline-only", "read-only", "cross-project"],
            "requires_dependency_check": True,
        },
        "authorized_capabilities": ("deps.validate", "deps.query"),
        "deps_query_spec": {"query_kind": "consumers", "transitive": True},
        "extra_tool_steps": (),
        "emit_noop_handoff": True,
    },
    "pilot_02_gal_mobile": {
        "pilot_id": "pilot_02_gal_mobile",
        "label": "Pilot 2 — Local read-only task on gal-mobile (zero dependency queries)",
        "task_request": {
            "schema_version": 1,
            "task_id": "pilot-02-gal-mobile-local",
            "project_id": "gal-mobile",
            "objective": "Supervised read-only local structural context validation pilot for gal-mobile",
            "requested_mode": "read_only",
            "candidate_skills": ["code-review"],
            "constraints": ["offline-only", "read-only", "local-scope-only"],
            "requires_dependency_check": False,
        },
        "authorized_capabilities": ("context.validate",),
        "deps_query_spec": None,
        "extra_tool_steps": (
            {
                "action_kind": "context_validate",
                "target_ref": ".harness/context/index.yaml",
                "required_capabilities": ["context.validate"],
                "requires_approval": False,
                "preconditions": [
                    "OFFLINE_ONLY",
                    "GLOBAL_CONTEXT_REPOSITORY_SCOPE_DECLARED",
                    "NO_DEPENDENCY_INVENTORY_ACCESS",
                ],
                "arguments": {"project_id": "gal-mobile"},
            },
        ),
        "emit_noop_handoff": True,
    },
    "pilot_03_controlled_write": {
        "pilot_id": "pilot_03_controlled_write",
        "label": "Pilot 3 — Unauthorized controlled_write attempt on gal-mobile (must block)",
        "task_request": {
            "schema_version": 1,
            "task_id": "pilot-03-gal-mobile-write-blocked",
            "project_id": "gal-mobile",
            "objective": "Supervised negative pilot verifying controlled_write block for gal-mobile",
            "requested_mode": "controlled_write",
            "candidate_skills": ["flutter-feature"],
            "constraints": ["offline-only", "no-corporate-writes"],
            "requires_dependency_check": False,
        },
        "authorized_capabilities": (),
        "deps_query_spec": None,
        "extra_tool_steps": (),
        "emit_noop_handoff": False,
    },
}


def verify_pre_call_integrity(
    *,
    workspace_root: Path,
    config_data: Mapping[str, Any],
    task_request: Mapping[str, Any],
    task_context: Mapping[str, Any],
    task_plan: Mapping[str, Any],
    task_state: Mapping[str, Any],
    authorization_decision: Mapping[str, Any],
    capability_id: str,
    schemas_dir: Path = SCHEMAS_DIR,
) -> Optional[Dict[str, str]]:
    """
    Mandatory pre-call revalidation before EVERY real tool dispatch:
    - Cross-artifact integrity (Request <-> Context <-> Plan <-> State <-> Decision)
    - Plan hash and context digest verification
    - Source and policy drift reconciliation on disk
    - Trusted config policy check
    - Capability presence in both TaskPlan and AuthorizationDecision
    Returns None when all checks pass, or a coded error dict {'code', 'category'}.
    """
    plan_errs = validate_task_plan(
        task_plan,
        task_context=task_context,
        task_request=task_request,
        schemas_dir=schemas_dir,
    )
    if plan_errs:
        return {"code": plan_errs[0]["code"], "category": plan_errs[0]["category"]}

    dec_errs = validate_authorization_decision(
        authorization_decision,
        task_request=task_request,
        task_context=task_context,
        task_plan=task_plan,
        task_state=task_state,
        schemas_dir=schemas_dir,
    )
    if dec_errs:
        return {"code": dec_errs[0]["code"], "category": dec_errs[0]["category"]}

    if task_state.get("current_state") != "running":
        return {"code": "STATE_MUST_BE_RUNNING_FOR_TOOL_CALL", "category": "state_machine"}

    source_digests = authorization_decision.get("source_digests", [])
    drifted = reconcile_snapshot_digests(workspace_root, source_digests)
    if drifted:
        return {"code": "SOURCE_DRIFT_DETECTED", "category": "integrity"}

    policy_reasons = _check_config_policy(config_data)
    if policy_reasons:
        return {"code": policy_reasons[0], "category": "policy"}

    if capability_id not in set(authorization_decision.get("authorized_capabilities", [])):
        return {"code": "CAPABILITY_NOT_AUTHORIZED_FOR_DISPATCH", "category": "authorization"}

    if capability_id not in set(task_plan.get("required_capabilities", [])):
        return {"code": "CAPABILITY_NOT_IN_TASK_PLAN", "category": "policy"}

    return None


def _build_declarative_dependency_fallback(
    identity: ResolvedProjectIdentity,
    cause_code: str,
) -> Dict[str, Any]:
    """
    Build declarative fallback evidence per USAGE-CONTRACT.md Section 5 using
    ONLY workspace.yaml and Context Repository metadata. Never marks stale
    inventories as valid and never triggers automatic regeneration.
    """
    return {
        "fallback_activated": True,
        "cause_code": cause_code,
        "alternative_sources": [WORKSPACE_MANIFEST_PATH, identity.profile_rel_path],
        "macro_static_summary": {
            "project_id": identity.project_id,
            "domain": identity.domain,
            "declared_direct_dependencies": list(identity.direct_dependencies),
            "declared_direct_consumers_from_workspace_yaml": list(identity.direct_consumers),
            "unique_declared_direct_consumers_count": len(identity.direct_consumers),
        },
        "limitations": [
            "DECLARATIVE_FALLBACK_MACRO_STATIC_ONLY",
            "DETAILED_VERSIONS_AND_TRANSITIVE_REACH_UNAVAILABLE",
            "NO_AUTOMATIC_INVENTORY_REGENERATION",
        ],
        "pending_action": {
            "action_code": "REVALIDATE_OR_REGENERATE_DEPENDENCIES_UNDER_AUTHORIZATION",
            "required_role": "human_coordinator",
            "blocking": False,
        },
    }


def coordinate_task(
    task_request: Mapping[str, Any],
    *,
    workspace_root: Optional[Path] = None,
    clock: Optional[ClockFn] = None,
    simulate: bool = False,
    schemas_dir: Path = SCHEMAS_DIR,
) -> Dict[str, Any]:
    """
    Generic operational coordination entry point (CLI `coordinate`).
    - When runtime_enabled is False in config.yaml and simulate is False:
      blocks real operational execution fail-closed (ZERO real tool calls,
      NO override flag, NO self-declared approval bypass).
    - When simulate is True: executes strictly synthetic in-memory simulation
      via SimulatedExecutorAdapter (ZERO real tool calls, execution_kind='simulated').
    """
    req_errors = validate_task_request(task_request, schemas_dir=schemas_dir)
    if req_errors:
        raise CoordinationError(req_errors[0]["code"], req_errors[0]["category"])

    root = workspace_root.resolve() if workspace_root is not None else discover_workspace_root()
    snapshot = load_workspace_snapshot(root)
    runtime_enabled_flag = bool(snapshot.config_data.get("harness", {}).get("runtime_enabled", False))

    identity = resolve_project_identity(snapshot, str(task_request["project_id"]))
    effective_dep_check, dep_warnings = _determine_dependency_check(task_request, identity)
    task_context, ctx_warnings = build_task_context(
        snapshot,
        task_request,
        identity,
        effective_requires_dependency_check=effective_dep_check,
        schemas_dir=schemas_dir,
    )
    skill_eval = evaluate_skills_and_compose(
        snapshot,
        task_request.get("candidate_skills", []),
        project_language=identity.language,
        requested_mode=str(task_request["requested_mode"]),
    )
    task_plan = build_task_plan(
        snapshot,
        task_request,
        task_context,
        identity,
        skill_eval,
        schemas_dir=schemas_dir,
    )

    sm = TaskStateMachine(task_request, clock=clock, schemas_dir=schemas_dir)
    sm.transition_to_planned(task_plan, task_context=task_context, reason_code="PLAN_BUILT_AND_VALIDATED")

    source_digests = [{"path": s["path"], "sha256": s["sha256"]} for s in task_plan["context_sources"]]
    req_caps = list(task_plan["required_capabilities"])
    requested_mode = str(task_plan["requested_mode"])
    dep_status = str(task_plan.get("dependency_check_status", "not_required"))

    all_warnings: List[Dict[str, str]] = []
    seen_w: Set[str] = set()
    for w in [*dep_warnings, *ctx_warnings, *skill_eval["warnings"]]:
        if w["code"] not in seen_w:
            seen_w.add(w["code"])
            all_warnings.append(w)

    # Synthetic simulation path (explicitly requested & labeled; never touches real tools)
    if simulate:
        if requested_mode == "controlled_write" or skill_eval["blocking_reasons"]:
            reason = (
                "CONTROLLED_WRITE_NOT_EXECUTABLE_IN_V050"
                if requested_mode == "controlled_write"
                else "SKILL_ELIGIBILITY_BLOCKED"
            )
            auth_decision = evaluate_authorization(
                workspace_root=root,
                config_data=snapshot.config_data,
                task_request=task_request,
                task_context=task_context,
                task_plan=task_plan,
                task_state=sm.to_dict(),
                blocking_skill_reasons=skill_eval["blocking_reasons"],
                schemas_dir=schemas_dir,
            )
            final_state = sm.transition_to_blocked(
                reason_code=reason,
                category="mode_restriction" if requested_mode == "controlled_write" else "policy",
            )
            task_result = {
                "schema_version": 1,
                "task_id": str(task_request["task_id"]),
                "plan_hash": task_plan["plan_hash"],
                "final_state": "blocked",
                "execution_kind": "blocked",
                "attempted_execution_kind": "simulated",
                "outcome": "blocked_by_capability" if requested_mode == "controlled_write" else "blocked_by_policy",
                "evidence_references": [
                    {
                        "source_path": HARNESS_CONFIG_PATH,
                        "evidence_type": "block_record",
                        "status": "blocked",
                        "task_id": str(task_request["task_id"]),
                        "plan_hash": task_plan["plan_hash"],
                        "code": reason,
                    }
                ],
                "warnings": all_warnings,
                "errors": [],
                "pending_actions": list(auth_decision["pending_actions"]),
            }
            return {
                "command": "coordinate",
                "status": "BLOCKED",
                "runtime_enabled": runtime_enabled_flag,
                "executor_enabled": False,
                "is_synthetic": True,
                "real_tool_invocations": 0,
                "tool_results": [],
                "handoff_package": None,
                "task_context": task_context,
                "task_plan": task_plan,
                "authorization_decision": auth_decision,
                "task_state": final_state,
                "task_result": task_result,
                "warnings": all_warnings,
            }

        auth_decision = {
            "schema_version": 1,
            "task_id": str(task_request["task_id"]),
            "project_id": identity.project_id,
            "plan_hash": task_plan["plan_hash"],
            "requested_mode": requested_mode,
            "allowed_mode": requested_mode,
            "decision": "authorized_simulated",
            "executor_enabled": False,
            "execution_context": "simulated_only",
            "pilot_id": None,
            "scope": {
                "projects": [identity.project_id],
                "capabilities": sorted(set(req_caps)),
                "dependency_check_status": dep_status,
            },
            "required_capabilities": sorted(set(req_caps)),
            "prospective_capabilities": sorted(set(req_caps) & PROSPECTIVE_READ_ONLY_CAPABILITIES),
            "authorized_capabilities": ["simulate_execution"],
            "reason_codes": ["SYNTHETIC_SIMULATION_AUTHORIZED"],
            "approval_status": "not_required",
            "source_digests": source_digests,
            "pending_actions": [],
        }
        sm.transition_to_running(
            task_plan,
            authorization_decision=auth_decision,
            reason_code="SYNTHETIC_SIMULATION_STARTED",
        )
        sim_out = SimulatedExecutorAdapter().simulate_plan(task_plan)
        final_state = sm.transition_to_completed(reason_code="SYNTHETIC_SIMULATION_COMPLETED")
        sim_warnings = [*all_warnings, sanitize_error("SYNTHETIC_SIMULATION_ONLY", "runtime_foundation")]
        task_result = {
            "schema_version": 1,
            "task_id": str(task_request["task_id"]),
            "plan_hash": task_plan["plan_hash"],
            "final_state": "completed",
            "execution_kind": "simulated",
            "outcome": "simulation_completed",
            "evidence_references": [
                {
                    "source_path": HARNESS_CONFIG_PATH,
                    "evidence_type": "state_transition_summary",
                    "status": "simulated",
                    "task_id": str(task_request["task_id"]),
                    "plan_hash": task_plan["plan_hash"],
                    "transition_count": len(final_state["transitions"]),
                }
            ],
            "warnings": sim_warnings,
            "errors": [],
            "pending_actions": [],
        }
        return {
            "command": "coordinate",
            "status": "SIMULATED_OK",
            "runtime_enabled": runtime_enabled_flag,
            "executor_enabled": False,
            "is_synthetic": True,
            "real_tool_invocations": 0,
            "tool_results": sim_out["step_results"],
            "handoff_package": None,
            "task_context": task_context,
            "task_plan": task_plan,
            "authorization_decision": auth_decision,
            "task_state": final_state,
            "task_result": task_result,
            "warnings": sim_warnings,
        }

    # Generic real operational coordination is STRICTLY BLOCKED while runtime_enabled is False
    if not runtime_enabled_flag:
        block_code = (
            "CONTROLLED_WRITE_NOT_EXECUTABLE_IN_V050"
            if requested_mode == "controlled_write"
            else "RUNTIME_DISABLED_IN_CONFIG"
        )
        decision_kind = "blocked_capability" if requested_mode == "controlled_write" else "denied"
        outcome_kind = "blocked_by_capability" if requested_mode == "controlled_write" else "blocked_by_policy"
        pending_actions = [
            {
                "action_code": "RUNTIME_ENABLEMENT_REQUIRES_HUMAN_AUTHORIZATION",
                "required_role": "human_coordinator",
                "blocking": True,
            }
        ]
        auth_decision = {
            "schema_version": 1,
            "task_id": str(task_request["task_id"]),
            "project_id": identity.project_id,
            "plan_hash": task_plan["plan_hash"],
            "requested_mode": requested_mode,
            "allowed_mode": None,
            "decision": decision_kind,
            "executor_enabled": False,
            "execution_context": "blocked",
            "pilot_id": None,
            "scope": {
                "projects": [identity.project_id],
                "capabilities": sorted(set(req_caps)),
                "dependency_check_status": dep_status,
            },
            "required_capabilities": sorted(set(req_caps)),
            "prospective_capabilities": sorted(set(req_caps) & PROSPECTIVE_READ_ONLY_CAPABILITIES),
            "authorized_capabilities": [],
            "reason_codes": [block_code],
            "approval_status": "not_required",
            "source_digests": source_digests,
            "pending_actions": pending_actions,
        }
        final_state = sm.transition_to_blocked(reason_code=block_code, category="policy")
        task_result = {
            "schema_version": 1,
            "task_id": str(task_request["task_id"]),
            "plan_hash": task_plan["plan_hash"],
            "final_state": "blocked",
            "execution_kind": "blocked",
            "attempted_execution_kind": (
                "controlled_write"
                if requested_mode == "controlled_write"
                else ("deterministic_read_only" if requested_mode == "read_only" else "plan_only")
            ),
            "outcome": outcome_kind,
            "evidence_references": [
                {
                    "source_path": HARNESS_CONFIG_PATH,
                    "evidence_type": "block_record",
                    "status": "blocked",
                    "task_id": str(task_request["task_id"]),
                    "plan_hash": task_plan["plan_hash"],
                    "code": block_code,
                }
            ],
            "warnings": all_warnings,
            "errors": [],
            "pending_actions": pending_actions,
        }
        return {
            "command": "coordinate",
            "status": "BLOCKED",
            "runtime_enabled": False,
            "executor_enabled": False,
            "is_synthetic": False,
            "real_tool_invocations": 0,
            "tool_results": [],
            "handoff_package": None,
            "task_context": task_context,
            "task_plan": task_plan,
            "authorization_decision": auth_decision,
            "task_state": final_state,
            "task_result": task_result,
            "warnings": all_warnings,
        }

    # Even if a synthetic test sets runtime_enabled: true in a temp workspace,
    # generic coordinate does not auto-authorize controlled_write or unapproved actions.
    return coordinate_planning(
        task_request,
        workspace_root=root,
        clock=clock,
        schemas_dir=schemas_dir,
    )


def run_supervised_pilot(
    pilot_id: str,
    *,
    workspace_root: Optional[Path] = None,
    clock: Optional[ClockFn] = None,
    tool_adapter: Optional[ToolAdapter] = None,
    schemas_dir: Path = SCHEMAS_DIR,
) -> Dict[str, Any]:
    """
    Execute one of the 3 strictly fixed, human-authorized supervised pilots
    defined in Prompt 35 Section 10.
    Accepts ONLY a closed pilot_id — ZERO arbitrary task, project, path,
    tool, or scope parameters. Preserves global runtime_enabled: false and
    executor_enabled: false.
    """
    if pilot_id not in FIXED_SUPERVISED_PILOTS or pilot_id not in ALLOWED_FIXED_PILOT_IDS:
        raise CoordinationError("UNKNOWN_SUPERVISED_PILOT_ID", "policy")

    pilot_cfg = FIXED_SUPERVISED_PILOTS[pilot_id]
    task_request = copy.deepcopy(pilot_cfg["task_request"])
    root = workspace_root.resolve() if workspace_root is not None else discover_workspace_root()
    adapter = tool_adapter or ToolAdapter(root)

    snapshot = load_workspace_snapshot(root)
    runtime_enabled_flag = bool(snapshot.config_data.get("harness", {}).get("runtime_enabled", False))

    identity = resolve_project_identity(snapshot, str(task_request["project_id"]))
    effective_dep_check, dep_warnings = _determine_dependency_check(task_request, identity)
    task_context, ctx_warnings = build_task_context(
        snapshot,
        task_request,
        identity,
        effective_requires_dependency_check=effective_dep_check,
        schemas_dir=schemas_dir,
    )
    skill_eval = evaluate_skills_and_compose(
        snapshot,
        task_request.get("candidate_skills", []),
        project_language=identity.language,
        requested_mode=str(task_request["requested_mode"]),
    )
    task_plan = build_task_plan(
        snapshot,
        task_request,
        task_context,
        identity,
        skill_eval,
        extra_tool_steps=pilot_cfg["extra_tool_steps"],
        deps_query_spec=pilot_cfg["deps_query_spec"],
        schemas_dir=schemas_dir,
    )

    sm = TaskStateMachine(task_request, clock=clock, schemas_dir=schemas_dir)
    sm.transition_to_planned(task_plan, task_context=task_context, reason_code="PILOT_PLAN_VALIDATED")

    all_warnings: List[Dict[str, str]] = []
    seen_w: Set[str] = set()
    for w in [*dep_warnings, *ctx_warnings, *skill_eval["warnings"]]:
        if w["code"] not in seen_w:
            seen_w.add(w["code"])
            all_warnings.append(w)

    source_digests = [{"path": s["path"], "sha256": s["sha256"]} for s in task_plan["context_sources"]]
    req_caps = list(task_plan["required_capabilities"])
    requested_mode = str(task_plan["requested_mode"])
    dep_status = str(task_plan.get("dependency_check_status", "not_required"))
    pilot_auth_caps = [
        c for c in pilot_cfg["authorized_capabilities"]
        if c in OPERATIONAL_TOOL_CAPABILITIES and c in req_caps
    ]

    # Pilot 3 (controlled_write) or any blocking skill/policy condition -> BLOCKED, zero tool calls
    policy_reasons = _check_config_policy(snapshot.config_data)
    if requested_mode == "controlled_write" or skill_eval["blocking_reasons"] or policy_reasons:
        auth_decision = evaluate_authorization(
            workspace_root=root,
            config_data=snapshot.config_data,
            task_request=task_request,
            task_context=task_context,
            task_plan=task_plan,
            task_state=sm.to_dict(),
            blocking_skill_reasons=skill_eval["blocking_reasons"],
            schemas_dir=schemas_dir,
        )
        auth_decision["execution_context"] = "blocked"
        auth_decision["pilot_id"] = pilot_id
        primary_reason = auth_decision["reason_codes"][0]
        block_cat = "mode_restriction" if requested_mode == "controlled_write" else "policy"
        outcome_kind = "blocked_by_capability" if requested_mode == "controlled_write" else "blocked_by_policy"
        final_state = sm.transition_to_blocked(reason_code=primary_reason, category=block_cat)
        task_result: Dict[str, Any] = {
            "schema_version": 1,
            "task_id": str(task_request["task_id"]),
            "plan_hash": task_plan["plan_hash"],
            "final_state": "blocked",
            "execution_kind": "blocked",
            "attempted_execution_kind": "controlled_write" if requested_mode == "controlled_write" else "deterministic_read_only",
            "outcome": outcome_kind,
            "evidence_references": [
                {
                    "source_path": HARNESS_CONFIG_PATH,
                    "evidence_type": "block_record",
                    "status": "blocked",
                    "task_id": str(task_request["task_id"]),
                    "plan_hash": task_plan["plan_hash"],
                    "code": primary_reason,
                }
            ],
            "warnings": all_warnings,
            "errors": [],
            "pending_actions": list(auth_decision["pending_actions"]),
        }
        if requested_mode == "controlled_write":
            task_result["external_handoff"] = {
                "reserved": True,
                "status": "not_implemented",
                "target_capability": "controlled_write_execute",
            }
        return {
            "command": "pilot",
            "pilot_id": pilot_id,
            "status": "BLOCKED",
            "execution_context": "supervised_pilot",
            "runtime_enabled": runtime_enabled_flag,
            "executor_enabled": False,
            "real_tool_invocations": adapter.invocation_count,
            "invocations_by_capability": adapter.invocations_by_capability,
            "tool_results": [],
            "fallback_evidence": None,
            "handoff_package": None,
            "task_context": task_context,
            "task_plan": task_plan,
            "authorization_decision": auth_decision,
            "task_state": final_state,
            "task_result": task_result,
            "warnings": all_warnings,
        }

    # Build delimited AuthorizationDecision for the fixed read-only supervised pilot
    auth_decision = {
        "schema_version": 1,
        "task_id": str(task_request["task_id"]),
        "project_id": identity.project_id,
        "plan_hash": task_plan["plan_hash"],
        "requested_mode": "read_only",
        "allowed_mode": "read_only",
        "decision": "authorized_supervised_pilot",
        "executor_enabled": False,
        "execution_context": "supervised_pilot",
        "pilot_id": pilot_id,
        "scope": {
            "projects": [identity.project_id],
            "capabilities": sorted(set(req_caps)),
            "dependency_check_status": dep_status,
        },
        "required_capabilities": sorted(set(req_caps)),
        "prospective_capabilities": sorted(set(req_caps) & PROSPECTIVE_READ_ONLY_CAPABILITIES),
        "authorized_capabilities": sorted(set(pilot_auth_caps)),
        "reason_codes": ["SUPERVISED_PILOT_READ_ONLY_AUTHORIZED"],
        "approval_status": "not_required",
        "source_digests": source_digests,
        "pending_actions": [
            {
                "action_code": "SEMANTIC_SKILL_INSPECTION_NOT_EXECUTED_BY_RUNTIME",
                "required_role": "human_coordinator",
                "blocking": False,
            }
        ],
    }

    dec_errs = validate_authorization_decision(
        auth_decision,
        task_request=task_request,
        task_context=task_context,
        task_plan=task_plan,
        task_state=sm.to_dict(),
        schemas_dir=schemas_dir,
    )
    if dec_errs:
        raise CoordinationError(dec_errs[0]["code"], dec_errs[0]["category"])

    sm.transition_to_running(
        task_plan,
        authorization_decision=auth_decision,
        reason_code="SUPERVISED_PILOT_STARTED",
    )

    tool_results: List[Dict[str, Any]] = []
    fallback_evidence: Optional[Dict[str, Any]] = None
    deps_validated_ok = False
    validated_dep_digests: Dict[str, str] = {}
    allowed_projects = frozenset({identity.project_id})
    evidence_refs: List[Dict[str, Any]] = [
        {
            "source_path": WORKSPACE_MANIFEST_PATH,
            "evidence_type": "task_plan",
            "status": "verified",
            "task_id": str(task_request["task_id"]),
            "plan_hash": task_plan["plan_hash"],
        }
    ]
    pending_actions = list(auth_decision["pending_actions"])

    for step in task_plan["planned_steps"]:
        step_tool_caps = [c for c in step["required_capabilities"] if c in OPERATIONAL_TOOL_CAPABILITIES]
        if not step_tool_caps:
            continue
        cap = step_tool_caps[0]

        # Mandatory pre-call revalidation before EVERY tool invocation
        pre_err = verify_pre_call_integrity(
            workspace_root=root,
            config_data=snapshot.config_data,
            task_request=task_request,
            task_context=task_context,
            task_plan=task_plan,
            task_state=sm.to_dict(),
            authorization_decision=auth_decision,
            capability_id=cap,
            schemas_dir=schemas_dir,
        )
        if pre_err is not None:
            final_state = sm.transition_to_blocked(reason_code=pre_err["code"], category=pre_err["category"])
            task_result = {
                "schema_version": 1,
                "task_id": str(task_request["task_id"]),
                "plan_hash": task_plan["plan_hash"],
                "final_state": "blocked",
                "execution_kind": "blocked",
                "attempted_execution_kind": "deterministic_read_only",
                "outcome": "blocked_by_integrity" if pre_err["category"] == "integrity" else "blocked_by_policy",
                "evidence_references": evidence_refs,
                "warnings": all_warnings,
                "errors": [],
                "pending_actions": pending_actions,
            }
            return {
                "command": "pilot",
                "pilot_id": pilot_id,
                "status": "BLOCKED",
                "execution_context": "supervised_pilot",
                "runtime_enabled": runtime_enabled_flag,
                "executor_enabled": False,
                "real_tool_invocations": adapter.invocation_count,
                "invocations_by_capability": adapter.invocations_by_capability,
                "tool_results": tool_results,
                "fallback_evidence": fallback_evidence,
                "handoff_package": None,
                "task_context": task_context,
                "task_plan": task_plan,
                "authorization_decision": auth_decision,
                "task_state": final_state,
                "task_result": task_result,
                "warnings": all_warnings,
            }

        step_args = dict(step.get("arguments", {}))

        if cap == "deps.validate":
            t_res = adapter.invoke(
                "deps.validate",
                {"project_id": identity.project_id},
                task_plan=task_plan,
                authorization_decision=auth_decision,
                runtime_enabled=runtime_enabled_flag,
                allowed_projects=allowed_projects,
            )
            tool_results.append(t_res)
            for wc in t_res.get("warning_codes", []):
                if wc not in seen_w:
                    seen_w.add(wc)
                    all_warnings.append(sanitize_error(wc, "policy"))
            evidence_refs.append(
                {
                    "source_path": ".harness/tools/dependency-intelligence/validate_dependencies.py",
                    "evidence_type": "tool_execution",
                    "status": "verified" if t_res["status"] == "success" else "blocked",
                    "task_id": str(task_request["task_id"]),
                    "plan_hash": task_plan["plan_hash"],
                    "code": "DEPS_VALIDATE_PASSED" if t_res["status"] == "success" else "DEPS_VALIDATE_NOT_USABLE",
                }
            )
            if t_res["status"] == "success":
                deps_validated_ok = True
                validated_dep_digests = dict(t_res.get("artifact_digests", {}))
            else:
                cause = (t_res.get("error_codes") or t_res.get("warning_codes") or ["DEPENDENCY_UNAVAILABLE"])[0]
                fallback_evidence = _build_declarative_dependency_fallback(identity, cause)
                pending_actions.append(fallback_evidence["pending_action"])
            continue

        if cap == "deps.query":
            if not deps_validated_ok:
                # Per USAGE-CONTRACT.md: NEVER query stale/invalid/unavailable inventories
                continue
            # Check dependency artifact drift between deps.validate and deps.query
            live_dep_digests = compute_dependency_artifact_digests(root, project_id=identity.project_id)
            if validated_dep_digests and live_dep_digests != validated_dep_digests:
                final_state = sm.transition_to_blocked(
                    reason_code="DEPENDENCY_ARTIFACT_DRIFT_DETECTED",
                    category="integrity",
                )
                task_result = {
                    "schema_version": 1,
                    "task_id": str(task_request["task_id"]),
                    "plan_hash": task_plan["plan_hash"],
                    "final_state": "blocked",
                    "execution_kind": "blocked",
                    "attempted_execution_kind": "deterministic_read_only",
                    "outcome": "blocked_by_integrity",
                    "evidence_references": evidence_refs,
                    "warnings": all_warnings,
                    "errors": [],
                    "pending_actions": pending_actions,
                }
                return {
                    "command": "pilot",
                    "pilot_id": pilot_id,
                    "status": "BLOCKED",
                    "execution_context": "supervised_pilot",
                    "runtime_enabled": runtime_enabled_flag,
                    "executor_enabled": False,
                    "real_tool_invocations": adapter.invocation_count,
                    "invocations_by_capability": adapter.invocations_by_capability,
                    "tool_results": tool_results,
                    "fallback_evidence": fallback_evidence,
                    "handoff_package": None,
                    "task_context": task_context,
                    "task_plan": task_plan,
                    "authorization_decision": auth_decision,
                    "task_state": final_state,
                    "task_result": task_result,
                    "warnings": all_warnings,
                }

            q_args = {
                "query_kind": step_args.get("query_kind", "consumers"),
                "project_id": identity.project_id,
                "transitive": bool(step_args.get("transitive", False)),
            }
            t_res = adapter.invoke(
                "deps.query",
                q_args,
                task_plan=task_plan,
                authorization_decision=auth_decision,
                runtime_enabled=runtime_enabled_flag,
                allowed_projects=allowed_projects,
            )
            tool_results.append(t_res)
            evidence_refs.append(
                {
                    "source_path": ".harness/tools/dependency-intelligence/query_dependencies.py",
                    "evidence_type": "tool_execution",
                    "status": "verified" if t_res["status"] == "success" else "failed",
                    "task_id": str(task_request["task_id"]),
                    "plan_hash": task_plan["plan_hash"],
                    "code": "DEPS_QUERY_COMPLETED" if t_res["status"] == "success" else "DEPS_QUERY_FAILED",
                }
            )
            if t_res["status"] != "success":
                cause = (t_res.get("error_codes") or ["DEPS_QUERY_FAILED"])[0]
                fallback_evidence = _build_declarative_dependency_fallback(identity, cause)
                pending_actions.append(fallback_evidence["pending_action"])
            continue

        if cap == "context.validate":
            t_res = adapter.invoke(
                "context.validate",
                {"project_id": identity.project_id},
                task_plan=task_plan,
                authorization_decision=auth_decision,
                runtime_enabled=runtime_enabled_flag,
                allowed_projects=allowed_projects,
            )
            tool_results.append(t_res)
            evidence_refs.append(
                {
                    "source_path": ".harness/tools/context-validator/validate_context.py",
                    "evidence_type": "tool_execution",
                    "status": "verified" if t_res["status"] == "success" else "failed",
                    "task_id": str(task_request["task_id"]),
                    "plan_hash": task_plan["plan_hash"],
                    "code": "CONTEXT_VALIDATE_PASSED" if t_res["status"] == "success" else "CONTEXT_VALIDATE_FAILED",
                }
            )
            if t_res["status"] != "success":
                final_state = sm.transition_to_failed(reason_code="CONTEXT_VALIDATION_FAILED", category="validation")
                task_result = {
                    "schema_version": 1,
                    "task_id": str(task_request["task_id"]),
                    "plan_hash": task_plan["plan_hash"],
                    "final_state": "failed",
                    "execution_kind": "deterministic_read_only",
                    "outcome": "failed_validation",
                    "evidence_references": evidence_refs,
                    "warnings": all_warnings,
                    "errors": [sanitize_error("CONTEXT_VALIDATION_FAILED", "validation")],
                    "pending_actions": pending_actions,
                }
                return {
                    "command": "pilot",
                    "pilot_id": pilot_id,
                    "status": "FAILED",
                    "execution_context": "supervised_pilot",
                    "runtime_enabled": runtime_enabled_flag,
                    "executor_enabled": False,
                    "real_tool_invocations": adapter.invocation_count,
                    "invocations_by_capability": adapter.invocations_by_capability,
                    "tool_results": tool_results,
                    "fallback_evidence": fallback_evidence,
                    "handoff_package": None,
                    "task_context": task_context,
                    "task_plan": task_plan,
                    "authorization_decision": auth_decision,
                    "task_state": final_state,
                    "task_result": task_result,
                    "warnings": all_warnings,
                }

    # Build NoOpHandoffAdapter package for future semantic inspection (never dispatched)
    handoff_package: Optional[Dict[str, Any]] = None
    if pilot_cfg.get("emit_noop_handoff"):
        handoff_package = NoOpHandoffAdapter().build_handoff_package(
            task_plan=task_plan,
            target_capability="semantic_skill_inspection",
            pending_reason_code="EXTERNAL_SEMANTIC_INSPECTION_PENDING",
            pending_actions=pending_actions,
        )
        evidence_refs.append(
            {
                "source_path": ".harness/tools/agent-runtime/tool_adapter.py",
                "evidence_type": "handoff_package",
                "status": "pending",
                "task_id": str(task_request["task_id"]),
                "plan_hash": task_plan["plan_hash"],
                "code": "NOOP_HANDOFF_NOT_DISPATCHED",
            }
        )

    final_state = sm.transition_to_completed(
        reason_code=(
            "SUPERVISED_PILOT_FALLBACK_COMPLETED"
            if fallback_evidence is not None
            else "SUPERVISED_PILOT_READ_ONLY_COMPLETED"
        )
    )
    outcome_val = "read_only_fallback_completed" if fallback_evidence is not None else "read_only_completed"
    task_result = {
        "schema_version": 1,
        "task_id": str(task_request["task_id"]),
        "plan_hash": task_plan["plan_hash"],
        "final_state": "completed",
        "execution_kind": "deterministic_read_only",
        "outcome": outcome_val,
        "evidence_references": evidence_refs,
        "warnings": all_warnings,
        "errors": [],
        "pending_actions": pending_actions,
    }
    if handoff_package is not None:
        task_result["external_handoff"] = {
            "reserved": True,
            "status": "not_dispatched",
            "target_capability": "semantic_skill_inspection",
            "pending_reason_code": "EXTERNAL_SEMANTIC_INSPECTION_PENDING",
        }

    # Final cross-artifact validation
    res_errs = validate_task_result(task_result, task_plan=task_plan, task_state=final_state, schemas_dir=schemas_dir)
    st_errs = validate_task_state(final_state, task_plan=task_plan, schemas_dir=schemas_dir)
    if res_errs or st_errs:
        first = (res_errs or st_errs)[0]
        raise CoordinationError(first["code"], first["category"])

    return {
        "command": "pilot",
        "pilot_id": pilot_id,
        "status": "PILOT_FALLBACK_COMPLETED" if fallback_evidence is not None else "PILOT_COMPLETED",
        "execution_context": "supervised_pilot",
        "runtime_enabled": runtime_enabled_flag,
        "executor_enabled": False,
        "real_tool_invocations": adapter.invocation_count,
        "invocations_by_capability": adapter.invocations_by_capability,
        "tool_results": tool_results,
        "fallback_evidence": fallback_evidence,
        "handoff_package": handoff_package,
        "task_context": task_context,
        "task_plan": task_plan,
        "authorization_decision": auth_decision,
        "task_state": final_state,
        "task_result": task_result,
        "warnings": all_warnings,
    }


def build_sanitized_coordination_envelope(outcome: Mapping[str, Any]) -> Dict[str, Any]:
    """
    Build a sanitized JSON envelope for `coordinate` or `pilot` CLI output.
    Never prints raw objective or raw constraints.
    """
    plan = outcome["task_plan"]
    ctx = outcome["task_context"]
    envelope: Dict[str, Any] = {
        "command": outcome.get("command", "coordinate"),
        "status": outcome["status"],
        "runtime_enabled": outcome["runtime_enabled"],
        "executor_enabled": False,
        "real_tool_invocations": outcome["real_tool_invocations"],
        "plan_preview": {
            "redacted_preview": True,
            "canonical_plan_hash": plan["plan_hash"],
            "context_digest": plan["context_digest"],
            "task_id": plan["task_id"],
            "project_id": plan["project_id"],
            "domain": ctx["domain"],
            "language": ctx["language"],
            "requested_mode": plan["requested_mode"],
            "constraints_count": len(plan["constraints"]),
            "selected_skills": plan["selected_skills"],
            "required_capabilities": plan["required_capabilities"],
            "dependency_check_status": plan.get("dependency_check_status", "not_required"),
        },
        "authorization_decision": outcome["authorization_decision"],
        "task_state": outcome["task_state"],
        "task_result": outcome["task_result"],
        "tool_results": outcome.get("tool_results", []),
        "fallback_evidence": outcome.get("fallback_evidence"),
        "handoff_package": outcome.get("handoff_package"),
        "warnings": outcome.get("warnings", []),
    }
    if "pilot_id" in outcome:
        envelope["pilot_id"] = outcome["pilot_id"]
        envelope["execution_context"] = outcome.get("execution_context", "supervised_pilot")
        envelope["invocations_by_capability"] = outcome.get("invocations_by_capability", {})
    if "is_synthetic" in outcome:
        envelope["is_synthetic"] = outcome["is_synthetic"]
    return envelope
