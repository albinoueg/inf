#!/usr/bin/env python3
"""
INF Harness — Context Validator (REF-001 / Hardened CV-001 a CV-006)

Ferramenta estritamente somente leitura e offline (fail-closed) para validação
do Context Repository (.harness/context/), do JSON Schema Draft 2020-12,
do template PROFILE.yaml, dos perfis descobertos, de identificadores, de
caminhos físicos e de consistência de evidências.

Restrições obrigatórias:
- Nunca modifica arquivos.
- Nunca acessa a rede nem resolve referências $ref remotas (fail-closed).
- Nunca executa comandos das aplicações.
- Sanitização redact-by-default: nunca reproduz valores brutos de instância
  nem trechos de conteúdo YAML/JSON em mensagens de erro.

Códigos de saída:
  0 - Validação concluída sem erros.
  1 - Uma ou mais falhas de validação encontradas.
  2 - Erro operacional (dependência offline ausente, argumento inválido ou
      diretório/workspace raiz inexistente).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

try:
    import yaml
    from jsonschema import Draft202012Validator, exceptions as js_exceptions
    from referencing import Registry
    from referencing.exceptions import NoSuchResource, Unresolvable
except ImportError as exc:  # pragma: no cover
    print(
        f"[ERROR] Dependência obrigatória ausente ({exc.name}). "
        "Modo offline fail-closed requer PyYAML, jsonschema e referencing (requirements.txt).",
        file=sys.stderr,
    )
    sys.exit(2)


SAFE_IDENTIFIER_RE = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")
WINDOWS_DRIVE_RE = re.compile(r"^[A-Za-z]:")
WILDCARD_CHARS = ("*", "?", "[")
REQUIRED_PROJECT_DOCS = (
    "agents",
    "architecture",
    "conventions",
    "integrations",
    "build_and_test",
)
VALID_DISCOVERY_STATES = {"not-started", "in-progress", "completed", "partial"}
VALID_HUMAN_REVIEW_STATES = {"pending", "in-review", "approved", "changes-requested"}
VALID_SCHEMA_VALIDATION_STATES = {"not-run", "passed", "failed"}
VALID_FRESHNESS_STATES = {"current", "needs-revalidation", "stale", "unknown"}


class DuplicateKeyError(yaml.YAMLError):
    """Lançada quando uma chave YAML duplicada é detectada."""

    def __init__(self, key_label: str, line: int) -> None:
        self.key_label = key_label
        self.line = line
        super().__init__("duplicate_key")


class NonStringKeyError(yaml.YAMLError):
    """Lançada quando uma chave YAML não é string."""

    def __init__(self, key_type: str, line: int) -> None:
        self.key_type = key_type
        self.line = line
        super().__init__("non_string_key")


class DuplicateJsonKeyError(ValueError):
    """Lançada quando uma chave JSON duplicada é detectada."""

    def __init__(self, key_label: str) -> None:
        self.key_label = key_label
        super().__init__("duplicate_json_key")


class UniqueKeySafeLoader(yaml.SafeLoader):
    """SafeLoader YAML que rejeita chaves duplicadas e chaves não textuais."""


def _safe_key_label(raw_key: Any) -> str:
    if isinstance(raw_key, str) and SAFE_IDENTIFIER_RE.match(raw_key):
        return raw_key
    return "<chave>"


def _construct_mapping_strict(
    loader: yaml.SafeLoader, node: yaml.nodes.MappingNode, deep: bool = False
) -> Dict[str, Any]:
    mapping: Dict[str, Any] = {}
    for key_node, value_node in node.value:
        line = getattr(key_node.start_mark, "line", -1) + 1
        if isinstance(key_node, (yaml.MappingNode, yaml.SequenceNode)):
            raise NonStringKeyError(type(key_node).__name__, line)
        key = loader.construct_object(key_node, deep=deep)
        if not isinstance(key, str):
            raise NonStringKeyError(type(key).__name__, line)
        if key in mapping:
            raise DuplicateKeyError(_safe_key_label(key), line)
        mapping[key] = loader.construct_object(value_node, deep=deep)
    return mapping


UniqueKeySafeLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _construct_mapping_strict
)


@dataclass
class ValidationIssue:
    phase: str  # parsing | structural | semantic | paths
    severity: str  # error | warning
    code: str
    target: str
    message: str


@dataclass
class ValidationReport:
    schema_valid: bool = False
    template_valid: bool = False
    workspace_structure_valid: bool = False
    index_structure_valid: bool = False
    discovered_projects: List[str] = field(default_factory=list)
    not_started_projects: List[str] = field(default_factory=list)
    validated_profiles: Dict[str, str] = field(default_factory=dict)
    issues: List[ValidationIssue] = field(default_factory=list)

    def add_error(self, phase: str, code: str, target: str, message: str) -> None:
        self.issues.append(ValidationIssue(phase, "error", code, target, message))

    def add_warning(self, phase: str, code: str, target: str, message: str) -> None:
        self.issues.append(ValidationIssue(phase, "warning", code, target, message))

    @property
    def error_count(self) -> int:
        return sum(1 for item in self.issues if item.severity == "error")

    @property
    def warning_count(self) -> int:
        return sum(1 for item in self.issues if item.severity == "warning")

    @property
    def passed(self) -> bool:
        return self.error_count == 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "passed": self.passed,
            "schema_valid": self.schema_valid,
            "template_valid": self.template_valid,
            "workspace_structure_valid": self.workspace_structure_valid,
            "index_structure_valid": self.index_structure_valid,
            "discovered_projects": self.discovered_projects,
            "not_started_projects": self.not_started_projects,
            "validated_profiles": self.validated_profiles,
            "error_count": self.error_count,
            "warning_count": self.warning_count,
            "evidence_path_disclaimer": (
                "A verificação de caminhos de evidência confirma apenas existência física "
                "e segurança do caminho; não comprova veracidade semântica das afirmações."
            ),
            "issues": [
                {
                    "phase": i.phase,
                    "severity": i.severity,
                    "code": i.code,
                    "target": i.target,
                    "message": i.message,
                }
                for i in self.issues
            ],
        }


# ---------------------------------------------------------------------------
# CV-001 & CV-002: Parsing robusto e formatação sanitizada (redact-by-default)
# ---------------------------------------------------------------------------


def _safe_field_path(path_parts: Iterable[Any]) -> str:
    segments: List[str] = []
    for part in path_parts:
        if isinstance(part, int):
            segments.append(f"[{part}]")
        elif isinstance(part, str) and SAFE_IDENTIFIER_RE.match(part):
            segments.append(part)
        else:
            segments.append("<field>")
    if not segments:
        return "<root>"
    out = ""
    for seg in segments:
        if seg.startswith("[") or not out:
            out += seg
        else:
            out += "." + seg
    return out


def format_schema_error_safe(err: js_exceptions.ValidationError) -> str:
    """Formata erro de JSON Schema sem nunca reproduzir valores brutos da instância."""
    field_path = _safe_field_path(err.absolute_path)
    rule = str(err.validator) if isinstance(err.validator, str) else "unknown"

    if rule == "required" and isinstance(err.validator_value, list):
        missing_names: List[str] = []
        if isinstance(err.instance, dict):
            for req in err.validator_value:
                if req not in err.instance and isinstance(req, str) and SAFE_IDENTIFIER_RE.match(req):
                    missing_names.append(req)
        if missing_names:
            return (
                f"Campo '{field_path}': propriedade obrigatória ausente "
                f"({', '.join(missing_names)}; regra 'required')."
            )
        return f"Campo '{field_path}': propriedade obrigatória ausente (regra 'required')."

    if rule == "type":
        expected = err.validator_value
        if isinstance(expected, list):
            expected_str = "/".join(str(t) for t in expected)
        else:
            expected_str = str(expected)
        return f"Campo '{field_path}': tipo inválido (esperado: {expected_str}; regra 'type')."

    if rule == "enum":
        return f"Campo '{field_path}': valor fora do conjunto permitido (regra 'enum')."

    if rule == "additionalProperties":
        return f"Campo '{field_path}': propriedade adicional não permitida (regra 'additionalProperties')."

    if rule in {"pattern", "const", "minLength", "minimum", "maximum", "minItems", "maxItems"}:
        return f"Campo '{field_path}': valor não atende à restrição estrutural (regra '{rule}')."

    return f"Campo '{field_path}': violação da regra '{rule}' do schema."


def load_yaml_file(path: Path) -> Tuple[Optional[Dict[str, Any]], Optional[Tuple[str, str]]]:
    """Lê e faz parsing estrito de YAML, retornando (dados, (codigo, mensagem_sanitizada))."""
    try:
        raw = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return None, ("YAML_ENCODING_ERROR", "Erro de codificação UTF-8 ao ler o arquivo YAML.")
    except OSError:
        return None, ("FILE_READ_ERROR", "Não foi possível ler o arquivo YAML.")

    try:
        data = yaml.load(raw, Loader=UniqueKeySafeLoader)
    except DuplicateKeyError as exc:
        return None, (
            "YAML_DUPLICATE_KEY",
            f"Chave YAML duplicada detectada ('{exc.key_label}', linha {exc.line}).",
        )
    except NonStringKeyError as exc:
        return None, (
            "YAML_NON_STRING_KEY",
            f"Chave YAML não textual rejeitada (tipo {exc.key_type}, linha {exc.line}).",
        )
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        if mark is not None:
            return None, (
                "YAML_SYNTAX_ERROR",
                f"Erro de sintaxe YAML (linha {mark.line + 1}, coluna {mark.column + 1}).",
            )
        return None, ("YAML_SYNTAX_ERROR", "Erro de sintaxe ou estrutura YAML inválida.")
    except Exception:
        return None, ("YAML_PARSE_ERROR", "Falha inesperada ao processar documento YAML.")

    if not isinstance(data, dict):
        return None, ("YAML_ROOT_NOT_MAPPING", "Documento YAML raiz deve ser um mapeamento.")
    return data, None


def load_json_file(path: Path) -> Tuple[Optional[Dict[str, Any]], Optional[Tuple[str, str]]]:
    """Lê e faz parsing estrito de JSON, rejeitando chaves duplicadas e sem expor conteúdo."""
    try:
        raw = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return None, ("JSON_ENCODING_ERROR", "Erro de codificação UTF-8 ao ler o arquivo JSON.")
    except OSError:
        return None, ("FILE_READ_ERROR", "Não foi possível ler o arquivo JSON.")

    def _reject_duplicate_json_keys(pairs: List[Tuple[str, Any]]) -> Dict[str, Any]:
        obj: Dict[str, Any] = {}
        for k, v in pairs:
            if k in obj:
                raise DuplicateJsonKeyError(_safe_key_label(k))
            obj[k] = v
        return obj

    try:
        data = json.loads(raw, object_pairs_hook=_reject_duplicate_json_keys)
    except DuplicateJsonKeyError as exc:
        return None, ("JSON_DUPLICATE_KEY", f"Chave JSON duplicada detectada ('{exc.key_label}').")
    except json.JSONDecodeError as exc:
        return None, (
            "JSON_SYNTAX_ERROR",
            f"Erro de sintaxe JSON (linha {exc.lineno}, coluna {exc.colno}).",
        )
    except Exception:
        return None, ("JSON_PARSE_ERROR", "Falha inesperada ao processar documento JSON.")

    if not isinstance(data, dict):
        return None, ("JSON_ROOT_NOT_OBJECT", "Documento JSON raiz deve ser um objeto.")
    return data, None


# ---------------------------------------------------------------------------
# CV-004: Validador JSON Schema estritamente offline (fail-closed)
# ---------------------------------------------------------------------------


def build_offline_validator(schema: Dict[str, Any]) -> Draft202012Validator:
    """Constrói Draft202012Validator com bloqueio total de recuperação remota ($ref)."""

    def _deny_remote_retrieve(uri: str) -> Any:
        raise NoSuchResource(ref="remote_ref_disabled")

    offline_registry = Registry(retrieve=_deny_remote_retrieve)
    return Draft202012Validator(schema, registry=offline_registry)


def _run_schema_validation(
    validator: Draft202012Validator,
    instance: Dict[str, Any],
    target: str,
    code_prefix: str,
    report: ValidationReport,
) -> bool:
    """Executa validação estrutural contra o schema bloqueando referências remotas."""
    before = report.error_count
    try:
        errors = sorted(validator.iter_errors(instance), key=lambda e: [str(p) for p in e.path])
    except (Unresolvable, NoSuchResource):
        report.add_error(
            "structural",
            "REMOTE_REF_BLOCKED",
            target,
            "Referência de schema externa ou não resolvida bloqueada em modo offline fail-closed.",
        )
        return False
    except Exception:
        report.add_error(
            "structural",
            f"{code_prefix}_VALIDATION_ERROR",
            target,
            "Falha controlada durante a validação estrutural do schema.",
        )
        return False

    for err in errors:
        report.add_error(
            "structural",
            f"{code_prefix}_SCHEMA_VIOLATION",
            target,
            format_schema_error_safe(err),
        )
    return report.error_count == before


# ---------------------------------------------------------------------------
# CV-005 & CV-006: Segurança de caminhos (sem path traversal ou absolutos)
# ---------------------------------------------------------------------------


def is_safe_relative_path(raw_path: Any) -> bool:
    if not isinstance(raw_path, str):
        return False
    cleaned = raw_path.strip()
    if not cleaned:
        return False
    if cleaned.startswith(("/", "\\")) or WINDOWS_DRIVE_RE.match(cleaned):
        return False
    if "\x00" in cleaned:
        return False
    parts = re.split(r"[\\/]+", cleaned)
    if any(part == ".." for part in parts):
        return False
    return True


def resolve_safe_path(base_dir: Path, rel_path: str) -> Optional[Path]:
    """Resolve caminho relativo seguro garantindo contenção dentro de base_dir."""
    if not is_safe_relative_path(rel_path):
        return None
    base_resolved = base_dir.resolve()
    candidate = (base_resolved / rel_path).resolve()
    try:
        candidate.relative_to(base_resolved)
    except ValueError:
        return None
    return candidate


def validate_evidence_path_safe(workspace_root: Path, raw_path: Any) -> Tuple[bool, str, str]:
    """
    Valida segurança e existência física de evidence[].path.
    Retorna (ok, error_code, message).
    Nota: existência física não comprova veracidade semântica da afirmação.
    """
    if not is_safe_relative_path(raw_path):
        return (
            False,
            "UNSAFE_EVIDENCE_PATH",
            "Caminho de evidência inseguro (absoluto, vazio ou tentativa de path traversal).",
        )

    cleaned = raw_path.strip()
    has_wildcard = any(ch in cleaned for ch in WILDCARD_CHARS)
    if has_wildcard:
        # Extrai prefixo de diretório antes do primeiro metacaractere
        parts = re.split(r"[\\/]+", cleaned)
        prefix_parts: List[str] = []
        for part in parts:
            if any(ch in part for ch in WILDCARD_CHARS):
                break
            prefix_parts.append(part)
        if not prefix_parts:
            return (
                False,
                "UNSAFE_EVIDENCE_WILDCARD",
                "Padrão wildcard em evidência sem diretório-base seguro.",
            )
        prefix_rel = "/".join(prefix_parts)
        resolved_prefix = resolve_safe_path(workspace_root, prefix_rel)
        if resolved_prefix is None or not resolved_prefix.is_dir():
            return (
                False,
                "EVIDENCE_PATH_NOT_FOUND",
                "Diretório-base de evidência com wildcard não encontrado no workspace.",
            )
        return True, "", ""

    resolved = resolve_safe_path(workspace_root, cleaned)
    if resolved is None:
        return (
            False,
            "UNSAFE_EVIDENCE_PATH",
            "Caminho de evidência escapa dos limites do workspace.",
        )
    if not resolved.exists():
        return (
            False,
            "EVIDENCE_PATH_NOT_FOUND",
            "Caminho de evidência não encontrado no workspace.",
        )
    return True, "", ""


# ---------------------------------------------------------------------------
# CV-003: Validação estrutural mínima de workspace.yaml e index.yaml
# ---------------------------------------------------------------------------


def _validate_workspace_structure(
    workspace_data: Dict[str, Any], report: ValidationReport
) -> Tuple[bool, Dict[str, Dict[str, Any]]]:
    before = report.error_count
    projects: Dict[str, Dict[str, Any]] = {}

    domains = workspace_data.get("domains")
    if not isinstance(domains, dict) or not domains:
        report.add_error(
            "structural",
            "WORKSPACE_STRUCTURE_INVALID",
            "workspace.yaml",
            "Campo obrigatório 'domains' ausente ou não é mapeamento não vazio.",
        )
        return False, projects

    for domain_id, domain_cfg in domains.items():
        dom_label = _safe_key_label(domain_id)
        if not isinstance(domain_cfg, dict):
            report.add_error(
                "structural",
                "WORKSPACE_STRUCTURE_INVALID",
                f"workspace.yaml#domains.{dom_label}",
                "Definição de domínio deve ser um mapeamento.",
            )
            continue
        domain_path = domain_cfg.get("path")
        if not is_safe_relative_path(domain_path):
            report.add_error(
                "structural",
                "WORKSPACE_UNSAFE_PATH",
                f"workspace.yaml#domains.{dom_label}.path",
                "Caminho de domínio ausente ou inseguro.",
            )
            continue
        proj_list = domain_cfg.get("projects")
        if not isinstance(proj_list, list):
            report.add_error(
                "structural",
                "WORKSPACE_STRUCTURE_INVALID",
                f"workspace.yaml#domains.{dom_label}.projects",
                "Lista 'projects' ausente ou tipo inválido.",
            )
            continue

        for idx, proj in enumerate(proj_list):
            if not isinstance(proj, dict):
                report.add_error(
                    "structural",
                    "WORKSPACE_STRUCTURE_INVALID",
                    f"workspace.yaml#domains.{dom_label}.projects[{idx}]",
                    "Entrada de projeto deve ser um mapeamento.",
                )
                continue
            pid = proj.get("id")
            ppath = proj.get("path")
            if not isinstance(pid, str) or not SAFE_IDENTIFIER_RE.match(pid):
                report.add_error(
                    "structural",
                    "WORKSPACE_INVALID_PROJECT_ID",
                    f"workspace.yaml#domains.{dom_label}.projects[{idx}].id",
                    "Identificador de projeto ausente ou inválido.",
                )
                continue
            if not is_safe_relative_path(ppath):
                report.add_error(
                    "structural",
                    "WORKSPACE_UNSAFE_PATH",
                    f"workspace.yaml#domains.{dom_label}.projects[{pid}].path",
                    "Caminho relativo do projeto ausente ou inseguro.",
                )
                continue
            if pid in projects:
                report.add_error(
                    "semantic",
                    "WORKSPACE_DUPLICATE_PROJECT_ID",
                    f"workspace.yaml#domains.{dom_label}.projects[{pid}]",
                    f"Identificador de projeto duplicado em workspace.yaml ('{pid}').",
                )
                continue

            deps = proj.get("dependencies", [])
            if deps is not None and not isinstance(deps, list):
                report.add_error(
                    "structural",
                    "WORKSPACE_STRUCTURE_INVALID",
                    f"workspace.yaml#domains.{dom_label}.projects[{pid}].dependencies",
                    "Campo 'dependencies' deve ser uma lista.",
                )
                deps = []

            rel_repo = f"{domain_path.strip('/')}/{ppath.strip('/')}"
            projects[pid] = {
                "id": pid,
                "domain": domain_id,
                "repository_path": rel_repo,
                "dependencies": deps or [],
            }

    return report.error_count == before, projects


def _validate_index_structure(
    index_data: Dict[str, Any], report: ValidationReport
) -> Tuple[bool, Dict[str, Dict[str, Any]]]:
    before = report.error_count
    entries_map: Dict[str, Dict[str, Any]] = {}

    for req_section in ("schemas", "templates", "global", "domains", "projects"):
        if not isinstance(index_data.get(req_section), dict):
            report.add_error(
                "structural",
                "INDEX_STRUCTURE_INVALID",
                f".harness/context/index.yaml#{req_section}",
                f"Seção obrigatória '{req_section}' ausente ou tipo inválido.",
            )

    projects_section = index_data.get("projects")
    if not isinstance(projects_section, dict):
        return False, entries_map

    raw_entries = projects_section.get("entries")
    if not isinstance(raw_entries, list):
        report.add_error(
            "structural",
            "INDEX_STRUCTURE_INVALID",
            ".harness/context/index.yaml#projects.entries",
            "Campo obrigatório 'entries' ausente ou não é lista.",
        )
        return False, entries_map

    for idx, entry in enumerate(raw_entries):
        if not isinstance(entry, dict):
            report.add_error(
                "structural",
                "INDEX_STRUCTURE_INVALID",
                f".harness/context/index.yaml#projects.entries[{idx}]",
                "Entrada de projeto em index.yaml deve ser um mapeamento.",
            )
            continue
        pid = entry.get("id")
        if not isinstance(pid, str) or not SAFE_IDENTIFIER_RE.match(pid):
            report.add_error(
                "structural",
                "INDEX_INVALID_PROJECT_ID",
                f".harness/context/index.yaml#projects.entries[{idx}].id",
                "Identificador de projeto ausente ou inválido em index.yaml.",
            )
            continue
        if pid in entries_map:
            report.add_error(
                "semantic",
                "INDEX_DUPLICATE_PROJECT_ID",
                f".harness/context/index.yaml#projects[{pid}]",
                f"Identificador de projeto duplicado em index.yaml ('{pid}').",
            )
            continue

        # Validação estrutural dos estados REF-004 no index.yaml
        for state_field, allowed in (
            ("discovery_state", VALID_DISCOVERY_STATES),
            ("human_review_state", VALID_HUMAN_REVIEW_STATES),
            ("schema_validation_state", VALID_SCHEMA_VALIDATION_STATES),
            ("freshness_state", VALID_FRESHNESS_STATES),
        ):
            if entry.get(state_field) not in allowed:
                report.add_error(
                    "structural",
                    "INDEX_INVALID_STATE",
                    f".harness/context/index.yaml#projects[{pid}].{state_field}",
                    f"Estado '{state_field}' ausente ou fora do conjunto permitido.",
                )

        entries_map[pid] = entry

    return report.error_count == before, entries_map


# ---------------------------------------------------------------------------
# Pipeline principal em 5 fases (CV-003)
# ---------------------------------------------------------------------------


def validate_workspace(workspace_root: Path) -> ValidationReport:
    report = ValidationReport()
    context_root = workspace_root / ".harness" / "context"

    # =========================================================================
    # FASE 1 — PARSING
    # =========================================================================
    workspace_data, ws_err = load_yaml_file(workspace_root / "workspace.yaml")
    if ws_err:
        report.add_error("parsing", ws_err[0], "workspace.yaml", ws_err[1])

    index_data, idx_err = load_yaml_file(context_root / "index.yaml")
    if idx_err:
        report.add_error("parsing", idx_err[0], ".harness/context/index.yaml", idx_err[1])

    schema_data, sch_err = load_json_file(
        context_root / "schemas" / "project-profile.schema.json"
    )
    if sch_err:
        report.add_error(
            "parsing",
            sch_err[0],
            ".harness/context/schemas/project-profile.schema.json",
            sch_err[1],
        )

    template_data, tpl_err = load_yaml_file(context_root / "templates" / "PROFILE.yaml")
    if tpl_err:
        report.add_error(
            "parsing", tpl_err[0], ".harness/context/templates/PROFILE.yaml", tpl_err[1]
        )

    if workspace_data is None or index_data is None or schema_data is None:
        return report

    # =========================================================================
    # FASE 2 — VALIDAÇÃO ESTRUTURAL
    # =========================================================================
    try:
        Draft202012Validator.check_schema(schema_data)
        validator = build_offline_validator(schema_data)
        report.schema_valid = True
    except js_exceptions.SchemaError:
        report.add_error(
            "structural",
            "SCHEMA_DRAFT202012_INVALID",
            ".harness/context/schemas/project-profile.schema.json",
            "O arquivo não é um JSON Schema Draft 2020-12 válido.",
        )
        return report

    ws_ok, ws_projects = _validate_workspace_structure(workspace_data, report)
    report.workspace_structure_valid = ws_ok

    idx_ok, idx_projects = _validate_index_structure(index_data, report)
    report.index_structure_valid = idx_ok

    # Validação estrutural do template PROFILE.yaml (separado dos perfis reais)
    if template_data is not None:
        tpl_schema_ok = _run_schema_validation(
            validator,
            template_data,
            ".harness/context/templates/PROFILE.yaml",
            "TEMPLATE",
            report,
        )
        if tpl_schema_ok:
            tpl_pid = (template_data.get("project") or {}).get("id")
            tpl_dstate = (template_data.get("discovery") or {}).get("discovery_state")
            if tpl_pid != "unknown" or tpl_dstate != "not-started":
                report.add_error(
                    "semantic",
                    "TEMPLATE_NOT_NEUTRAL",
                    ".harness/context/templates/PROFILE.yaml",
                    "Template deve manter project.id='unknown' e discovery.discovery_state='not-started'.",
                )
            else:
                report.template_valid = True

    # Parsing + validação estrutural individual de cada perfil (falha isolada por perfil)
    parsed_valid_profiles: Dict[str, Dict[str, Any]] = {}
    for pid, entry in sorted(idx_projects.items()):
        dstate = entry.get("discovery_state")
        if dstate == "not-started":
            report.not_started_projects.append(pid)
            continue
        if dstate not in VALID_DISCOVERY_STATES:
            continue

        report.discovered_projects.append(pid)
        profile_rel = entry.get("profile")
        if not is_safe_relative_path(profile_rel):
            report.add_error(
                "paths",
                "UNSAFE_PROFILE_PATH",
                f".harness/context/index.yaml#projects[{pid}].profile",
                "Caminho de perfil ausente ou inseguro.",
            )
            report.validated_profiles[pid] = "failed"
            continue

        profile_path = resolve_safe_path(context_root, profile_rel)
        target_label = f".harness/context/{profile_rel}"
        if profile_path is None or not profile_path.is_file():
            report.add_error(
                "paths",
                "PROFILE_MISSING",
                target_label,
                f"Projeto '{pid}' já iniciado/descoberto, mas PROFILE.yaml não foi encontrado.",
            )
            report.validated_profiles[pid] = "failed"
            continue

        prof_data, prof_err = load_yaml_file(profile_path)
        if prof_err or prof_data is None:
            report.add_error("parsing", prof_err[0], target_label, prof_err[1])
            report.validated_profiles[pid] = "failed"
            continue

        if not _run_schema_validation(validator, prof_data, target_label, "PROFILE", report):
            # CV-003: não executa validação semântica em perfil rejeitado pelo schema
            report.validated_profiles[pid] = "failed"
            continue

        parsed_valid_profiles[pid] = prof_data

    # =========================================================================
    # FASE 3 — VALIDAÇÃO SEMÂNTICA (CV-005 e CV-006)
    # =========================================================================
    ws_ids: Set[str] = set(ws_projects.keys())
    idx_ids: Set[str] = set(idx_projects.keys())

    for missing in sorted(ws_ids - idx_ids):
        report.add_error(
            "semantic",
            "PROJECT_ID_MISSING_IN_INDEX",
            ".harness/context/index.yaml",
            f"Projeto '{missing}' existe em workspace.yaml mas está ausente em index.yaml.",
        )
    for extra in sorted(idx_ids - ws_ids):
        report.add_error(
            "semantic",
            "PROJECT_ID_UNKNOWN_IN_WORKSPACE",
            ".harness/context/index.yaml",
            f"Projeto '{extra}' existe em index.yaml mas não está cadastrado em workspace.yaml.",
        )

    # Integridade referencial das dependências em workspace.yaml
    for pid, ws_proj in sorted(ws_projects.items()):
        for dep_idx, dep in enumerate(ws_proj["dependencies"]):
            if not isinstance(dep, dict):
                continue
            target_proj = dep.get("project")
            if not isinstance(target_proj, str) or target_proj not in ws_ids:
                report.add_error(
                    "semantic",
                    "WORKSPACE_UNKNOWN_DEPENDENCY",
                    f"workspace.yaml#projects[{pid}].dependencies[{dep_idx}]",
                    "Dependência aponta para projeto não cadastrado em workspace.yaml.",
                )
            elif target_proj == pid:
                report.add_error(
                    "semantic",
                    "WORKSPACE_SELF_DEPENDENCY",
                    f"workspace.yaml#projects[{pid}].dependencies[{dep_idx}]",
                    "Dependência em workspace.yaml referencia o próprio repositório.",
                )

    # Consistência de domínio/repositório entre workspace.yaml e index.yaml
    for pid, entry in sorted(idx_projects.items()):
        if pid in ws_projects:
            ws_proj = ws_projects[pid]
            if entry.get("domain") != ws_proj["domain"]:
                report.add_error(
                    "semantic",
                    "DOMAIN_MISMATCH",
                    f".harness/context/index.yaml#projects[{pid}].domain",
                    "Domínio em index.yaml diverge de workspace.yaml.",
                )
            repo_cfg = entry.get("repository_path")
            if isinstance(repo_cfg, dict) and isinstance(repo_cfg.get("path"), str):
                if repo_cfg["path"].strip("/") != ws_proj["repository_path"]:
                    report.add_error(
                        "semantic",
                        "REPO_PATH_MISMATCH",
                        f".harness/context/index.yaml#projects[{pid}].repository_path",
                        "Caminho de repositório em index.yaml diverge de workspace.yaml.",
                    )

    # Semântica por perfil aprovado na Fase 2
    for pid, prof_data in sorted(parsed_valid_profiles.items()):
        entry = idx_projects[pid]
        target_label = f".harness/context/{entry.get('profile')}"
        before_prof = report.error_count

        _validate_profile_semantics(
            pid=pid,
            prof_data=prof_data,
            ws_projects=ws_projects,
            idx_entry=entry,
            target_label=target_label,
            report=report,
        )

        # =====================================================================
        # FASE 4 (parte perfil) — VERIFICAÇÃO DE CAMINHOS DO PERFIL
        # =====================================================================
        _validate_profile_paths(
            workspace_root=workspace_root,
            context_root=context_root,
            pid=pid,
            prof_data=prof_data,
            idx_entry=entry,
            target_label=target_label,
            report=report,
        )

        report.validated_profiles[pid] = (
            "passed" if report.error_count == before_prof else "failed"
        )

    # =========================================================================
    # FASE 4 (parte global/workspace) — VERIFICAÇÃO DE CAMINHOS FÍSICOS
    # =========================================================================
    _validate_global_and_project_paths(
        workspace_root=workspace_root,
        context_root=context_root,
        index_data=index_data,
        idx_projects=idx_projects,
        report=report,
    )

    # =========================================================================
    # FASE 5 — CONSOLIDAÇÃO (retorna objeto pronto para formatação textual/JSON)
    # =========================================================================
    return report


def _validate_profile_semantics(
    *,
    pid: str,
    prof_data: Dict[str, Any],
    ws_projects: Dict[str, Dict[str, Any]],
    idx_entry: Dict[str, Any],
    target_label: str,
    report: ValidationReport,
) -> None:
    proj = prof_data["project"]
    if proj["id"] != pid:
        report.add_error(
            "semantic",
            "PROFILE_ID_MISMATCH",
            f"{target_label}#project.id",
            f"Identificador do perfil diverge do projeto esperado ('{pid}').",
        )

    ws_proj = ws_projects.get(pid)
    if ws_proj is not None:
        if proj["domain"] != ws_proj["domain"]:
            report.add_error(
                "semantic",
                "PROFILE_DOMAIN_MISMATCH",
                f"{target_label}#project.domain",
                "Domínio do perfil diverge de workspace.yaml.",
            )
        if proj["path"].strip("/") != ws_proj["repository_path"]:
            report.add_error(
                "semantic",
                "PROFILE_PATH_MISMATCH",
                f"{target_label}#project.path",
                "Caminho do repositório no perfil diverge de workspace.yaml.",
            )

    # Consistência dos 4 estados REF-004 entre index.yaml e PROFILE.yaml
    disc = prof_data["discovery"]
    for sk in (
        "discovery_state",
        "human_review_state",
        "schema_validation_state",
        "freshness_state",
    ):
        if idx_entry.get(sk) != disc.get(sk):
            report.add_error(
                "semantic",
                "STATE_MISMATCH",
                f"{target_label}#discovery.{sk}",
                f"Estado '{sk}' diverge entre index.yaml e PROFILE.yaml.",
            )

    # CV-005 & CV-006: dependências internas e search_scope para no-usage-observed
    ws_ids = set(ws_projects.keys())
    deps = prof_data["dependencies"]
    for group_name in ("internal", "external"):
        for idx, dep in enumerate(deps[group_name]):
            dep_target = f"{target_label}#dependencies.{group_name}[{idx}]"
            if dep.get("usage") == "no-usage-observed":
                sscope = dep.get("search_scope")
                if not isinstance(sscope, str) or not sscope.strip():
                    report.add_error(
                        "semantic",
                        "MISSING_SEARCH_SCOPE",
                        dep_target,
                        "Dependência com usage='no-usage-observed' exige campo 'search_scope' preenchido.",
                    )
            if group_name == "internal":
                dep_pid = dep.get("project_id")
                if dep_pid is not None and dep_pid not in ws_ids:
                    report.add_error(
                        "semantic",
                        "UNKNOWN_INTERNAL_DEPENDENCY",
                        dep_target,
                        "Dependência interna referencia project_id não cadastrado em workspace.yaml.",
                    )
                # Nota CV-005: dep_pid == pid é permitido quando representa submódulo intra-projeto
                # (ex.: fis-service-resources dentro de fis-service), sem confundir com ciclo entre repos.

    # CV-006: consistência de consumidores internos conhecidos
    for idx, cons in enumerate(prof_data["consumers"]["items"]):
        cons_target = f"{target_label}#consumers.items[{idx}]"
        cons_domain = cons.get("domain")
        cons_pid = cons.get("project_id")
        if cons_domain in {"fis", "gal"}:
            if cons_pid not in ws_projects:
                report.add_error(
                    "semantic",
                    "UNKNOWN_INTERNAL_CONSUMER",
                    cons_target,
                    "Consumidor interno referencia project_id não cadastrado em workspace.yaml.",
                )
            elif ws_projects[cons_pid]["domain"] != cons_domain:
                report.add_error(
                    "semantic",
                    "CONSUMER_DOMAIN_MISMATCH",
                    cons_target,
                    "Domínio declarado para consumidor interno diverge de workspace.yaml.",
                )

    # CV-006: unicidade dos IDs de evidência dentro do perfil
    seen_ev_ids: Set[str] = set()
    for idx, ev in enumerate(prof_data["evidence"]):
        ev_id = ev["id"]
        if ev_id in seen_ev_ids:
            report.add_error(
                "semantic",
                "DUPLICATE_EVIDENCE_ID",
                f"{target_label}#evidence[{idx}]",
                f"Identificador de evidência duplicado no perfil ('{_safe_key_label(ev_id)}').",
            )
        seen_ev_ids.add(ev_id)


def _validate_profile_paths(
    *,
    workspace_root: Path,
    context_root: Path,
    pid: str,
    prof_data: Dict[str, Any],
    idx_entry: Dict[str, Any],
    target_label: str,
    report: ValidationReport,
) -> None:
    # Documentos obrigatórios do projeto descoberto
    docs = idx_entry.get("documents")
    if not isinstance(docs, dict):
        report.add_error(
            "paths",
            "PROJECT_DOCS_MISSING",
            f".harness/context/index.yaml#projects[{pid}].documents",
            "Mapeamento de documentos obrigatórios ausente para projeto descoberto.",
        )
    else:
        for doc_key in REQUIRED_PROJECT_DOCS:
            doc_rel = docs.get(doc_key)
            if not is_safe_relative_path(doc_rel):
                report.add_error(
                    "paths",
                    "UNSAFE_DOCUMENT_PATH",
                    f".harness/context/index.yaml#projects[{pid}].documents.{doc_key}",
                    f"Caminho do documento obrigatório '{doc_key}' ausente ou inseguro.",
                )
                continue
            resolved_doc = resolve_safe_path(context_root, doc_rel)
            if resolved_doc is None or not resolved_doc.is_file():
                report.add_error(
                    "paths",
                    "PROJECT_DOC_MISSING",
                    f".harness/context/{doc_rel}",
                    f"Documento obrigatório '{doc_key}' do projeto '{pid}' não encontrado.",
                )

    # Caminhos das evidências (CV-006)
    for idx, ev in enumerate(prof_data["evidence"]):
        ev_id_safe = _safe_key_label(ev.get("id"))
        ok, err_code, err_msg = validate_evidence_path_safe(workspace_root, ev.get("path"))
        if not ok:
            report.add_error(
                "paths",
                err_code,
                f"{target_label}#evidence[{idx}:{ev_id_safe}]",
                err_msg,
            )


def _validate_global_and_project_paths(
    *,
    workspace_root: Path,
    context_root: Path,
    index_data: Dict[str, Any],
    idx_projects: Dict[str, Dict[str, Any]],
    report: ValidationReport,
) -> None:
    # Schemas e templates (context_root)
    for section in ("schemas", "templates"):
        block = index_data.get(section)
        if not isinstance(block, dict):
            continue
        for key, value in block.items():
            if key == "base":
                continue
            target = f".harness/context/index.yaml#{section}.{_safe_key_label(key)}"
            if not is_safe_relative_path(value):
                report.add_error("paths", "UNSAFE_PATH", target, "Caminho relativo inseguro.")
                continue
            resolved = resolve_safe_path(context_root, value)
            if resolved is None or not resolved.exists():
                report.add_error("paths", "PATH_NOT_FOUND", target, "Caminho declarado em context_root não existe.")

    # Global docs e rules (workspace_root)
    global_cfg = index_data.get("global")
    if isinstance(global_cfg, dict):
        for group in ("always_load", "core_docs", "on_demand_docs", "rules"):
            items = global_cfg.get(group)
            if not isinstance(items, list):
                continue
            for idx, rel_path in enumerate(items):
                target = f".harness/context/index.yaml#global.{group}[{idx}]"
                if not is_safe_relative_path(rel_path):
                    report.add_error("paths", "UNSAFE_PATH", target, "Caminho relativo inseguro.")
                    continue
                resolved = resolve_safe_path(workspace_root, rel_path)
                if resolved is None or not resolved.exists():
                    report.add_error("paths", "PATH_NOT_FOUND", target, "Caminho declarado em workspace_root não existe.")

    # Domínios (workspace_root)
    domains_cfg = index_data.get("domains")
    if isinstance(domains_cfg, dict):
        for dom_id, dom_data in domains_cfg.items():
            if not isinstance(dom_data, dict):
                continue
            instr = dom_data.get("instructions")
            if isinstance(instr, dict):
                rel_path = instr.get("path")
                target = f".harness/context/index.yaml#domains.{_safe_key_label(dom_id)}.instructions"
                if not is_safe_relative_path(rel_path):
                    report.add_error("paths", "UNSAFE_PATH", target, "Caminho de instruções de domínio inseguro.")
                else:
                    resolved = resolve_safe_path(workspace_root, rel_path)
                    if resolved is None or not resolved.exists():
                        report.add_error("paths", "PATH_NOT_FOUND", target, "Arquivo de instruções de domínio não encontrado.")

    # CV-005: Diretório do repositório e diretório de contexto para TODOS os projetos (inclusive not-started)
    for pid, entry in sorted(idx_projects.items()):
        # context_dir
        ctx_rel = entry.get("context_dir")
        ctx_target = f".harness/context/index.yaml#projects[{pid}].context_dir"
        if not is_safe_relative_path(ctx_rel):
            report.add_error("paths", "UNSAFE_PATH", ctx_target, "Caminho de diretório de contexto inseguro.")
        else:
            ctx_resolved = resolve_safe_path(context_root, ctx_rel)
            if ctx_resolved is None or not ctx_resolved.is_dir():
                report.add_error("paths", "CONTEXT_DIR_MISSING", ctx_target, "Diretório de contexto não encontrado.")

        # repository_path
        repo_cfg = entry.get("repository_path")
        repo_target = f".harness/context/index.yaml#projects[{pid}].repository_path"
        repo_rel = repo_cfg.get("path") if isinstance(repo_cfg, dict) else None
        if not is_safe_relative_path(repo_rel):
            report.add_error("paths", "UNSAFE_PATH", repo_target, "Caminho de repositório inseguro ou ausente.")
        else:
            repo_resolved = resolve_safe_path(workspace_root, repo_rel)
            if repo_resolved is None or not repo_resolved.is_dir():
                report.add_error("paths", "REPO_DIR_MISSING", repo_target, "Diretório físico do repositório não encontrado.")

        # Aviso se projeto not-started já possuir PROFILE.yaml
        if entry.get("discovery_state") == "not-started":
            prof_rel = entry.get("profile")
            if is_safe_relative_path(prof_rel):
                prof_resolved = resolve_safe_path(context_root, prof_rel)
                if prof_resolved is not None and prof_resolved.exists():
                    report.add_warning(
                        "paths",
                        "PROFILE_EXISTS_FOR_NOT_STARTED",
                        f".harness/context/{prof_rel}",
                        f"Projeto '{pid}' está marcado como 'not-started', mas PROFILE.yaml já existe.",
                    )


def format_text_report(report: ValidationReport) -> str:
    lines: List[str] = [
        "=== INF Harness — Context Validator Report ===",
        f"Schema Draft 2020-12: {'VALID' if report.schema_valid else 'INVALID'}",
        f"Workspace structure: {'VALID' if report.workspace_structure_valid else 'INVALID'}",
        f"Index structure: {'VALID' if report.index_structure_valid else 'INVALID'}",
        f"Template PROFILE.yaml: {'VALID' if report.template_valid else 'INVALID'}",
        f"Projetos descobertos ({len(report.discovered_projects)}): {', '.join(report.discovered_projects) or 'nenhum'}",
        f"Projetos não iniciados ({len(report.not_started_projects)}): {', '.join(report.not_started_projects) or 'nenhum'}",
    ]
    if report.validated_profiles:
        lines.append("Resultado por perfil:")
        for pid, status in sorted(report.validated_profiles.items()):
            lines.append(f"  - {pid}: {status.upper()}")
    lines.append(f"Erros: {report.error_count} | Avisos: {report.warning_count}")
    if report.issues:
        lines.append("Detalhes:")
        for issue in report.issues:
            lines.append(
                f"  [{issue.severity.upper()}][{issue.phase}] ({issue.code}) {issue.target}: {issue.message}"
            )
    lines.append(
        "Nota: a existência física de arquivos de evidência não comprova a veracidade semântica das afirmações."
    )
    lines.append(f"Resultado final: {'PASSED' if report.passed else 'FAILED'}")
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validador estático e offline (fail-closed) do Context Repository do INF Harness."
    )
    parser.add_argument(
        "--workspace-root",
        type=Path,
        default=Path.cwd(),
        help="Caminho da raiz do workspace INF (padrão: diretório atual).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emite o relatório consolidado sanitizado em formato JSON.",
    )
    args = parser.parse_args(argv)

    try:
        root = args.workspace_root.resolve()
    except OSError:
        print("[ERROR] Caminho de workspace inválido.", file=sys.stderr)
        return 2

    if not root.is_dir():
        print("[ERROR] Diretório de workspace inexistente ou inacessível.", file=sys.stderr)
        return 2
    if not (root / "workspace.yaml").is_file():
        print("[ERROR] Arquivo workspace.yaml não encontrado na raiz informada.", file=sys.stderr)
        return 2

    report = validate_workspace(root)
    if args.json:
        print(json.dumps(report.to_dict(), indent=2, ensure_ascii=False))
    else:
        print(format_text_report(report))

    return 0 if report.passed else 1


if __name__ == "__main__":
    sys.exit(main())
