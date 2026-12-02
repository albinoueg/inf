"""
Testes automatizados do Context Validator (REF-001 / Hardened CV-001 a CV-006).

Utiliza exclusivamente diretórios temporários (tempfile.TemporaryDirectory)
e fixtures sintéticas, sem modificar arquivos do workspace INF.
"""

from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

VALIDATOR_DIR = Path(__file__).resolve().parents[1]
if str(VALIDATOR_DIR) not in sys.path:
    sys.path.insert(0, str(VALIDATOR_DIR))

import validate_context as vc  # noqa: E402


REAL_SCHEMA_PATH = (
    Path(__file__).resolve().parents[3]
    / "context"
    / "schemas"
    / "project-profile.schema.json"
)


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _minimal_profile_yaml(
    *,
    project_id: str = "app-alpha",
    domain: str = "fis",
    repo_path: str = "projects/fis/app-alpha",
    discovery_state: str = "completed",
    human_review_state: str = "pending",
    schema_validation_state: str = "not-run",
    freshness_state: str = "current",
    usage: str = "consumed",
    search_scope: str = '"src/main/java/**/*.java"',
    evidence_path: str = "projects/fis/app-alpha/pom.xml",
    extra_evidence: str = "",
) -> str:
    return f"""schema_version: 1
project:
  id: {project_id}
  name: APP-ALPHA
  domain: {domain}
  path: {repo_path}
  type: rest-api
  repository: independent
  summary: null
language:
  name: java
  version: "1.8"
  status: confirmed
  notes: null
frameworks:
  status: confirmed
  items: []
build_tool:
  name: maven
  version: null
  packaging: ear
  status: confirmed
  notes: null
observed_version:
  value: "1.0.0"
  source: "{evidence_path}#project.version"
  status: confirmed
modules:
  multi_module: false
  status: confirmed
  items: []
architecture:
  style: "REST API"
  layers: []
  patterns: []
  entrypoints: []
  state_management: null
  navigation: null
  status: confirmed
  notes: null
dependencies:
  status: confirmed
  internal: []
  external:
    - project_id: null
      name: "example:lib"
      version: "1.0.0"
      relation_type: library
      usage: {usage}
      scope: compile
      search_scope: {search_scope}
      status: confirmed
      notes: null
consumers:
  status: confirmed
  items: []
runtime:
  platform: "Java 8"
  server_or_target: null
  sdk_constraints: null
  fvm_version: null
  context_root: null
  environments: []
  status: confirmed
  notes: null
persistence:
  databases: []
  orm_or_driver: []
  local_storage: []
  offline_first: false
  synchronization: null
  status: unknown
  notes: null
security:
  authentication: null
  authorization: null
  sensitive_data_policy: "Nenhuma credencial registrada."
  observations: []
  status: unknown
build_and_test:
  build_commands: []
  test_frameworks: []
  test_commands: []
  profiles_or_flavors: []
  ci_cd: null
  status: unknown
  notes: null
discovery:
  discovery_state: {discovery_state}
  human_review_state: {human_review_state}
  schema_validation_state: {schema_validation_state}
  freshness_state: {freshness_state}
  working_tree_state: clean
  inspected_at: "2026-12-02"
  commit: "abc1234"
  branch: "master"
  discovered_with:
    - project-discovery
  reviewed_at: null
  notes: null
evidence:
  - id: EV-001
    claim: "Versão observada"
    field: "observed_version"
    path: "{evidence_path}"
    locator: "project.version"
    commit: "abc1234"
    inspected_at: "2026-12-02"
    working_tree_state: clean
    status: confirmed
{extra_evidence}pending_information: []
"""


