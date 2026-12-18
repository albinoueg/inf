#!/usr/bin/env python3
"""
INF Harness — Agent Runtime Tool Adapter, NoOp Handoff & Simulated Executor
(v0.5.0 / Prompt 35).

Provides:
1. Closed static allowlist of 4 real read-only deterministic Harness tools:
   - context.validate -> .harness/tools/context-validator/validate_context.py
   - skills.validate  -> .harness/tools/skill-validator/validate_skills.py
   - deps.validate    -> .harness/tools/dependency-intelligence/validate_dependencies.py
   - deps.query       -> .harness/tools/dependency-intelligence/query_dependencies.py
2. Isolated direct Python import via importlib.util.spec_from_file_location
   (zero sys.path pollution, zero global common.py collision, zero shell=True,
   zero user-supplied modules/callables, zero automatic retry).
3. Dispatch-point authorization and scope enforcement (respecting global
   runtime_enabled: false and strictly fixed supervised pilot IDs).
4. Minimized, sanitized typed ToolExecutionResult (never echoing raw stdout/stderr,
   tracebacks, absolute paths, or credentials).
5. NoOpHandoffAdapter (structured pending/not_dispatched package, zero external dispatch).
6. SimulatedExecutorAdapter (explicitly synthetic fixtures only, zero real tool calls).
"""

from __future__ import annotations

import hmac
import importlib.util
import sys
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from typing import Any, Dict, FrozenSet, List, Mapping, Optional, Sequence, Tuple

from contracts import (
    MAX_INPUT_BYTES,
    OPERATIONAL_TOOL_CAPABILITIES,
    ContractError,
    PathSecurityError,
    resolve_confined_path,
    sha256_bytes,
    validate_relative_path,
)


ALLOWED_FIXED_PILOT_IDS: FrozenSet[str] = frozenset(
    {
        "pilot_01_gal_common",
        "pilot_02_gal_mobile",
        "pilot_03_controlled_write",
    }
)

ALLOWED_DEPS_QUERY_KINDS: FrozenSet[str] = frozenset({"deps", "consumers", "anomalies", "summary"})
TRANSITIVE_COMPATIBLE_QUERIES: FrozenSet[str] = frozenset({"deps", "consumers"})


@dataclass(frozen=True)
class ToolSpec:
    """Immutable metadata for a single allowlisted read-only Harness tool."""

    capability_id: str
    script_rel_path: str
    read_scope: str
    requires_dep_common: bool
    uses_internal_git_readonly: bool
    description: str


# Static closed allowlist — NO dynamic registration, NO user-supplied paths or callables.
TOOL_CATALOG: Mapping[str, ToolSpec] = {
    "context.validate": ToolSpec(
        capability_id="context.validate",
        script_rel_path=".harness/tools/context-validator/validate_context.py",
        read_scope="global_context_repository_structural",
        requires_dep_common=False,
        uses_internal_git_readonly=False,
        description="Offline Draft 2020-12 structural validation of the INF Context Repository.",
    ),
    "skills.validate": ToolSpec(
        capability_id="skills.validate",
        script_rel_path=".harness/tools/skill-validator/validate_skills.py",
        read_scope="global_skill_registry_structural",
        requires_dep_common=False,
        uses_internal_git_readonly=False,
        description="Offline Draft 2020-12 structural validation of Skill Registry and skills.",
    ),
    "deps.validate": ToolSpec(
        capability_id="deps.validate",
        script_rel_path=".harness/tools/dependency-intelligence/validate_dependencies.py",
        read_scope="global_dependency_artifacts_and_git_readonly",
        requires_dep_common=True,
        uses_internal_git_readonly=True,
        description="Offline fail-closed validation and staleness gate for Dependency Intelligence.",
    ),
    "deps.query": ToolSpec(
        capability_id="deps.query",
        script_rel_path=".harness/tools/dependency-intelligence/query_dependencies.py",
        read_scope="dependency_graph_and_project_inventory",
        requires_dep_common=True,
        uses_internal_git_readonly=False,
        description="Read-only delimited query over validated Dependency Intelligence graph.",
    ),
}

DEPENDENCY_COMMON_REL_PATH = ".harness/tools/dependency-intelligence/common.py"
DEPENDENCY_GRAPH_REL_PATH = ".harness/dependencies/graph.json"
DEPENDENCY_PROJECTS_DIR_REL_PATH = ".harness/dependencies/projects"


