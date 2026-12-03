#!/usr/bin/env python3
"""
INF Harness — Skill Validator (v0.3.0 — Hybrid Skills Engineering)

Ferramenta determinística, estritamente somente leitura e offline (fail-closed)
para validação de skills nativas (.harness/skills/), comunitárias
(.harness/vendor/skills/) e adaptadas (.harness/skills/), do Skill Registry
(.harness/skills/registry.yaml), do manifesto de lock
(.harness/vendor/skills.lock.yaml), dos JSON Schemas Draft 2020-12, do
frontmatter YAML Agent Skills, das referências e da integridade SHA-256.

Restrições obrigatórias:
- Nunca modifica arquivos.
- Nunca acessa a rede, nunca realiza downloads e nunca resolve $ref remoto.
- Nunca executa scripts de skills.
- Sanitização redact-by-default: nunca reproduz valores brutos de instância
  YAML/JSON nem trechos de conteúdo em mensagens de erro.
- Validação estrutural não equivale à qualidade semântica da skill.

Códigos de saída:
  0 - Validação concluída sem erros.
  1 - Uma ou mais falhas de validação encontradas.
  2 - Erro operacional (dependência offline ausente, argumento inválido ou
      diretório/workspace raiz inexistente).
"""

from __future__ import annotations

import argparse
import hashlib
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
SKILL_ID_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
WINDOWS_DRIVE_RE = re.compile(r"^[A-Za-z]:")
SHA256_HASH_RE = re.compile(r"^sha256:[a-f0-9]{64}$")
FENCED_CODE_BLOCK_RE = re.compile(r"(^|\n)([ \t]*)(`{3,}|~{3,})[^\n]*\n.*?\n[ \t]*\3[ \t]*(?=\n|$)", re.DOTALL)
INLINE_CODE_RE = re.compile(r"`[^`\n]+`")
MARKDOWN_LINK_RE = re.compile(r"(?<!!)\[[^\]]+\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")

VALID_ORIGINS = {"native", "community", "adapted"}
VALID_CATEGORIES = {"context", "meta", "java", "flutter", "quality", "architecture"}
VALID_STATUSES = {"draft", "experimental", "active", "deprecated"}
VALID_EXECUTION_MODES = {"read-only", "planning", "controlled-write", "validation"}
VALID_SECURITY_REVIEW_STATES = {"pending", "in-review", "approved", "rejected", "needs-revalidation"}
DEFAULT_EXCLUDED_PATTERNS = {".git", "__pycache__", ".DS_Store"}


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
    phase: str  # parsing | structural | semantic | paths | integrity
    severity: str  # error | warning
    code: str
    target: str
    message: str