def _build_synthetic_workspace(root: Path, include_gamma: bool = False) -> None:
    """Cria um workspace sintético mínimo e válido em diretório temporário."""
    schema_text = REAL_SCHEMA_PATH.read_text(encoding="utf-8")
    _write(root / ".harness/context/schemas/project-profile.schema.json", schema_text)
    _write(root / "AGENTS.md", "# Global\n")
    _write(root / ".harness/config.yaml", "schema_version: 1\n")
    _write(root / "projects/fis/AGENTS.md", "# FIS\n")
    _write(root / "projects/fis/app-alpha/pom.xml", "<project/>\n")
    _write(root / "projects/fis/app-beta/pom.xml", "<project/>\n")

    gamma_ws = ""
    gamma_idx = ""
    if include_gamma:
        _write(root / "projects/fis/app-gamma/pom.xml", "<project/>\n")
        for doc in ("AGENTS.md", "ARCHITECTURE.md", "CONVENTIONS.md", "INTEGRATIONS.md", "BUILD-AND-TEST.md"):
            _write(root / ".harness/context/projects/app-gamma" / doc, f"# Gamma {doc}\n")
        _write(
            root / ".harness/context/projects/app-gamma/PROFILE.yaml",
            _minimal_profile_yaml(
                project_id="app-gamma",
                repo_path="projects/fis/app-gamma",
                evidence_path="projects/fis/app-gamma/pom.xml",
            ),
        )
        gamma_ws = """      - id: app-gamma
        name: APP-GAMMA
        path: app-gamma
        language: java
        type: rest-api
"""
        gamma_idx = """    - id: app-gamma
      domain: fis
      repository_path:
        base: workspace_root
        path: projects/fis/app-gamma
      context_dir: projects/app-gamma
      discovery_state: completed
      human_review_state: pending
      schema_validation_state: not-run
      freshness_state: current
      profile: projects/app-gamma/PROFILE.yaml
      documents:
        agents: projects/app-gamma/AGENTS.md
        architecture: projects/app-gamma/ARCHITECTURE.md
        conventions: projects/app-gamma/CONVENTIONS.md
        integrations: projects/app-gamma/INTEGRATIONS.md
        build_and_test: projects/app-gamma/BUILD-AND-TEST.md
"""

    _write(
        root / "workspace.yaml",
        f"""schema_version: 1
domains:
  fis:
    name: FIS
    path: projects/fis
    projects:
      - id: app-alpha
        name: APP-ALPHA
        path: app-alpha
        language: java
        type: rest-api
      - id: app-beta
        name: APP-BETA
        path: app-beta
        language: java
        type: batch
{gamma_ws}""",
    )

    _write(
        root / ".harness/context/templates/PROFILE.yaml",
        _minimal_profile_yaml(
            project_id="unknown",
            domain="unknown",
            repo_path="unknown",
            discovery_state="not-started",
            human_review_state="pending",
            schema_validation_state="not-run",
            freshness_state="unknown",
            usage="unknown",
            evidence_path="workspace.yaml",
        ),
    )

    for doc in ("AGENTS.md", "ARCHITECTURE.md", "CONVENTIONS.md", "INTEGRATIONS.md", "BUILD-AND-TEST.md"):
        _write(root / ".harness/context/templates" / doc, f"# Template {doc}\n")
        _write(root / ".harness/context/projects/app-alpha" / doc, f"# Alpha {doc}\n")

    _write(root / ".harness/context/projects/app-alpha/PROFILE.yaml", _minimal_profile_yaml())
    _write(root / ".harness/context/projects/app-beta/.gitkeep", "")

    _write(
        root / ".harness/context/index.yaml",
        f"""schema_version: 1
schemas:
  base: context_root
  project_profile: schemas/project-profile.schema.json
templates:
  base: context_root
  profile: templates/PROFILE.yaml
global:
  base: workspace_root
  always_load:
    - AGENTS.md
    - workspace.yaml
    - .harness/config.yaml
domains:
  fis:
    name: FIS
    instructions:
      base: workspace_root
      path: projects/fis/AGENTS.md
projects:
  base: context_root
  entries:
    - id: app-alpha
      domain: fis
      repository_path:
        base: workspace_root
        path: projects/fis/app-alpha
      context_dir: projects/app-alpha
      discovery_state: completed
      human_review_state: pending
      schema_validation_state: not-run
      freshness_state: current
      profile: projects/app-alpha/PROFILE.yaml
      documents:
        agents: projects/app-alpha/AGENTS.md
        architecture: projects/app-alpha/ARCHITECTURE.md
        conventions: projects/app-alpha/CONVENTIONS.md
        integrations: projects/app-alpha/INTEGRATIONS.md
        build_and_test: projects/app-alpha/BUILD-AND-TEST.md
    - id: app-beta
      domain: fis
      repository_path:
        base: workspace_root
        path: projects/fis/app-beta
      context_dir: projects/app-beta
      discovery_state: not-started
      human_review_state: pending
      schema_validation_state: not-run
      freshness_state: unknown
      profile: projects/app-beta/PROFILE.yaml
{gamma_idx}""",
    )


