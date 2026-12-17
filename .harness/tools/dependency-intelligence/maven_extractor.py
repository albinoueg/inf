#!/usr/bin/env python3
"""
INF Harness — Static Maven Dependency Extractor.

Reads root and module pom.xml files statically (no Maven execution, no network,
no DTD/ENTITY XML, redact-by-default for profiles and sensitive property keys).
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from common import (
    HARNESS_VERSION,
    MAVEN_NS,
    SCHEMA_VERSION,
    ManifestParseError,
    SecurityViolationError,
    get_git_baseline,
    is_sensitive_key,
    parse_xml_safe,
    resolve_safe_path,
    sha256_file,
    to_portable_relpath,
)

PROP_PATTERN = re.compile(r"\$\{([^}]+)\}")
SEFAZ_GROUPS = ("br.gov.go.sefaz", "br.gov.go.economia")


def _xml_text(el: ET.Element, tag: str) -> Optional[str]:
    node = el.find(f"m:{tag}", MAVEN_NS)
    if node is None:
        node = el.find(tag)
    if node is not None and node.text is not None:
        txt = node.text.strip()
        return txt if txt else None
    return None


def _xml_find(el: ET.Element, path: str) -> Optional[ET.Element]:
    node = el.find(path, MAVEN_NS)
    if node is None:
        node = el.find(path.replace("m:", ""))
    return node


def _xml_findall(el: ET.Element, path: str) -> List[ET.Element]:
    nodes = el.findall(path, MAVEN_NS)
    if not nodes:
        nodes = el.findall(path.replace("m:", ""))
    return nodes


def _extract_properties_sanitized(pom_el: ET.Element) -> Tuple[Dict[str, str], int]:
    """
    Extract <properties> from a POM, redacting any sensitive key names.
    Profile properties are intentionally NOT extracted for values.
    """
    props: Dict[str, str] = {}
    redacted_count = 0
    props_el = _xml_find(pom_el, "m:properties")
    if props_el is not None:
        for ch in props_el:
            tag = ch.tag.split("}")[-1]
            if is_sensitive_key(tag):
                redacted_count += 1
                continue
            props[tag] = (ch.text or "").strip()
    return props, redacted_count


def _extract_profile_names_and_counts(pom_el: ET.Element) -> Tuple[List[str], int]:
    """Extract profile IDs only (never property values) and count skipped profile properties."""
    names: List[str] = []
    skipped_props = 0
    for pr in _xml_findall(pom_el, "m:profiles/m:profile"):
        pid = _xml_text(pr, "id")
        if pid:
            names.append(pid)
        pr_props = _xml_find(pr, "m:properties")
        if pr_props is not None:
            skipped_props += len(list(pr_props))
    return sorted(set(names)), skipped_props


def resolve_property_value(
    raw_value: Optional[str],
    props: Dict[str, str],
) -> Tuple[Optional[str], str, List[str]]:
    """
    Statically resolve Maven ${property} placeholders with cycle detection.
    Returns (resolved_value_or_none, status, unresolved_or_circular_keys).
    status in: 'resolved-static', 'unresolved', 'circular-property', 'unknown'
    """
    if raw_value is None:
        return None, "unknown", []

    if "${" not in raw_value:
        return raw_value, "resolved-static", []

    unresolved: List[str] = []
    circular: List[str] = []

    def _resolve_expr(text: str, visiting: Set[str]) -> Optional[str]:
        def _replace(match: re.Match[str]) -> str:
            key = match.group(1).strip()
            if key in visiting:
                circular.append(key)
                return match.group(0)
            if key not in props:
                unresolved.append(key)
                return match.group(0)
            val = props[key]
            if "${" in val:
                nested = _resolve_expr(val, visiting | {key})
                return nested if nested is not None else match.group(0)
            return val

        return PROP_PATTERN.sub(_replace, text)

    resolved = _resolve_expr(raw_value, set())
    if circular:
        return None, "circular-property", sorted(set(circular))
    if unresolved or (resolved is not None and "${" in resolved):
        return None, "unresolved", sorted(set(unresolved))
    return resolved, "resolved-static", []


def _parse_exclusions(dep_el: ET.Element) -> List[str]:
    exclusions: List[str] = []
    for ex in _xml_findall(dep_el, "m:exclusions/m:exclusion"):
        eg = _xml_text(ex, "groupId") or "*"
        ea = _xml_text(ex, "artifactId") or "*"
        exclusions.append(f"{eg}:{ea}")
    return sorted(set(exclusions))


def _classify_origin(
    coord: str,
    group_id: str,
    coord_index: Dict[str, Dict[str, Any]],
) -> Tuple[str, Optional[str], Optional[str]]:
    """
    Classify a Maven dependency origin strictly by canonical coordinate index:
    - inf-internal (only when exact coordinate matches workspace index)
    - sefaz-corporate (br.gov.go.sefaz / br.gov.go.economia outside INF index)
    - third-party
    """
    if coord in coord_index:
        hit = coord_index[coord]
        return "inf-internal", hit["project_id"], hit["module_id"]
    if any(group_id == g or group_id.startswith(g + ".") for g in SEFAZ_GROUPS):
        return "sefaz-corporate", None, None
    return "third-party", None, None


def extract_maven_project(
    workspace_root: Path,
    project_meta: Dict[str, Any],
    coord_index: Dict[str, Dict[str, Any]],
    *,
    coverage_scope: str = "pilot",
) -> Dict[str, Any]:
    """Extract a canonical static dependency inventory for a Maven project."""
    project_id = project_meta["id"]
    repo_dir = resolve_safe_path(workspace_root, Path(project_meta["repository_path"]))
    root_pom_path = resolve_safe_path(repo_dir, Path("pom.xml"))
    root_el = parse_xml_safe(root_pom_path)

    git_baseline = get_git_baseline(repo_dir)
    manifests: List[Dict[str, str]] = [
        {
            "path": to_portable_relpath(workspace_root, root_pom_path),
            "kind": "pom-root",
            "sha256": sha256_file(root_pom_path),
        }
    ]

    root_g = _xml_text(root_el, "groupId")
    root_a = _xml_text(root_el, "artifactId") or project_id
    root_v = _xml_text(root_el, "version")
    root_pkg = _xml_text(root_el, "packaging") or "jar"

    root_props, root_redacted = _extract_properties_sanitized(root_el)
    if root_v:
        root_props.setdefault("project.version", root_v)
    if root_g:
        root_props.setdefault("project.groupId", root_g)
    if root_a:
        root_props.setdefault("project.artifactId", root_a)

    root_profiles, root_profile_props = _extract_profile_names_and_counts(root_el)
    all_profiles: Set[str] = set(root_profiles)
    total_redacted = root_redacted + root_profile_props

    # Aggregated modules from root POM
    agg_modules: List[str] = []
    for m_node in _xml_findall(root_el, "m:modules/m:module"):
        if m_node.text and m_node.text.strip():
            agg_modules.append(m_node.text.strip())
    agg_modules = sorted(agg_modules)

    root_module_id = f"{project_id}:{root_a}"
    root_relpath = to_portable_relpath(workspace_root, root_pom_path)

    root_parent_el = _xml_find(root_el, "m:parent")
    root_parent_ref = None
    if root_parent_el is not None:
        root_parent_ref = {
            "group_id": _xml_text(root_parent_el, "groupId"),
            "artifact_id": _xml_text(root_parent_el, "artifactId"),
            "version": _xml_text(root_parent_el, "version"),
            "relative_path": _xml_text(root_parent_el, "relativePath"),
            "local_parent_module_id": None,
        }

    modules: List[Dict[str, Any]] = [
        {
            "module_id": root_module_id,
            "name": root_a,
            "role": "root-aggregator" if agg_modules else "module",
            "manifest_path": root_relpath,
            "coordinates": {
                "group_id": root_g,
                "artifact_id": root_a,
                "declared_version": root_v,
                "resolved_version": root_v,
                "packaging": root_pkg,
            },
            "parent_ref": root_parent_ref,
            "aggregated_modules": agg_modules,
        }
    ]

    dependencies: List[Dict[str, Any]] = []
    relations: List[Dict[str, Any]] = []
    anomalies: List[Dict[str, Any]] = []
    managed_versions_by_coord: Dict[str, Tuple[Optional[str], Optional[str]]] = {}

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

    def _process_dep_list(
        dep_elements: List[ET.Element],
        *,
        module_id: str,
        manifest_relpath: str,
        eff_props: Dict[str, str],
        is_dep_mgmt: bool,
    ) -> None:
        for idx, dep_el in enumerate(dep_elements, start=1):
            g = _xml_text(dep_el, "groupId") or ""
            a = _xml_text(dep_el, "artifactId") or ""
            if not g or not a:
                continue
            v_decl = _xml_text(dep_el, "version")
            scope = _xml_text(dep_el, "scope")
            dep_type = _xml_text(dep_el, "type")
            classifier = _xml_text(dep_el, "classifier")
            opt_raw = _xml_text(dep_el, "optional")
            optional = True if opt_raw == "true" else (False if opt_raw == "false" else None)
            exclusions = _parse_exclusions(dep_el)

            coord = f"{g}:{a}"
            is_bom = is_dep_mgmt and dep_type == "pom" and scope == "import"
            section = (
                "bom_import"
                if is_bom
                else ("dependency_management" if is_dep_mgmt else "dependency")
            )
            locator_base = (
                f"dependencyManagement.dependencies.dependency[{idx}]({coord})"
                if is_dep_mgmt
                else f"dependencies.dependency[{idx}]({coord})"
            )

            v_resolved, res_status, bad_keys = resolve_property_value(v_decl, eff_props)
            managed_v: Optional[str] = None
            if v_decl is None and not is_dep_mgmt and coord in managed_versions_by_coord:
                _, managed_v = managed_versions_by_coord[coord]
                res_status = "managed-static" if managed_v else "unknown"

            if is_dep_mgmt and not is_bom:
                managed_versions_by_coord[coord] = (v_decl, v_resolved)

            origin, target_pid, target_mid = _classify_origin(coord, g, coord_index)

            confidence = "confirmed"
            if res_status == "unresolved":
                confidence = "unknown"
                _record_anomaly(
                    "UNRESOLVED_PROPERTY",
                    "conflict",
                    "medium",
                    f"Propriedade(s) nao resolvida(s) estaticamente em {coord}: {', '.join(bad_keys)}.",
                    coord,
                    manifest_relpath,
                    locator_base,
                )
            elif res_status == "circular-property":
                confidence = "conflicting"
                _record_anomaly(
                    "CIRCULAR_PROPERTY",
                    "incompatibility",
                    "high",
                    f"Referencia circular de propriedade detectada em {coord}: {', '.join(bad_keys)}.",
                    coord,
                    manifest_relpath,
                    locator_base,
                )

            check_ver = v_resolved or managed_v or v_decl or ""
            if "SNAPSHOT" in check_ver.upper():
                _record_anomaly(
                    "SNAPSHOT_DEPENDENCY",
                    "observation",
                    "medium",
                    f"Dependencia SNAPSHOT declarada ({coord}:{check_ver}); versao mutavel sem garantia de reprodutibilidade.",
                    coord,
                    manifest_relpath,
                    locator_base,
                )

            raw_parts = [f"{g}:{a}:{v_decl or '<managed>'}"]
            if dep_type:
                raw_parts.append(f"type={dep_type}")
            if scope:
                raw_parts.append(f"scope={scope}")
            if classifier:
                raw_parts.append(f"classifier={classifier}")
            if optional is not None:
                raw_parts.append(f"optional={str(optional).lower()}")

            dep_id = f"{module_id}:{section}:{coord}"
            dependencies.append(
                {
                    "id": dep_id,
                    "module_id": module_id,
                    "ecosystem": "maven",
                    "section": section,
                    "origin": origin,
                    "name": coord,
                    "group_id": g,
                    "artifact_id": a,
                    "target_project_id": target_pid,
                    "target_module_id": target_mid,
                    "declared_version": v_decl,
                    "statically_resolved_version": v_resolved,
                    "managed_version": managed_v,
                    "locked_version": None,
                    "effective_runtime_version": None,
                    "resolution_status": res_status,
                    "scope": scope,
                    "type": dep_type,
                    "classifier": classifier,
                    "optional": optional,
                    "exclusions": exclusions,
                    "source_descriptor": {},
                    "raw_declaration_sanitized": " ".join(raw_parts),
                    "confidence": confidence,
                    "evidence": {"path": manifest_relpath, "locator": locator_base},
                }
            )

            # Record explicit relation when target is an internal INF project/module
            if origin == "inf-internal" and target_pid:
                rel_kind = "bom_import" if is_bom else "build_library"
                rel_conf = confidence
                target_obs_ver = coord_index[coord].get("observed_version")
                if (
                    target_pid != project_id
                    and v_resolved
                    and target_obs_ver
                    and v_resolved != target_obs_ver
                ):
                    rel_conf = "conflicting"
                    _record_anomaly(
                        "VERSION_DRIFT",
                        "conflict",
                        "medium",
                        (
                            f"Divergencia de versao entre {project_id} ({coord}:{v_resolved}) "
                            f"e versao observada no repositorio de {target_pid} ({target_obs_ver}). "
                            "Divergencia declarada nao implica falha comprovada em runtime."
                        ),
                        coord,
                        manifest_relpath,
                        locator_base,
                    )
                relations.append(
                    {
                        "id": f"{module_id}->{target_mid or target_pid}:{rel_kind}",
                        "source_project_id": project_id,
                        "source_module_id": module_id,
                        "target_project_id": target_pid,
                        "target_module_id": target_mid,
                        "relation_kind": rel_kind,
                        "source_of_truth": "manifest-extracted",
                        "version_declared": v_decl,
                        "version_resolved_static": v_resolved,
                        "confidence": rel_conf,
                        "evidence": {"path": manifest_relpath, "locator": locator_base},
                    }
                )

    # Process root POM dependencyManagement and dependencies
    _process_dep_list(
        _xml_findall(root_el, "m:dependencyManagement/m:dependencies/m:dependency"),
        module_id=root_module_id,
        manifest_relpath=root_relpath,
        eff_props=root_props,
        is_dep_mgmt=True,
    )
    _process_dep_list(
        _xml_findall(root_el, "m:dependencies/m:dependency"),
        module_id=root_module_id,
        manifest_relpath=root_relpath,
        eff_props=root_props,
        is_dep_mgmt=False,
    )

    # Process each aggregated module
    for mod_name in agg_modules:
        mod_pom_path = resolve_safe_path(repo_dir, Path(mod_name) / "pom.xml")
        mod_el = parse_xml_safe(mod_pom_path)
        mod_relpath = to_portable_relpath(workspace_root, mod_pom_path)

        manifests.append(
            {
                "path": mod_relpath,
                "kind": "pom-module",
                "sha256": sha256_file(mod_pom_path),
            }
        )

        mod_parent_el = _xml_find(mod_el, "m:parent")
        parent_ref = None
        inherits_local_root = False
        if mod_parent_el is not None:
            pg = _xml_text(mod_parent_el, "groupId")
            pa = _xml_text(mod_parent_el, "artifactId")
            pv = _xml_text(mod_parent_el, "version")
            prel = _xml_text(mod_parent_el, "relativePath")
            inherits_local_root = (pg == root_g and pa == root_a)
            parent_ref = {
                "group_id": pg,
                "artifact_id": pa,
                "version": pv,
                "relative_path": prel,
                "local_parent_module_id": root_module_id if inherits_local_root else None,
            }

        mod_g = _xml_text(mod_el, "groupId") or (root_g if inherits_local_root else None)
        mod_a = _xml_text(mod_el, "artifactId") or mod_name
        mod_v_decl = _xml_text(mod_el, "version")
        mod_v_res = mod_v_decl or (root_v if inherits_local_root else None)
        mod_pkg = _xml_text(mod_el, "packaging") or "jar"
        mod_id = f"{project_id}:{mod_a}"

        modules.append(
            {
                "module_id": mod_id,
                "name": mod_a,
                "role": "module",
                "manifest_path": mod_relpath,
                "coordinates": {
                    "group_id": mod_g,
                    "artifact_id": mod_a,
                    "declared_version": mod_v_decl,
                    "resolved_version": mod_v_res,
                    "packaging": mod_pkg,
                },
                "parent_ref": parent_ref,
                "aggregated_modules": [],
            }
        )

        # Structural relations: module_aggregation & parent_inheritance
        relations.append(
            {
                "id": f"{root_module_id}->{mod_id}:module_aggregation",
                "source_project_id": project_id,
                "source_module_id": root_module_id,
                "target_project_id": project_id,
                "target_module_id": mod_id,
                "relation_kind": "module_aggregation",
                "source_of_truth": "manifest-extracted",
                "version_declared": None,
                "version_resolved_static": None,
                "confidence": "confirmed",
                "evidence": {"path": root_relpath, "locator": f"modules.module({mod_name})"},
            }
        )
        if inherits_local_root:
            relations.append(
                {
                    "id": f"{mod_id}->{root_module_id}:parent_inheritance",
                    "source_project_id": project_id,
                    "source_module_id": mod_id,
                    "target_project_id": project_id,
                    "target_module_id": root_module_id,
                    "relation_kind": "parent_inheritance",
                    "source_of_truth": "manifest-extracted",
                    "version_declared": parent_ref["version"] if parent_ref else None,
                    "version_resolved_static": root_v,
                    "confidence": "confirmed",
                    "evidence": {"path": mod_relpath, "locator": "project.parent"},
                }
            )

        mod_props, mod_redacted = _extract_properties_sanitized(mod_el)
        mod_profiles, mod_profile_props = _extract_profile_names_and_counts(mod_el)
        all_profiles.update(mod_profiles)
        total_redacted += mod_redacted + mod_profile_props

        eff_props = dict(root_props) if inherits_local_root else {}
        eff_props.update(mod_props)
        if mod_v_res:
            eff_props["project.version"] = mod_v_res
        if mod_g:
            eff_props["project.groupId"] = mod_g
        eff_props["project.artifactId"] = mod_a

        _process_dep_list(
            _xml_findall(mod_el, "m:dependencyManagement/m:dependencies/m:dependency"),
            module_id=mod_id,
            manifest_relpath=mod_relpath,
            eff_props=eff_props,
            is_dep_mgmt=True,
        )
        _process_dep_list(
            _xml_findall(mod_el, "m:dependencies/m:dependency"),
            module_id=mod_id,
            manifest_relpath=mod_relpath,
            eff_props=eff_props,
            is_dep_mgmt=False,
        )

    # Detect multiple declared versions of the same artifact across modules in the project
    versions_by_coord: Dict[str, Set[str]] = {}
    first_evidence_by_coord: Dict[str, Dict[str, str]] = {}
    for dep in dependencies:
        if dep["section"] != "dependency":
            continue
        ver = dep["statically_resolved_version"] or dep["managed_version"] or dep["declared_version"]
        if not ver:
            continue
        versions_by_coord.setdefault(dep["name"], set()).add(ver)
        first_evidence_by_coord.setdefault(dep["name"], dep["evidence"])

    for coord, vers in sorted(versions_by_coord.items()):
        if len(vers) > 1:
            _record_anomaly(
                "MULTIPLE_DECLARED_VERSIONS",
                "conflict",
                "medium",
                (
                    f"Multiplas versoes declaradas para {coord} dentro de {project_id}: "
                    f"{', '.join(sorted(vers))}. Divergencia declarada nao comprova incompatibilidade em runtime."
                ),
                coord,
                first_evidence_by_coord[coord]["path"],
                first_evidence_by_coord[coord]["locator"],
            )

    # Generic observation: unused *.version properties declared in root POM
    used_prop_keys: Set[str] = set()
    for dep in dependencies:
        if dep["declared_version"]:
            used_prop_keys.update(k.strip() for k in PROP_PATTERN.findall(dep["declared_version"]))
    for raw_val in root_props.values():
        used_prop_keys.update(k.strip() for k in PROP_PATTERN.findall(raw_val))
    for pkey in sorted(root_props.keys()):
        if pkey.endswith(".version") and pkey not in ("project.version",) and pkey not in used_prop_keys:
            _record_anomaly(
                "UNUSED_PROPERTY",
                "observation",
                "low",
                f"Propriedade de versao '{pkey}' declarada no POM raiz de {project_id} sem uso observado em dependencias extraidas.",
                pkey,
                root_relpath,
                f"properties.{pkey}",
            )

    # Generic observation: sibling artifacts in same groupId sharing a base prefix (e.g. foo and foo-bar)
    # with different declared versions — strictly an observation, never a proven conflict.
    by_group: Dict[str, Dict[str, Tuple[str, Dict[str, str]]]] = {}
    for dep in dependencies:
        if dep["section"] != "dependency" or not dep["group_id"] or not dep["artifact_id"]:
            continue
        ver = dep["statically_resolved_version"] or dep["managed_version"] or dep["declared_version"]
        if not ver:
            continue
        by_group.setdefault(dep["group_id"], {}).setdefault(dep["artifact_id"], (ver, dep["evidence"]))

    for gid, art_map in sorted(by_group.items()):
        art_names = sorted(art_map.keys())
        for base_art in art_names:
            base_ver, base_ev = art_map[base_art]
            for sib_art in art_names:
                if sib_art == base_art or not sib_art.startswith(base_art + "-"):
                    continue
                sib_ver, _ = art_map[sib_art]
                if sib_ver != base_ver:
                    _record_anomaly(
                        "RELATED_ARTIFACT_VERSION_OBSERVATION",
                        "observation",
                        "low",
                        (
                            f"Artefatos relacionados do mesmo groupId ({gid}:{base_art}:{base_ver} e "
                            f"{gid}:{sib_art}:{sib_ver}) possuem versoes declaradas distintas; "
                            "observacao estatica que nao comprova conflito ou incompatibilidade."
                        ),
                        f"{gid}:{base_art}|{sib_art}",
                        base_ev["path"],
                        base_ev["locator"],
                    )

    # Deterministic sorting
    manifests.sort(key=lambda m: m["path"])
    modules.sort(key=lambda m: m["module_id"])
    dependencies.sort(key=lambda d: (d["module_id"], d["section"], d["name"], d["id"]))
    relations.sort(key=lambda r: (r["relation_kind"], r["source_module_id"] or "", r["target_project_id"], r["target_module_id"] or "", r["id"]))
    anomalies.sort(key=lambda a: (a["code"], a["target"] or "", a["id"]))

    limitations = [
        {
            "code": "MAVEN_TRANSITIVE_TREE_NOT_RESOLVED_STATICALLY",
            "message": (
                "Extracao estatica de pom.xml nao executa Maven; a arvore transitiva efetiva "
                "(incluindo artefatos corporativos externos como br.gov.go.sefaz:sefazgo-javaee-*) "
                "permanece desconhecida e nao e presumida."
            ),
            "scope": "ecosystem:maven",
        },
        {
            "code": "MAVEN_EFFECTIVE_VERSION_UNCONFIRMED_RUNTIME",
            "message": (
                "Versoes obtidas por substituicao estatica de propriedades (${...}) representam "
                "valores declarados nos manifestos locais, nao versoes efetivamente resolvidas "
                "em build ou implantadas em ambiente."
            ),
            "scope": "ecosystem:maven",
        },
        {
            "code": "MAVEN_PROFILE_PROPERTIES_REDACTED",
            "message": (
                "Valores de propriedades em <profiles> nao sao extraidos nem persistidos por politica "
                "redact-by-default; apenas nomes de perfis detectados sao registrados."
            ),
            "scope": "security:sanitization",
        },
    ]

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
            "ecosystem": "maven",
            "repository_path": project_meta["repository_path"],
            "declared_version": root_v,
        },
        "git_baseline": git_baseline,
        "manifests": manifests,
        "sdk_and_runtime": {
            "compiler_source": root_props.get("maven.compiler.source"),
            "compiler_target": root_props.get("maven.compiler.target"),
            "profiles_detected": sorted(all_profiles),
            "properties_redacted_count": total_redacted,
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