@dataclass
class ValidationReport:
    registry_schema_valid: bool = False
    lock_schema_valid: bool = False
    registry_valid: bool = False
    lock_valid: bool = False
    cataloged_skills: List[str] = field(default_factory=list)
    uncataloged_skills: List[str] = field(default_factory=list)
    validated_skills: Dict[str, str] = field(default_factory=dict)
    locked_skills: List[str] = field(default_factory=list)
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
            "registry_schema_valid": self.registry_schema_valid,
            "lock_schema_valid": self.lock_schema_valid,
            "registry_valid": self.registry_valid,
            "lock_valid": self.lock_valid,
            "cataloged_skills": self.cataloged_skills,
            "uncataloged_skills": self.uncataloged_skills,
            "validated_skills": self.validated_skills,
            "locked_skills": self.locked_skills,
            "error_count": self.error_count,
            "warning_count": self.warning_count,
            "structural_only_disclaimer": (
                "A validação estrutural e de integridade confirma conformidade de "
                "schema, frontmatter, caminhos e hash; não comprova qualidade "
                "semântica nem substitui revisão humana ou avaliações comportamentais."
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
# Parsing seguro e sanitização redact-by-default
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
        expected_str = "/".join(str(t) for t in expected) if isinstance(expected, list) else str(expected)
        return f"Campo '{field_path}': tipo inválido (esperado: {expected_str}; regra 'type')."

    if rule == "enum":
        return f"Campo '{field_path}': valor fora do conjunto permitido (regra 'enum')."

    if rule == "additionalProperties":
        return f"Campo '{field_path}': propriedade adicional não permitida (regra 'additionalProperties')."

    if rule in {"pattern", "const", "minLength", "maxLength", "minItems", "maxItems", "uniqueItems"}:
        return f"Campo '{field_path}': valor não atende à restrição estrutural (regra '{rule}')."

    if rule in {"not", "oneOf", "anyOf", "allOf"}:
        return f"Campo '{field_path}': violação de regra condicional/estrutural ('{rule}')."

    return f"Campo '{field_path}': violação da regra '{rule}' do schema."


def parse_yaml_string(raw: str) -> Tuple[Optional[Dict[str, Any]], Optional[Tuple[str, str]]]:
    """Faz parsing estrito de string YAML sem expor conteúdo bruto."""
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


def load_yaml_file(path: Path) -> Tuple[Optional[Dict[str, Any]], Optional[Tuple[str, str]]]:
    """Lê e faz parsing estrito de arquivo YAML."""
    try:
        raw = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return None, ("YAML_ENCODING_ERROR", "Erro de codificação UTF-8 ao ler o arquivo YAML.")
    except OSError:
        return None, ("FILE_READ_ERROR", "Não foi possível ler o arquivo YAML.")
    return parse_yaml_string(raw)


def load_json_file(path: Path) -> Tuple[Optional[Dict[str, Any]], Optional[Tuple[str, str]]]:
    """Lê e faz parsing estrito de arquivo JSON rejeitando chaves duplicadas."""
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
# Validação JSON Schema Draft 2020-12 estritamente offline (fail-closed)
# ---------------------------------------------------------------------------


def build_offline_validator(schema: Dict[str, Any]) -> Draft202012Validator:
    """Constrói Draft202012Validator bloqueando qualquer recuperação remota de $ref."""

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
# Segurança de caminhos e integridade SHA-256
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


def resolve_markdown_relative_path(workspace_root: Path, doc_dir: Path, raw_link: str) -> Optional[Path]:
    """Resolve link Markdown relativo a doc_dir garantindo contenção em workspace_root."""
    cleaned = raw_link.strip()
    if not cleaned or cleaned.startswith(("/", "\\")) or WINDOWS_DRIVE_RE.match(cleaned) or "\x00" in cleaned:
        return None
    base_resolved = workspace_root.resolve()
    candidate = (doc_dir.resolve() / cleaned).resolve()
    try:
        candidate.relative_to(base_resolved)
    except ValueError:
        return None
    return candidate


def compute_directory_sha256(
    directory: Path, excluded_patterns: Optional[Iterable[str]] = None
) -> str:
    """
    Calcula hash SHA-256 canônico e determinístico sobre todos os arquivos
    regulares sob 'directory' (ordenados lexicograficamente por caminho POSIX).
    """
    excluded = set(excluded_patterns or DEFAULT_EXCLUDED_PATTERNS)
    base_resolved = directory.resolve()
    entries: List[Tuple[str, str]] = []

    for item in base_resolved.rglob("*"):
        if not item.is_file():
            continue
        rel = item.relative_to(base_resolved)
        if any(part in excluded for part in rel.parts):
            continue
        posix_rel = rel.as_posix()
        file_digest = hashlib.sha256(item.read_bytes()).hexdigest()
        entries.append((posix_rel, file_digest))

    entries.sort(key=lambda pair: pair[0])
    manifest = "".join(f"{rel}:{digest}\n" for rel, digest in entries)
    final_digest = hashlib.sha256(manifest.encode("utf-8")).hexdigest()
    return f"sha256:{final_digest}"


# ---------------------------------------------------------------------------
# Frontmatter Agent Skills e referências locais documentadas
# ---------------------------------------------------------------------------


def extract_frontmatter_and_body(
    raw_content: str,
) -> Tuple[Optional[str], str, Optional[Tuple[str, str]]]:
    """Extrai frontmatter YAML delimitado por '---' na linha 1 e o corpo Markdown."""
    normalized = raw_content.replace("\r\n", "\n").replace("\r", "\n")
    lines = normalized.split("\n")
    if not lines or lines[0].strip() != "---":
        return None, normalized, (
            "FRONTMATTER_MISSING",
            "Frontmatter YAML obrigatório ausente no início do arquivo SKILL.md.",
        )

    closing_idx: Optional[int] = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            closing_idx = idx
            break

    if closing_idx is None:
        return None, normalized, (
            "FRONTMATTER_UNCLOSED",
            "Delimitador de fechamento '---' do frontmatter YAML não encontrado.",
        )

    fm_text = "\n".join(lines[1:closing_idx])
    body_text = "\n".join(lines[closing_idx + 1 :])
    return fm_text, body_text, None


def extract_documented_local_links(markdown_body: str) -> List[str]:
    """
    Extrai links Markdown [texto](destino) fora de blocos de código cercados e
    código inline, ignorando URLs externas, âncoras internas e placeholders.
    """
    without_fenced = FENCED_CODE_BLOCK_RE.sub("\n", markdown_body)
    without_inline = INLINE_CODE_RE.sub("", without_fenced)
    links: List[str] = []
    for match in MARKDOWN_LINK_RE.finditer(without_inline):
        target = match.group(1).strip()
        if not target:
            continue
        lower = target.lower()
        if lower.startswith(("http://", "https://", "mailto:", "ftp://", "#")):
            continue
        target_no_anchor = target.split("#", 1)[0].strip()
        if not target_no_anchor:
            continue
        if any(ch in target_no_anchor for ch in ("{", "}", "<", ">", "*")):
            continue
        links.append(target_no_anchor)
    return links


def _detect_reference_cycles(graph: Dict[str, List[str]]) -> List[str]:
    """Retorna IDs de skills envolvidos em ciclos de referência."""
    visited: Set[str] = set()
    in_stack: Set[str] = set()
    cyclic_nodes: Set[str] = set()

    def _dfs(node: str) -> None:
        visited.add(node)
        in_stack.add(node)
        for nxt in graph.get(node, []):
            if nxt not in graph:
                continue
            if nxt in in_stack:
                cyclic_nodes.add(node)
                cyclic_nodes.add(nxt)
            elif nxt not in visited:
                _dfs(nxt)
        in_stack.remove(node)

    for skill_id in sorted(graph.keys()):
        if skill_id not in visited:
            _dfs(skill_id)
    return sorted(cyclic_nodes)


# ---------------------------------------------------------------------------
# Pipeline principal de validação
# ---------------------------------------------------------------------------


def validate_skills_workspace(workspace_root: Path) -> ValidationReport:
    report = ValidationReport()

    skills_root = workspace_root / ".harness" / "skills"
    vendor_root = workspace_root / ".harness" / "vendor"
    vendor_skills_root = vendor_root / "skills"

    registry_path = skills_root / "registry.yaml"
    registry_schema_path = skills_root / "_schemas" / "skill-registry.schema.json"
    lock_path = vendor_root / "skills.lock.yaml"
    lock_schema_path = skills_root / "_schemas" / "skills-lock.schema.json"

    # =========================================================================
    # FASE 1 — PARSING
    # =========================================================================
    registry_data: Optional[Dict[str, Any]] = None
    if not registry_path.is_file():
        report.add_error(
            "parsing",
            "REGISTRY_MISSING",
            ".harness/skills/registry.yaml",
            "Arquivo obrigatório .harness/skills/registry.yaml não encontrado.",
        )
    else:
        registry_data, reg_err = load_yaml_file(registry_path)
        if reg_err:
            report.add_error("parsing", reg_err[0], ".harness/skills/registry.yaml", reg_err[1])

    registry_schema_data: Optional[Dict[str, Any]] = None
    if not registry_schema_path.is_file():
        report.add_error(
            "parsing",
            "REGISTRY_SCHEMA_MISSING",
            ".harness/skills/_schemas/skill-registry.schema.json",
            "Schema obrigatório skill-registry.schema.json não encontrado.",
        )
    else:
        registry_schema_data, sch_err = load_json_file(registry_schema_path)
        if sch_err:
            report.add_error(
                "parsing",
                sch_err[0],
                ".harness/skills/_schemas/skill-registry.schema.json",
                sch_err[1],
            )

    lock_data: Optional[Dict[str, Any]] = None
    if not lock_path.is_file():
        report.add_error(
            "parsing",
            "SKILLS_LOCK_MISSING",
            ".harness/vendor/skills.lock.yaml",
            "Manifesto obrigatório .harness/vendor/skills.lock.yaml não encontrado.",
        )
    else:
        lock_data, lock_err = load_yaml_file(lock_path)
        if lock_err:
            report.add_error("parsing", lock_err[0], ".harness/vendor/skills.lock.yaml", lock_err[1])

    lock_schema_data: Optional[Dict[str, Any]] = None
    if not lock_schema_path.is_file():
        report.add_error(
            "parsing",
            "SKILLS_LOCK_SCHEMA_MISSING",
            ".harness/skills/_schemas/skills-lock.schema.json",
            "Schema obrigatório skills-lock.schema.json não encontrado.",
        )
    else:
        lock_schema_data, lsch_err = load_json_file(lock_schema_path)
        if lsch_err:
            report.add_error(
                "parsing",
                lsch_err[0],
                ".harness/skills/_schemas/skills-lock.schema.json",
                lsch_err[1],
            )

    # =========================================================================
    # FASE 2 — VALIDAÇÃO ESTRUTURAL (JSON Schema Draft 2020-12 offline)
    # =========================================================================
    if registry_schema_data is not None:
        try:
            Draft202012Validator.check_schema(registry_schema_data)
            registry_validator = build_offline_validator(registry_schema_data)
            report.registry_schema_valid = True
        except js_exceptions.SchemaError:
            report.add_error(
                "structural",
                "REGISTRY_SCHEMA_INVALID",
                ".harness/skills/_schemas/skill-registry.schema.json",
                "O arquivo não é um JSON Schema Draft 2020-12 válido.",
            )
            registry_validator = None

        if registry_validator is not None and registry_data is not None:
            report.registry_valid = _run_schema_validation(
                registry_validator,
                registry_data,
                ".harness/skills/registry.yaml",
                "REGISTRY",
                report,
            )

    if lock_schema_data is not None:
        try:
            Draft202012Validator.check_schema(lock_schema_data)
            lock_validator = build_offline_validator(lock_schema_data)
            report.lock_schema_valid = True
        except js_exceptions.SchemaError:
            report.add_error(
                "structural",
                "LOCK_SCHEMA_INVALID",
                ".harness/skills/_schemas/skills-lock.schema.json",
                "O arquivo não é um JSON Schema Draft 2020-12 válido.",
            )
            lock_validator = None

        if lock_validator is not None and lock_data is not None:
            report.lock_valid = _run_schema_validation(
                lock_validator,
                lock_data,
                ".harness/vendor/skills.lock.yaml",
                "LOCK",
                report,
            )

    if registry_data is None:
        return report

    raw_skills = registry_data.get("skills")
    if not isinstance(raw_skills, list):
        return report

    # =========================================================================
    # FASE 3 — VALIDAÇÃO INDIVIDUAL DE SKILLS (COM CONTINUIDADE APÓS FALHA)
    # =========================================================================
    seen_ids: Set[str] = set()
    seen_names: Dict[str, str] = {}
    cataloged_entries: Dict[str, Dict[str, Any]] = {}
    cataloged_dirs_native: Set[str] = set()
    cataloged_dirs_vendor: Set[str] = set()
    ref_graph: Dict[str, List[str]] = {}

    for idx, entry in enumerate(raw_skills):
        if not isinstance(entry, dict):
            report.add_error(
                "structural",
                "SKILL_ENTRY_INVALID",
                f".harness/skills/registry.yaml#skills[{idx}]",
                "Entrada de skill deve ser um mapeamento.",
            )
            continue

        raw_id = entry.get("id")
        skill_label = (
            raw_id
            if isinstance(raw_id, str) and SAFE_IDENTIFIER_RE.match(raw_id)
            else f"index-{idx}"
        )
        entry_target = f".harness/skills/registry.yaml#skills[{skill_label}]"
        entry_errors_before = report.error_count

        if not isinstance(raw_id, str) or not SKILL_ID_RE.match(raw_id) or len(raw_id) > 64:
            report.add_error(
                "semantic",
                "INVALID_SKILL_ID",
                entry_target,
                "Identificador de skill inválido (deve ser kebab-case com 1 a 64 caracteres).",
            )
            report.validated_skills[skill_label] = "failed"
            continue

        if raw_id in seen_ids:
            report.add_error(
                "semantic",
                "DUPLICATE_SKILL_ID",
                entry_target,
                f"Identificador de skill duplicado no registry ('{raw_id}').",
            )
            report.validated_skills[raw_id] = "failed"
            continue

        seen_ids.add(raw_id)
        report.cataloged_skills.append(raw_id)
        cataloged_entries[raw_id] = entry

        origin = entry.get("origin")
        category = entry.get("category")
        status = entry.get("status")
        exec_mode = entry.get("execution_mode")
        sec_state = entry.get("security_review_state")

        if origin not in VALID_ORIGINS:
            report.add_error("semantic", "INVALID_ORIGIN", entry_target, "Campo 'origin' inválido.")
        if category not in VALID_CATEGORIES:
            report.add_error("semantic", "INVALID_CATEGORY", entry_target, "Campo 'category' inválido.")
        if status not in VALID_STATUSES:
            report.add_error("semantic", "INVALID_STATUS", entry_target, "Campo 'status' inválido.")
        if exec_mode not in VALID_EXECUTION_MODES:
            report.add_error(
                "semantic", "INVALID_EXECUTION_MODE", entry_target, "Campo 'execution_mode' inválido."
            )
        if sec_state not in VALID_SECURITY_REVIEW_STATES:
            report.add_error(
                "semantic",
                "INVALID_SECURITY_REVIEW_STATE",
                entry_target,
                "Campo 'security_review_state' inválido.",
            )

        # Validação de procedência por origem
        provenance = entry.get("provenance")
        if origin in {"community", "adapted"} and not isinstance(provenance, dict):
            report.add_error(
                "semantic",
                "MISSING_PROVENANCE",
                entry_target,
                "Skills 'community' e 'adapted' exigem bloco obrigatório 'provenance'.",
            )
        elif origin == "native" and provenance is not None:
            report.add_error(
                "semantic",
                "UNEXPECTED_PROVENANCE",
                entry_target,
                "Skills 'native' não devem declarar bloco 'provenance'.",
            )

        # Validação de caminho e correspondência origem <-> localização
        raw_path = entry.get("path")
        if not is_safe_relative_path(raw_path):
            report.add_error(
                "paths",
                "UNSAFE_SKILL_PATH",
                entry_target,
                "Caminho da skill inseguro (absoluto, vazio ou tentativa de path traversal).",
            )
            report.validated_skills[raw_id] = "failed"
            continue

        normalized_path = raw_path.strip().replace("\\", "/")
        in_native_root = normalized_path.startswith(".harness/skills/")
        in_vendor_root = normalized_path.startswith(".harness/vendor/skills/")

        if not (in_native_root or in_vendor_root):
            report.add_error(
                "paths",
                "DISALLOWED_SKILL_LOCATION",
                entry_target,
                "Caminho da skill fora dos diretórios permitidos (.harness/skills/ ou .harness/vendor/skills/).",
            )
            report.validated_skills[raw_id] = "failed"
            continue

        if origin in {"native", "adapted"} and not in_native_root:
            report.add_error(
                "semantic",
                "ORIGIN_LOCATION_MISMATCH",
                entry_target,
                "Skills 'native' e 'adapted' devem residir em .harness/skills/{id}/SKILL.md.",
            )
        elif origin == "community" and not in_vendor_root:
            report.add_error(
                "semantic",
                "ORIGIN_LOCATION_MISMATCH",
                entry_target,
                "Skills 'community' devem residir em .harness/vendor/skills/{id}/SKILL.md.",
            )

        resolved_skill_file = resolve_safe_path(workspace_root, normalized_path)
        if resolved_skill_file is None:
            report.add_error(
                "paths",
                "UNSAFE_SKILL_PATH",
                entry_target,
                "Caminho da skill escapa dos limites do workspace.",
            )
            report.validated_skills[raw_id] = "failed"
            continue

        dir_name = resolved_skill_file.parent.name
        if in_native_root:
            cataloged_dirs_native.add(dir_name)
        elif in_vendor_root:
            cataloged_dirs_vendor.add(dir_name)

        if resolved_skill_file.name != "SKILL.md":
            report.add_error(
                "paths",
                "INVALID_SKILL_FILENAME",
                normalized_path,
                "Arquivo principal da skill deve se chamar exatamente 'SKILL.md'.",
            )

        if dir_name != raw_id:
            report.add_error(
                "semantic",
                "ID_DIRECTORY_MISMATCH",
                normalized_path,
                f"Identificador '{raw_id}' não corresponde ao nome do diretório da skill.",
            )

        if not resolved_skill_file.is_file():
            report.add_error(
                "paths",
                "SKILL_FILE_MISSING",
                normalized_path,
                "Arquivo SKILL.md referenciado no registry não foi encontrado.",
            )
            report.validated_skills[raw_id] = "failed"
            continue

        # Leitura e validação do frontmatter YAML do SKILL.md
        try:
            raw_md = resolved_skill_file.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            report.add_error(
                "parsing",
                "SKILL_ENCODING_ERROR",
                normalized_path,
                "Erro de codificação UTF-8 ao ler SKILL.md.",
            )
            report.validated_skills[raw_id] = "failed"
            continue
        except OSError:
            report.add_error(
                "parsing",
                "SKILL_READ_ERROR",
                normalized_path,
                "Não foi possível ler o arquivo SKILL.md.",
            )
            report.validated_skills[raw_id] = "failed"
            continue

        fm_text, body_text, fm_extract_err = extract_frontmatter_and_body(raw_md)
        if fm_extract_err or fm_text is None:
            report.add_error("semantic", fm_extract_err[0], normalized_path, fm_extract_err[1])
            report.validated_skills[raw_id] = "failed"
            continue

        fm_data, fm_parse_err = parse_yaml_string(fm_text)
        if fm_parse_err or fm_data is None:
            report.add_error(
                "parsing",
                f"FRONTMATTER_{fm_parse_err[0]}",
                normalized_path,
                f"Frontmatter inválido: {fm_parse_err[1]}",
            )
            report.validated_skills[raw_id] = "failed"
            continue

        fm_name = fm_data.get("name")
        fm_desc = fm_data.get("description")
        fm_meta = fm_data.get("metadata")

        if not isinstance(fm_name, str) or not SKILL_ID_RE.match(fm_name) or len(fm_name) > 64:
            report.add_error(
                "semantic",
                "FRONTMATTER_INVALID_NAME",
                normalized_path,
                "Campo 'name' ausente ou fora do padrão kebab-case (1 a 64 caracteres) no frontmatter.",
            )
        else:
            if fm_name != dir_name:
                report.add_error(
                    "semantic",
                    "NAME_DIRECTORY_MISMATCH",
                    normalized_path,
                    "Campo 'name' do frontmatter não corresponde ao nome do diretório da skill.",
                )
            if fm_name != raw_id:
                report.add_error(
                    "semantic",
                    "NAME_ID_MISMATCH",
                    normalized_path,
                    f"Campo 'name' do frontmatter não corresponde ao 'id' ('{raw_id}') no registry.",
                )
            if fm_name in seen_names:
                report.add_error(
                    "semantic",
                    "DUPLICATE_SKILL_NAME",
                    normalized_path,
                    f"Nome de skill duplicado entre múltiplos SKILL.md ('{fm_name}').",
                )
            else:
                seen_names[fm_name] = normalized_path

        if not isinstance(fm_desc, str) or not fm_desc.strip():
            report.add_error(
                "semantic",
                "FRONTMATTER_MISSING_DESCRIPTION",
                normalized_path,
                "Campo obrigatório 'description' ausente ou vazio no frontmatter.",
            )
        elif len(fm_desc.strip()) > 1024:
            report.add_error(
                "semantic",
                "FRONTMATTER_DESCRIPTION_TOO_LONG",
                normalized_path,
                "Campo 'description' excede o limite de 1024 caracteres do padrão Agent Skills.",
            )

        if fm_meta is not None and not isinstance(fm_meta, dict):
            report.add_error(
                "semantic",
                "FRONTMATTER_INVALID_METADATA",
                normalized_path,
                "Campo opcional 'metadata' do frontmatter deve ser um mapeamento.",
            )

        # Validação de caminhos de evaluation_evidence
        eval_evidences = entry.get("evaluation_evidence")
        if isinstance(eval_evidences, list):
            for ev_idx, ev_path in enumerate(eval_evidences):
                ev_target = f"{entry_target}.evaluation_evidence[{ev_idx}]"
                if not is_safe_relative_path(ev_path):
                    report.add_error(
                        "paths",
                        "UNSAFE_EVIDENCE_PATH",
                        ev_target,
                        "Caminho de evidência de avaliação inseguro.",
                    )
                    continue
                resolved_ev = resolve_safe_path(workspace_root, ev_path)
                if resolved_ev is None or not resolved_ev.exists():
                    report.add_error(
                        "paths",
                        "EVIDENCE_PATH_NOT_FOUND",
                        ev_target,
                        "Arquivo de evidência de avaliação não encontrado no workspace.",
                    )

        # Validação de referências locais explicitamente documentadas (fora de blocos de código)
        for local_link in extract_documented_local_links(body_text):
            resolved_link = resolve_markdown_relative_path(
                workspace_root, resolved_skill_file.parent, local_link
            )
            if resolved_link is None:
                report.add_error(
                    "paths",
                    "UNSAFE_LOCAL_REFERENCE",
                    normalized_path,
                    "Link local documentado no SKILL.md é absoluto ou escapa do workspace.",
                )
            elif not resolved_link.exists():
                report.add_error(
                    "paths",
                    "BROKEN_LOCAL_REFERENCE",
                    normalized_path,
                    "Referência local explicitamente documentada no SKILL.md não existe.",
                )

        refs = entry.get("references_skills")
        if isinstance(refs, list):
            ref_graph[raw_id] = [r for r in refs if isinstance(r, str)]
        else:
            ref_graph[raw_id] = []

        report.validated_skills[raw_id] = (
            "passed" if report.error_count == entry_errors_before else "failed"
        )

    # =========================================================================
    # FASE 4 — VALIDAÇÕES SEMÂNTICAS GLOBAIS, SKILLS NÃO CATALOGADAS E LOCKFILE
    # =========================================================================

    # 4.1 Referências entre skills (existência, auto-referência e ciclos)
    for sid, refs in sorted(ref_graph.items()):
        for ref_id in refs:
            ref_target = f".harness/skills/registry.yaml#skills[{sid}].references_skills"
            if ref_id == sid:
                report.add_error(
                    "semantic",
                    "SELF_SKILL_REFERENCE",
                    ref_target,
                    f"Skill '{sid}' não pode referenciar a si mesma.",
                )
            elif ref_id not in cataloged_entries:
                report.add_error(
                    "semantic",
                    "UNKNOWN_SKILL_REFERENCE",
                    ref_target,
                    f"Skill '{sid}' referencia skill inexistente no registry.",
                )

    for cyclic_id in _detect_reference_cycles(ref_graph):
        report.add_error(
            "semantic",
            "CIRCULAR_SKILL_REFERENCE",
            f".harness/skills/registry.yaml#skills[{cyclic_id}].references_skills",
            f"Ciclo detectado em references_skills envolvendo '{cyclic_id}'.",
        )

    # 4.2 Skills não catalogadas em .harness/skills/ e .harness/vendor/skills/
    if skills_root.is_dir():
        for child in sorted(skills_root.iterdir(), key=lambda p: p.name):
            if not child.is_dir() or child.name.startswith(("_", ".")):
                continue
            if child.name not in cataloged_dirs_native:
                rel_dir = f".harness/skills/{child.name}"
                report.uncataloged_skills.append(rel_dir)
                report.add_error(
                    "semantic",
                    "UNCATALOGED_SKILL",
                    rel_dir,
                    "Diretório de skill encontrado em .harness/skills/ sem cadastro no registry.yaml.",
                )

    if vendor_skills_root.is_dir():
        for child in sorted(vendor_skills_root.iterdir(), key=lambda p: p.name):
            if not child.is_dir() or child.name.startswith(("_", ".")):
                continue
            if child.name not in cataloged_dirs_vendor:
                rel_dir = f".harness/vendor/skills/{child.name}"
                report.uncataloged_skills.append(rel_dir)
                report.add_error(
                    "semantic",
                    "UNCATALOGED_VENDOR_SKILL",
                    rel_dir,
                    "Diretório de skill encontrado em .harness/vendor/skills/ sem cadastro no registry.yaml.",
                )

    # 4.3 Consistência registry.yaml <-> .harness/vendor/skills.lock.yaml e integridade SHA-256
    lock_entries_by_id: Dict[str, Dict[str, Any]] = {}
    lock_paths_seen: Set[str] = set()
    excluded_patterns = DEFAULT_EXCLUDED_PATTERNS

    if lock_data is not None:
        integrity_cfg = lock_data.get("integrity")
        if isinstance(integrity_cfg, dict) and isinstance(integrity_cfg.get("excluded_patterns"), list):
            excluded_patterns = {
                p for p in integrity_cfg["excluded_patterns"] if isinstance(p, str) and p
            } or DEFAULT_EXCLUDED_PATTERNS

        raw_lock_skills = lock_data.get("skills")
        if isinstance(raw_lock_skills, list):
            for lidx, lentry in enumerate(raw_lock_skills):
                if not isinstance(lentry, dict):
                    continue
                lid = lentry.get("id")
                lpath = lentry.get("local_path")
                ltarget = f".harness/vendor/skills.lock.yaml#skills[{lid if isinstance(lid, str) and SAFE_IDENTIFIER_RE.match(lid) else lidx}]"

                if isinstance(lid, str) and SKILL_ID_RE.match(lid):
                    if lid in lock_entries_by_id:
                        report.add_error(
                            "semantic",
                            "LOCK_DUPLICATE_ID",
                            ltarget,
                            f"Identificador duplicado em skills.lock.yaml ('{lid}').",
                        )
                    else:
                        lock_entries_by_id[lid] = lentry
                        report.locked_skills.append(lid)

                if not is_safe_relative_path(lpath):
                    report.add_error(
                        "paths",
                        "LOCK_UNSAFE_PATH",
                        ltarget,
                        "Caminho local_path inseguro em skills.lock.yaml.",
                    )
                    continue

                norm_lpath = lpath.strip().replace("\\", "/")
                if norm_lpath in lock_paths_seen:
                    report.add_error(
                        "semantic",
                        "LOCK_DUPLICATE_PATH",
                        ltarget,
                        "Caminho local_path duplicado em skills.lock.yaml.",
                    )
                lock_paths_seen.add(norm_lpath)

                if not norm_lpath.startswith(".harness/vendor/skills/"):
                    report.add_error(
                        "paths",
                        "LOCK_DISALLOWED_LOCATION",
                        ltarget,
                        "local_path em skills.lock.yaml deve residir sob .harness/vendor/skills/.",
                    )
                    continue

                resolved_ldir = resolve_safe_path(workspace_root, norm_lpath)
                if resolved_ldir is None or not resolved_ldir.is_dir():
                    report.add_error(
                        "paths",
                        "LOCK_DIR_MISSING",
                        ltarget,
                        "Diretório vendored declarado em skills.lock.yaml não foi encontrado.",
                    )
                    continue

                if not (resolved_ldir / "SKILL.md").is_file():
                    report.add_error(
                        "paths",
                        "LOCK_SKILL_FILE_MISSING",
                        ltarget,
                        "SKILL.md ausente no diretório vendored declarado em skills.lock.yaml.",
                    )

                expected_hash = lentry.get("integrity_hash")
                if isinstance(expected_hash, str):
                    if not SHA256_HASH_RE.match(expected_hash):
                        report.add_error(
                            "integrity",
                            "INVALID_INTEGRITY_HASH_FORMAT",
                            ltarget,
                            "Formato de integrity_hash inválido (esperado 'sha256:<64-hex>').",
                        )
                    else:
                        actual_hash = compute_directory_sha256(resolved_ldir, excluded_patterns)
                        if actual_hash != expected_hash:
                            report.add_error(
                                "integrity",
                                "INTEGRITY_HASH_MISMATCH",
                                ltarget,
                                "Hash SHA-256 calculado para a skill vendored diverge do valor registrado em skills.lock.yaml.",
                            )

    referenced_lock_ids: Set[str] = set()
    for sid, entry in sorted(cataloged_entries.items()):
        origin = entry.get("origin")
        prov = entry.get("provenance") if isinstance(entry.get("provenance"), dict) else None
        entry_target = f".harness/skills/registry.yaml#skills[{sid}]"

        if origin == "community":
            lock_id = prov.get("lock_entry_id") if prov else None
            if not isinstance(lock_id, str) or lock_id not in lock_entries_by_id:
                report.add_error(
                    "semantic",
                    "LOCK_ENTRY_MISSING",
                    entry_target,
                    f"Skill community '{sid}' não possui entrada correspondente em .harness/vendor/skills.lock.yaml.",
                )
                report.validated_skills[sid] = "failed"
            else:
                referenced_lock_ids.add(lock_id)
                lentry = lock_entries_by_id[lock_id]
                expected_skill_path = f"{lentry.get('local_path', '').rstrip('/')}/SKILL.md"
                actual_skill_path = str(entry.get("path", "")).replace("\\", "/")
                if expected_skill_path != actual_skill_path:
                    report.add_error(
                        "semantic",
                        "LOCK_PATH_MISMATCH",
                        entry_target,
                        f"Caminho da skill '{sid}' no registry diverge de local_path em skills.lock.yaml.",
                    )
                    report.validated_skills[sid] = "failed"
                for field_name in ("source_repository", "original_name", "pinned_revision", "license"):
                    if prov and prov.get(field_name) != lentry.get(field_name):
                        report.add_error(
                            "semantic",
                            "LOCK_PROVENANCE_MISMATCH",
                            entry_target,
                            f"Campo de procedência '{field_name}' em registry.yaml diverge de skills.lock.yaml.",
                        )
                        report.validated_skills[sid] = "failed"

        elif origin == "adapted" and prov and isinstance(prov.get("lock_entry_id"), str):
            lock_id = prov["lock_entry_id"]
            if lock_id not in lock_entries_by_id:
                report.add_error(
                    "semantic",
                    "LOCK_ENTRY_MISSING",
                    entry_target,
                    f"Skill adapted '{sid}' referencia lock_entry_id inexistente em skills.lock.yaml.",
                )
                report.validated_skills[sid] = "failed"
            else:
                referenced_lock_ids.add(lock_id)

    for lid in sorted(set(lock_entries_by_id.keys()) - referenced_lock_ids):
        report.add_error(
            "semantic",
            "ORPHAN_LOCK_ENTRY",
            f".harness/vendor/skills.lock.yaml#skills[{lid}]",
            f"Entrada '{lid}' em skills.lock.yaml não está referenciada no registry.yaml.",
        )

    return report


# ---------------------------------------------------------------------------
# Formatação textual e CLI
# ---------------------------------------------------------------------------


def format_text_report(report: ValidationReport) -> str:
    lines: List[str] = [
        "=== INF Harness — Skill Validator ===",
        f"Status geral:           {'PASS' if report.passed else 'FAIL'}",
        f"Registry Schema 2020-12:{'OK' if report.registry_schema_valid else 'FAIL'}",
        f"Lock Schema 2020-12:    {'OK' if report.lock_schema_valid else 'FAIL'}",
        f"Registry estrutural:    {'OK' if report.registry_valid else 'FAIL'}",
        f"Lock estrutural:        {'OK' if report.lock_valid else 'FAIL'}",
        f"Skills catalogadas:     {len(report.cataloged_skills)}",
        f"Skills não catalogadas: {len(report.uncataloged_skills)}",
        f"Skills no lockfile:     {len(report.locked_skills)}",
        f"Erros:                  {report.error_count}",
        f"Avisos:                 {report.warning_count}",
        "Nota: Validação estrutural e de integridade não comprova qualidade semântica nem substitui revisão humana.",
    ]

    if report.validated_skills:
        lines.append("")
        lines.append("Skills avaliadas:")
        for sid, status in sorted(report.validated_skills.items()):
            lines.append(f"  - {sid}: {status}")

    if report.issues:
        lines.append("")
        lines.append("Ocorrências:")
        for issue in report.issues:
            lines.append(
                f"  [{issue.severity.upper()}][{issue.phase}][{issue.code}] "
                f"{issue.target}: {issue.message}"
            )
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="INF Harness — Validador determinístico, offline e somente leitura de Skills."
    )
    parser.add_argument(
        "--workspace",
        type=Path,
        default=Path.cwd(),
        help="Raiz do workspace INF (padrão: diretório atual).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emite o relatório consolidado em formato JSON.",
    )
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return 2 if exc.code != 0 else 0

    workspace_root: Path = args.workspace
    if not workspace_root.exists() or not workspace_root.is_dir():
        print(
            "[ERROR] Diretório de workspace inexistente ou inválido.",
            file=sys.stderr,
        )
        return 2

    report = validate_skills_workspace(workspace_root)
    if args.json:
        print(json.dumps(report.to_dict(), ensure_ascii=False, indent=2))
    else:
        print(format_text_report(report))
    return 0 if report.passed else 1


if __name__ == "__main__":
    sys.exit(main())