class TestContextValidatorHardened(unittest.TestCase):
    def test_valid_profile_and_not_started_project_exit_0(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _build_synthetic_workspace(root)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = vc.main(["--workspace-root", str(root)])
            self.assertEqual(rc, 0, msg=buf.getvalue())
            report = vc.validate_workspace(root)
            self.assertEqual(report.discovered_projects, ["app-alpha"])
            self.assertEqual(report.not_started_projects, ["app-beta"])
            self.assertEqual(report.validated_profiles["app-alpha"], "passed")

    def test_invalid_yaml_syntax_exit_1(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _build_synthetic_workspace(root)
            _write(root / ".harness/context/projects/app-alpha/PROFILE.yaml", "schema_version: [unclosed\n")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = vc.main(["--workspace-root", str(root)])
            self.assertEqual(rc, 1)
            self.assertIn("YAML_SYNTAX_ERROR", buf.getvalue())

    def test_duplicate_yaml_key_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _build_synthetic_workspace(root)
            _write(
                root / ".harness/context/projects/app-alpha/PROFILE.yaml",
                _minimal_profile_yaml() + "\nschema_version: 1\n",
            )
            report = vc.validate_workspace(root)
            self.assertFalse(report.passed)
            self.assertTrue(any(i.code == "YAML_DUPLICATE_KEY" for i in report.issues))

    def test_non_string_yaml_key_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _build_synthetic_workspace(root)
            _write(
                root / ".harness/context/projects/app-alpha/PROFILE.yaml",
                "123: valor\n" + _minimal_profile_yaml(),
            )
            report = vc.validate_workspace(root)
            self.assertFalse(report.passed)
            self.assertTrue(any(i.code == "YAML_NON_STRING_KEY" for i in report.issues))

    def test_incorrect_structural_type_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _build_synthetic_workspace(root)
            bad = _minimal_profile_yaml().replace("multi_module: false", 'multi_module: "nao-booleano"')
            _write(root / ".harness/context/projects/app-alpha/PROFILE.yaml", bad)
            report = vc.validate_workspace(root)
            self.assertFalse(report.passed)
            self.assertTrue(any(i.code == "PROFILE_SCHEMA_VIOLATION" and "regra 'type'" in i.message for i in report.issues))

    def test_invalid_enum_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _build_synthetic_workspace(root)
            bad = _minimal_profile_yaml(usage="enum-invalido")
            _write(root / ".harness/context/projects/app-alpha/PROFILE.yaml", bad)
            report = vc.validate_workspace(root)
            self.assertFalse(report.passed)
            self.assertTrue(any(i.code == "PROFILE_SCHEMA_VIOLATION" and "regra 'enum'" in i.message for i in report.issues))

    def test_missing_required_property_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _build_synthetic_workspace(root)
            bad = _minimal_profile_yaml().replace("pending_information: []\n", "")
            _write(root / ".harness/context/projects/app-alpha/PROFILE.yaml", bad)
            report = vc.validate_workspace(root)
            self.assertFalse(report.passed)
            self.assertTrue(any(i.code == "PROFILE_SCHEMA_VIOLATION" and "pending_information" in i.message for i in report.issues))

    def test_invalid_schema_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _build_synthetic_workspace(root)
            _write(
                root / ".harness/context/schemas/project-profile.schema.json",
                json.dumps({"$schema": "https://json-schema.org/draft/2020-12/schema", "type": 12345}),
            )
            report = vc.validate_workspace(root)
            self.assertFalse(report.passed)
            self.assertFalse(report.schema_valid)
            self.assertTrue(any(i.code == "SCHEMA_DRAFT202012_INVALID" for i in report.issues))

    def test_remote_ref_blocked_offline_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _build_synthetic_workspace(root)
            remote_schema = {
                "$schema": "https://json-schema.org/draft/2020-12/schema",
                "$ref": "https://example.invalid/remote-schema.json",
            }
            _write(
                root / ".harness/context/schemas/project-profile.schema.json",
                json.dumps(remote_schema),
            )
            report = vc.validate_workspace(root)
            self.assertFalse(report.passed)
            self.assertTrue(any(i.code == "REMOTE_REF_BLOCKED" for i in report.issues))

    def test_duplicate_project_id_in_workspace_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _build_synthetic_workspace(root)
            ws_path = root / "workspace.yaml"
            ws_path.write_text(
                ws_path.read_text(encoding="utf-8")
                + "      - id: app-alpha\n        name: DUP\n        path: app-alpha\n",
                encoding="utf-8",
            )
            report = vc.validate_workspace(root)
            self.assertFalse(report.passed)
            self.assertTrue(any(i.code == "WORKSPACE_DUPLICATE_PROJECT_ID" for i in report.issues))

    def test_inconsistent_project_id_in_profile_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _build_synthetic_workspace(root)
            _write(
                root / ".harness/context/projects/app-alpha/PROFILE.yaml",
                _minimal_profile_yaml(project_id="outro-id"),
            )
            report = vc.validate_workspace(root)
            self.assertFalse(report.passed)
            self.assertTrue(any(i.code == "PROFILE_ID_MISMATCH" for i in report.issues))

    def test_nonexistent_path_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _build_synthetic_workspace(root)
            _write(
                root / ".harness/context/projects/app-alpha/PROFILE.yaml",
                _minimal_profile_yaml(evidence_path="projects/fis/app-alpha/inexistente.xml"),
            )
            report = vc.validate_workspace(root)
            self.assertFalse(report.passed)
            self.assertTrue(any(i.code == "EVIDENCE_PATH_NOT_FOUND" for i in report.issues))

    def test_path_traversal_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _build_synthetic_workspace(root)
            _write(
                root / ".harness/context/projects/app-alpha/PROFILE.yaml",
                _minimal_profile_yaml(evidence_path="../../etc/passwd"),
            )
            report = vc.validate_workspace(root)
            self.assertFalse(report.passed)
            self.assertTrue(any(i.code == "UNSAFE_EVIDENCE_PATH" for i in report.issues))

    def test_duplicate_evidence_id_and_missing_search_scope_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _build_synthetic_workspace(root)
            dup_ev = """  - id: EV-001
    claim: "Duplicada"
    field: "language"
    path: "projects/fis/app-alpha/pom.xml"
    locator: "properties"
    commit: "abc1234"
    inspected_at: "2026-12-02"
    working_tree_state: clean
    status: confirmed
"""
            _write(
                root / ".harness/context/projects/app-alpha/PROFILE.yaml",
                _minimal_profile_yaml(
                    usage="no-usage-observed",
                    search_scope="null",
                    extra_evidence=dup_ev,
                ),
            )
            report = vc.validate_workspace(root)
            self.assertFalse(report.passed)
            self.assertTrue(any(i.code == "DUPLICATE_EVIDENCE_ID" for i in report.issues))
            self.assertTrue(any(i.code == "MISSING_SEARCH_SCOPE" for i in report.issues))

    def test_invalid_profile_does_not_abort_other_profiles(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _build_synthetic_workspace(root, include_gamma=True)
            _write(
                root / ".harness/context/projects/app-alpha/PROFILE.yaml",
                _minimal_profile_yaml(usage="enum-invalido"),
            )
            report = vc.validate_workspace(root)
            self.assertFalse(report.passed)
            self.assertEqual(report.validated_profiles["app-alpha"], "failed")
            self.assertEqual(report.validated_profiles["app-gamma"], "passed")

    def test_sanitizes_fictitious_sensitive_values_in_text_and_json_reports(self) -> None:
        secret_fixture = "FAKE_SECRET_TOKEN_987654321"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _build_synthetic_workspace(root)
            bad = _minimal_profile_yaml(usage=secret_fixture)
            _write(root / ".harness/context/projects/app-alpha/PROFILE.yaml", bad)

            report = vc.validate_workspace(root)
            text_out = vc.format_text_report(report)
            json_out = json.dumps(report.to_dict(), ensure_ascii=False)

            self.assertFalse(report.passed)
            self.assertNotIn(secret_fixture, text_out)
            self.assertNotIn(secret_fixture, json_out)

    def test_operational_error_returns_exit_code_2(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            missing_dir = Path(tmp) / "nao-existe"
            err_buf = io.StringIO()
            with contextlib.redirect_stderr(err_buf):
                rc = vc.main(["--workspace-root", str(missing_dir)])
            self.assertEqual(rc, 2)


if __name__ == "__main__":
    unittest.main()
