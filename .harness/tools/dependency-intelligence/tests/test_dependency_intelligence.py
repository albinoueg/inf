#!/usr/bin/env python3
"""
INF Harness — Synthetic Unit Test Suite for Dependency Intelligence MVP.

Uses exclusively synthetic temporary workspaces and fixtures (never real
credentials, never modifies corporate repositories, strictly offline).
"""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

TOOL_DIR = Path(__file__).resolve().parent.parent
WORKSPACE_ROOT = TOOL_DIR.parent.parent.parent
SCHEMAS_SRC = WORKSPACE_ROOT / ".harness" / "dependencies" / "schemas"

if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

from common import (
    DuplicateKeyError,
    ManifestParseError,
    SecurityViolationError,
    build_maven_coordinate_index,
    load_json_strict,
    load_workspace_catalog,
    load_yaml_strict,
    parse_xml_safe,
    resolve_safe_path,
    sanitize_url,
)
from extract_dependencies import run_extraction
from flutter_extractor import classify_sdk_constraint_compatibility, extract_flutter_project
from maven_extractor import extract_maven_project
from query_dependencies import _traverse_graph, query_anomalies, query_consumers, query_deps, query_summary
from validate_dependencies import validate_all


def _write(path: Path, content: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def _create_synthetic_workspace(base: Path) -> Path:
    """Create a self-contained synthetic INF-like workspace with schemas."""
    shutil.copytree(SCHEMAS_SRC, base / ".harness" / "dependencies" / "schemas")
    _write(
        base / "workspace.yaml",
        """schema_version: 1
workspace:
  id: syn
  name: Synthetic
domains:
  gal:
    name: GAL Synthetic
    path: projects/gal
    projects:
      - id: gal-common
        name: GAL-COMMON
        path: gal-common
        language: java
        type: library
        dependencies: []
      - id: gal-service
        name: GAL-SERVICE
        path: gal-service
        language: java
        type: rest-api
        dependencies:
          - project: gal-common
            type: build
      - id: gal-mobile
        name: GAL-MOBILE
        path: gal-mobile
        language: dart
        framework: flutter
        type: mobile
        dependencies:
          - project: gal-service
            type: rest-api
            status: confirmed
          - project: fis-service
            type: rest-api
            status: confirmed
  fis:
    name: FIS Synthetic
    path: projects/fis
    projects:
      - id: fis-service
        name: FIS-SERVICE
        path: fis-service
        language: java
        type: rest-api
        dependencies: []
      - id: eon
        name: EON
        path: eon
        language: dart
        framework: flutter
        type: mobile
        dependencies: []
""",
    )
    # gal-common POM headers (referenced project, not inventoried in pilot)
    _write(
        base / "projects/gal/gal-common/pom.xml",
        """<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>br.gov.go.sefaz</groupId>
  <artifactId>syn-common</artifactId>
  <version>1.9.1</version>
  <packaging>pom</packaging>
  <modules><module>syn-common-domain</module></modules>
</project>
""",
    )
    _write(
        base / "projects/gal/gal-common/syn-common-domain/pom.xml",
        """<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <parent>
    <groupId>br.gov.go.sefaz</groupId>
    <artifactId>syn-common</artifactId>
    <version>1.9.1</version>
  </parent>
  <artifactId>syn-common-domain</artifactId>
</project>
""",
    )
    # fis-service POM header (referenced cross-domain project)
    _write(
        base / "projects/fis/fis-service/pom.xml",
        """<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>br.gov.go.sefaz</groupId>
  <artifactId>syn-fis-service</artifactId>
  <version>2.4.8</version>
  <packaging>pom</packaging>
</project>
""",
    )
    return base


class TestMavenExtractor(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.ws = _create_synthetic_workspace(Path(self._tmp.name))

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_maven_full_features_and_anomalies(self) -> None:
        # Root POM with BOM, dependencyManagement, local props, circular prop, sensitive profile
        _write(
            self.ws / "projects/gal/gal-service/pom.xml",
            """<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>br.gov.go.sefaz</groupId>
  <artifactId>syn-service</artifactId>
  <version>1.8.1</version>
  <packaging>pom</packaging>
  <modules>
    <module>syn-service-domain</module>
    <module>syn-service-rest</module>
  </modules>
  <properties>
    <maven.compiler.source>1.8</maven.compiler.source>
    <maven.compiler.target>1.8</maven.compiler.target>
    <common.version>1.9.0</common.version>
    <managed.lib.version>3.1.0</managed.lib.version>
    <loop.a>${loop.b}</loop.a>
    <loop.b>${loop.a}</loop.b>
    <service.api.secret>SYNTHETIC_DO_NOT_LEAK_1</service.api.secret>
  </properties>
  <dependencyManagement>
    <dependencies>
      <dependency>
        <groupId>br.gov.go.sefaz</groupId>
        <artifactId>syn-common</artifactId>
        <version>${common.version}</version>
        <type>pom</type>
        <scope>import</scope>
      </dependency>
      <dependency>
        <groupId>org.example</groupId>
        <artifactId>managed-lib</artifactId>
        <version>${managed.lib.version}</version>
      </dependency>
    </dependencies>
  </dependencyManagement>
  <profiles>
    <profile>
      <id>prod</id>
      <properties>
        <db.password>SYNTHETIC_DO_NOT_LEAK_2</db.password>
      </properties>
    </profile>
  </profiles>
</project>
""",
        )
        _write(
            self.ws / "projects/gal/gal-service/syn-service-domain/pom.xml",
            """<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <parent>
    <groupId>br.gov.go.sefaz</groupId>
    <artifactId>syn-service</artifactId>
    <version>1.8.1</version>
  </parent>
  <artifactId>syn-service-domain</artifactId>
  <dependencies>
    <dependency>
      <groupId>br.gov.go.sefaz</groupId>
      <artifactId>syn-common-domain</artifactId>
      <version>${common.version}</version>
    </dependency>
    <dependency>
      <groupId>org.example</groupId>
      <artifactId>managed-lib</artifactId>
    </dependency>
    <dependency>
      <groupId>br.gov.go.sefaz</groupId>
      <artifactId>corp-snap</artifactId>
      <version>1.0.0-SNAPSHOT</version>
      <exclusions>
        <exclusion>
          <groupId>commons-logging</groupId>
          <artifactId>commons-logging</artifactId>
        </exclusion>
      </exclusions>
    </dependency>
    <dependency>
      <groupId>org.example</groupId>
      <artifactId>unresolved-lib</artifactId>
      <version>${missing.version}</version>
    </dependency>
    <dependency>
      <groupId>org.example</groupId>
      <artifactId>circular-lib</artifactId>
      <version>${loop.a}</version>
    </dependency>
    <dependency>
      <groupId>org.example</groupId>
      <artifactId>dup-lib</artifactId>
      <version>1.0.0</version>
    </dependency>
  </dependencies>
</project>
""",
        )
        _write(
            self.ws / "projects/gal/gal-service/syn-service-rest/pom.xml",
            """<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <parent>
    <groupId>br.gov.go.sefaz</groupId>
    <artifactId>syn-service</artifactId>
    <version>1.8.1</version>
  </parent>
  <artifactId>syn-service-rest</artifactId>
  <packaging>war</packaging>
  <dependencies>
    <dependency>
      <groupId>org.example</groupId>
      <artifactId>dup-lib</artifactId>
      <version>2.0.0</version>
      <optional>true</optional>
    </dependency>
  </dependencies>
</project>
""",
        )

        catalog = load_workspace_catalog(self.ws)
        coord_index = build_maven_coordinate_index(self.ws, catalog)
        inv = extract_maven_project(self.ws, catalog["gal-service"], coord_index)

        # Ensure zero sensitive values leaked anywhere in serialized output
        serialized = json.dumps(inv)
        self.assertNotIn("SYNTHETIC_DO_NOT_LEAK_1", serialized)
        self.assertNotIn("SYNTHETIC_DO_NOT_LEAK_2", serialized)
        self.assertEqual(inv["sdk_and_runtime"]["profiles_detected"], ["prod"])
        self.assertEqual(inv["sdk_and_runtime"]["properties_redacted_count"], 2)

        # Modules, aggregation, parent inheritance
        self.assertEqual(len(inv["modules"]), 3)
        rel_kinds = {r["relation_kind"] for r in inv["relations"]}
        self.assertIn("module_aggregation", rel_kinds)
        self.assertIn("parent_inheritance", rel_kinds)
        self.assertIn("bom_import", rel_kinds)
        self.assertIn("build_library", rel_kinds)

        # Managed version vs resolved vs unresolved vs circular
        deps_by_name = {(d["section"], d["name"]): d for d in inv["dependencies"]}
        self.assertEqual(deps_by_name[("bom_import", "br.gov.go.sefaz:syn-common")]["target_project_id"], "gal-common")
        self.assertEqual(deps_by_name[("dependency", "org.example:managed-lib")]["managed_version"], "3.1.0")
        self.assertEqual(deps_by_name[("dependency", "org.example:managed-lib")]["resolution_status"], "managed-static")
        self.assertEqual(deps_by_name[("dependency", "org.example:unresolved-lib")]["resolution_status"], "unresolved")
        self.assertEqual(deps_by_name[("dependency", "org.example:circular-lib")]["resolution_status"], "circular-property")
        self.assertEqual(deps_by_name[("dependency", "br.gov.go.sefaz:corp-snap")]["exclusions"], ["commons-logging:commons-logging"])
        self.assertIsNone(deps_by_name[("dependency", "br.gov.go.sefaz:corp-snap")]["effective_runtime_version"])

        # Expected anomalies
        anom_codes = {a["code"] for a in inv["anomalies"]}
        self.assertIn("VERSION_DRIFT", anom_codes)
        self.assertIn("SNAPSHOT_DEPENDENCY", anom_codes)
        self.assertIn("UNRESOLVED_PROPERTY", anom_codes)
        self.assertIn("CIRCULAR_PROPERTY", anom_codes)
        self.assertIn("MULTIPLE_DECLARED_VERSIONS", anom_codes)

    def test_xml_dtd_rejected(self) -> None:
        bad_xml = _write(
            self.ws / "projects/gal/gal-service/pom.xml",
            """<?xml version="1.0"?>
<!DOCTYPE project [<!ENTITY xxe SYSTEM "file:///etc/passwd">]>
<project><artifactId>&xxe;</artifactId></project>
""",
        )
        with self.assertRaises(SecurityViolationError):
            parse_xml_safe(bad_xml)

    def test_xml_malformed_rejected(self) -> None:
        bad_xml = _write(self.ws / "projects/gal/gal-service/pom.xml", "<project><broken></project>")
        with self.assertRaises(ManifestParseError):
            parse_xml_safe(bad_xml)


class TestFlutterExtractor(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.ws = _create_synthetic_workspace(Path(self._tmp.name))

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_flutter_with_lockfile_fvm_path_git_overrides_and_cred_redaction(self) -> None:
        _write(
            self.ws / "projects/gal/gal-mobile/pubspec.yaml",
            """name: syn_mobile
version: 1.0.0+1
environment:
  sdk: ">=2.12.0 <4.0.0"
  flutter: ">=3.19.0"
dependencies:
  flutter:
    sdk: flutter
  dio: ^5.7.0
  local_pkg:
    path: packages/local_pkg
  missing_pkg:
    path: packages/does_not_exist
  git_pkg:
    git:
      url: https://synuser:SYNTHETIC_SECRET_PASS@git.example.local/team/pkg.git?token=SYNTHETIC_TOKEN
      ref: v1.2.3
dev_dependencies:
  flutter_test:
    sdk: flutter
  mocktail: ^1.0.5
dependency_overrides:
  intl: 0.19.0
""",
        )
        _write(
            self.ws / "projects/gal/gal-mobile/packages/local_pkg/pubspec.yaml",
            """name: local_pkg
version: 0.2.0
environment:
  sdk: ">=2.17.1 <4.0.0"
""",
        )
        _write(
            self.ws / "projects/gal/gal-mobile/pubspec.lock",
            """packages:
  dio:
    version: "5.7.1"
  mocktail:
    version: "1.0.5"
""",
        )
        _write(self.ws / "projects/gal/gal-mobile/.fvmrc", '{"flutter": "3.24.5"}\n')

        catalog = load_workspace_catalog(self.ws)
        inv = extract_flutter_project(self.ws, catalog["gal-mobile"])

        # Credentials must never appear anywhere in output
        serialized = json.dumps(inv)
        self.assertNotIn("SYNTHETIC_SECRET_PASS", serialized)
        self.assertNotIn("SYNTHETIC_TOKEN", serialized)

        self.assertTrue(inv["sdk_and_runtime"]["lockfile_present"])
        self.assertTrue(inv["sdk_and_runtime"]["fvm_present"])
        self.assertEqual(inv["sdk_and_runtime"]["fvm_flutter_version"], "3.24.5")
        self.assertEqual(inv["sdk_and_runtime"]["flutter_sdk_constraint"], ">=3.19.0")

        deps = {(d["section"], d["name"]): d for d in inv["dependencies"]}
        self.assertEqual(deps[("dependency", "dio")]["declared_version"], "^5.7.0")
        self.assertEqual(deps[("dependency", "dio")]["locked_version"], "5.7.1")
        self.assertEqual(deps[("dependency", "dio")]["resolution_status"], "locked")
        self.assertIsNone(deps[("dependency", "dio")]["effective_runtime_version"])
        self.assertEqual(deps[("dependency", "flutter")]["origin"], "sdk")
        self.assertEqual(deps[("dependency", "local_pkg")]["origin"], "path")
        self.assertEqual(deps[("dependency", "git_pkg")]["origin"], "git")
        self.assertIn("<REDACTED>@git.example.local", deps[("dependency", "git_pkg")]["source_descriptor"]["git_url"])
        self.assertIn(("dependency_override", "intl"), deps)

        anom_codes = {a["code"] for a in inv["anomalies"]}
        self.assertIn("SENSITIVE_VALUE_REDACTED", anom_codes)
        self.assertIn("LOCAL_PATH_UNMAPPED", anom_codes)
        self.assertIn("CONSTRAINT_PARTIAL_OVERLAP", anom_codes)
        self.assertNotIn("CONSTRAINT_MISMATCH", anom_codes)
        self.assertNotIn("LOCKFILE_MISSING", anom_codes)
        self.assertNotIn("FVM_CONFIG_MISSING", anom_codes)

    def test_sdk_constraint_classification_modes(self) -> None:
        self.assertEqual(
            classify_sdk_constraint_compatibility(">=2.12.0 <3.0.0", ">=2.12.0 <3.0.0"),
            "equivalent",
        )
        # EON + simple_rsa3 scenario: non-empty intersection [2.17.1, 3.0.0)
        self.assertEqual(
            classify_sdk_constraint_compatibility(">=2.12.0 <3.0.0", ">=2.17.1 <3.0.0"),
            "partially-overlapping",
        )
        # Disjoint ranges: empty intersection
        self.assertEqual(
            classify_sdk_constraint_compatibility(">=2.12.0 <3.0.0", ">=3.0.0 <4.0.0"),
            "disjoint",
        )
        # Indeterminate expression
        self.assertEqual(
            classify_sdk_constraint_compatibility(">=2.12.0 <3.0.0", "invalid-expr || ^3.0.0"),
            "indeterminate",
        )

    def test_flutter_without_lockfile_and_fvm(self) -> None:
        _write(
            self.ws / "projects/gal/gal-mobile/pubspec.yaml",
            """name: syn_mobile
version: 1.0.0+1
environment:
  sdk: ">=3.7.0-0 <4.0.0"
dependencies:
  flutter:
    sdk: flutter
  http: ^1.2.2
""",
        )
        catalog = load_workspace_catalog(self.ws)
        inv = extract_flutter_project(self.ws, catalog["gal-mobile"])
        self.assertFalse(inv["sdk_and_runtime"]["lockfile_present"])
        self.assertFalse(inv["sdk_and_runtime"]["fvm_present"])
        anom_codes = {a["code"] for a in inv["anomalies"]}
        self.assertIn("LOCKFILE_MISSING", anom_codes)
        self.assertIn("FVM_CONFIG_MISSING", anom_codes)

    def test_yaml_duplicate_key_rejected(self) -> None:
        dup_yaml = _write(
            self.ws / "projects/gal/gal-mobile/pubspec.yaml",
            "name: a\nname: b\n",
        )
        with self.assertRaises(DuplicateKeyError):
            load_yaml_strict(dup_yaml)


class TestGraphValidationDeterminismAndSecurity(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.ws = _create_synthetic_workspace(Path(self._tmp.name))
        _write(
            self.ws / "projects/gal/gal-service/pom.xml",
            """<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>br.gov.go.sefaz</groupId>
  <artifactId>syn-service</artifactId>
  <version>1.8.1</version>
  <packaging>pom</packaging>
  <modules><module>syn-service-domain</module></modules>
  <dependencyManagement>
    <dependencies>
      <dependency>
        <groupId>br.gov.go.sefaz</groupId>
        <artifactId>syn-common</artifactId>
        <version>1.9.1</version>
        <type>pom</type>
        <scope>import</scope>
      </dependency>
    </dependencies>
  </dependencyManagement>
</project>
""",
        )
        _write(
            self.ws / "projects/gal/gal-service/syn-service-domain/pom.xml",
            """<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <parent>
    <groupId>br.gov.go.sefaz</groupId>
    <artifactId>syn-service</artifactId>
    <version>1.8.1</version>
  </parent>
  <artifactId>syn-service-domain</artifactId>
  <dependencies>
    <dependency>
      <groupId>br.gov.go.sefaz</groupId>
      <artifactId>syn-common-domain</artifactId>
      <version>1.9.1</version>
    </dependency>
  </dependencies>
</project>
""",
        )
        _write(
            self.ws / "projects/gal/gal-mobile/pubspec.yaml",
            """name: syn_mobile
version: 1.4.11+163
environment:
  sdk: ">=3.7.0-0 <4.0.0"
dependencies:
  flutter:
    sdk: flutter
  dio: ^5.7.0
""",
        )

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_end_to_end_determinism_validation_and_queries(self) -> None:
        out_dir = self.ws / ".harness" / "dependencies"
        hashes_1 = run_extraction(self.ws, ["gal-service", "gal-mobile"], out_dir)
        hashes_2 = run_extraction(self.ws, ["gal-service", "gal-mobile"], out_dir)
        self.assertEqual(hashes_1, hashes_2)

        report = validate_all(self.ws, out_dir)
        self.assertEqual(report["status"], "PASS", report["errors"])
        self.assertEqual(report["error_count"], 0)

        # Direct and transitive queries
        deps_mob = query_deps(self.ws, out_dir, "gal-mobile", transitive=True)
        self.assertEqual(len(deps_mob["direct_relations"]), 2)
        self.assertTrue(
            any(
                r["project_id"] == "gal-common" and r["path"] == ["gal-mobile", "gal-service", "gal-common"]
                for r in deps_mob["indirect_potential_reach"]
            )
        )

        cons_common = query_consumers(self.ws, out_dir, "gal-common", transitive=True)
        self.assertEqual(cons_common["coverage_status"], "referenced")
        # Regression 9.1: gal-service has 2 relations (bom_import + build_library) to gal-common,
        # but must be counted as 1 unique consumer project!
        self.assertEqual(cons_common["metrics"]["direct_relations_count"], 2)
        self.assertEqual(cons_common["metrics"]["unique_direct_consumers_count"], 1)
        self.assertEqual(cons_common["metrics"]["unique_direct_consumers"], ["gal-service"])
        self.assertEqual(cons_common["metrics"]["unique_indirect_projects_count"], 1)
        self.assertEqual(cons_common["metrics"]["unique_indirect_projects"], ["gal-mobile"])
        self.assertTrue(any(e["source_project_id"] == "gal-service" for e in cons_common["direct_consumers"]))
        self.assertTrue(any(i["project_id"] == "gal-mobile" for i in cons_common["indirect_potential_consumers"]))

        anoms = query_anomalies(self.ws, out_dir, "gal-mobile")
        self.assertEqual(anoms["total"], 2)

        summ = query_summary(self.ws, out_dir, "gal-service")
        self.assertEqual(summ["coverage_status"], "inventoried")
        self.assertEqual(summ["inter_project_dependency_relations_count"], 2)
        self.assertEqual(summ["unique_direct_providers_count"], 1)

        # Invalid project_id must fail explicitly
        with self.assertRaises(ValueError):
            query_deps(self.ws, out_dir, "non-existent-project")

    def test_staleness_on_manifest_and_workspace_change_without_commit(self) -> None:
        out_dir = self.ws / ".harness" / "dependencies"
        run_extraction(self.ws, ["gal-service", "gal-mobile"], out_dir)
        before_bytes = (out_dir / "projects" / "gal-mobile.json").read_bytes()

        # Modify pubspec.yaml without any Git commit
        _write(
            self.ws / "projects/gal/gal-mobile/pubspec.yaml",
            """name: syn_mobile
version: 1.4.12+164
environment:
  sdk: ">=3.7.0-0 <4.0.0"
dependencies:
  flutter:
    sdk: flutter
  dio: ^5.7.0
""",
        )
        # Modify workspace.yaml (add harmless comment)
        ws_file = self.ws / "workspace.yaml"
        ws_file.write_text(ws_file.read_text(encoding="utf-8") + "\n# touched\n", encoding="utf-8")

        report = validate_all(self.ws, out_dir)
        self.assertEqual(report["status"], "PASS")
        self.assertTrue(any("[STALE] gal-mobile: manifesto" in w for w in report["warnings"]))
        self.assertTrue(any("[STALE] graph: fonte 'workspace.yaml'" in w for w in report["warnings"]))
        # Validator must remain strictly read-only (never auto-regenerate)
        self.assertEqual((out_dir / "projects" / "gal-mobile.json").read_bytes(), before_bytes)

    def test_staleness_on_newly_appeared_pubspec_lock_and_fvm(self) -> None:
        out_dir = self.ws / ".harness" / "dependencies"
        run_extraction(self.ws, ["gal-service", "gal-mobile"], out_dir)
        before_bytes = (out_dir / "projects" / "gal-mobile.json").read_bytes()

        # Previously absent pubspec.lock, .fvmrc and .fvm/fvm_config.json now appear
        _write(self.ws / "projects/gal/gal-mobile/pubspec.lock", "packages:\n  dio:\n    version: \"5.7.1\"\n")
        _write(self.ws / "projects/gal/gal-mobile/.fvmrc", '{"flutter": "3.24.5"}\n')
        _write(self.ws / "projects/gal/gal-mobile/.fvm/fvm_config.json", '{"flutterSdkVersion": "3.24.5"}\n')

        report = validate_all(self.ws, out_dir)
        self.assertEqual(report["status"], "PASS")
        self.assertTrue(any("pubspec.lock" in w and "[STALE]" in w for w in report["warnings"]))
        self.assertTrue(any(".fvmrc" in w and "[STALE]" in w for w in report["warnings"]))
        self.assertTrue(any(".fvm/fvm_config.json" in w and "[STALE]" in w for w in report["warnings"]))
        # Must remain strictly read-only
        self.assertEqual((out_dir / "projects" / "gal-mobile.json").read_bytes(), before_bytes)

    def test_maven_unused_property_and_related_sibling_observation(self) -> None:
        _write(
            self.ws / "projects/gal/gal-service/pom.xml",
            """<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>br.gov.go.sefaz</groupId>
  <artifactId>syn-service</artifactId>
  <version>1.8.1</version>
  <packaging>pom</packaging>
  <modules><module>syn-service-domain</module></modules>
  <properties>
    <unused.lib.version>9.9.9</unused.lib.version>
  </properties>
</project>
""",
        )
        _write(
            self.ws / "projects/gal/gal-service/syn-service-domain/pom.xml",
            """<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <parent>
    <groupId>br.gov.go.sefaz</groupId>
    <artifactId>syn-service</artifactId>
    <version>1.8.1</version>
  </parent>
  <artifactId>syn-service-domain</artifactId>
  <dependencies>
    <dependency>
      <groupId>org.apache.poi</groupId>
      <artifactId>poi</artifactId>
      <version>3.17</version>
    </dependency>
    <dependency>
      <groupId>org.apache.poi</groupId>
      <artifactId>poi-ooxml</artifactId>
      <version>3.12</version>
    </dependency>
  </dependencies>
</project>
""",
        )
        catalog = load_workspace_catalog(self.ws)
        coord_index = build_maven_coordinate_index(self.ws, catalog)
        inv = extract_maven_project(self.ws, catalog["gal-service"], coord_index)
        anoms_by_code = {a["code"]: a for a in inv["anomalies"]}
        self.assertIn("UNUSED_PROPERTY", anoms_by_code)
        self.assertEqual(anoms_by_code["UNUSED_PROPERTY"]["category"], "observation")
        self.assertIn("RELATED_ARTIFACT_VERSION_OBSERVATION", anoms_by_code)
        self.assertEqual(anoms_by_code["RELATED_ARTIFACT_VERSION_OBSERVATION"]["category"], "observation")

    def test_cycle_protection_in_graph_traversal(self) -> None:
        cyclic_edges = [
            {"id": "e1", "source_project_id": "a", "target_project_id": "b", "relation_kind": "build_library", "source_of_truth": "manifest-extracted"},
            {"id": "e2", "source_project_id": "b", "target_project_id": "c", "relation_kind": "build_library", "source_of_truth": "manifest-extracted"},
            {"id": "e3", "source_project_id": "c", "target_project_id": "a", "relation_kind": "build_library", "source_of_truth": "manifest-extracted"},
        ]
        direct, indirect = _traverse_graph(cyclic_edges, "a", direction="deps", transitive=True)
        self.assertEqual(len(direct), 1)
        self.assertEqual([i["project_id"] for i in indirect], ["c"])

    def test_path_traversal_blocked(self) -> None:
        with self.assertRaises(SecurityViolationError):
            resolve_safe_path(self.ws, Path("../outside.txt"), allow_missing=True)

    def test_json_duplicate_key_and_schema_failure(self) -> None:
        out_dir = self.ws / ".harness" / "dependencies"
        run_extraction(self.ws, ["gal-service", "gal-mobile"], out_dir)

        dup_json = _write(out_dir / "projects" / "gal-mobile.json", '{"a": 1, "a": 2}\n')
        with self.assertRaises(DuplicateKeyError):
            load_json_strict(dup_json)

        # Schema violation: missing required fields
        _write(out_dir / "projects" / "gal-mobile.json", '{"schema_version": 1}\n')
        report = validate_all(self.ws, out_dir)
        self.assertEqual(report["status"], "FAIL")
        self.assertGreater(report["error_count"], 0)

    def test_sanitize_url_redaction(self) -> None:
        san, red = sanitize_url("https://user:pass@host.local/repo.git?api_key=123&ok=yes")
        self.assertTrue(red)
        self.assertNotIn("pass", san)
        self.assertNotIn("123", san)
        self.assertIn("ok=yes", san)


if __name__ == "__main__":
    unittest.main()
