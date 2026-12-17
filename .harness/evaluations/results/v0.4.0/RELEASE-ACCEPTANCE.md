# Release Acceptance — INF Harness v0.4.0 (Dependency Intelligence)

> **Data de fechamento:** `2026-12-17`  
> **Estado da release:** **`released`** (fechamento formal executado no Prompt 31, mantendo `runtime_enabled: false` e as limitações estáticas explícitas abaixo)  
> **Próxima versão planejada:** `v0.5.0 — Agent Runtime` (não iniciada)

---

## 1. Identificação e objetivos da `v0.4.0`

Construir uma capacidade estruturada, determinística, offline, auditável e reutilizável de **Dependency Intelligence** para os nove projetos corporativos do INF (`7` Java/Maven + `2` Flutter/Dart), integrada de forma declarativa às skills `context-selection` e `impact-analysis`, preservando `runtime_enabled: false` e a integridade de todos os repositórios corporativos.

## 2. Histórico consolidado (Prompts 27 a 31)

| Prompt | Etapa | Entrega consolidada |
|---|---|---|
| **27** | Discovery & Design (`read-only`) | Diagnóstico estático dos 9 projetos, desenho da arquitetura MVP e seleção dos pilotos `gal-service` e `gal-mobile`. |
| **28** | Dependency Inventory MVP | Extratores Maven/Flutter, construtor de grafo, validador fail-closed, CLI de consulta, JSON Schemas Draft 2020-12 e `11/11` testes sintéticos nos pilotos. |
| **29** | Workspace Dependency Mapping | Expansão integral para `9/9` projetos (`coverage_mode: "full"`), métricas de projetos únicos vs. relações, classificação de constraints SDK, `source_hashes`/staleness e `14/14` testes. |
| **30** | Dependency Intelligence Integration | Registro declarativo em `.harness/config.yaml`, `USAGE-CONTRACT.md`, integração seletiva em `context-selection` e `impact-analysis`, staleness para aparecimento de `pubspec.lock`/FVM (`15/15` testes) e `6/6` cenários supervisionados `PASS`. |
| **31** | Validation & Release Acceptance | Atualização formal de metadados (`0.4.0` / `released`), regeneração controlada de `graph.json`, comprovação final de determinismo (`10/10` SHA-256), validação dos 3 validadores e aceite consolidado. |

## 3. Arquitetura, componentes e cobertura

- **Ferramentas (`.harness/tools/dependency-intelligence/`, Python 3.12 stdlib + `PyYAML`, `jsonschema`, `referencing` já presentes em `.venv`):** `common.py`, `maven_extractor.py`, `flutter_extractor.py`, `graph_builder.py`, `extract_dependencies.py`, `validate_dependencies.py`, `query_dependencies.py`, `tests/test_dependency_intelligence.py`.
- **Artefatos derivados e contratos (`.harness/dependencies/`):** `schemas/project-inventory.schema.json`, `schemas/dependency-graph.schema.json`, `projects/{project_id}.json` (`9/9`), `graph.json`, `README.md`, `USAGE-CONTRACT.md`.
- **Cobertura integral do workspace (`9/9`):** `eon`, `fis`, `fis-batch`, `fis-service` (domínio FIS); `gal-batch`, `gal-common`, `gal-mobile`, `gal-service`, `gal-web` (domínio GAL).
- **Indicadores consolidados:** `30` manifestos, `220` declarações de dependências (`120` Maven + `100` Flutter/Dart), `13` relações interprojetos (`5` `bom_import`, `5` `build_library`, `3` `rest_api`, incluindo cross-domain `gal-mobile → fis-service`), `12` anomalias/observações/limitações (`3` `conflict`, `5` `observation`, `4` `limitation`, `0` incompatibilidades comprovadas), `816` propriedades de `<profiles>` Maven redigidas.

## 4. Evidências de testes, avaliações e validadores

| Verificação | Resultado | Referência |
|---|---|---|
| Suíte `unittest` (fixtures sintéticas) | **`15/15 OK`** (`0` falhas) | `.harness/tools/dependency-intelligence/tests/test_dependency_intelligence.py` |
| Avaliações supervisionadas de integração | **`6/6 PASS`** (incluindo controles negativos isolados de staleness e artefato inválido/ausente) | `.harness/evaluations/results/v0.4.0/dependency-intelligence-integration.md` |
| `Dependency Validator` (`validate_dependencies.py`) | **`PASS`** (`9/9` inventários + `graph.json`, `0` erros, **`0` `[STALE]`**, `12` avisos `[QUALITY]`) | Execução final pós-fechamento (`exit 0`) |
| `Context Validator` (`validate_context.py`) | **`PASSED`** (`9/9` perfis válidos, `0` erros, `0` avisos) | Execução final pós-fechamento (`exit 0`) |
| `Skill Validator` (`validate_skills.py`) | **`PASS`** (`16/16` skills válidas, `0` no lockfile, `0` erros, `0` avisos) | Execução final pós-fechamento (`exit 0`) |

