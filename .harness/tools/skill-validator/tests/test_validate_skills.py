#!/usr/bin/env python3
"""
Suíte de testes automatizados (unittest) para o Skill Validator do INF Harness.

Utiliza exclusivamente fixtures sintéticas em diretórios temporários
(tempfile.TemporaryDirectory), sem acessar a rede, sem executar scripts de
terceiros e sem tocar nos repositórios corporativos.
"""

from __future__ import annotations

import io
import json
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

VALIDATOR_DIR = Path(__file__).resolve().parent.parent
WORKSPACE_ROOT = VALIDATOR_DIR.parent.parent.parent
SCHEMAS_DIR = WORKSPACE_ROOT / ".harness" / "skills" / "_schemas"

if str(VALIDATOR_DIR) not in sys.path:
    sys.path.insert(0, str(VALIDATOR_DIR))

import validate_skills as vs  # noqa: E402


def _make_valid_registry(skills: List[Dict[str, Any]]) -> Dict[str, Any]:
    return {
        "schema_version": 1,
        "metadata": {
            "harness_version": "0.3.0",
            "status": "in-development",
            "standard": "Agent Skills",
            "description": "Registry sintético para testes.",
        },
        "path_conventions": {
            "base": "workspace_root",
            "native_and_adapted_root": ".harness/skills",
            "community_root": ".harness/vendor/skills",
            "notes": "Caminhos relativos à raiz do workspace.",
        },
        "skills": skills,
    }


def _make_valid_lock(skills: List[Dict[str, Any]]) -> Dict[str, Any]:
    return {
        "schema_version": 1,
        "metadata": {
            "harness_version": "0.3.0",
            "format": "inf-external-skills-lock-v1",
            "not_vercel_skills_lock": True,
            "description": "Lock sintético para testes.",
        },
        "integrity": {
            "algorithm": "sha256",
            "canonical_format": "sha256:<64-hex>",
            "excluded_patterns": [".git", "__pycache__", ".DS_Store"],
            "scope_description": "Todos os arquivos regulares sob local_path.",
        },
        "skills": skills,
    }


def _make_native_entry(skill_id: str, **overrides: Any) -> Dict[str, Any]:
    entry: Dict[str, Any] = {
        "id": skill_id,
        "path": f".harness/skills/{skill_id}/SKILL.md",
        "origin": "native",
        "category": "context",
        "status": "experimental",
        "execution_mode": "read-only",
        "languages": ["any"],
        "security_review_state": "approved",
    }
    entry.update(overrides)
    return entry


def _make_skill_md(
    name: str,
    description: str = "Skill sintética para validação estrutural.",
    body: str = "# Skill\n\n## Objetivo\n\nTeste.\n",
) -> str:
    return f"---\nname: {name}\ndescription: {description}\n---\n\n{body}"


