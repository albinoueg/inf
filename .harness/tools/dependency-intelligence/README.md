# Dependency Intelligence Tooling (`.harness/tools/dependency-intelligence/`)

> **INF Harness `v0.4.0` — Extração estática, validação fail-closed e consultas offline (`9/9` projetos)**

## 1. Arquitetura dos módulos

- `common.py` — utilitários compartilhados, controles de segurança (anti-DTD/XXE, rejeição de chaves duplicadas YAML/JSON, proteção contra path traversal e symlinks/junctions, redação de URLs e chaves sensíveis), serialização JSON canônica determinística e leitura de `workspace.yaml`.
- `maven_extractor.py` — extração estática de POMs raiz e submódulos Maven (`parent`, `modules`, `properties`, `dependencyManagement`, BOM imports, `dependencies`, `SNAPSHOT`s, propriedades não resolvidas/circulares/não utilizadas, múltiplas versões declaradas, observações entre artefatos irmãos e redação integral de `<profiles>`).
- `flutter_extractor.py` — extração estática de `pubspec.yaml`, `pubspec.lock` (quando presente), `.fvmrc` / `.fvm/fvm_config.json` (quando presentes), pacotes locais `path` autorizados e classificação estática de compatibilidade de constraints SDK (`equivalent`, `partially-overlapping`, `disjoint`, `indeterminate`).
- `graph_builder.py` — construção do grafo direcionado (`consumidor → provedor`), cobertura (`pilot` ou `full`), `source_hashes` (SHA-256 de `workspace.yaml` e `PROFILE.yaml` consultados) e consolidação de anomalias.
- `extract_dependencies.py` — CLI orquestrador (padrão: extração integral de todos os projetos de `workspace.yaml`; suporta `--projects <id...>` para extração seletiva).
- `validate_dependencies.py` — validador offline *fail-closed* contra JSON Schemas Draft 2020-12 (sem `$ref` remoto) + checagens semânticas, de integridade, de caminhos e de staleness (`HEAD`, working tree, SHA-256 de manifestos e `source_hashes` do grafo), separando erros estruturais de avisos de qualidade.
- `query_dependencies.py` — CLI read-only em JSON (`deps`, `consumers`, `anomalies`, `summary`), diferenciando quantidade de relações diretas, projetos únicos diretos e projetos únicos alcançados indiretamente.
- `tests/test_dependency_intelligence.py` — suíte `unittest` com fixtures exclusivamente sintéticas.

## 2. Pré-requisitos

Python 3.12 com `.venv` já existente do INF Harness (`PyYAML`, `jsonschema`, `referencing` — listados em `requirements.txt`; zero dependências adicionais).

## 3. Como executar

### Extração determinística

```powershell
# Extracao integral do workspace (9/9 projetos)
.venv/Scripts/python.exe .harness/tools/dependency-intelligence/extract_dependencies.py

# Extracao seletiva por project_id
.venv/Scripts/python.exe .harness/tools/dependency-intelligence/extract_dependencies.py --projects gal-service gal-mobile
```

### Validação fail-closed

```powershell
.venv/Scripts/python.exe .harness/tools/dependency-intelligence/validate_dependencies.py
```

### Consultas read-only (saída JSON)

```powershell
.venv/Scripts/python.exe .harness/tools/dependency-intelligence/query_dependencies.py consumers --project gal-common --transitive
.venv/Scripts/python.exe .harness/tools/dependency-intelligence/query_dependencies.py consumers --project fis --transitive
.venv/Scripts/python.exe .harness/tools/dependency-intelligence/query_dependencies.py consumers --project fis-service --transitive
.venv/Scripts/python.exe .harness/tools/dependency-intelligence/query_dependencies.py consumers --project gal-service --transitive
.venv/Scripts/python.exe .harness/tools/dependency-intelligence/query_dependencies.py deps --project gal-mobile --transitive
.venv/Scripts/python.exe .harness/tools/dependency-intelligence/query_dependencies.py deps --project eon --transitive
.venv/Scripts/python.exe .harness/tools/dependency-intelligence/query_dependencies.py anomalies --project fis
.venv/Scripts/python.exe .harness/tools/dependency-intelligence/query_dependencies.py anomalies --project fis-batch
.venv/Scripts/python.exe .harness/tools/dependency-intelligence/query_dependencies.py anomalies --project eon
.venv/Scripts/python.exe .harness/tools/dependency-intelligence/query_dependencies.py anomalies
.venv/Scripts/python.exe .harness/tools/dependency-intelligence/query_dependencies.py summary --project gal-common
```

### Testes automatizados (fixtures sintéticas)

```powershell
.venv/Scripts/python.exe -m unittest discover -s .harness/tools/dependency-intelligence/tests -v
```

## 4. Política de segurança e restrições

- Operação 100% offline e somente leitura sobre os repositórios das aplicações corporativas.
- Nunca executa Maven, Flutter, Dart, builds ou operações Git de escrita.
- Bloqueia XML com `DOCTYPE`/`ENTITY`, chaves YAML/JSON duplicadas, path traversal e symlinks/junctions que escapem dos caminhos autorizados.
- Redige automaticamente propriedades de `<profiles>` Maven, chaves sensíveis e credenciais em URLs.