class ToolAdapterError(ContractError):
    """Raised when a tool dispatch violates allowlist, argument, or authorization controls."""


def _load_isolated_module(
    workspace_root: Path,
    script_rel_path: str,
    private_module_name: str,
    *,
    requires_dep_common: bool = False,
) -> ModuleType:
    """
    Load an allowlisted tool script in an isolated namespace using
    importlib.util.spec_from_file_location without mutating sys.path.

    For dependency-intelligence tools that do `from common import ...`, loads
    their confined common.py and binds sys.modules['common'] ONLY during
    exec_module, restoring the exact previous sys.modules['common'] entry in
    a finally block.
    """
    script_path = resolve_confined_path(workspace_root, script_rel_path, allow_missing=False)
    spec = importlib.util.spec_from_file_location(private_module_name, str(script_path))
    if spec is None or spec.loader is None:
        raise ToolAdapterError("TOOL_MODULE_SPEC_UNAVAILABLE", "capability")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[private_module_name] = mod

    if not requires_dep_common:
        try:
            spec.loader.exec_module(mod)
        except Exception:
            sys.modules.pop(private_module_name, None)
            raise
        return mod

    common_path = resolve_confined_path(workspace_root, DEPENDENCY_COMMON_REL_PATH, allow_missing=False)
    common_spec = importlib.util.spec_from_file_location("_inf_rt_dep_common", str(common_path))
    if common_spec is None or common_spec.loader is None:
        sys.modules.pop(private_module_name, None)
        raise ToolAdapterError("TOOL_COMMON_SPEC_UNAVAILABLE", "capability")
    common_mod = importlib.util.module_from_spec(common_spec)
    sys.modules["_inf_rt_dep_common"] = common_mod
    common_spec.loader.exec_module(common_mod)

    had_prev = "common" in sys.modules
    prev_common = sys.modules.get("common")
    sys.modules["common"] = common_mod
    try:
        spec.loader.exec_module(mod)
    except Exception:
        sys.modules.pop(private_module_name, None)
        raise
    finally:
        if had_prev and prev_common is not None:
            sys.modules["common"] = prev_common
        else:
            sys.modules.pop("common", None)

    return mod


def compute_dependency_artifact_digests(
    workspace_root: Path,
    *,
    project_id: Optional[str] = None,
) -> Dict[str, str]:
    """
    Compute SHA-256 digests of graph.json and (if specified) the target project
    inventory JSON so drift between deps.validate and deps.query is detected.
    """
    digests: Dict[str, str] = {}
    candidates = [DEPENDENCY_GRAPH_REL_PATH]
    if project_id:
        candidates.append(f"{DEPENDENCY_PROJECTS_DIR_REL_PATH}/{project_id}.json")
    for rel in candidates:
        if not validate_relative_path(rel):
            continue
        try:
            resolved = resolve_confined_path(workspace_root, rel, allow_missing=True)
            if resolved.is_file() and resolved.stat().st_size <= MAX_INPUT_BYTES * 8:
                digests[rel] = sha256_bytes(resolved.read_bytes())
        except (ContractError, OSError):
            continue
    return digests