class SkillValidatorTestCase(unittest.TestCase):
    def _build_fixture(
        self,
        registry_data: Optional[Dict[str, Any]] = None,
        lock_data: Optional[Dict[str, Any]] = None,
        skill_files: Optional[Dict[str, str]] = None,
        extra_files: Optional[Dict[str, str]] = None,
        registry_raw: Optional[str] = None,
        registry_schema_override: Optional[Dict[str, Any]] = None,
    ) -> tempfile.TemporaryDirectory[str]:
        tmp = tempfile.TemporaryDirectory()
        root = Path(tmp.name)

        schemas_dst = root / ".harness" / "skills" / "_schemas"
        schemas_dst.mkdir(parents=True, exist_ok=True)
        shutil.copy2(SCHEMAS_DIR / "skill-registry.schema.json", schemas_dst / "skill-registry.schema.json")
        shutil.copy2(SCHEMAS_DIR / "skills-lock.schema.json", schemas_dst / "skills-lock.schema.json")

        if registry_schema_override is not None:
            (schemas_dst / "skill-registry.schema.json").write_text(
                json.dumps(registry_schema_override, indent=2), encoding="utf-8"
            )

        vendor_skills = root / ".harness" / "vendor" / "skills"
        vendor_skills.mkdir(parents=True, exist_ok=True)

        if registry_raw is not None:
            (root / ".harness" / "skills" / "registry.yaml").write_text(registry_raw, encoding="utf-8")
        elif registry_data is not None:
            (root / ".harness" / "skills" / "registry.yaml").write_text(
                yaml.safe_dump(registry_data, sort_keys=False, allow_unicode=True),
                encoding="utf-8",
            )

        if lock_data is not None:
            (root / ".harness" / "vendor" / "skills.lock.yaml").write_text(
                yaml.safe_dump(lock_data, sort_keys=False, allow_unicode=True),
                encoding="utf-8",
            )

        for rel_path, content in (skill_files or {}).items():
            full = root / rel_path
            full.parent.mkdir(parents=True, exist_ok=True)
            full.write_text(content, encoding="utf-8")

        for rel_path, content in (extra_files or {}).items():
            full = root / rel_path
            full.parent.mkdir(parents=True, exist_ok=True)
            full.write_text(content, encoding="utf-8")

        return tmp

    def _run_cli(self, args: List[str]) -> tuple[int, str, str]:
        out_buf = io.StringIO()
        err_buf = io.StringIO()
        with redirect_stdout(out_buf), redirect_stderr(err_buf):
            code = vs.main(args)
        return code, out_buf.getvalue(), err_buf.getvalue()

    # 1. Registry válido e skill válida (+ exemplos em blocos de código ignorados)
    def test_valid_registry_and_native_skill_passes_with_exit_0(self) -> None:
        body = (
            "# Sample Skill\n\n"
            "Veja [referência local](references/guide.md).\n\n"
            "```markdown\n"
            "[exemplo ilustrativo inexistente](nao/existe/aqui.md)\n"
            "```\n\n"
            "Inline `[outro exemplo](tambem/nao/existe.md)` ignorado.\n"
        )
        reg = _make_valid_registry([_make_native_entry("sample-skill")])
        lock = _make_valid_lock([])
        with self._build_fixture(
            registry_data=reg,
            lock_data=lock,
            skill_files={".harness/skills/sample-skill/SKILL.md": _make_skill_md("sample-skill", body=body)},
            extra_files={".harness/skills/sample-skill/references/guide.md": "# Guide\n"},
        ) as tmp:
            code, out, _ = self._run_cli(["--workspace", tmp, "--json"])
            self.assertEqual(code, 0)
            payload = json.loads(out)
            self.assertTrue(payload["passed"])
            self.assertEqual(payload["error_count"], 0)
            self.assertEqual(payload["validated_skills"].get("sample-skill"), "passed")

    # 2. Registry inválido (propriedade obrigatória ausente)
    def test_invalid_registry_schema_fails_with_exit_1(self) -> None:
        reg = {"schema_version": 1, "skills": []}  # falta metadata e path_conventions
        lock = _make_valid_lock([])
        with self._build_fixture(registry_data=reg, lock_data=lock) as tmp:
            code, out, _ = self._run_cli(["--workspace", tmp, "--json"])
            self.assertEqual(code, 1)
            payload = json.loads(out)
            self.assertFalse(payload["passed"])
            codes = {i["code"] for i in payload["issues"]}
            self.assertIn("REGISTRY_SCHEMA_VIOLATION", codes)

    # 3. Frontmatter ausente
    def test_missing_frontmatter_fails(self) -> None:
        reg = _make_valid_registry([_make_native_entry("no-fm")])
        lock = _make_valid_lock([])
        with self._build_fixture(
            registry_data=reg,
            lock_data=lock,
            skill_files={".harness/skills/no-fm/SKILL.md": "# Skill sem frontmatter\n"},
        ) as tmp:
            report = vs.validate_skills_workspace(Path(tmp))
            self.assertFalse(report.passed)
            self.assertIn("FRONTMATTER_MISSING", {i.code for i in report.issues})

    # 4. Frontmatter inválido (sintaxe YAML quebrada e chave duplicada)
    def test_invalid_frontmatter_and_duplicate_key_fail(self) -> None:
        reg = _make_valid_registry([_make_native_entry("bad-fm"), _make_native_entry("dup-fm")])
        lock = _make_valid_lock([])
        with self._build_fixture(
            registry_data=reg,
            lock_data=lock,
            skill_files={
                ".harness/skills/bad-fm/SKILL.md": "---\nname: bad-fm\ndescription: [unclosed\n---\n# Bad\n",
                ".harness/skills/dup-fm/SKILL.md": "---\nname: dup-fm\nname: dup-fm\ndescription: ok\n---\n# Dup\n",
            },
        ) as tmp:
            report = vs.validate_skills_workspace(Path(tmp))
            codes = {i.code for i in report.issues}
            self.assertIn("FRONTMATTER_YAML_SYNTAX_ERROR", codes)
            self.assertIn("FRONTMATTER_YAML_DUPLICATE_KEY", codes)

    # 5. Nome incompatível com o diretório
    def test_name_directory_mismatch_fails(self) -> None:
        reg = _make_valid_registry([_make_native_entry("dir-alpha")])
        lock = _make_valid_lock([])
        with self._build_fixture(
            registry_data=reg,
            lock_data=lock,
            skill_files={".harness/skills/dir-alpha/SKILL.md": _make_skill_md("other-name")},
        ) as tmp:
            report = vs.validate_skills_workspace(Path(tmp))
            codes = {i.code for i in report.issues}
            self.assertIn("NAME_DIRECTORY_MISMATCH", codes)
            self.assertIn("NAME_ID_MISMATCH", codes)

    # 6. Description ausente
    def test_missing_description_fails(self) -> None:
        reg = _make_valid_registry([_make_native_entry("no-desc")])
        lock = _make_valid_lock([])
        with self._build_fixture(
            registry_data=reg,
            lock_data=lock,
            skill_files={".harness/skills/no-desc/SKILL.md": "---\nname: no-desc\n---\n# Body\n"},
        ) as tmp:
            report = vs.validate_skills_workspace(Path(tmp))
            self.assertIn("FRONTMATTER_MISSING_DESCRIPTION", {i.code for i in report.issues})

    # 7. Identificador duplicado e chave YAML duplicada no registry
    def test_duplicate_skill_id_fails(self) -> None:
        reg = _make_valid_registry([_make_native_entry("dup-skill"), _make_native_entry("dup-skill")])
        lock = _make_valid_lock([])
        with self._build_fixture(
            registry_data=reg,
            lock_data=lock,
            skill_files={".harness/skills/dup-skill/SKILL.md": _make_skill_md("dup-skill")},
        ) as tmp:
            report = vs.validate_skills_workspace(Path(tmp))
            self.assertIn("DUPLICATE_SKILL_ID", {i.code for i in report.issues})

    def test_duplicate_yaml_key_in_registry_fails(self) -> None:
        raw = "schema_version: 1\nschema_version: 1\n"
        lock = _make_valid_lock([])
        with self._build_fixture(registry_raw=raw, lock_data=lock) as tmp:
            report = vs.validate_skills_workspace(Path(tmp))
            self.assertIn("YAML_DUPLICATE_KEY", {i.code for i in report.issues})

    # 8 e 9. Estado inválido e categoria inválida
    def test_invalid_status_and_category_fail(self) -> None:
        reg = _make_valid_registry(
            [_make_native_entry("bad-meta", status="published", category="devops")]
        )
        lock = _make_valid_lock([])
        with self._build_fixture(
            registry_data=reg,
            lock_data=lock,
            skill_files={".harness/skills/bad-meta/SKILL.md": _make_skill_md("bad-meta")},
        ) as tmp:
            report = vs.validate_skills_workspace(Path(tmp))
            codes = {i.code for i in report.issues}
            self.assertIn("INVALID_STATUS", codes)
            self.assertIn("INVALID_CATEGORY", codes)

    # 10. Referência inexistente (skill e arquivo local) e ciclo
    def test_unknown_skill_reference_and_broken_local_reference_fail(self) -> None:
        reg = _make_valid_registry(
            [_make_native_entry("ref-skill", references_skills=["ghost-skill"])]
        )
        lock = _make_valid_lock([])
        body = "# Skill\n\nVeja [faltando](references/inexistente.md).\n"
        with self._build_fixture(
            registry_data=reg,
            lock_data=lock,
            skill_files={".harness/skills/ref-skill/SKILL.md": _make_skill_md("ref-skill", body=body)},
        ) as tmp:
            report = vs.validate_skills_workspace(Path(tmp))
            codes = {i.code for i in report.issues}
            self.assertIn("UNKNOWN_SKILL_REFERENCE", codes)
            self.assertIn("BROKEN_LOCAL_REFERENCE", codes)

    def test_circular_skill_reference_fails(self) -> None:
        reg = _make_valid_registry(
            [
                _make_native_entry("skill-a", references_skills=["skill-b"]),
                _make_native_entry("skill-b", references_skills=["skill-a"]),
            ]
        )
        lock = _make_valid_lock([])
        with self._build_fixture(
            registry_data=reg,
            lock_data=lock,
            skill_files={
                ".harness/skills/skill-a/SKILL.md": _make_skill_md("skill-a"),
                ".harness/skills/skill-b/SKILL.md": _make_skill_md("skill-b"),
            },
        ) as tmp:
            report = vs.validate_skills_workspace(Path(tmp))
            self.assertIn("CIRCULAR_SKILL_REFERENCE", {i.code for i in report.issues})

    # 11 e 12. Caminho absoluto e path traversal bloqueados
    def test_absolute_path_and_path_traversal_blocked(self) -> None:
        reg = _make_valid_registry(
            [
                _make_native_entry("abs-skill", path="/etc/passwd"),
                _make_native_entry("trav-skill", path=".harness/skills/../../fora/SKILL.md"),
            ]
        )
        lock = _make_valid_lock([])
        with self._build_fixture(registry_data=reg, lock_data=lock) as tmp:
            report = vs.validate_skills_workspace(Path(tmp))
            unsafe = [i for i in report.issues if i.code == "UNSAFE_SKILL_PATH"]
            self.assertEqual(len(unsafe), 2)

    # 13. Referência remota de schema bloqueada (offline fail-closed)
    def test_remote_schema_ref_blocked_fail_closed(self) -> None:
        remote_schema = {
            "$schema": "https://json-schema.org/draft/2020-12/schema",
            "$ref": "https://example.invalid/remote-skill-schema.json",
        }
        reg = _make_valid_registry([])
        lock = _make_valid_lock([])
        with self._build_fixture(
            registry_data=reg, lock_data=lock, registry_schema_override=remote_schema
        ) as tmp:
            report = vs.validate_skills_workspace(Path(tmp))
            self.assertFalse(report.passed)
            self.assertIn("REMOTE_REF_BLOCKED", {i.code for i in report.issues})

    # 14. Sanitização: valores sensíveis fictícios não vazam em texto nem JSON
    def test_sensitive_fictional_values_never_leak_in_reports(self) -> None:
        secret_token = "SUPER_SECRET_FICTIONAL_TOKEN_987654321"
        reg = _make_valid_registry(
            [_make_native_entry("sec-skill", status=secret_token, category=secret_token)]
        )
        lock = _make_valid_lock([])
        with self._build_fixture(
            registry_data=reg,
            lock_data=lock,
            skill_files={".harness/skills/sec-skill/SKILL.md": _make_skill_md("sec-skill")},
        ) as tmp:
            code_txt, out_txt, err_txt = self._run_cli(["--workspace", tmp])
            code_json, out_json, err_json = self._run_cli(["--workspace", tmp, "--json"])
            self.assertEqual(code_txt, 1)
            self.assertEqual(code_json, 1)
            for stream in (out_txt, err_txt, out_json, err_json):
                self.assertNotIn(secret_token, stream)

    # 15. Continuidade da validação após uma skill inválida
    def test_validation_continues_after_invalid_skill(self) -> None:
        reg = _make_valid_registry(
            [_make_native_entry("broken-skill"), _make_native_entry("healthy-skill")]
        )
        lock = _make_valid_lock([])
        with self._build_fixture(
            registry_data=reg,
            lock_data=lock,
            skill_files={
                ".harness/skills/broken-skill/SKILL.md": "# Sem frontmatter\n",
                ".harness/skills/healthy-skill/SKILL.md": _make_skill_md("healthy-skill"),
            },
        ) as tmp:
            report = vs.validate_skills_workspace(Path(tmp))
            self.assertFalse(report.passed)
            self.assertEqual(report.validated_skills.get("broken-skill"), "failed")
            self.assertEqual(report.validated_skills.get("healthy-skill"), "passed")

    # 16. Skills não catalogadas (.harness/skills e .harness/vendor/skills)
    def test_uncataloged_native_and_vendor_skills_detected(self) -> None:
        reg = _make_valid_registry([])
        lock = _make_valid_lock([])
        with self._build_fixture(
            registry_data=reg,
            lock_data=lock,
            skill_files={
                ".harness/skills/orphan-native/SKILL.md": _make_skill_md("orphan-native"),
                ".harness/vendor/skills/orphan-vendor/SKILL.md": _make_skill_md("orphan-vendor"),
            },
        ) as tmp:
            report = vs.validate_skills_workspace(Path(tmp))
            codes = {i.code for i in report.issues}
            self.assertIn("UNCATALOGED_SKILL", codes)
            self.assertIn("UNCATALOGED_VENDOR_SKILL", codes)

    # 17. Estratégia híbrida: community + lock + SHA-256 válido e adulterado
    def test_valid_community_and_adapted_skills_with_sha256_pass(self) -> None:
        community_md = _make_skill_md("ext-review", "Skill comunitária vendored.")
        adapted_md = _make_skill_md("inf-tdd", "Skill adaptada para o INF.")

        with self._build_fixture(
            registry_data=_make_valid_registry([]),
            lock_data=_make_valid_lock([]),
            skill_files={
                ".harness/vendor/skills/ext-review/SKILL.md": community_md,
                ".harness/skills/inf-tdd/SKILL.md": adapted_md,
            },
        ) as tmp:
            root = Path(tmp)
            digest = vs.compute_directory_sha256(root / ".harness" / "vendor" / "skills" / "ext-review")

            reg = _make_valid_registry(
                [
                    {
                        "id": "ext-review",
                        "path": ".harness/vendor/skills/ext-review/SKILL.md",
                        "origin": "community",
                        "category": "quality",
                        "status": "experimental",
                        "execution_mode": "read-only",
                        "languages": ["any"],
                        "security_review_state": "approved",
                        "provenance": {
                            "source_repository": "example-org/skills",
                            "original_name": "code-review",
                            "pinned_revision": "abc1234",
                            "license": "MIT",
                            "lock_entry_id": "ext-review",
                        },
                    },
                    {
                        "id": "inf-tdd",
                        "path": ".harness/skills/inf-tdd/SKILL.md",
                        "origin": "adapted",
                        "category": "quality",
                        "status": "experimental",
                        "execution_mode": "planning",
                        "languages": ["java", "dart"],
                        "security_review_state": "approved",
                        "provenance": {
                            "source_repository": "example-org/skills",
                            "original_name": "tdd",
                            "pinned_revision": "def5678",
                            "license": "MIT",
                            "adaptation_summary": "Adaptada para políticas offline e Java/Flutter do INF.",
                        },
                    },
                ]
            )
            lock = _make_valid_lock(
                [
                    {
                        "id": "ext-review",
                        "source_repository": "example-org/skills",
                        "original_name": "code-review",
                        "pinned_revision": "abc1234",
                        "source_path": "skills/code-review",
                        "local_path": ".harness/vendor/skills/ext-review",
                        "integrity_hash": digest,
                        "license": "MIT",
                        "acquired_at": "2026-12-02",
                        "review_state": "approved",
                    }
                ]
            )
            (root / ".harness" / "skills" / "registry.yaml").write_text(
                yaml.safe_dump(reg, sort_keys=False, allow_unicode=True), encoding="utf-8"
            )
            (root / ".harness" / "vendor" / "skills.lock.yaml").write_text(
                yaml.safe_dump(lock, sort_keys=False, allow_unicode=True), encoding="utf-8"
            )

            report_ok = vs.validate_skills_workspace(root)
            self.assertTrue(report_ok.passed, f"Erros inesperados: {report_ok.issues}")

            # Adultera o arquivo vendored e confirma detecção pelo SHA-256
            (root / ".harness" / "vendor" / "skills" / "ext-review" / "SKILL.md").write_text(
                community_md + "\n<!-- alterado -->\n", encoding="utf-8"
            )
            report_tampered = vs.validate_skills_workspace(root)
            self.assertFalse(report_tampered.passed)
            self.assertIn("INTEGRITY_HASH_MISMATCH", {i.code for i in report_tampered.issues})

    # 18. Incompatibilidade origem <-> localização, falta de procedência e inconsistência de lock
    def test_origin_location_mismatch_missing_provenance_and_lock_inconsistency(self) -> None:
        reg = _make_valid_registry(
            [
                {
                    "id": "misplaced-community",
                    "path": ".harness/skills/misplaced-community/SKILL.md",
                    "origin": "community",
                    "category": "quality",
                    "status": "draft",
                    "execution_mode": "read-only",
                    "languages": ["any"],
                    "security_review_state": "pending",
                },
                {
                    "id": "misplaced-native",
                    "path": ".harness/vendor/skills/misplaced-native/SKILL.md",
                    "origin": "native",
                    "category": "context",
                    "status": "draft",
                    "execution_mode": "read-only",
                    "languages": ["any"],
                    "security_review_state": "pending",
                },
            ]
        )
        lock = _make_valid_lock(
            [
                {
                    "id": "orphan-lock",
                    "source_repository": "example-org/skills",
                    "original_name": "orphan-lock",
                    "pinned_revision": "1234567",
                    "source_path": "skills/orphan-lock",
                    "local_path": ".harness/vendor/skills/misplaced-native",
                    "integrity_hash": None,
                    "license": "MIT",
                    "acquired_at": "2026-12-02",
                    "review_state": "pending",
                }
            ]
        )
        with self._build_fixture(
            registry_data=reg,
            lock_data=lock,
            skill_files={
                ".harness/skills/misplaced-community/SKILL.md": _make_skill_md("misplaced-community"),
                ".harness/vendor/skills/misplaced-native/SKILL.md": _make_skill_md("misplaced-native"),
            },
        ) as tmp:
            report = vs.validate_skills_workspace(Path(tmp))
            codes = {i.code for i in report.issues}
            self.assertIn("ORIGIN_LOCATION_MISMATCH", codes)
            self.assertIn("MISSING_PROVENANCE", codes)
            self.assertIn("LOCK_ENTRY_MISSING", codes)
            self.assertIn("ORPHAN_LOCK_ENTRY", codes)

    # 19. Código de saída 2 para erro operacional
    def test_operational_errors_return_exit_2(self) -> None:
        code_missing, _, _ = self._run_cli(["--workspace", "Z:/caminho/que/nao/existe/inf"])
        self.assertEqual(code_missing, 2)

        code_bad_arg, _, _ = self._run_cli(["--opcao-invalida"])
        self.assertEqual(code_bad_arg, 2)


if __name__ == "__main__":
    unittest.main()