## 5. Comprovação final de determinismo (baseline `v0.4.0`, Run 1 == Run 2)

| Artefato | SHA-256 idêntico em duas execuções consecutivas |
|---|---|
| `.harness/dependencies/graph.json` | `81cac64197a2f1cce16cfa85489cf1af4601c6ee1ff08d11f2bd8f236347b4f1` |
| `.harness/dependencies/projects/eon.json` | `c3099479bf6530937f8b2e9be5784a503d751dc813cdcc44c05961d25cc69676` |
| `.harness/dependencies/projects/fis.json` | `19deea3f7e6575e603980bd2e09313e238732c840b00a9c7a879e299cb3bff66` |
| `.harness/dependencies/projects/fis-batch.json` | `aab3cf2a3b00959ff5bceb09626c34ce5aa5d918a7d20cae9f79d05809df7d5b` |
| `.harness/dependencies/projects/fis-service.json` | `fc84676a7a3ed91052a0824daef036c3c3cd71f975a4a7561c3736ae6d685527` |
| `.harness/dependencies/projects/gal-batch.json` | `cc6fad4ecb7f08017a3cbb6b09ea0bdad4d2b8bc333ecfa0f1f8d6d1389f574b` |
| `.harness/dependencies/projects/gal-common.json` | `35606258b8c8a0f01efd19ffb4434d1899a4413e7772df7f1ce07e51ea1735b8` |
| `.harness/dependencies/projects/gal-mobile.json` | `177128a1d54874e8440046a09f89df49f0122bccfef42c08162c6dd8f997e3ec` |
| `.harness/dependencies/projects/gal-service.json` | `4dc6738189cb9fd676b0b5d493b9b5f55f394fb6b9196c98383d85143b8c551c` |
| `.harness/dependencies/projects/gal-web.json` | `b8f7023da66ceba11fc61f30dbfa57f329006df3cee607e1792304cc31bdd85b` |

## 6. Segurança, preservação e estado de governança

- **Segurança:** operação 100% offline; zero dependências Python novas; zero execução de Maven/Flutter/Dart; redact-by-default (`816` props de `<profiles>` redigidas); bloqueio de XML DTD/ENTITY, chaves duplicadas YAML/JSON, path traversal, symlinks/junctions e `$ref` remoto.
- **Repositórios corporativos:** **`9/9 CLEAN`** (zero arquivos alterados em `projects/fis/*` e `projects/gal/*`).
- **Skills (`16/16` preservadas, sem promoções):** `6 active/approved` (incluindo `context-selection`) + `10 experimental/approved` (incluindo `impact-analysis`); `skills.lock.yaml` vazio.
- **Runtime:** **`runtime_enabled: false`**.

## 7. Limitações explícitas mantidas

1. Análise estática e offline (`static-only`); não resolve árvores transitivas externas (`transitive_tree_resolved: false`).
2. Não comprova versões efetivamente instaladas, compiladas ou implantadas (`effective_runtime_version: null`).
3. Não garante compatibilidade de contratos nem substitui análise semântica em código-fonte.
4. Não identifica consumidores externos fora do workspace INF nem oferece auditoria externa de vulnerabilidades.
5. Ausência de `pubspec.lock` e FVM em `eon` e `gal-mobile` mantida como limitação legítima das fontes reais.
6. Não possui regeneração automática de inventários, enforcement programático por runtime, Agent Runtime nem execução autônoma (`runtime_enabled: false`).

## 8. Critérios de aceite e checkpoint Git

- **Critérios de aceite:** **`20/20 PASS`**.
- **Estado final dos artefatos de release:** **`v0.4.0` — `released`**.
- **Situação do checkpoint Git:** o fechamento formal dos artefatos está concluído localmente sobre o commit `9c0d6f8` (`main`), porém **nenhum `git add`, `commit`, `tag` ou `push` foi executado** (checkpoint Git pendente de autorização explícita do coordenador humano; sugestão de commit: `v0.4.0 — Dependency Intelligence`, tag: `v0.4.0`).