def validate_tool_arguments(
    capability_id: str,
    arguments: Mapping[str, Any],
    *,
    allowed_projects: Optional[FrozenSet[str]] = None,
) -> Dict[str, Any]:
    """
    Strictly validate and normalize tool arguments against the closed contract.
    Rejects extra keys, unknown capabilities, invalid project_ids, incompatible
    transitive flags, and unsafe values.
    """
    if capability_id not in TOOL_CATALOG:
        raise ToolAdapterError("CAPABILITY_NOT_IN_TOOL_ALLOWLIST", "capability")
    if not isinstance(arguments, Mapping):
        raise ToolAdapterError("INVALID_TOOL_ARGUMENTS_TYPE", "validation")

    if capability_id in {"context.validate", "skills.validate", "deps.validate"}:
        allowed_keys = {"project_id"} if capability_id in {"context.validate", "deps.validate"} else set()
        extra = set(arguments.keys()) - allowed_keys
        if extra:
            raise ToolAdapterError("UNEXPECTED_TOOL_ARGUMENT", "validation")
        normalized: Dict[str, Any] = {}
        if "project_id" in arguments and arguments["project_id"] is not None:
            pid = arguments["project_id"]
            if not isinstance(pid, str) or not pid or (allowed_projects is not None and pid not in allowed_projects):
                raise ToolAdapterError("INVALID_OR_OUT_OF_SCOPE_PROJECT_ID", "policy")
            normalized["project_id"] = pid
        return normalized

    # capability_id == "deps.query"
    allowed_keys = {"query_kind", "project_id", "transitive"}
    extra = set(arguments.keys()) - allowed_keys
    if extra:
        raise ToolAdapterError("UNEXPECTED_TOOL_ARGUMENT", "validation")

    query_kind = arguments.get("query_kind")
    if not isinstance(query_kind, str) or query_kind not in ALLOWED_DEPS_QUERY_KINDS:
        raise ToolAdapterError("INVALID_DEPS_QUERY_KIND", "validation")

    pid = arguments.get("project_id")
    if query_kind in {"deps", "consumers", "summary"}:
        if not isinstance(pid, str) or not pid:
            raise ToolAdapterError("PROJECT_ID_REQUIRED_FOR_QUERY", "validation")
    elif pid is not None and (not isinstance(pid, str) or not pid):
        raise ToolAdapterError("INVALID_OR_OUT_OF_SCOPE_PROJECT_ID", "validation")

    if pid is not None and allowed_projects is not None and pid not in allowed_projects:
        raise ToolAdapterError("INVALID_OR_OUT_OF_SCOPE_PROJECT_ID", "policy")

    transitive = arguments.get("transitive", False)
    if not isinstance(transitive, bool):
        raise ToolAdapterError("INVALID_TRANSITIVE_ARGUMENT", "validation")
    if transitive and query_kind not in TRANSITIVE_COMPATIBLE_QUERIES:
        raise ToolAdapterError("TRANSITIVE_NOT_SUPPORTED_FOR_QUERY", "validation")

    return {
        "query_kind": query_kind,
        "project_id": pid,
        "transitive": transitive,
    }


def _classify_deps_validate_report(
    report: Any,
    *,
    artifact_digests: Dict[str, str],
    scope_project_id: Optional[str],
) -> Dict[str, Any]:
    """
    Interpret full validate_dependencies.py report (NEVER just exit code).
    Separates structural FAIL, [STALE] warnings (even with status PASS),
    and [QUALITY] warnings, preserving limitations without leaking raw text.
    """
    if not isinstance(report, Mapping):
        return {
            "capability_id": "deps.validate",
            "status": "error",
            "execution_mode": "real",
            "read_scope": TOOL_CATALOG["deps.validate"].read_scope,
            "timeout_enforced": False,
            "scope_project_id": scope_project_id,
            "indicators": {},
            "warning_codes": [],
            "error_codes": ["MALFORMED_VALIDATOR_REPORT"],
            "artifact_digests": artifact_digests,
            "limitations": ["VALIDATOR_OUTPUT_UNPARSEABLE"],
        }

    raw_status = report.get("status")
    errors = report.get("errors", [])
    warnings = report.get("warnings", [])
    inv_count = report.get("inventories_validated", 0)

    if not isinstance(errors, list) or not isinstance(warnings, list) or not isinstance(inv_count, int):
        return {
            "capability_id": "deps.validate",
            "status": "error",
            "execution_mode": "real",
            "read_scope": TOOL_CATALOG["deps.validate"].read_scope,
            "timeout_enforced": False,
            "scope_project_id": scope_project_id,
            "indicators": {},
            "warning_codes": [],
            "error_codes": ["MALFORMED_VALIDATOR_REPORT"],
            "artifact_digests": artifact_digests,
            "limitations": ["VALIDATOR_OUTPUT_UNPARSEABLE"],
        }

    stale_count = sum(1 for w in warnings if isinstance(w, str) and w.startswith("[STALE]"))
    quality_count = sum(1 for w in warnings if isinstance(w, str) and w.startswith("[QUALITY]"))
    indeterminate_count = sum(
        1 for w in warnings if isinstance(w, str) and ("unknown" in w.lower() or "inacessivel" in w.lower())
    )

    warning_codes: List[str] = []
    error_codes: List[str] = []
    limitations: List[str] = []

    if raw_status != "PASS" or len(errors) > 0:
        norm_status = "invalid"
        error_codes.append("DEPENDENCY_VALIDATION_FAILED")
        limitations.append("INVENTORIES_INVALID_USE_FALLBACK")
    elif stale_count > 0:
        norm_status = "stale"
        warning_codes.append("DEPENDENCY_ARTIFACTS_STALE")
        limitations.append("STALE_INVENTORIES_CANNOT_BE_USED_AS_CURRENT")
    elif indeterminate_count > 0:
        norm_status = "stale"
        warning_codes.append("DEPENDENCY_FRESHNESS_INDETERMINATE")
        limitations.append("FRESHNESS_PENDING_VERIFICATION")
    else:
        norm_status = "success"

    if quality_count > 0:
        warning_codes.append("PREEXISTING_QUALITY_WARNINGS_PRESENT")
        limitations.append("QUALITY_ANOMALIES_LIMIT_STATIC_INTERPRETATION")

    return {
        "capability_id": "deps.validate",
        "status": norm_status,
        "execution_mode": "real",
        "read_scope": TOOL_CATALOG["deps.validate"].read_scope,
        "timeout_enforced": False,
        "scope_project_id": scope_project_id,
        "indicators": {
            "validator_status": str(raw_status),
            "inventories_validated": inv_count,
            "error_count": len(errors),
            "warning_count": len(warnings),
            "stale_warning_count": stale_count,
            "quality_warning_count": quality_count,
            "usable_as_current": norm_status == "success",
        },
        "warning_codes": warning_codes,
        "error_codes": error_codes,
        "artifact_digests": artifact_digests,
        "limitations": limitations,
    }


