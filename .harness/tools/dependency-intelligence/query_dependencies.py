#!/usr/bin/env python3
"""
INF Harness — Read-Only Dependency Intelligence Query CLI.

Queries derived inventories and graph.json offline with structured JSON output
for human inspection, tools, and future skill consumption (context-selection,
impact-analysis).

Subcommands:
  deps      --project <id> [--transitive]
  consumers --project <id> [--transitive]
  anomalies [--project <id>]
  summary   --project <id>
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import deque
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from common import (
    DuplicateKeyError,
    ManifestParseError,
    SAFE_PROJECT_ID_RE,
    SecurityViolationError,
    load_json_strict,
    resolve_safe_path,
)


def _load_graph_and_nodes(
    workspace_root: Path,
    deps_dir: Path,
) -> Tuple[Dict[str, Any], Dict[str, Dict[str, Any]]]:
    graph_path = resolve_safe_path(workspace_root, deps_dir / "graph.json")
    graph = load_json_strict(graph_path)
    nodes = {n["project_id"]: n for n in graph.get("nodes", [])}
    return graph, nodes


def _load_inventory_if_present(
    workspace_root: Path,
    deps_dir: Path,
    project_id: str,
) -> Optional[Dict[str, Any]]:
    inv_candidate = deps_dir / "projects" / f"{project_id}.json"
    if not inv_candidate.exists():
        return None
    inv_path = resolve_safe_path(workspace_root, inv_candidate)
    return load_json_strict(inv_path)


def _validate_project_id(project_id: str, nodes: Dict[str, Dict[str, Any]]) -> None:
    if not SAFE_PROJECT_ID_RE.match(project_id) or project_id not in nodes:
        raise ValueError(
            f"Identificador de projeto invalido ou inexistente no grafo: '{project_id}'."
        )


def _traverse_graph(
    edges: List[Dict[str, Any]],
    start_id: str,
    *,
    direction: str,
    transitive: bool,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """
    Traverse directed edges (consumer -> provider) safely with cycle protection.
    direction == 'deps': follow source -> target (what start_id depends on)
    direction == 'consumers': follow target -> source (who depends on/consumes start_id)
    Returns (direct_edges, indirect_reach_entries).
    """
    adj: Dict[str, List[Dict[str, Any]]] = {}
    for e in edges:
        key = e["source_project_id"] if direction == "deps" else e["target_project_id"]
        adj.setdefault(key, []).append(e)

    direct = sorted(
        adj.get(start_id, []),
        key=lambda e: (e["source_project_id"], e["target_project_id"], e["relation_kind"], e["id"]),
    )

    if not transitive:
        return direct, []

    # BFS collecting deduplicated cycle-free paths of length >= 2
    indirect_by_key: Dict[Tuple[str, Tuple[str, ...]], Dict[str, Any]] = {}
    queue: deque[Tuple[str, List[str], List[Dict[str, Any]]]] = deque()

    for edge in direct:
        nxt = edge["target_project_id"] if direction == "deps" else edge["source_project_id"]
        if nxt == start_id:
            continue
        queue.append((nxt, [start_id, nxt], [edge]))

    while queue:
        curr, node_path, edge_path = queue.popleft()
        for edge in sorted(adj.get(curr, []), key=lambda e: e["id"]):
            nxt = edge["target_project_id"] if direction == "deps" else edge["source_project_id"]
            if nxt in node_path:
                # Cycle prevented
                continue
            new_nodes = node_path + [nxt]
            new_edges = edge_path + [edge]
            if len(new_edges) >= 2:
                key = (nxt, tuple(new_nodes))
                if key not in indirect_by_key:
                    indirect_by_key[key] = {
                        "project_id": nxt,
                        "hops": len(new_edges),
                        "path": new_nodes,
                        "relation_kinds": [ep["relation_kind"] for ep in new_edges],
                        "sources_of_truth": sorted(set(ep["source_of_truth"] for ep in new_edges)),
                        "edge_ids": [ep["id"] for ep in new_edges],
                    }
            queue.append((nxt, new_nodes, new_edges))

    indirect = [indirect_by_key[k] for k in sorted(indirect_by_key.keys())]
    return direct, indirect


def query_deps(
    workspace_root: Path,
    deps_dir: Path,
    project_id: str,
    *,
    transitive: bool = False,
) -> Dict[str, Any]:
    graph, nodes = _load_graph_and_nodes(workspace_root, deps_dir)
    _validate_project_id(project_id, nodes)
    direct, indirect = _traverse_graph(
        graph["edges"], project_id, direction="deps", transitive=transitive
    )
    inv = _load_inventory_if_present(workspace_root, deps_dir, project_id)
    node = nodes[project_id]
    unique_direct_providers = sorted({e["target_project_id"] for e in direct})
    unique_indirect_projects = sorted({i["project_id"] for i in indirect})

    result: Dict[str, Any] = {
        "query": "deps",
        "project_id": project_id,
        "coverage_status": node["coverage_status"],
        "graph_coverage_mode": graph["metadata"]["coverage_mode"],
        "transitive_requested": transitive,
        "metrics": {
            "direct_relations_count": len(direct),
            "unique_direct_providers_count": len(unique_direct_providers),
            "unique_direct_providers": unique_direct_providers,
            "indirect_paths_count": len(indirect),
            "unique_indirect_projects_count": len(unique_indirect_projects),
            "unique_indirect_projects": unique_indirect_projects,
        },
        "direct_relations": direct,
        "indirect_potential_reach": indirect,
        "transitive_disclaimer": (
            "Alcance potencial dentro do grafo estatico conhecido; nao representa arvore "
            "transitiva efetivamente resolvida por Maven/pub nem impacto semantico confirmado."
        ),
        "limitations": (inv["limitations"] if inv else graph["limitations"]),
    }
    if inv is not None:
        result["declared_dependencies_summary"] = {
            "total": len(inv["dependencies"]),
            "by_origin": _count_by(inv["dependencies"], "origin"),
            "by_section": _count_by(inv["dependencies"], "section"),
            "by_resolution_status": _count_by(inv["dependencies"], "resolution_status"),
        }
    return result


def query_consumers(
    workspace_root: Path,
    deps_dir: Path,
    project_id: str,
    *,
    transitive: bool = False,
) -> Dict[str, Any]:
    graph, nodes = _load_graph_and_nodes(workspace_root, deps_dir)
    _validate_project_id(project_id, nodes)
    direct, indirect = _traverse_graph(
        graph["edges"], project_id, direction="consumers", transitive=transitive
    )
    node = nodes[project_id]
    unique_direct_consumers = sorted({e["source_project_id"] for e in direct})
    unique_indirect_projects = sorted({i["project_id"] for i in indirect})
    return {
        "query": "consumers",
        "project_id": project_id,
        "coverage_status": node["coverage_status"],
        "graph_coverage_mode": graph["metadata"]["coverage_mode"],
        "graph_coverage": graph["coverage"],
        "transitive_requested": transitive,
        "metrics": {
            "direct_relations_count": len(direct),
            "unique_direct_consumers_count": len(unique_direct_consumers),
            "unique_direct_consumers": unique_direct_consumers,
            "indirect_paths_count": len(indirect),
            "unique_indirect_projects_count": len(unique_indirect_projects),
            "unique_indirect_projects": unique_indirect_projects,
        },
        "direct_consumers": direct,
        "indirect_potential_consumers": indirect,
        "transitive_disclaimer": (
            "Consumidores indiretos representam alcance potencial no grafo estatico conhecido "
            "(cobertura parcial de piloto); ausencia de consumidor no grafo nao comprova "
            "ausencia absoluta de impacto."
        ),
        "limitations": graph["limitations"],
    }


def query_anomalies(
    workspace_root: Path,
    deps_dir: Path,
    project_id: Optional[str] = None,
) -> Dict[str, Any]:
    graph, nodes = _load_graph_and_nodes(workspace_root, deps_dir)
    if project_id is not None:
        _validate_project_id(project_id, nodes)
        items = [a for a in graph["anomalies"] if a["project_id"] == project_id]
        inv = _load_inventory_if_present(workspace_root, deps_dir, project_id)
        limitations = inv["limitations"] if inv else graph["limitations"]
        cov_status = nodes[project_id]["coverage_status"]
    else:
        items = list(graph["anomalies"])
        limitations = graph["limitations"]
        cov_status = graph["metadata"]["coverage_mode"]

    return {
        "query": "anomalies",
        "project_id": project_id,
        "coverage_status": cov_status,
        "graph_coverage_mode": graph["metadata"]["coverage_mode"],
        "total": len(items),
        "by_category": _count_by(items, "category"),
        "anomalies": items,
        "limitations": limitations,
    }


def query_summary(
    workspace_root: Path,
    deps_dir: Path,
    project_id: str,
) -> Dict[str, Any]:
    graph, nodes = _load_graph_and_nodes(workspace_root, deps_dir)
    _validate_project_id(project_id, nodes)
    node = nodes[project_id]
    inv = _load_inventory_if_present(workspace_root, deps_dir, project_id)
    direct_deps, _ = _traverse_graph(graph["edges"], project_id, direction="deps", transitive=False)
    direct_cons, _ = _traverse_graph(graph["edges"], project_id, direction="consumers", transitive=False)
    proj_anoms = [a for a in graph["anomalies"] if a["project_id"] == project_id]
    unique_providers = sorted({e["target_project_id"] for e in direct_deps})
    unique_consumers = sorted({e["source_project_id"] for e in direct_cons})

    summary: Dict[str, Any] = {
        "query": "summary",
        "project_id": project_id,
        "name": node["name"],
        "domain": node["domain"],
        "ecosystem": node["ecosystem"],
        "coverage_status": node["coverage_status"],
        "declared_version": node["declared_version"],
        "git_commit": node["git_commit"],
        "graph_coverage_mode": graph["metadata"]["coverage_mode"],
        "inter_project_dependency_relations_count": len(direct_deps),
        "unique_direct_providers_count": len(unique_providers),
        "unique_direct_providers": unique_providers,
        "inter_project_consumer_relations_count": len(direct_cons),
        "unique_direct_consumers_count": len(unique_consumers),
        "unique_direct_consumers": unique_consumers,
        "anomalies_count": len(proj_anoms),
        "limitations": inv["limitations"] if inv else graph["limitations"],
    }
    if inv is not None:
        summary["extraction_coverage"] = inv["extraction_coverage"]
        summary["sdk_and_runtime"] = inv["sdk_and_runtime"]
        summary["modules_count"] = len(inv["modules"])
        summary["dependencies_by_origin"] = _count_by(inv["dependencies"], "origin")
        summary["dependencies_by_resolution_status"] = _count_by(
            inv["dependencies"], "resolution_status"
        )
    return summary


def _count_by(items: List[Dict[str, Any]], key: str) -> Dict[str, int]:
    counts: Dict[str, int] = {}
    for item in items:
        val = str(item.get(key, "unknown"))
        counts[val] = counts.get(val, 0) + 1
    return dict(sorted(counts.items()))


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="CLI de consulta read-only sobre os inventarios de Dependency Intelligence."
    )
    parser.add_argument(
        "--workspace",
        type=Path,
        default=Path.cwd(),
        help="Raiz do workspace INF (padrao: diretorio atual).",
    )
    parser.add_argument(
        "--dependencies-dir",
        type=Path,
        default=None,
        help="Diretorio de artefatos derivados (padrao: .harness/dependencies).",
    )

    sub = parser.add_subparsers(dest="command", required=True)

    p_deps = sub.add_parser("deps", help="Consultar dependencias diretas ou transitivas de um projeto.")
    p_deps.add_argument("--project", required=True, help="project_id canonico.")
    p_deps.add_argument("--transitive", action="store_true", help="Incluir alcance transitivo potencial.")

    p_cons = sub.add_parser("consumers", help="Consultar consumidores diretos ou transitivos de um projeto.")
    p_cons.add_argument("--project", required=True, help="project_id canonico.")
    p_cons.add_argument("--transitive", action="store_true", help="Incluir consumidores indiretos potenciais.")

    p_anom = sub.add_parser("anomalies", help="Consultar anomalias e limitacoes registradas.")
    p_anom.add_argument("--project", required=False, default=None, help="Filtrar por project_id.")

    p_sum = sub.add_parser("summary", help="Consultar resumo estruturado de um projeto.")
    p_sum.add_argument("--project", required=True, help="project_id canonico.")

    args = parser.parse_args(argv)
    workspace_root = args.workspace.resolve()
    deps_dir = (args.dependencies_dir or (workspace_root / ".harness" / "dependencies")).resolve()

    try:
        if args.command == "deps":
            out = query_deps(workspace_root, deps_dir, args.project, transitive=args.transitive)
        elif args.command == "consumers":
            out = query_consumers(workspace_root, deps_dir, args.project, transitive=args.transitive)
        elif args.command == "anomalies":
            out = query_anomalies(workspace_root, deps_dir, args.project)
        elif args.command == "summary":
            out = query_summary(workspace_root, deps_dir, args.project)
        else:  # pragma: no cover
            raise ValueError(f"Comando desconhecido: {args.command}")
    except (ValueError, SecurityViolationError, DuplicateKeyError, ManifestParseError) as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1
    except Exception as exc:  # pragma: no cover
        print(f"[ERROR] Erro operacional inesperado: {type(exc).__name__}", file=sys.stderr)
        return 2

    print(json.dumps(out, indent=2, sort_keys=True, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
