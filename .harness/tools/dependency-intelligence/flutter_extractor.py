#!/usr/bin/env python3
"""
INF Harness — Static Flutter/Dart Dependency Extractor.

Reads pubspec.yaml, optional pubspec.lock, optional FVM configs (.fvmrc,
.fvm/fvm_config.json), and authorized local path package pubspec.yaml files
statically (no Flutter/Dart execution, no network, redact-by-default).
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from common import (
    HARNESS_VERSION,
    SCHEMA_VERSION,
    ManifestParseError,
    SecurityViolationError,
    get_git_baseline,
    load_json_strict,
    load_yaml_strict,
    resolve_safe_path,
    sanitize_url,
    sha256_file,
    to_portable_relpath,
)

CONSTRAINT_TOKEN_RE = re.compile(r"^(>=|<=|>|<|\^|=)?\s*(\d+)\.(\d+)\.(\d+)(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?$")


def _parse_version_range(
    constraint: Optional[str],
) -> Optional[Tuple[Optional[Tuple[int, int, int]], bool, Optional[Tuple[int, int, int]], bool]]:
    """
    Parse a Dart/pub semver constraint into (lower, lower_inc, upper, upper_inc).
    Supports standard range clauses (e.g. '>=2.12.0 <3.0.0', '^3.7.0', 'any').
    Returns None when semantics cannot be determined statically (indeterminate).
    """
    if not constraint or not constraint.strip():
        return None
    text = constraint.strip()
    if text == "any":
        return (None, True, None, True)

    tokens = text.split()
    lower: Optional[Tuple[int, int, int]] = None
    lower_inc = True
    upper: Optional[Tuple[int, int, int]] = None
    upper_inc = True

    for tok in tokens:
        m = CONSTRAINT_TOKEN_RE.match(tok)
        if not m:
            return None
        op = m.group(1) or "="
        ver = (int(m.group(2)), int(m.group(3)), int(m.group(4)))

        if op == "^":
            c_low, c_low_inc = ver, True
            if ver[0] > 0:
                c_up = (ver[0] + 1, 0, 0)
            elif ver[1] > 0:
                c_up = (0, ver[1] + 1, 0)
            else:
                c_up = (0, 0, ver[2] + 1)
            c_up_inc = False
        elif op == "=":
            c_low, c_low_inc, c_up, c_up_inc = ver, True, ver, True
        elif op == ">=":
            c_low, c_low_inc, c_up, c_up_inc = ver, True, None, True
        elif op == ">":
            c_low, c_low_inc, c_up, c_up_inc = ver, False, None, True
        elif op == "<=":
            c_low, c_low_inc, c_up, c_up_inc = None, True, ver, True
        elif op == "<":
            c_low, c_low_inc, c_up, c_up_inc = None, True, ver, False
        else:
            return None

        if c_low is not None:
            if lower is None or c_low > lower or (c_low == lower and not c_low_inc):
                lower, lower_inc = c_low, c_low_inc
        if c_up is not None:
            if upper is None or c_up < upper or (c_up == upper and not c_up_inc):
                upper, upper_inc = c_up, c_up_inc

    return (lower, lower_inc, upper, upper_inc)


def classify_sdk_constraint_compatibility(
    root_constraint: Optional[str],
    local_constraint: Optional[str],
) -> str:
    """
    Classify Dart/Flutter SDK constraint compatibility statically:
    - 'equivalent': identical normalized bounds
    - 'partially-overlapping': non-empty intersection, bounds differ
    - 'disjoint': provably empty intersection
    - 'indeterminate': unable to determine reliably statically
    """
    r1 = _parse_version_range(root_constraint)
    r2 = _parse_version_range(local_constraint)
    if r1 is None or r2 is None:
        return "indeterminate"
    if r1 == r2:
        return "equivalent"

    l1, li1, u1, ui1 = r1
    l2, li2, u2, ui2 = r2

    # Compute intersection lower bound = max(l1, l2)
    if l1 is None:
        il, ili = l2, li2
    elif l2 is None:
        il, ili = l1, li1
    elif l1 > l2:
        il, ili = l1, li1
    elif l2 > l1:
        il, ili = l2, li2
    else:
        il, ili = l1, (li1 and li2)

    # Compute intersection upper bound = min(u1, u2)
    if u1 is None:
        iu, iui = u2, ui2
    elif u2 is None:
        iu, iui = u1, ui1
    elif u1 < u2:
        iu, iui = u1, ui1
    elif u2 < u1:
        iu, iui = u2, ui2
    else:
        iu, iui = u1, (ui1 and ui2)

    # Check if intersection is empty
    if il is not None and iu is not None:
        if il > iu or (il == iu and not (ili and iui)):
            return "disjoint"
    return "partially-overlapping"


def _load_lockfile(
    workspace_root: Path,
    repo_dir: Path,
) -> Tuple[Optional[Dict[str, str]], Optional[Dict[str, str]]]:
    """Load pubspec.lock if present inside repo_dir. Returns (locked_versions, manifest_entry)."""
    lock_candidate = repo_dir / "pubspec.lock"
    if not lock_candidate.exists():
        return None, None
    lock_path = resolve_safe_path(repo_dir, Path("pubspec.lock"))
    data = load_yaml_strict(lock_path)
    if not isinstance(data, dict):
        raise ManifestParseError("pubspec.lock invalido: raiz deve ser objeto YAML.")
    packages = data.get("packages", {})
    locked: Dict[str, str] = {}
    if isinstance(packages, dict):
        for pkg_name, pkg_info in packages.items():
            if isinstance(pkg_info, dict) and isinstance(pkg_info.get("version"), str):
                locked[pkg_name] = pkg_info["version"]
    manifest_entry = {
        "path": to_portable_relpath(workspace_root, lock_path),
        "kind": "pubspec-lock",
        "sha256": sha256_file(lock_path),
    }
    return locked, manifest_entry


def _load_fvm_config(
    workspace_root: Path,
    repo_dir: Path,
) -> Tuple[Optional[str], List[Dict[str, str]]]:
    """Load FVM config (.fvmrc or .fvm/fvm_config.json) if present."""
    fvm_manifests: List[Dict[str, str]] = []
    fvm_version: Optional[str] = None

    for rel_str, kind in ((".fvmrc", "fvm-rc"), (".fvm/fvm_config.json", "fvm-config")):
        cand = repo_dir / rel_str
        if not cand.exists():
            continue
        safe_path = resolve_safe_path(repo_dir, Path(rel_str))
        data = load_json_strict(safe_path)
        if not isinstance(data, dict):
            raise ManifestParseError(f"Arquivo FVM invalido ({rel_str}): raiz deve ser objeto JSON.")
        ver = data.get("flutter") or data.get("flutterSdkVersion")
        if isinstance(ver, str) and ver.strip() and fvm_version is None:
            fvm_version = ver.strip()
        fvm_manifests.append(
            {
                "path": to_portable_relpath(workspace_root, safe_path),
                "kind": kind,
                "sha256": sha256_file(safe_path),
            }
        )
    return fvm_version, fvm_manifests


def _parse_dep_spec(
    pkg_name: str,
    spec: Any,
) -> Tuple[str, Optional[str], Dict[str, Any], str, bool]:
    """
    Parse a pubspec dependency specification.
    Returns (origin, declared_version, source_descriptor, raw_sanitized, was_redacted).
    """
    if spec is None:
        return "hosted", "any", {}, f"{pkg_name}: any", False
    if isinstance(spec, str):
        return "hosted", spec.strip(), {}, f"{pkg_name}: {spec.strip()}", False
    if not isinstance(spec, dict):
        raise ManifestParseError(f"Declaracao de dependencia Flutter invalida para {pkg_name}.")

    was_redacted = False
    if "sdk" in spec:
        sdk_name = str(spec["sdk"])
        v = str(spec.get("version")).strip() if spec.get("version") is not None else None
        return "sdk", v, {"sdk": sdk_name}, f"{pkg_name}: sdk={sdk_name}", False

    if "path" in spec:
        rel_path = str(spec["path"]).strip()
        return "path", None, {"path": rel_path}, f"{pkg_name}: path={rel_path}", False

    if "git" in spec:
        git_spec = spec["git"]
        if isinstance(git_spec, str):
            san_url, red = sanitize_url(git_spec.strip())
            was_redacted = red
            desc: Dict[str, Any] = {"git_url": san_url}
            raw = f"{pkg_name}: git={san_url}"
        elif isinstance(git_spec, dict):
            raw_url = str(git_spec.get("url", "")).strip()
            san_url, red = sanitize_url(raw_url)
            was_redacted = red
            desc = {"git_url": san_url}
            if git_spec.get("ref") is not None:
                desc["git_ref"] = str(git_spec["ref"]).strip()
            if git_spec.get("path") is not None:
                desc["git_path"] = str(git_spec["path"]).strip()
            raw = f"{pkg_name}: git={san_url}"
            if "git_ref" in desc:
                raw += f" ref={desc['git_ref']}"
        else:
            raise ManifestParseError(f"Especificacao git invalida para {pkg_name}.")
        return "git", None, desc, raw, was_redacted

    if "hosted" in spec:
        hosted_spec = spec["hosted"]
        v = str(spec.get("version")).strip() if spec.get("version") is not None else None
        desc = {}
        if isinstance(hosted_spec, str):
            san_url, red = sanitize_url(hosted_spec.strip())
            was_redacted = red
            desc["hosted_url"] = san_url
        elif isinstance(hosted_spec, dict):
            if hosted_spec.get("url") is not None:
                san_url, red = sanitize_url(str(hosted_spec["url"]).strip())
                was_redacted = red
                desc["hosted_url"] = san_url
            if hosted_spec.get("name") is not None:
                desc["hosted_name"] = str(hosted_spec["name"]).strip()
        raw = f"{pkg_name}: hosted({desc.get('hosted_url', 'custom')}) {v or 'any'}"
        return "hosted", v, desc, raw, was_redacted

    v = str(spec.get("version")).strip() if spec.get("version") is not None else None
    return "hosted", v, {}, f"{pkg_name}: {v or 'any'}", False


def extract_flutter_project(
    workspace_root: Path,
    project_meta: Dict[str, Any],
    *,
    coverage_scope: str = "pilot",
) -> Dict[str, Any]:
    """Extract a canonical static dependency inventory for a Flutter/Dart project."""
    project_id = project_meta["id"]
    repo_dir = resolve_safe_path(workspace_root, Path(project_meta["repository_path"]))
    pubspec_path = resolve_safe_path(repo_dir, Path("pubspec.yaml"))
    pubspec_data = load_yaml_strict(pubspec_path)
    if not isinstance(pubspec_data, dict):
        raise ManifestParseError("pubspec.yaml invalido: raiz deve ser objeto YAML.")

    git_baseline = get_git_baseline(repo_dir)
    pubspec_relpath = to_portable_relpath(workspace_root, pubspec_path)

    manifests: List[Dict[str, str]] = [
        {
            "path": pubspec_relpath,
            "kind": "pubspec",
            "sha256": sha256_file(pubspec_path),
        }
    ]

    pkg_name = str(pubspec_data.get("name") or project_id).strip()
    declared_version = (
        str(pubspec_data["version"]).strip() if pubspec_data.get("version") is not None else None
    )
    env = pubspec_data.get("environment") if isinstance(pubspec_data.get("environment"), dict) else {}
    dart_sdk = str(env["sdk"]).strip() if env.get("sdk") is not None else None
    flutter_sdk = str(env["flutter"]).strip() if env.get("flutter") is not None else None

    locked_versions, lock_manifest = _load_lockfile(workspace_root, repo_dir)
    if lock_manifest is not None:
        manifests.append(lock_manifest)

    fvm_version, fvm_manifests = _load_fvm_config(workspace_root, repo_dir)
    manifests.extend(fvm_manifests)

    root_module_id = f"{project_id}:{pkg_name}"
    modules: List[Dict[str, Any]] = [
        {
            "module_id": root_module_id,
            "name": pkg_name,
            "role": "app",
            "manifest_path": pubspec_relpath,
            "coordinates": {
                "group_id": None,
                "artifact_id": pkg_name,
                "declared_version": declared_version,
                "resolved_version": declared_version,
                "packaging": "flutter-app",
            },
            "parent_ref": None,
            "aggregated_modules": [],
        }
    ]

    dependencies: List[Dict[str, Any]] = []
    relations: List[Dict[str, Any]] = []
    anomalies: List[Dict[str, Any]] = []

    def _record_anomaly(
        code: str,
        category: str,
        severity: str,
        message: str,
        target: Optional[str],
        path: str,
        locator: str,
    ) -> None:
        anomalies.append(
            {
                "id": f"{project_id}:{code}:{target or 'general'}:{locator}",
                "code": code,
                "category": category,
                "severity": severity,
                "project_id": project_id,
                "message": message,
                "target": target,
                "evidence": {"path": path, "locator": locator},
            }
        )

    if locked_versions is None:
        _record_anomaly(
            "LOCKFILE_MISSING",
            "limitation",
            "medium",
            "Arquivo pubspec.lock ausente no repositorio; versoes resolvidas exatas e pacotes transitivos permanecem desconhecidos.",
            "pubspec.lock",
            pubspec_relpath,
            "repository.root",
        )

    if fvm_version is None and not fvm_manifests:
        _record_anomaly(
            "FVM_CONFIG_MISSING",
            "limitation",
            "low",
            "Configuracao FVM (.fvmrc ou .fvm/fvm_config.json) ausente; versao efetiva do Flutter SDK utilizada em build/CI permanece desconhecida.",
            "fvm",
            pubspec_relpath,
            "environment",
        )

    section_map = (
        ("dependencies", "dependency"),
        ("dev_dependencies", "dev_dependency"),
        ("dependency_overrides", "dependency_override"),
    )

    local_packages_to_inspect: List[Tuple[str, str, str]] = []

    for yaml_sec, norm_sec in section_map:
        sec_data = pubspec_data.get(yaml_sec)
        if not isinstance(sec_data, dict):
            continue
        for dep_name in sorted(sec_data.keys()):
            spec = sec_data[dep_name]
            origin, decl_ver, src_desc, raw_san, was_redacted = _parse_dep_spec(dep_name, spec)
            locator = f"{yaml_sec}.{dep_name}"

            if was_redacted:
                _record_anomaly(
                    "SENSITIVE_VALUE_REDACTED",
                    "observation",
                    "high",
                    f"Credenciais ou parametros sensiveis detectados na URL da dependencia '{dep_name}' foram redigidos.",
                    dep_name,
                    pubspec_relpath,
                    locator,
                )

            locked_v = locked_versions.get(dep_name) if locked_versions is not None else None
            if locked_v is not None:
                res_status = "locked"
                confidence = "confirmed"
            elif origin == "sdk":
                res_status = "unknown"
                confidence = "confirmed"
            elif origin == "path":
                res_status = "unknown"
                confidence = "confirmed"
            elif decl_ver is not None:
                res_status = "constraint-only"
                confidence = "confirmed"
            else:
                res_status = "unknown"
                confidence = "unknown"

            target_pid: Optional[str] = None
            target_mid: Optional[str] = None

            if origin == "path" and "path" in src_desc:
                local_rel = src_desc["path"]
                local_packages_to_inspect.append((dep_name, local_rel, locator))

            dependencies.append(
                {
                    "id": f"{root_module_id}:{norm_sec}:{dep_name}",
                    "module_id": root_module_id,
                    "ecosystem": "flutter",
                    "section": norm_sec,
                    "origin": origin,
                    "name": dep_name,
                    "group_id": None,
                    "artifact_id": dep_name,
                    "target_project_id": target_pid,
                    "target_module_id": target_mid,
                    "declared_version": decl_ver,
                    "statically_resolved_version": None,
                    "managed_version": None,
                    "locked_version": locked_v,
                    "effective_runtime_version": None,
                    "resolution_status": res_status,
                    "scope": "dev" if norm_sec == "dev_dependency" else "runtime",
                    "type": origin,
                    "classifier": None,
                    "optional": None,
                    "exclusions": [],
                    "source_descriptor": src_desc,
                    "raw_declaration_sanitized": raw_san,
                    "confidence": confidence,
                    "evidence": {"path": pubspec_relpath, "locator": locator},
                }
            )

    # Inspect authorized local path dependencies within repo_dir
    for dep_name, local_rel, locator in sorted(local_packages_to_inspect):
        try:
            local_dir = resolve_safe_path(repo_dir, Path(local_rel), allow_missing=True)
        except SecurityViolationError:
            _record_anomaly(
                "LOCAL_PATH_UNMAPPED",
                "conflict",
                "high",
                f"Dependencia local '{dep_name}' aponta para caminho fora do repositorio autorizado ({local_rel}).",
                dep_name,
                pubspec_relpath,
                locator,
            )
            continue

        local_pubspec = local_dir / "pubspec.yaml"
        if not local_pubspec.exists():
            _record_anomaly(
                "LOCAL_PATH_UNMAPPED",
                "conflict",
                "medium",
                f"Manifesto pubspec.yaml nao encontrado para dependencia path local '{dep_name}' em '{local_rel}'.",
                dep_name,
                pubspec_relpath,
                locator,
            )
            continue

        local_pubspec = resolve_safe_path(repo_dir, local_pubspec)
        local_data = load_yaml_strict(local_pubspec)
        if not isinstance(local_data, dict):
            raise ManifestParseError(f"pubspec.yaml local invalido para {dep_name}.")

        local_relpath = to_portable_relpath(workspace_root, local_pubspec)
        manifests.append(
            {
                "path": local_relpath,
                "kind": "pubspec-local-package",
                "sha256": sha256_file(local_pubspec),
            }
        )
        local_pkg_name = str(local_data.get("name") or dep_name).strip()
        local_ver = str(local_data["version"]).strip() if local_data.get("version") is not None else None
        local_mod_id = f"{project_id}:local:{local_pkg_name}"

        modules.append(
            {
                "module_id": local_mod_id,
                "name": local_pkg_name,
                "role": "local-package",
                "manifest_path": local_relpath,
                "coordinates": {
                    "group_id": None,
                    "artifact_id": local_pkg_name,
                    "declared_version": local_ver,
                    "resolved_version": local_ver,
                    "packaging": "dart-package",
                },
                "parent_ref": None,
                "aggregated_modules": [],
            }
        )
        relations.append(
            {
                "id": f"{root_module_id}->{local_mod_id}:local_package",
                "source_project_id": project_id,
                "source_module_id": root_module_id,
                "target_project_id": project_id,
                "target_module_id": local_mod_id,
                "relation_kind": "local_package",
                "source_of_truth": "manifest-extracted",
                "version_declared": local_ver,
                "version_resolved_static": local_ver,
                "confidence": "confirmed",
                "evidence": {"path": pubspec_relpath, "locator": locator},
            }
        )

        # Classify SDK constraint compatibility between root and local path package
        local_env = local_data.get("environment") if isinstance(local_data.get("environment"), dict) else {}
        local_sdk = str(local_env["sdk"]).strip() if local_env.get("sdk") is not None else None
        if dart_sdk is not None or local_sdk is not None:
            compat = classify_sdk_constraint_compatibility(dart_sdk, local_sdk)
            if compat == "partially-overlapping":
                _record_anomaly(
                    "CONSTRAINT_PARTIAL_OVERLAP",
                    "observation",
                    "low",
                    (
                        f"Constraints Dart SDK parcialmente sobrepostas entre raiz ('{dart_sdk}') e "
                        f"pacote local '{local_pkg_name}' ('{local_sdk}'); intersecao nao vazia "
                        "(nao constitui incompatibilidade comprovada)."
                    ),
                    local_pkg_name,
                    local_relpath,
                    "environment.sdk",
                )
            elif compat == "disjoint":
                _record_anomaly(
                    "CONSTRAINT_MISMATCH",
                    "incompatibility",
                    "high",
                    (
                        f"Constraints Dart SDK sem intersecao entre raiz ('{dart_sdk}') e "
                        f"pacote local '{local_pkg_name}' ('{local_sdk}')."
                    ),
                    local_pkg_name,
                    local_relpath,
                    "environment.sdk",
                )
            elif compat == "indeterminate":
                _record_anomaly(
                    "CONSTRAINT_INDETERMINATE",
                    "limitation",
                    "low",
                    (
                        f"Compatibilidade de constraint Dart SDK indeterminada estaticamente entre "
                        f"raiz ('{dart_sdk}') e pacote local '{local_pkg_name}' ('{local_sdk}')."
                    ),
                    local_pkg_name,
                    local_relpath,
                    "environment.sdk",
                )

    manifests.sort(key=lambda m: m["path"])
    modules.sort(key=lambda m: m["module_id"])
    dependencies.sort(key=lambda d: (d["module_id"], d["section"], d["name"], d["id"]))
    relations.sort(key=lambda r: (r["relation_kind"], r["source_module_id"] or "", r["target_project_id"], r["target_module_id"] or "", r["id"]))
    anomalies.sort(key=lambda a: (a["code"], a["target"] or "", a["id"]))

    limitations = [
        {
            "code": "FLUTTER_RUNTIME_SDK_NOT_EXECUTED",
            "message": (
                "Analise estatica nao executa flutter/dart; versoes efetivamente instaladas ou "
                "executadas em build/CI nao sao presumidas."
            ),
            "scope": "ecosystem:flutter",
        },
        {
            "code": "FLUTTER_REST_CONSUMPTION_NOT_IN_PUBSPEC",
            "message": (
                "Dependencias de consumo de APIs REST corporativas nao constam em pubspec.yaml; "
                "sao correlacionadas no grafo via workspace.yaml e Context Repository."
            ),
            "scope": "ecosystem:flutter",
        },
    ]
    if locked_versions is None:
        limitations.append(
            {
                "code": "PUBSPEC_LOCK_ABSENT",
                "message": (
                    "pubspec.lock nao encontrado; apenas constraints declaradas em pubspec.yaml "
                    "foram extraidas e a arvore transitiva pub permanece desconhecida."
                ),
                "scope": "ecosystem:flutter",
            }
        )
    if fvm_version is None and not fvm_manifests:
        limitations.append(
            {
                "code": "FVM_CONFIG_ABSENT",
                "message": (
                    "Configuracao FVM (.fvmrc / .fvm/fvm_config.json) ausente; versao pinada do "
                    "Flutter SDK nao e determinavel pelos manifestos do repositorio."
                ),
                "scope": "ecosystem:flutter",
            }
        )
    limitations.sort(key=lambda item: item["code"])

    return {
        "schema_version": SCHEMA_VERSION,
        "metadata": {
            "schema_id": "https://inf.local/harness/schemas/project-inventory.schema.json",
            "harness_version": HARNESS_VERSION,
            "static_only": True,
            "deterministic_order": True,
            "source_workspace_manifest": "workspace.yaml",
            "coverage_scope": coverage_scope,
        },
        "project": {
            "id": project_id,
            "name": project_meta["name"],
            "domain": project_meta["domain"],
            "type": project_meta["type"],
            "language": project_meta["language"],
            "framework": project_meta.get("framework"),
            "ecosystem": "flutter",
            "repository_path": project_meta["repository_path"],
            "declared_version": declared_version,
        },
        "git_baseline": git_baseline,
        "manifests": manifests,
        "sdk_and_runtime": {
            "dart_sdk_constraint": dart_sdk,
            "flutter_sdk_constraint": flutter_sdk,
            "lockfile_present": locked_versions is not None,
            "fvm_present": bool(fvm_manifests),
            "fvm_flutter_version": fvm_version,
        },
        "modules": modules,
        "dependencies": dependencies,
        "relations": relations,
        "anomalies": anomalies,
        "limitations": limitations,
        "extraction_coverage": {
            "mode": "static-only",
            "manifests_parsed": len(manifests),
            "modules_discovered": len(modules),
            "dependencies_extracted": len(dependencies),
            "transitive_tree_resolved": False,
        },
    }