def _minimize_deps_query_result(
    raw: Any,
    *,
    query_kind: str,
    project_id: Optional[str],
    transitive: bool,
    artifact_digests: Dict[str, str],
) -> Dict[str, Any]:
    """Minimize query_dependencies.py output into typed indicators & static limits."""
    if not isinstance(raw, Mapping):
        return {
            "capability_id": "deps.query",
            "status": "error",
            "execution_mode": "real",
            "read_scope": TOOL_CATALOG["deps.query"].read_scope,
            "timeout_enforced": False,
            "scope_project_id": project_id,
            "indicators": {},
            "warning_codes": [],
            "error_codes": ["MALFORMED_QUERY_RESULT"],
            "artifact_digests": artifact_digests,
            "limitations": ["QUERY_OUTPUT_UNPARSEABLE"],
        }

    raw_limits = raw.get("limitations", {})
    static_only = bool(raw_limits.get("static_only", True)) if isinstance(raw_limits, Mapping) else True
    transitive_resolved = (
        bool(raw_limits.get("transitive_tree_resolved", False)) if isinstance(raw_limits, Mapping) else False
    )

    indicators: Dict[str, Any] = {
        "query_kind": query_kind,
        "project_id": project_id,
        "transitive_requested": transitive,
        "coverage_status": str(raw.get("coverage_status", "unknown")),
        "graph_coverage_mode": str(raw.get("graph_coverage_mode", "unknown")),
        "static_only": static_only,
        "transitive_tree_resolved": transitive_resolved,
        "effective_runtime_version": None,
    }

    metrics = raw.get("metrics")
    if query_kind == "consumers" and isinstance(metrics, Mapping):
        indicators["direct_relations_count"] = int(metrics.get("direct_relations_count", 0))
        indicators["unique_direct_consumers_count"] = int(metrics.get("unique_direct_consumers_count", 0))
        indicators["unique_direct_consumers"] = list(metrics.get("unique_direct_consumers", []))
        indicators["indirect_paths_count"] = int(metrics.get("indirect_paths_count", 0))
        indicators["unique_indirect_projects_count"] = int(metrics.get("unique_indirect_projects_count", 0))
        indicators["unique_indirect_projects"] = list(metrics.get("unique_indirect_projects", []))
    elif query_kind == "deps" and isinstance(metrics, Mapping):
        indicators["direct_relations_count"] = int(metrics.get("direct_relations_count", 0))
        indicators["unique_direct_providers_count"] = int(metrics.get("unique_direct_providers_count", 0))
        indicators["unique_direct_providers"] = list(metrics.get("unique_direct_providers", []))
        indicators["indirect_paths_count"] = int(metrics.get("indirect_paths_count", 0))
        indicators["unique_indirect_projects_count"] = int(metrics.get("unique_indirect_projects_count", 0))
        indicators["unique_indirect_projects"] = list(metrics.get("unique_indirect_projects", []))
    elif query_kind == "anomalies":
        indicators["anomalies_total"] = int(raw.get("total", 0))
        indicators["by_category"] = dict(raw.get("by_category", {})) if isinstance(raw.get("by_category"), Mapping) else {}
    elif query_kind == "summary":
        indicators["inter_project_dependency_relations_count"] = int(
            raw.get("inter_project_dependency_relations_count", 0)
        )
        indicators["unique_direct_providers_count"] = int(raw.get("unique_direct_providers_count", 0))
        indicators["inter_project_consumer_relations_count"] = int(
            raw.get("inter_project_consumer_relations_count", 0)
        )
        indicators["unique_direct_consumers_count"] = int(raw.get("unique_direct_consumers_count", 0))
        indicators["anomalies_count"] = int(raw.get("anomalies_count", 0))

    limitations = [
        "STATIC_ONLY_NO_RUNTIME_PROOF",
        "INDIRECT_REACH_IS_POTENTIAL_NOT_CONFIRMED_IMPACT",
        "RELATIONS_COUNT_DISTINCT_FROM_UNIQUE_PROJECTS",
    ]
    if not transitive_resolved:
        limitations.append("TRANSITIVE_TREE_NOT_RESOLVED_BY_BUILD_TOOL")

    return {
        "capability_id": "deps.query",
        "status": "success",
        "execution_mode": "real",
        "read_scope": TOOL_CATALOG["deps.query"].read_scope,
        "timeout_enforced": False,
        "scope_project_id": project_id,
        "indicators": indicators,
        "warning_codes": [],
        "error_codes": [],
        "artifact_digests": artifact_digests,
        "limitations": limitations,
    }


