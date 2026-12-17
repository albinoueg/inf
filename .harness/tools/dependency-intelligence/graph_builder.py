#!/usr/bin/env python3
"""
INF Harness — Dependency Graph Builder & Cross-Project Anomaly Aggregator.

Builds a partial (pilot) or full directed dependency graph (consumer -> provider)
preserving relation semantics, source of truth, evidence, coverage status, and
explicit static-analysis limitations.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from common import (
    HARNESS_VERSION,
    SCHEMA_VERSION,
    ManifestParseError,
    SecurityViolationError,
    load_yaml_strict,
    resolve_safe_path,
    sha256_file,
)


def _load_profile_rest_evidence(
    workspace_root: Path,
    source_project_id: str,
    target_project_id: str,
) -> Optional[Dict[str, str]]:
    """
    Look up optional REST integration evidence from the Context Repository PROFILE.yaml
    for an inventoried project without duplicating profile contents.
    """
    rel_profile = Path(".harness/context/projects") / source_project_id / "PROFILE.yaml"
    try:
        profile_path = resolve_safe_path(workspace_root, rel_profile)
        prof = load_yaml_strict(profile_path)
    except (SecurityViolationError, ManifestParseError):
        return None
    if not isinstance(prof, dict):
        return None
    internal_deps = prof.get("dependencies", {}).get("internal", [])
    if isinstance(internal_deps, list):
        for dep in internal_deps:
            if (
                isinstance(dep, dict)
                and dep.get("project_id") == target_project_id
                and dep.get("relation_type") == "rest-api"
            ):
                return {
                    "path": rel_profile.as_posix(),
                    "locator": f"dependencies.internal[project_id={target_project_id}]",
                }
    return None


def _lookup_referenced_project_identity(
    workspace_root: Path,
    project_id: str,
    coord_index: Dict[str, Dict[str, Any]],
) -> Tuple[Optional[str], Optional[Dict[str, str]]]:
    """
    Recognize observed version and coordinate evidence for a referenced (non-inventoried)
    project from canonical sources (POM identity header or workspace.yaml) without
    performing full inventory extraction.
    """
    # Check Maven coordinate index first (prefers root coordinate where module_id matches artifact)
    for _, info in sorted(coord_index.items()):
        if info["project_id"] == project_id and info["evidence"]["path"].endswith("/pom.xml"):
            parts = info["evidence"]["path"].split("/")
            # Root pom has 4 parts: projects/{domain}/{repo}/pom.xml
            if len(parts) == 4:
                return info.get("observed_version"), info["evidence"]
    for _, info in sorted(coord_index.items()):
        if info["project_id"] == project_id:
            return info.get("observed_version"), info["evidence"]
    return None, {"path": "workspace.yaml", "locator": f"domains.*.projects[id={project_id}]"}


def build_dependency_graph(
    workspace_root: Path,
    catalog: Dict[str, Dict[str, Any]],
    inventories: Dict[str, Dict[str, Any]],
    coord_index: Dict[str, Dict[str, Any]],
    *,
    coverage_mode: str = "pilot",
) -> Dict[str, Any]:
    """Build the canonical dependency graph JSON object."""
    inventoried_ids = sorted(inventories.keys())
    referenced_ids: Set[str] = set()
    edges: List[Dict[str, Any]] = []
    seen_edge_ids: Set[str] = set()
    anomalies: List[Dict[str, Any]] = []
    consulted_sources: Dict[str, str] = {}

    ws_path = resolve_safe_path(workspace_root, Path("workspace.yaml"))
    consulted_sources["workspace.yaml"] = sha256_file(ws_path)

    def _add_edge(edge: Dict[str, Any]) -> None:
        if edge["id"] in seen_edge_ids:
            return
        seen_edge_ids.add(edge["id"])
        edges.append(edge)
        for pid in (edge["source_project_id"], edge["target_project_id"]):
            if pid not in inventories and pid in catalog:
                referenced_ids.add(pid)

    # 1. Manifest-extracted inter-project relations from inventoried projects
    #    (intra-project structural relations stay in project inventories;
    #     graph.json focuses on inter-project relations while keeping exact module provenance)
    for pid in inventoried_ids:
        inv = inventories[pid]
        src_domain = catalog[pid]["domain"]
        anomalies.extend(inv.get("anomalies", []))

        for rel in inv.get("relations", []):
            tgt_pid = rel["target_project_id"]
            if tgt_pid == pid:
                # Intra-project module aggregation / parent inheritance / local_package
                # are kept inside each project inventory; do not pollute inter-project graph edges.
                continue
            tgt_domain = catalog[tgt_pid]["domain"] if tgt_pid in catalog else "unknown"
            tgt_obs_ver, _ = _lookup_referenced_project_identity(workspace_root, tgt_pid, coord_index)
            if tgt_pid in inventories:
                tgt_obs_ver = inventories[tgt_pid]["project"].get("declared_version")

            edge_id = (
                f"{rel['source_project_id']}:{rel['source_module_id'] or 'root'}"
                f"->{tgt_pid}:{rel['target_module_id'] or 'root'}:{rel['relation_kind']}"
            )
            _add_edge(
                {
                    "id": edge_id,
                    "source_project_id": rel["source_project_id"],
                    "source_module_id": rel["source_module_id"],
                    "target_project_id": tgt_pid,
                    "target_module_id": rel["target_module_id"],
                    "relation_kind": rel["relation_kind"],
                    "cross_domain": src_domain != tgt_domain,
                    "source_of_truth": rel["source_of_truth"],
                    "version_declared": rel["version_declared"],
                    "version_resolved_static": rel["version_resolved_static"],
                    "target_observed_version": tgt_obs_ver,
                    "confidence": rel["confidence"],
                    "evidence": [rel["evidence"]],
                }
            )

        # 2. Workspace-declared non-build relations (e.g., REST APIs) for inventoried projects
        for wdep in catalog[pid].get("dependencies", []):
            tgt_pid = wdep.get("project")
            dep_type = wdep.get("type")
            if not tgt_pid or tgt_pid not in catalog:
                continue
            if dep_type != "rest-api":
                # Build relations are extracted directly from manifests above
                continue
            tgt_domain = catalog[tgt_pid]["domain"]
            ev_list = [
                {
                    "path": "workspace.yaml",
                    "locator": f"domains.{src_domain}.projects[id={pid}].dependencies[project={tgt_pid}]",
                }
            ]
            prof_ev = _load_profile_rest_evidence(workspace_root, pid, tgt_pid)
            source_truth = "workspace-declared"
            if prof_ev is not None:
                ev_list.append(prof_ev)
                source_truth = "context-profile"
                prof_file = resolve_safe_path(workspace_root, Path(prof_ev["path"]))
                consulted_sources[prof_ev["path"]] = sha256_file(prof_file)

            tgt_obs_ver = (
                inventories[tgt_pid]["project"].get("declared_version")
                if tgt_pid in inventories
                else _lookup_referenced_project_identity(workspace_root, tgt_pid, coord_index)[0]
            )
            ws_status = wdep.get("status", "confirmed")
            confidence = ws_status if ws_status in ("confirmed", "inferred", "pending-verification", "unknown", "conflicting", "stale") else "confirmed"

            edge_id = f"{pid}:root->{tgt_pid}:root:rest_api"
            _add_edge(
                {
                    "id": edge_id,
                    "source_project_id": pid,
                    "source_module_id": None,
                    "target_project_id": tgt_pid,
                    "target_module_id": None,
                    "relation_kind": "rest_api",
                    "cross_domain": src_domain != tgt_domain,
                    "source_of_truth": source_truth,
                    "version_declared": None,
                    "version_resolved_static": None,
                    "target_observed_version": tgt_obs_ver,
                    "confidence": confidence,
                    "evidence": ev_list,
                }
            )

    referenced_sorted = sorted(referenced_ids)
    uncovered_sorted = sorted(
        pid for pid in catalog.keys() if pid not in inventories and pid not in referenced_ids
    )

    # Build nodes for all workspace projects with explicit coverage_status
    nodes: List[Dict[str, Any]] = []
    for pid in sorted(catalog.keys()):
        meta = catalog[pid]
        if pid in inventories:
            inv = inventories[pid]
            nodes.append(
                {
                    "project_id": pid,
                    "name": meta["name"],
                    "domain": meta["domain"],
                    "ecosystem": meta["ecosystem"],
                    "coverage_status": "inventoried",
                    "declared_version": inv["project"]["declared_version"],
                    "git_commit": inv["git_baseline"]["commit"],
                    "inventory_path": f".harness/dependencies/projects/{pid}.json",
                    "coordinate_evidence": {
                        "path": inv["manifests"][0]["path"],
                        "locator": "manifest.root",
                    },
                }
            )
        elif pid in referenced_ids:
            obs_ver, coord_ev = _lookup_referenced_project_identity(workspace_root, pid, coord_index)
            nodes.append(
                {
                    "project_id": pid,
                    "name": meta["name"],
                    "domain": meta["domain"],
                    "ecosystem": meta["ecosystem"],
                    "coverage_status": "referenced",
                    "declared_version": obs_ver,
                    "git_commit": None,
                    "inventory_path": None,
                    "coordinate_evidence": coord_ev,
                }
            )
        else:
            nodes.append(
                {
                    "project_id": pid,
                    "name": meta["name"],
                    "domain": meta["domain"],
                    "ecosystem": meta["ecosystem"],
                    "coverage_status": "uncovered",
                    "declared_version": None,
                    "git_commit": None,
                    "inventory_path": None,
                    "coordinate_evidence": {
                        "path": "workspace.yaml",
                        "locator": f"domains.{meta['domain']}.projects[id={pid}]",
                    },
                }
            )

    edges.sort(
        key=lambda e: (
            e["source_project_id"],
            e["target_project_id"],
            e["relation_kind"],
            e["id"],
        )
    )
    anomalies.sort(key=lambda a: (a["project_id"], a["code"], a["target"] or "", a["id"]))

    limitations = [
        {
            "code": "GRAPH_TRANSITIVE_IS_POTENTIAL_REACH_ONLY",
            "message": (
                "Caminhos transitivos no grafo representam alcance potencial entre projetos "
                "no grafo estatico conhecido, NAO uma arvore transitiva efetivamente resolvida "
                "pelo Maven ou pub nem impacto semântico comprovado."
            ),
            "scope": "graph:traversal",
        },
        {
            "code": "STATIC_EXTRACTION_NO_BUILD_EXECUTION",
            "message": (
                "Nenhuma ferramenta de build (Maven, Flutter, Dart) foi executada; artefatos "
                "corporativos externos e dependencias transitivas de terceiros nao sao resolvidos."
            ),
            "scope": "graph:global",
        },
    ]
    if coverage_mode == "pilot":
        limitations.append(
            {
                "code": "PILOT_PARTIAL_COVERAGE",
                "message": (
                    f"Cobertura parcial de piloto: apenas {len(inventoried_ids)} de {len(catalog)} "
                    "projetos do workspace foram inventariados; projetos referenciados possuem "
                    "identidade verificada por fonte canonica sem inventario completo."
                ),
                "scope": "graph:coverage",
            }
        )
    else:
        limitations.append(
            {
                "code": "WORKSPACE_FULL_COVERAGE_NOT_EXTERNAL_RESOLUTION",
                "message": (
                    f"Cobertura integral do workspace ({len(inventoried_ids)}/{len(catalog)} projetos "
                    "declarados em workspace.yaml); nao equivale a resolucao completa de dependencias "
                    "transitivas externas, artefatos corporativos fora do workspace ou consumidores externos."
                ),
                "scope": "graph:coverage",
            }
        )
    limitations.sort(key=lambda item: item["code"])

    source_hashes = [
        {"path": p, "sha256": h} for p, h in sorted(consulted_sources.items())
    ]

    return {
        "schema_version": SCHEMA_VERSION,
        "metadata": {
            "schema_id": "https://inf.local/harness/schemas/dependency-graph.schema.json",
            "harness_version": HARNESS_VERSION,
            "static_only": True,
            "deterministic_order": True,
            "source_workspace_manifest": "workspace.yaml",
            "coverage_mode": coverage_mode,
        },
        "source_hashes": source_hashes,
        "coverage": {
            "inventoried_projects": inventoried_ids,
            "referenced_projects": referenced_sorted,
            "uncovered_projects": uncovered_sorted,
            "total_workspace_projects": len(catalog),
        },
        "nodes": nodes,
        "edges": edges,
        "anomalies": anomalies,
        "limitations": limitations,
    }
