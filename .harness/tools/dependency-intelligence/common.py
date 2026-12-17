#!/usr/bin/env python3
"""
INF Harness — Dependency Intelligence Shared Utilities & Security Controls.

Offline, read-only, redact-by-default helpers shared across extractors,
graph builder, validator, and query CLI.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import yaml


HARNESS_VERSION = "0.4.0-mvp"
SCHEMA_VERSION = 1

SAFE_PROJECT_ID_RE = re.compile(r"^[a-z0-9-]+$")
WINDOWS_DRIVE_RE = re.compile(r"^[A-Za-z]:")
SENSITIVE_KEY_RE = re.compile(
    r"(pass|passwd|password|secret|token|apikey|api[_-]?key|auth|authorization|"
    r"cred|credential|private[_-]?key|keytab|jaas|bearer|client[_-]?secret)",
    re.IGNORECASE,
)
UNSAFE_XML_RE = re.compile(r"<!\s*(DOCTYPE|ENTITY)\b", re.IGNORECASE)
MAVEN_NS = {"m": "http://maven.apache.org/POM/4.0.0"}


class SecurityViolationError(ValueError):
    """Raised when a security policy (path traversal, symlink escape, unsafe XML) is violated."""


class DuplicateKeyError(ValueError):
    """Raised when duplicate keys are detected in YAML or JSON."""


class ManifestParseError(ValueError):
    """Raised when a manifest is malformed."""


class _StrictYAMLConstructor(yaml.SafeLoader):
    """YAML SafeLoader rejecting duplicate mapping keys and non-string keys."""


def _construct_mapping_no_duplicates(
    loader: _StrictYAMLConstructor,
    node: yaml.nodes.MappingNode,
    deep: bool = False,
) -> Dict[str, Any]:
    mapping: Dict[str, Any] = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if not isinstance(key, str):
            raise ManifestParseError(
                f"Chave YAML nao-string nao permitida na linha {key_node.start_mark.line + 1}."
            )
        if key in mapping:
            raise DuplicateKeyError(
                f"Chave YAML duplicada detectada na linha {key_node.start_mark.line + 1}."
            )
        mapping[key] = loader.construct_object(value_node, deep=deep)
    return mapping


_StrictYAMLConstructor.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG,
    _construct_mapping_no_duplicates,
)


def load_yaml_strict(path: Path) -> Any:
    """Load a YAML file strictly rejecting duplicate keys and non-string keys."""
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ManifestParseError(f"Nao foi possivel ler arquivo YAML: {path.name}") from exc
    try:
        return yaml.load(raw, Loader=_StrictYAMLConstructor)
    except (DuplicateKeyError, ManifestParseError):
        raise
    except yaml.YAMLError as exc:
        raise ManifestParseError(f"YAML malformado em {path.name}.") from exc


def load_json_strict(path: Path) -> Any:
    """Load a JSON file strictly rejecting duplicate object keys."""
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ManifestParseError(f"Nao foi possivel ler arquivo JSON: {path.name}") from exc

    def _no_dups(pairs: List[Tuple[str, Any]]) -> Dict[str, Any]:
        obj: Dict[str, Any] = {}
        for k, v in pairs:
            if k in obj:
                raise DuplicateKeyError(f"Chave JSON duplicada detectada em {path.name}.")
            obj[k] = v
        return obj

    try:
        return json.loads(raw, object_pairs_hook=_no_dups)
    except DuplicateKeyError:
        raise
    except json.JSONDecodeError as exc:
        raise ManifestParseError(f"JSON malformado em {path.name}.") from exc


def parse_xml_safe(path: Path) -> ET.Element:
    """Parse an XML file rejecting DTD declarations and external entity definitions."""
    try:
        raw = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        raw = path.read_text(encoding="latin-1")
    except OSError as exc:
        raise ManifestParseError(f"Nao foi possivel ler arquivo XML: {path.name}") from exc

    if UNSAFE_XML_RE.search(raw):
        raise SecurityViolationError(
            f"XML proibido (DTD ou ENTITY detectado) em {path.name}."
        )
    try:
        return ET.fromstring(raw)
    except ET.ParseError as exc:
        raise ManifestParseError(f"XML malformado em {path.name}.") from exc


def is_reparse_point_or_symlink(path: Path) -> bool:
    """Detect symlinks and Windows junctions/reparse points."""
    try:
        if path.is_symlink():
            return True
        st = os.lstat(path)
        file_attrs = getattr(st, "st_file_attributes", 0)
        reparse_flag = 0x0400  # FILE_ATTRIBUTE_REPARSE_POINT on Windows
        return bool(file_attrs & reparse_flag)
    except OSError:
        return False


def resolve_safe_path(root: Path, candidate: Path, *, allow_missing: bool = False) -> Path:
    """
    Validate that candidate stays strictly within root without path traversal,
    symlinks, or Windows junctions escaping the authorized root.
    """
    root_resolved = root.resolve()
    raw_str = str(candidate)
    if "\x00" in raw_str:
        raise SecurityViolationError("Caminho contem byte nulo.")

    if candidate.is_absolute():
        combined = candidate
    else:
        combined = root_resolved / candidate

    # Walk existing components from root down to detect symlinks/junctions
    try:
        rel_parts = combined.relative_to(root_resolved).parts
    except ValueError:
        # Might contain '..' segments; check after normalization
        rel_parts = None

    if rel_parts is not None:
        curr = root_resolved
        for part in rel_parts:
            if part in ("", "."):
                continue
            if part == "..":
                raise SecurityViolationError("Path traversal detectado.")
            curr = curr / part
            if curr.exists() and is_reparse_point_or_symlink(curr):
                raise SecurityViolationError("Symlink ou junction nao autorizado detectado.")

    resolved = combined.resolve()
    try:
        resolved.relative_to(root_resolved)
    except ValueError as exc:
        raise SecurityViolationError("Caminho escapa do diretorio autorizado.") from exc

    if not allow_missing and not resolved.exists():
        raise ManifestParseError("Arquivo autorizado nao encontrado.")

    return resolved


def validate_relative_portable_path(path_str: str) -> bool:
    """Return True if path_str is a clean relative POSIX path without traversal."""
    if not path_str or path_str.startswith("/") or path_str.startswith("\\"):
        return False
    if WINDOWS_DRIVE_RE.match(path_str):
        return False
    if "\\" in path_str:
        return False
    parts = path_str.split("/")
    if any(p in ("..", "") for p in parts):
        return False
    return True


def to_portable_relpath(workspace_root: Path, path: Path) -> str:
    """Convert an absolute path inside workspace_root to a portable POSIX relative path."""
    rel = path.resolve().relative_to(workspace_root.resolve())
    return rel.as_posix()


def sha256_file(path: Path) -> str:
    """Compute SHA-256 hex digest of a file."""
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    """Compute SHA-256 hex digest of bytes."""
    return hashlib.sha256(data).hexdigest()


def canonical_json_bytes(data: Any) -> bytes:
    """Serialize data to deterministic canonical UTF-8 JSON with LF newlines."""
    text = json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    return text.encode("utf-8")


def write_canonical_json(path: Path, data: Any) -> str:
    """Write canonical deterministic JSON and return its SHA-256 hex digest."""
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = canonical_json_bytes(data)
    path.write_bytes(raw)
    return sha256_bytes(raw)


def is_sensitive_key(key: str) -> bool:
    """Return True if a property/key name looks potentially sensitive."""
    return bool(SENSITIVE_KEY_RE.search(key or ""))


def sanitize_url(url: str) -> Tuple[str, bool]:
    """
    Remove embedded credentials (user:pass@host) and sensitive query parameter
    values from a URL. Returns (sanitized_url, was_redacted).
    """
    if not url:
        return url, False
    was_redacted = False
    try:
        parts = urlsplit(url)
    except ValueError:
        return "<REDACTED_URL>", True

    netloc = parts.netloc
    if "@" in netloc:
        _, host_part = netloc.rsplit("@", 1)
        netloc = f"<REDACTED>@{host_part}"
        was_redacted = True

    query = parts.query
    if query:
        pairs = parse_qsl(query, keep_blank_values=True)
        cleaned = []
        for k, v in pairs:
            if is_sensitive_key(k):
                cleaned.append((k, "<REDACTED>"))
                was_redacted = True
            else:
                cleaned.append((k, v))
        query = urlencode(cleaned)

    sanitized = urlunsplit((parts.scheme, netloc, parts.path, query, parts.fragment))
    return sanitized, was_redacted


def get_git_baseline(repo_path: Path) -> Dict[str, str]:
    """Read-only Git baseline check (commit SHA and working tree state)."""
    if not (repo_path / ".git").exists():
        return {"commit": "unknown", "working_tree_state": "unknown"}
    try:
        commit = subprocess.check_output(
            ["git", "-C", str(repo_path), "rev-parse", "HEAD"],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=10,
        ).strip()
        if not re.match(r"^[0-9a-f]{40}$", commit):
            commit = "unknown"
    except Exception:
        commit = "unknown"

    try:
        status_out = subprocess.check_output(
            ["git", "-C", str(repo_path), "status", "--porcelain"],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=10,
        ).strip()
        wt_state = "dirty" if status_out else "clean"
    except Exception:
        wt_state = "unknown"

    return {"commit": commit, "working_tree_state": wt_state}


def load_workspace_catalog(workspace_root: Path) -> Dict[str, Dict[str, Any]]:
    """
    Load canonical project catalog from workspace.yaml keyed by project_id.
    Does not duplicate workspace.yaml; returns an in-memory index.
    """
    ws_path = resolve_safe_path(workspace_root, Path("workspace.yaml"))
    data = load_yaml_strict(ws_path)
    if not isinstance(data, dict) or not isinstance(data.get("domains"), dict):
        raise ManifestParseError("workspace.yaml invalido: secao 'domains' ausente.")

    projects: Dict[str, Dict[str, Any]] = {}
    for domain_id, domain_cfg in sorted(data["domains"].items()):
        domain_path = domain_cfg.get("path", "")
        for proj in domain_cfg.get("projects", []):
            pid = proj.get("id")
            if not isinstance(pid, str) or not SAFE_PROJECT_ID_RE.match(pid):
                raise ManifestParseError(f"project_id invalido em workspace.yaml: {pid!r}")
            rel_repo = f"{domain_path}/{proj.get('path', '')}".strip("/")
            lang = proj.get("language", "")
            fw = proj.get("framework")
            if lang == "java":
                ecosystem = "maven"
            elif lang == "dart" or fw == "flutter":
                ecosystem = "flutter"
            else:
                ecosystem = "unknown"
            projects[pid] = {
                "id": pid,
                "name": proj.get("name", pid),
                "domain": domain_id,
                "type": proj.get("type", "unknown"),
                "language": lang,
                "framework": fw,
                "ecosystem": ecosystem,
                "repository_path": rel_repo,
                "dependencies": proj.get("dependencies", []),
            }
    return projects


def _xml_text(el: ET.Element, tag: str) -> Optional[str]:
    node = el.find(f"m:{tag}", MAVEN_NS)
    if node is None:
        node = el.find(tag)
    if node is not None and node.text is not None:
        txt = node.text.strip()
        return txt if txt else None
    return None


def build_maven_coordinate_index(
    workspace_root: Path,
    catalog: Dict[str, Dict[str, Any]],
) -> Dict[str, Dict[str, Any]]:
    """
    Build a lightweight canonical Maven coordinate -> project_id index from
    workspace.yaml projects by reading only identity headers of their POMs.
    This allows identifying internal INF references (e.g., gal-common) by
    coordinate and evidence without performing full inventory extraction of
    non-pilot projects.
    """
    coord_index: Dict[str, Dict[str, Any]] = {}
    for pid, meta in sorted(catalog.items()):
        if meta["ecosystem"] != "maven":
            continue
        repo_rel = Path(meta["repository_path"])
        try:
            repo_dir = resolve_safe_path(workspace_root, repo_rel)
        except (SecurityViolationError, ManifestParseError):
            continue

        root_pom = repo_dir / "pom.xml"
        if not root_pom.exists():
            continue
        try:
            root_pom = resolve_safe_path(repo_dir, Path("pom.xml"))
            root_el = parse_xml_safe(root_pom)
        except (SecurityViolationError, ManifestParseError):
            continue

        root_g = _xml_text(root_el, "groupId")
        root_a = _xml_text(root_el, "artifactId")
        root_v = _xml_text(root_el, "version")
        if root_g and root_a:
            key = f"{root_g}:{root_a}"
            coord_index[key] = {
                "project_id": pid,
                "module_id": f"{pid}:{root_a}",
                "observed_version": root_v,
                "evidence": {
                    "path": to_portable_relpath(workspace_root, root_pom),
                    "locator": "project.artifactId",
                },
            }

        # Inspect declared <modules> identity headers only
        modules_el = root_el.find("m:modules", MAVEN_NS)
        if modules_el is None:
            modules_el = root_el.find("modules")
        if modules_el is not None:
            for mod_node in modules_el:
                if not mod_node.tag.endswith("module") or not mod_node.text:
                    continue
                mod_name = mod_node.text.strip()
                try:
                    mod_pom = resolve_safe_path(repo_dir, Path(mod_name) / "pom.xml")
                    mod_el = parse_xml_safe(mod_pom)
                except (SecurityViolationError, ManifestParseError):
                    continue
                mod_g = _xml_text(mod_el, "groupId") or root_g
                mod_a = _xml_text(mod_el, "artifactId")
                mod_v = _xml_text(mod_el, "version") or root_v
                if mod_g and mod_a:
                    mkey = f"{mod_g}:{mod_a}"
                    coord_index[mkey] = {
                        "project_id": pid,
                        "module_id": f"{pid}:{mod_a}",
                        "observed_version": mod_v,
                        "evidence": {
                            "path": to_portable_relpath(workspace_root, mod_pom),
                            "locator": "project.artifactId",
                        },
                    }
    return coord_index