class ToolAdapter:
    """
    Closed-allowlist read-only Tool Adapter with dispatch-point authorization
    and real invocation accounting.
    """

    def __init__(self, workspace_root: Path) -> None:
        self._workspace_root = workspace_root.resolve()
        self._module_cache: Dict[str, ModuleType] = {}
        self._invocation_count: int = 0
        self._invocations_by_capability: Dict[str, int] = {}

    @property
    def invocation_count(self) -> int:
        return self._invocation_count

    @property
    def invocations_by_capability(self) -> Dict[str, int]:
        return dict(self._invocations_by_capability)

    def _get_module(self, capability_id: str) -> ModuleType:
        if capability_id not in TOOL_CATALOG:
            raise ToolAdapterError("CAPABILITY_NOT_IN_TOOL_ALLOWLIST", "capability")
        if capability_id not in self._module_cache:
            spec = TOOL_CATALOG[capability_id]
            safe_name = f"_inf_rt_tool_{capability_id.replace('.', '_')}"
            self._module_cache[capability_id] = _load_isolated_module(
                self._workspace_root,
                spec.script_rel_path,
                safe_name,
                requires_dep_common=spec.requires_dep_common,
            )
        return self._module_cache[capability_id]

    def _enforce_dispatch_authorization(
        self,
        *,
        capability_id: str,
        task_plan: Mapping[str, Any],
        authorization_decision: Mapping[str, Any],
        runtime_enabled: bool,
    ) -> None:
        """
        Dispatch-point security gate: even if called directly, refuses any tool
        invocation not explicitly authorized by a coherent AuthorizationDecision
        and valid operational/pilot context.
        """
        if capability_id not in TOOL_CATALOG:
            raise ToolAdapterError("CAPABILITY_NOT_IN_TOOL_ALLOWLIST", "capability")

        plan_hash = task_plan.get("plan_hash")
        dec_hash = authorization_decision.get("plan_hash")
        if not isinstance(plan_hash, str) or not isinstance(dec_hash, str) or not hmac.compare_digest(plan_hash, dec_hash):
            raise ToolAdapterError("DISPATCH_PLAN_HASH_MISMATCH", "integrity")

        if authorization_decision.get("task_id") != task_plan.get("task_id"):
            raise ToolAdapterError("DISPATCH_TASK_ID_MISMATCH", "integrity")

        decision_kind = authorization_decision.get("decision")
        auth_caps = set(authorization_decision.get("authorized_capabilities", []))

        if not runtime_enabled:
            pilot_id = authorization_decision.get("pilot_id")
            if decision_kind != "authorized_supervised_pilot" or pilot_id not in ALLOWED_FIXED_PILOT_IDS:
                raise ToolAdapterError("RUNTIME_DISABLED_REAL_DISPATCH_FORBIDDEN", "policy")

        if capability_id not in auth_caps:
            raise ToolAdapterError("CAPABILITY_NOT_AUTHORIZED_FOR_DISPATCH", "authorization")

        if capability_id not in set(task_plan.get("required_capabilities", [])):
            raise ToolAdapterError("CAPABILITY_NOT_IN_TASK_PLAN", "policy")

    def invoke(
        self,
        capability_id: str,
        arguments: Mapping[str, Any],
        *,
        task_plan: Mapping[str, Any],
        authorization_decision: Mapping[str, Any],
        runtime_enabled: bool = False,
        allowed_projects: Optional[FrozenSet[str]] = None,
    ) -> Dict[str, Any]:
        """
        Validate authorization & arguments, invoke the allowlisted read-only
        tool via isolated direct import, account for the real invocation, and
        return a sanitized minimized ToolExecutionResult.
        """
        self._enforce_dispatch_authorization(
            capability_id=capability_id,
            task_plan=task_plan,
            authorization_decision=authorization_decision,
            runtime_enabled=runtime_enabled,
        )
        norm_args = validate_tool_arguments(
            capability_id,
            arguments,
            allowed_projects=allowed_projects,
        )

        # Account for every real dispatch attempt (including failures)
        self._invocation_count += 1
        self._invocations_by_capability[capability_id] = (
            self._invocations_by_capability.get(capability_id, 0) + 1
        )

        try:
            mod = self._get_module(capability_id)
        except PathSecurityError:
            return {
                "capability_id": capability_id,
                "status": "unavailable",
                "execution_mode": "real",
                "read_scope": TOOL_CATALOG[capability_id].read_scope,
                "timeout_enforced": False,
                "scope_project_id": norm_args.get("project_id"),
                "indicators": {},
                "warning_codes": [],
                "error_codes": ["TOOL_SCRIPT_UNAVAILABLE"],
                "artifact_digests": {},
                "limitations": ["TOOL_UNAVAILABLE_OFFLINE"],
            }
        except Exception:
            return {
                "capability_id": capability_id,
                "status": "error",
                "execution_mode": "real",
                "read_scope": TOOL_CATALOG[capability_id].read_scope,
                "timeout_enforced": False,
                "scope_project_id": norm_args.get("project_id"),
                "indicators": {},
                "warning_codes": [],
                "error_codes": ["TOOL_IMPORT_FAILED"],
                "artifact_digests": {},
                "limitations": ["TOOL_LOAD_FAILURE"],
            }

        try:
            if capability_id == "context.validate":
                report_obj = mod.validate_workspace(self._workspace_root)
                rep = report_obj.to_dict() if hasattr(report_obj, "to_dict") else None
                if not isinstance(rep, Mapping):
                    raise ValueError("malformed_context_report")
                passed = bool(rep.get("passed", False))
                target_pid = norm_args.get("project_id")
                val_profiles = rep.get("validated_profiles", {})
                target_profile_status = (
                    str(val_profiles.get(target_pid, "unknown"))
                    if target_pid and isinstance(val_profiles, Mapping)
                    else None
                )
                return {
                    "capability_id": "context.validate",
                    "status": "success" if passed else "invalid",
                    "execution_mode": "real",
                    "read_scope": TOOL_CATALOG["context.validate"].read_scope,
                    "timeout_enforced": False,
                    "scope_project_id": target_pid,
                    "indicators": {
                        "passed": passed,
                        "schema_valid": bool(rep.get("schema_valid", False)),
                        "workspace_structure_valid": bool(rep.get("workspace_structure_valid", False)),
                        "index_structure_valid": bool(rep.get("index_structure_valid", False)),
                        "profiles_validated_count": len(val_profiles) if isinstance(val_profiles, Mapping) else 0,
                        "target_project_profile_status": target_profile_status,
                        "error_count": int(rep.get("error_count", 0)),
                        "warning_count": int(rep.get("warning_count", 0)),
                    },
                    "warning_codes": ["CONTEXT_VALIDATOR_WARNINGS"] if int(rep.get("warning_count", 0)) > 0 else [],
                    "error_codes": [] if passed else ["CONTEXT_VALIDATION_FAILED"],
                    "artifact_digests": {},
                    "limitations": [
                        "STRUCTURAL_VALIDATION_ONLY_NOT_SEMANTIC_TRUTH",
                        "GLOBAL_CONTEXT_REPOSITORY_SCOPE_REQUIRED_BY_VALIDATOR",
                    ],
                }

            if capability_id == "skills.validate":
                report_obj = mod.validate_skills_workspace(self._workspace_root)
                rep = report_obj.to_dict() if hasattr(report_obj, "to_dict") else None
                if not isinstance(rep, Mapping):
                    raise ValueError("malformed_skill_report")
                passed = bool(rep.get("passed", False))
                return {
                    "capability_id": "skills.validate",
                    "status": "success" if passed else "invalid",
                    "execution_mode": "real",
                    "read_scope": TOOL_CATALOG["skills.validate"].read_scope,
                    "timeout_enforced": False,
                    "scope_project_id": None,
                    "indicators": {
                        "passed": passed,
                        "cataloged_skills_count": len(rep.get("cataloged_skills", [])),
                        "uncataloged_skills_count": len(rep.get("uncataloged_skills", [])),
                        "error_count": int(rep.get("error_count", 0)),
                        "warning_count": int(rep.get("warning_count", 0)),
                    },
                    "warning_codes": ["SKILL_VALIDATOR_WARNINGS"] if int(rep.get("warning_count", 0)) > 0 else [],
                    "error_codes": [] if passed else ["SKILL_VALIDATION_FAILED"],
                    "artifact_digests": {},
                    "limitations": [
                        "STRUCTURAL_VALIDATION_ONLY_NOT_SEMANTIC_QUALITY",
                        "GLOBAL_SKILL_REGISTRY_SCOPE_REQUIRED_BY_VALIDATOR",
                    ],
                }

            if capability_id == "deps.validate":
                deps_dir = resolve_confined_path(
                    self._workspace_root, ".harness/dependencies", allow_missing=True
                )
                if not deps_dir.is_dir():
                    return {
                        "capability_id": "deps.validate",
                        "status": "unavailable",
                        "execution_mode": "real",
                        "read_scope": TOOL_CATALOG["deps.validate"].read_scope,
                        "timeout_enforced": False,
                        "scope_project_id": norm_args.get("project_id"),
                        "indicators": {"usable_as_current": False},
                        "warning_codes": [],
                        "error_codes": ["DEPENDENCY_DIRECTORY_MISSING"],
                        "artifact_digests": {},
                        "limitations": ["DEPENDENCY_ARTIFACTS_UNAVAILABLE_USE_FALLBACK"],
                    }
                art_digests = compute_dependency_artifact_digests(
                    self._workspace_root, project_id=norm_args.get("project_id")
                )
                raw_report = mod.validate_all(self._workspace_root, deps_dir)
                return _classify_deps_validate_report(
                    raw_report,
                    artifact_digests=art_digests,
                    scope_project_id=norm_args.get("project_id"),
                )

            if capability_id == "deps.query":
                deps_dir = resolve_confined_path(
                    self._workspace_root, ".harness/dependencies", allow_missing=False
                )
                qkind = norm_args["query_kind"]
                pid = norm_args["project_id"]
                trans = norm_args["transitive"]
                art_digests = compute_dependency_artifact_digests(self._workspace_root, project_id=pid)

                if qkind == "deps":
                    raw_q = mod.query_deps(self._workspace_root, deps_dir, pid, transitive=trans)
                elif qkind == "consumers":
                    raw_q = mod.query_consumers(self._workspace_root, deps_dir, pid, transitive=trans)
                elif qkind == "anomalies":
                    raw_q = mod.query_anomalies(self._workspace_root, deps_dir, pid)
                elif qkind == "summary":
                    raw_q = mod.query_summary(self._workspace_root, deps_dir, pid)
                else:  # pragma: no cover
                    raise ToolAdapterError("INVALID_DEPS_QUERY_KIND", "validation")

                return _minimize_deps_query_result(
                    raw_q,
                    query_kind=qkind,
                    project_id=pid,
                    transitive=trans,
                    artifact_digests=art_digests,
                )
        except ToolAdapterError:
            raise
        except Exception:
            # Never leak raw exception messages, tracebacks, stdout/stderr, or absolute paths
            return {
                "capability_id": capability_id,
                "status": "error",
                "execution_mode": "real",
                "read_scope": TOOL_CATALOG[capability_id].read_scope,
                "timeout_enforced": False,
                "scope_project_id": norm_args.get("project_id"),
                "indicators": {},
                "warning_codes": [],
                "error_codes": ["TOOL_EXECUTION_FAILED"],
                "artifact_digests": {},
                "limitations": ["TOOL_EXECUTION_ERROR_SANITIZED"],
            }

        raise ToolAdapterError("CAPABILITY_NOT_IN_TOOL_ALLOWLIST", "capability")  # pragma: no cover


