#!/usr/bin/env python3
"""
INF Harness — Dependency Extraction Orchestrator CLI.

Orchestrates deterministic, offline, static-only extraction of project
dependency inventories and the derived dependency graph.

Default pilot scope (Prompt 28): gal-service, gal-mobile.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Dict, List

from common import (
    ManifestParseError,
    SecurityViolationError,
    build_maven_coordinate_index,
    load_workspace_catalog,
    write_canonical_json,
)
from flutter_extractor import extract_flutter_project
from graph_builder import build_dependency_graph
from maven_extractor import extract_maven_project

DEFAULT_PILOT_PROJECTS = ["gal-service", "gal-mobile"]


def run_extraction(
    workspace_root: Path,
    project_ids: List[str] | None,
    output_dir: Path,
) -> Dict[str, str]:
    """
    Extract inventories for project_ids (or all workspace projects when None)
    and build graph.json under output_dir.
    Returns mapping of portable relative output path -> SHA-256 hex digest.
    """
    catalog = load_workspace_catalog(workspace_root)
    if project_ids is None:
        selected_ids = sorted(catalog.keys())
    else:
        unknown = [pid for pid in project_ids if pid not in catalog]
        if unknown:
            raise ValueError(f"Projeto(s) desconhecido(s) em workspace.yaml: {', '.join(sorted(unknown))}")
        selected_ids = sorted(set(project_ids))

    coverage_mode = "full" if len(selected_ids) == len(catalog) else "pilot"
    coord_index = build_maven_coordinate_index(workspace_root, catalog)

    inventories: Dict[str, Dict] = {}
    hashes: Dict[str, str] = {}

    for pid in selected_ids:
        meta = catalog[pid]
        if meta["ecosystem"] == "maven":
            inv = extract_maven_project(
                workspace_root, meta, coord_index, coverage_scope=coverage_mode
            )
        elif meta["ecosystem"] == "flutter":
            inv = extract_flutter_project(
                workspace_root, meta, coverage_scope=coverage_mode
            )
        else:
            raise ValueError(f"Ecossistema nao suportado para '{pid}': {meta['ecosystem']}")

        inventories[pid] = inv
        out_path = output_dir / "projects" / f"{pid}.json"
        digest = write_canonical_json(out_path, inv)
        rel = out_path.resolve().relative_to(workspace_root.resolve()).as_posix()
        hashes[rel] = digest

    graph = build_dependency_graph(
        workspace_root,
        catalog,
        inventories,
        coord_index,
        coverage_mode=coverage_mode,
    )
    graph_path = output_dir / "graph.json"
    graph_digest = write_canonical_json(graph_path, graph)
    graph_rel = graph_path.resolve().relative_to(workspace_root.resolve()).as_posix()
    hashes[graph_rel] = graph_digest

    return dict(sorted(hashes.items()))


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Extrator estatico e deterministico de dependencias do INF Harness."
    )
    parser.add_argument(
        "--workspace",
        type=Path,
        default=Path.cwd(),
        help="Raiz do workspace INF (padrao: diretorio atual).",
    )
    parser.add_argument(
        "--projects",
        nargs="+",
        default=None,
        help="Lista opcional de project_id para extracao seletiva (padrao: todos os projetos de workspace.yaml).",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Diretorio de saida dos artefatos derivados (padrao: .harness/dependencies).",
    )
    args = parser.parse_args(argv)

    workspace_root = args.workspace.resolve()
    output_dir = (args.output_dir or (workspace_root / ".harness" / "dependencies")).resolve()

    try:
        hashes = run_extraction(workspace_root, args.projects, output_dir)
    except (SecurityViolationError, ManifestParseError, ValueError) as exc:
        print(f"[ERROR] Falha na extracao: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:  # pragma: no cover
        print(f"[ERROR] Erro operacional inesperado: {type(exc).__name__}", file=sys.stderr)
        return 2

    print(json.dumps({"status": "ok", "artifacts": hashes}, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
