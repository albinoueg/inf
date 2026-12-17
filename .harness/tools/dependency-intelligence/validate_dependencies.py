#!/usr/bin/env python3
"""
INF Harness — Dependency Intelligence Validator (Fail-Closed, Offline).

Validates derived project inventories (.harness/dependencies/projects/*.json)
and the dependency graph (.harness/dependencies/graph.json) against JSON
Schemas Draft 2020-12 plus semantic integrity, path safety, determinism, and
staleness checks (separating structural errors from quality warnings).

Exit codes:
  0 - Valid (0 structural/semantic errors; quality warnings may be present).
  1 - One or more structural/semantic validation errors found.
  2 - Operational error (missing files, invalid arguments).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

try:
    from jsonschema import Draft202012Validator
    from referencing import Registry
    from referencing.exceptions import NoSuchResource
except ImportError as exc:  # pragma: no cover
    print(
        f"[ERROR] Dependencia obrigatoria ausente ({exc.name}). "
        "Modo offline fail-closed requer PyYAML, jsonschema e referencing.",
        file=sys.stderr,
    )
    sys.exit(2)

from common import (
    DuplicateKeyError,
    ManifestParseError,
    SecurityViolationError,
    get_git_baseline,
    load_json_strict,
    load_workspace_catalog,
    resolve_safe_path,
    sha256_file,
    validate_relative_portable_path,
)


def _offline_retrieve(uri: str) -> Any:
    """Fail-closed referencing retriever that blocks any external/remote $ref."""
    raise NoSuchResource(ref=uri)


def _build_offline_validator(schema_path: Path) -> Draft202012Validator:
    schema = load_json_strict(schema_path)
    if not isinstance(schema, dict):
        raise ManifestParseError(f"Schema invalido: {schema_path.name}")
    Draft202012Validator.check_schema(schema)
    registry = Registry(retrieve=_offline_retrieve)
    return Draft202012Validator(schema, registry=registry)


def _check_portable_path(
    label: str,
    path_str: Any,
    errors: List[str],
) -> None:
    if not isinstance(path_str, str) or not validate_relative_portable_path(path_str):
        errors.append(f"[PATH] Caminho invalido ou nao portavel em {label}.")


def validate_project_inventory(
    workspace_root: Path,
    inventory_path: Path,
    validator: Draft202012Validator,
    catalog: Dict[str, Dict[str, Any]],
) -> Tuple[List[str], List[str], Dict[str, Any] | None]:
    """Validate a single project inventory JSON file. Returns (errors, warnings, data)."""
    errors: List[str] = []
    warnings: List[str] = []

    try:
        safe_inv = resolve_safe_path(workspace_root, inventory_path)
        data = load_json_strict(safe_inv)
    except (SecurityViolationError, DuplicateKeyError, ManifestParseError) as exc:
        errors.append(f"[LOAD] {inventory_path.name}: {exc}")
        return errors, warnings, None

    if not isinstance(data, dict):
        errors.append(f"[SCHEMA] {inventory_path.name}: raiz JSON deve ser objeto.")
        return errors, warnings, None

    # JSON Schema Draft 2020-12 validation (sanitized: never echo raw values)
    for err in sorted(validator.iter_errors(data), key=lambda e: list(e.absolute_path)):
        loc = ".".join(str(p) for p in err.absolute_path) or "<root>"
        errors.append(
            f"[SCHEMA] {inventory_path.name} em '{loc}': violacao de regra '{err.validator}'."
        )

    if errors:
        return errors, warnings, data

    pid = data["project"]["id"]
    if pid not in catalog:
        errors.append(f"[IDENTITY] {inventory_path.name}: project_id '{pid}' inexistente em workspace.yaml.")
    else:
        expected_repo = catalog[pid]["repository_path"]
        if data["project"]["repository_path"] != expected_repo:
            errors.append(
                f"[IDENTITY] {inventory_path.name}: repository_path diverge de workspace.yaml."
            )
        if inventory_path.stem != pid:
            errors.append(
                f"[IDENTITY] {inventory_path.name}: nome do arquivo deve corresponder ao project_id '{pid}'."
            )

    _check_portable_path(f"{pid}.project.repository_path", data["project"]["repository_path"], errors)

    for m in data["manifests"]:
        _check_portable_path(f"{pid}.manifests[].path", m["path"], errors)

    module_ids: Set[str] = set()
    for mod in data["modules"]:
        mid = mod["module_id"]
        if mid in module_ids:
            errors.append(f"[INTEGRITY] {pid}: module_id duplicado '{mid}'.")
        module_ids.add(mid)
        _check_portable_path(f"{pid}.modules[{mid}].manifest_path", mod["manifest_path"], errors)

    dep_ids: Set[str] = set()
    for dep in data["dependencies"]:
        did = dep["id"]
        if did in dep_ids:
            errors.append(f"[INTEGRITY] {pid}: dependency id duplicado '{did}'.")
        dep_ids.add(did)
        if dep["module_id"] not in module_ids:
            errors.append(f"[INTEGRITY] {pid}: dependencia referencia module_id inexistente '{dep['module_id']}'.")
        if dep["effective_runtime_version"] is not None:
            errors.append(
                f"[SEMANTICS] {pid}: effective_runtime_version deve ser null em modo static-only ('{did}')."
            )
        res_status = dep["resolution_status"]
        conf = dep["confidence"]
        if res_status == "unresolved" and conf == "confirmed":
            errors.append(
                f"[SEMANTICS] {pid}: dependencia '{did}' com resolution_status='unresolved' nao pode ter confidence='confirmed'."
            )
        if res_status == "circular-property" and conf == "confirmed":
            errors.append(
                f"[SEMANTICS] {pid}: dependencia '{did}' com resolution_status='circular-property' nao pode ter confidence='confirmed'."
            )
        if res_status == "locked" and dep["locked_version"] is None:
            errors.append(
                f"[SEMANTICS] {pid}: dependencia '{did}' com resolution_status='locked' exige locked_version."
            )
        if dep["target_project_id"] is not None and dep["target_project_id"] not in catalog:
            errors.append(
                f"[INTEGRITY] {pid}: target_project_id desconhecido '{dep['target_project_id']}'."
            )
        _check_portable_path(f"{pid}.dependencies[{did}].evidence.path", dep["evidence"]["path"], errors)

    for rel in data["relations"]:
        if rel["target_project_id"] not in catalog:
            errors.append(
                f"[INTEGRITY] {pid}: relacao aponta para target_project_id desconhecido '{rel['target_project_id']}'."
            )
        _check_portable_path(f"{pid}.relations[{rel['id']}].evidence.path", rel["evidence"]["path"], errors)

    for anom in data["anomalies"]:
        _check_portable_path(f"{pid}.anomalies[{anom['id']}].evidence.path", anom["evidence"]["path"], errors)
        warnings.append(f"[QUALITY] {pid}: anomalia '{anom['code']}' ({anom['category']}/{anom['severity']}).")

    # Staleness checks (quality warnings, not structural errors; strictly read-only)
    if pid in catalog:
        repo_path = workspace_root / catalog[pid]["repository_path"]
        if repo_path.exists():
            live_git = get_git_baseline(repo_path)
            recorded_commit = data["git_baseline"]["commit"]
            if (
                live_git["commit"] != "unknown"
                and recorded_commit != "unknown"
                and live_git["commit"] != recorded_commit
            ):
                warnings.append(
                    f"[STALE] {pid}: inventario desatualizado em relacao ao HEAD atual do repositorio."
                )
            if live_git["working_tree_state"] == "dirty":
                warnings.append(
                    f"[STALE] {pid}: repositorio possui alteracoes locais nao commitadas (working tree dirty)."
                )
        for m in data["manifests"]:
            try:
                m_path = resolve_safe_path(workspace_root, Path(m["path"]))
                live_hash = sha256_file(m_path)
                if live_hash != m["sha256"]:
                    warnings.append(
                        f"[STALE] {pid}: manifesto '{m['path']}' alterado em relacao ao SHA-256 registrado."
                    )
            except (SecurityViolationError, ManifestParseError):
                warnings.append(
                    f"[STALE] {pid}: manifesto '{m['path']}' ausente ou inacessivel para verificacao de hash."
                )

        # Detect previously absent Flutter lockfile/FVM files that now exist on disk
        if data["project"]["ecosystem"] == "flutter" and repo_path.exists():
            recorded_paths = {m["path"] for m in data["manifests"]}
            sdk_rt = data.get("sdk_and_runtime", {})
            for optional_rel, flag_key in (
                ("pubspec.lock", "lockfile_present"),
                (".fvmrc", "fvm_present"),
                (".fvm/fvm_config.json", "fvm_present"),
            ):
                cand = repo_path / optional_rel
                portable_cand = f"{catalog[pid]['repository_path']}/{optional_rel}".strip("/")
                if cand.exists() and portable_cand not in recorded_paths:
                    warnings.append(
                        f"[STALE] {pid}: arquivo relevante '{portable_cand}' passou a existir apos a extracao "
                        f"({flag_key}={sdk_rt.get(flag_key)})."
                    )

    return errors, warnings, data


def validate_graph(
    workspace_root: Path,
    graph_path: Path,
    validator: Draft202012Validator,
    catalog: Dict[str, Dict[str, Any]],
    loaded_inventories: Dict[str, Dict[str, Any]],
) -> Tuple[List[str], List[str]]:
    """Validate graph.json structurally and semantically."""
    errors: List[str] = []
    warnings: List[str] = []

    try:
        safe_graph = resolve_safe_path(workspace_root, graph_path)
        data = load_json_strict(safe_graph)
    except (SecurityViolationError, DuplicateKeyError, ManifestParseError) as exc:
        errors.append(f"[LOAD] {graph_path.name}: {exc}")
        return errors, warnings

    if not isinstance(data, dict):
        errors.append(f"[SCHEMA] {graph_path.name}: raiz JSON deve ser objeto.")
        return errors, warnings

    for err in sorted(validator.iter_errors(data), key=lambda e: list(e.absolute_path)):
        loc = ".".join(str(p) for p in err.absolute_path) or "<root>"
        errors.append(
            f"[SCHEMA] {graph_path.name} em '{loc}': violacao de regra '{err.validator}'."
        )

    if errors:
        return errors, warnings

    node_by_id: Dict[str, Dict[str, Any]] = {}
    for node in data["nodes"]:
        pid = node["project_id"]
        if pid in node_by_id:
            errors.append(f"[GRAPH] node duplicado: '{pid}'.")
        if pid not in catalog:
            errors.append(f"[GRAPH] node '{pid}' inexistente em workspace.yaml.")
        node_by_id[pid] = node
        if node["inventory_path"] is not None:
            _check_portable_path(f"graph.nodes[{pid}].inventory_path", node["inventory_path"], errors)
        if node["coordinate_evidence"] is not None:
            _check_portable_path(
                f"graph.nodes[{pid}].coordinate_evidence.path",
                node["coordinate_evidence"]["path"],
                errors,
            )

    cov = data["coverage"]
    inv_nodes = sorted(p for p, n in node_by_id.items() if n["coverage_status"] == "inventoried")
    ref_nodes = sorted(p for p, n in node_by_id.items() if n["coverage_status"] == "referenced")
    unc_nodes = sorted(p for p, n in node_by_id.items() if n["coverage_status"] == "uncovered")

    if sorted(cov["inventoried_projects"]) != inv_nodes:
        errors.append("[GRAPH] coverage.inventoried_projects diverge dos nodes.")
    if sorted(cov["referenced_projects"]) != ref_nodes:
        errors.append("[GRAPH] coverage.referenced_projects diverge dos nodes.")
    if sorted(cov["uncovered_projects"]) != unc_nodes:
        errors.append("[GRAPH] coverage.uncovered_projects diverge dos nodes.")
    if cov["total_workspace_projects"] != len(catalog):
        errors.append("[GRAPH] coverage.total_workspace_projects diverge de workspace.yaml.")
    if sorted(loaded_inventories.keys()) != inv_nodes:
        errors.append("[GRAPH] projetos inventariados em disco divergem de graph.json.")

    edge_ids: Set[str] = set()
    for edge in data["edges"]:
        eid = edge["id"]
        if eid in edge_ids:
            errors.append(f"[GRAPH] edge id duplicado: '{eid}'.")
        edge_ids.add(eid)
        if edge["source_project_id"] not in node_by_id:
            errors.append(f"[GRAPH] edge '{eid}' possui source_project_id inexistente.")
        if edge["target_project_id"] not in node_by_id:
            errors.append(f"[GRAPH] edge '{eid}' possui target_project_id inexistente.")
        for ev in edge["evidence"]:
            _check_portable_path(f"graph.edges[{eid}].evidence.path", ev["path"], errors)

    for anom in data["anomalies"]:
        _check_portable_path(f"graph.anomalies[{anom['id']}].evidence.path", anom["evidence"]["path"], errors)

    # Check graph source_hashes staleness (workspace.yaml and consulted PROFILE.yaml files)
    for src in data.get("source_hashes", []):
        _check_portable_path(f"graph.source_hashes[{src['path']}]", src["path"], errors)
        try:
            src_path = resolve_safe_path(workspace_root, Path(src["path"]))
            if sha256_file(src_path) != src["sha256"]:
                warnings.append(
                    f"[STALE] graph: fonte '{src['path']}' alterada em relacao ao SHA-256 registrado."
                )
        except (SecurityViolationError, ManifestParseError):
            warnings.append(
                f"[STALE] graph: fonte '{src['path']}' ausente ou inacessivel para verificacao de hash."
            )

    return errors, warnings


def validate_all(
    workspace_root: Path,
    dependencies_dir: Path,
) -> Dict[str, Any]:
    """Run full fail-closed validation of schemas, inventories, and graph."""
    catalog = load_workspace_catalog(workspace_root)
    schemas_dir = dependencies_dir / "schemas"
    inv_schema_path = resolve_safe_path(workspace_root, schemas_dir / "project-inventory.schema.json")
    graph_schema_path = resolve_safe_path(workspace_root, schemas_dir / "dependency-graph.schema.json")

    inv_validator = _build_offline_validator(inv_schema_path)
    graph_validator = _build_offline_validator(graph_schema_path)

    projects_dir = resolve_safe_path(workspace_root, dependencies_dir / "projects")
    inv_files = sorted(projects_dir.glob("*.json"))
    if not inv_files:
        return {
            "status": "FAIL",
            "errors": ["[LOAD] Nenhum inventario de projeto encontrado em projects/."],
            "warnings": [],
            "inventories_validated": 0,
        }

    all_errors: List[str] = []
    all_warnings: List[str] = []
    loaded_inventories: Dict[str, Dict[str, Any]] = {}

    for inv_file in inv_files:
        errs, warns, data = validate_project_inventory(
            workspace_root, inv_file, inv_validator, catalog
        )
        all_errors.extend(errs)
        all_warnings.extend(warns)
        if data is not None and not errs:
            loaded_inventories[data["project"]["id"]] = data

    graph_path = dependencies_dir / "graph.json"
    g_errs, g_warns = validate_graph(
        workspace_root, graph_path, graph_validator, catalog, loaded_inventories
    )
    all_errors.extend(g_errs)
    all_warnings.extend(g_warns)

    return {
        "status": "PASS" if not all_errors else "FAIL",
        "inventories_validated": len(inv_files),
        "error_count": len(all_errors),
        "warning_count": len(all_warnings),
        "errors": all_errors,
        "warnings": all_warnings,
    }


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validador offline fail-closed dos artefatos de Dependency Intelligence."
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
    args = parser.parse_args(argv)

    workspace_root = args.workspace.resolve()
    deps_dir = (args.dependencies_dir or (workspace_root / ".harness" / "dependencies")).resolve()

    try:
        report = validate_all(workspace_root, deps_dir)
    except (SecurityViolationError, DuplicateKeyError, ManifestParseError, ValueError) as exc:
        print(f"[ERROR] Falha operacional na validacao: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:  # pragma: no cover
        print(f"[ERROR] Erro operacional inesperado: {type(exc).__name__}", file=sys.stderr)
        return 2

    print(json.dumps(report, indent=2, sort_keys=True, ensure_ascii=False))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