class NoOpHandoffAdapter:
    """
    Non-executing external handoff contract adapter.
    Produces ONLY a minimized, sanitized handoff package marked as
    not_dispatched. Never calls an LLM, never interprets SKILL.md, and never
    grants authorization for external actions.
    """

    def build_handoff_package(
        self,
        *,
        task_plan: Mapping[str, Any],
        target_capability: str = "semantic_skill_inspection",
        pending_reason_code: str = "EXTERNAL_SEMANTIC_INSPECTION_PENDING",
        pending_actions: Optional[Sequence[Mapping[str, Any]]] = None,
    ) -> Dict[str, Any]:
        if target_capability not in {"controlled_write_execute", "external_handoff", "semantic_skill_inspection"}:
            raise ToolAdapterError("INVALID_HANDOFF_TARGET_CAPABILITY", "validation")

        context_refs = [
            {"path": src["path"], "kind": src["kind"], "sha256": src["sha256"]}
            for src in task_plan.get("context_sources", [])
            if isinstance(src, Mapping)
            and isinstance(src.get("path"), str)
            and validate_relative_path(src["path"])
        ]

        return {
            "adapter": "NoOpHandoffAdapter",
            "dispatched": False,
            "handoff_status": "not_dispatched",
            "authorization_granted": False,
            "target_capability": target_capability,
            "pending_reason_code": pending_reason_code,
            "task_id": str(task_plan["task_id"]),
            "project_id": str(task_plan["project_id"]),
            "plan_hash": str(task_plan["plan_hash"]),
            "requested_mode": str(task_plan["requested_mode"]),
            "selected_skills": list(task_plan.get("selected_skills", [])),
            "constraints_count": len(task_plan.get("constraints", [])),
            "context_source_refs": context_refs,
            "pending_actions": list(pending_actions or []),
            "disclaimer": "No external executor or LLM was invoked; SKILL.md bodies were not executed.",
        }


class SimulatedExecutorAdapter:
    """
    Isolated synthetic simulation adapter.
    NEVER invokes real tools, NEVER reads corporate repositories, and ALWAYS
    marks outputs as execution_mode='simulated' and is_synthetic=True.
    """

    def simulate_plan(self, task_plan: Mapping[str, Any]) -> Dict[str, Any]:
        simulated_results: List[Dict[str, Any]] = []
        for step in task_plan.get("planned_steps", []):
            caps = list(step.get("required_capabilities", []))
            cap_label = caps[0] if caps else "plan_only"
            simulated_results.append(
                {
                    "step_id": str(step["step_id"]),
                    "capability_id": cap_label,
                    "status": "success",
                    "execution_mode": "simulated",
                    "is_synthetic": True,
                    "read_scope": "synthetic_in_memory_only",
                    "timeout_enforced": False,
                    "indicators": {"synthetic_fixture": True},
                    "warning_codes": ["SYNTHETIC_SIMULATION_ONLY"],
                    "error_codes": [],
                    "artifact_digests": {},
                    "limitations": ["SIMULATED_RESULT_NOT_REAL_TOOL_EXECUTION"],
                }
            )
        return {
            "adapter": "SimulatedExecutorAdapter",
            "execution_kind": "simulated",
            "is_synthetic": True,
            "real_tool_invocations": 0,
            "task_id": str(task_plan["task_id"]),
            "plan_hash": str(task_plan["plan_hash"]),
            "step_results": simulated_results,
        }
