# Changelog — INF Harness

Todas as alterações relevantes na infraestrutura central do **INF Harness**
e na documentação compartilhada do ecossistema **INF** são registradas neste arquivo.

## [0.6.0] — 2026-12-21 — Controlled Execution

### Resumo do fechamento formal

- **Release formalmente encerrada nos artefatos locais (`status: released`, `stage: controlled-execution`)** em `2026-12-21`, mantendo **`runtime_enabled: false`**, **`executor_enabled: false`**, **`operational_execution_enabled: false`**, **`default_mode: read-only`**, `16/16` skills intactas, `skills.lock.yaml` vazio e os nove repositórios corporativos inalterados (`9/9 CLEAN`). Nenhuma operação Git de commit/tag/push ou habilitação operacional foi executada automaticamente.
- **Arquitetura entregue (Alternativa A — Controlled Execution experimental/supervisionada em ambiente sintético):** `8` novos contratos JSON Schema Draft 2020-12 em `.harness/runtime/controlled-execution/schemas/` (totalizando `14` schemas de runtime + controlled-execution), política default-deny `.harness/policies/controlled-execution-policy.yaml` e módulos em `.harness/tools/agent-runtime/` (`execution_policy.py`, `fixture_executor.py`, `fixture_test_runner.py`, `supervised_fixture_pilot.py`, integração CLI fechada em `run_task.py` e `4` novas suítes `unittest`).
- **Piloto supervisionado (P41-A, P41.1 e P41-B):** cenário fixo *write-only* `fixture_01_controlled_replace` (`fixture.file.replace`, `synthetic_fixture_only`, `p41_supervised_fixture_pilot_only`) validado com correção P41.1 de pós-verificação read-only independente de alvo + manifesto completo antes do descarte (`verification_status: unchanged_verified`), consolidando `5` ensaios manuais locais do coordenador (negação pós-P41.1 `P41-CA-08` e aprovação pós-P41.1 `P41-CA-09`) em `.harness/evaluations/results/v0.6.0/supervised-controlled-execution-pilot.md`.
- **Validações, regressão e aceite:** `8` suítes `unittest` (`154` casos distintos — `86` legados + `68` novos; `150 OK / 4 skips` em sandbox e `152 OK / 2 skips` consolidado com a prova local P39 `13/14 OK`), `3/3` validadores read-only (`Context 9/9`, `Skills 16/16`, `Dependencies 9/9`, `0 STALE`, `12 QUALITY` históricas) e `3/3` pilotos read-only legados (`pilot_01_gal_common`, `pilot_02_gal_mobile`, `pilot_03_controlled_write`) revalidados. Aceite formal registrado em `.harness/evaluations/results/v0.6.0/RELEASE-ACCEPTANCE.md`.
- **Próxima versão planejada:** `v0.7.0 — Multi-Repository Workflows` (não iniciada).

### Added

- **Políticas e Autorização (P38):** `.harness/policies/controlled-execution-policy.yaml`, `4` schemas (`execution-policy`, `fixture-action-plan`, `execution-approval`, `execution-evidence`), `execution_policy.py` e `tests/test_controlled_execution_policy.py` (`16` casos).
- **Substituição Controlada em Fixture (P39):** `fixture-change-evidence.schema.json`, `fixture_executor.py` (`FixtureConfinementGuard`, `FixtureTestSession`, `FixtureWriteAdapter`, núcleo físico `_execute_physical_replace_core` com staging exclusivo + `os.replace` único + pós-verificação independente) e `tests/test_fixture_executor.py` (`14` casos; hard link e junction reais comprovados localmente no host Windows).
- **Runner de Testes de Laboratório Windows (P40):** `fixture-test-plan.schema.json`, `fixture-test-evidence.schema.json`, `fixture_test_runner.py` (Windows Job Object privado com `KILL_ON_JOB_CLOSE` e `ACTIVE_PROCESS=6`, criação suspensa, `fixture.test.run` fechado, cap combinado de saída, prazo monotônico e encerramento de árvore; fora do piloto P41 e sem `command.execute` genérico) e `tests/test_fixture_test_runner.py` (`10` casos — Fase A + Fase B).
- **Piloto Supervisionado Local e Correção Negativa (P41-A / P41.1 / P41-B):** `supervised-fixture-pilot-evidence.schema.json` (com `verification_status: unchanged_verified`), `supervised_fixture_pilot.py` (sessão efêmera local, verificação TTY pré-setup, preview em português, desafio por sessão com TTL `180s` UTC+monotônico, consumo único sob lock, pós-verificação negativa read-only independente antes do descarte e tratamento fail-closed de drift/erro/cleanup), subcomando CLI fechado `fixture-pilot --pilot-id fixture_01_controlled_replace` em `run_task.py`, `tests/test_supervised_fixture_pilot.py` (`28` casos: `19` P41-A + `9` P41.1) e relatórios formais `.harness/evaluations/results/v0.6.0/supervised-controlled-execution-pilot.md` e `RELEASE-ACCEPTANCE.md`.

### Changed

- **Metadados globais e documentação de release:** `workspace.yaml`, `.harness/config.yaml` (`stage: controlled-execution`, preservando `runtime_enabled: false`), `.harness/skills/registry.yaml` (somente `metadata.harness_version`), `README.md`, `CHANGELOG.md`, `.harness/runtime/README.md` e `.harness/tools/agent-runtime/README.md` atualizados para `0.6.0` (`status: released`), com sincronização condicional de `.harness/dependencies/graph.json` para o novo digest de `workspace.yaml` (mantendo os `9/9` inventários byte a byte idênticos).

### Security & Limitations

- **`runtime_enabled: false`, `executor_enabled: false`, `operational_execution_enabled: false` e `default_mode: read-only` preservados:** nenhuma permissão operacional em repositórios corporativos foi concedida; `command.execute` bloqueado; `fixture.test.run` restrito a testes de laboratório.
- Limitações explícitas mantidas: `human_identity_verified: false` (confirmação em console local sem autenticação criptográfica externa), `filesystem_sandbox_verified: false`, `network_isolation_verified: false`, `full_host_isolation_verified: false`, risco residual TOCTOU do SO, ausência de aprovação persistente ou retry cego, skip conhecido de symlink por privilégio Windows, `timeout_enforced: false` nas chamadas diretas legadas e ausência de integração ativa com LLM/CI/CD/serviços externos.

---

## [0.5.0] — 2026-12-18 — Agent Runtime

### Resumo do fechamento formal

- **Release formalmente encerrada nos artefatos (`status: released`)** em `2026-12-18`, mantendo **`runtime_enabled: false`**, `executor_enabled: false`, todas as flags restritivas preservadas, `16/16` skills intactas e os nove repositórios corporativos inalterados (`9/9 CLEAN`).
- **Arquitetura entregue (Alternativa B, Python 3.12 offline e determinístico):** `6` contratos JSON Schema Draft 2020-12 em `.harness/runtime/schemas/` e runtime modular em `.harness/tools/agent-runtime/` (`contracts.py`, `state_machine.py`, `coordinator.py`, `tool_adapter.py`, `run_task.py` e `tests/test_agent_runtime.py`).
- **Validações, testes e pilotos:** `35` testes `unittest` do Agent Runtime (`34 OK`, `1 skipped` de symlink/junction real no Windows com guarda mock aprovada), `Context Validator` (`9/9 PASSED`, `17/17` testes), `Skill Validator` (`16/16 PASS`, `19/19` testes), `Dependency Validator` (`9/9 PASS`, `0` erros, `0` `[STALE]`, `12` `[QUALITY]` preexistentes, `15/15` testes), determinismo byte a byte comprovado e `3/3` pilotos supervisionados fixos aprovados (`pilot_01_gal_common`, `pilot_02_gal_mobile`, `pilot_03_controlled_write`).
- **Aceite formal:** registrado em `.harness/evaluations/results/v0.5.0/RELEASE-ACCEPTANCE.md` e `.harness/evaluations/results/v0.5.0/supervised-runtime-pilot.md`.
- **Próxima versão planejada:** `v0.6.0 — Controlled Execution` (não iniciada).

### Added

- **Contratos JSON Schema Draft 2020-12 (`.harness/runtime/schemas/`):** `task-request.schema.json`, `task-context.schema.json`, `task-plan.schema.json` (imutável após `plan_hash`), `authorization-decision.schema.json` (decisão independente), `task-state.schema.json` e `task-result.schema.json`.
- **Fundação e integridade (`contracts.py`, `state_machine.py`):** parsing estrito JSON/YAML, validação offline *fail-closed* via `referencing.Registry`, SHA-256 canônico, sanitização *redact-by-default* (inclusive redação de `field_path` controlado pelo usuário como `[REDACTED_KEY]`), confinamento de caminhos anti-symlink/junction e máquina de estados com tabela fechada e estados terminais imutáveis.
- **Coordenador e Authorization Gate (`coordinator.py`):** snapshot em memória das fontes canônicas, resolução de identidade em `workspace.yaml`/`index.yaml`/`PROFILE.yaml`, seleção progressiva de contexto, motor de elegibilidade cumulativa e composição de skills sobre `registry.yaml`, planejamento seletivo de Dependency Intelligence, Authorization Gate local com allowlist fechada, revalidação pré-chamada, detecção de *drift* de fontes/artefatos e fallback declarativo (`USAGE-CONTRACT.md`).
- **Tool Adapter, Handoff e Simulação (`tool_adapter.py`):** allowlist estática fechada de `4` capacidades read-only (`context.validate`, `skills.validate`, `deps.validate`, `deps.query`) via importação isolada (`importlib.util.spec_from_file_location`, sem poluir `sys.path` nem colidir `common.py`), gate no ponto de despacho, `NoOpHandoffAdapter` (`not_dispatched`) e `SimulatedExecutorAdapter` isolado (`0` chamadas reais).
- **CLI offline (`run_task.py`):** subcomandos `validate-contract`, `verify-plan-hash`, `demo-state-machine`, `plan`, `coordinate` (bloqueado enquanto `runtime_enabled: false`, com `--simulate` sintético isolado) e `pilot` (`--pilot-id` fechado para os 3 cenários fixos).

### Changed

- **Metadados globais de release:** `workspace.yaml`, `.harness/config.yaml` (`stage: agent-runtime`, preservando `runtime_enabled: false`), `.harness/skills/registry.yaml` (somente `metadata.harness_version`), `README.md` e `CHANGELOG.md` atualizados para `0.5.0` (`status: released`), com sincronização condicional de `.harness/dependencies/graph.json` para o novo digest de `workspace.yaml` (preservando os `9/9` inventários byte a byte).

### Security & Limitations

- **`runtime_enabled: false` mantido na v0.5.0:** execução operacional genérica desabilitada; `controlled_write_execute` e `external_handoff` bloqueados mesmo com aprovação sintética; nenhuma aprovação autodeclarada aceita.
- Limitações explícitas mantidas: ausência de canal autenticado de aprovação humana, ausência de sandbox de SO ou timeout de SO em chamadas diretas (`timeout_enforced: false`), teste real de symlink/junction *skipped* por privilégio Windows (guarda mock aprovada), `references_skills` sem taxonomia formal obrigatório/documental (resolvido conservadoramente) e ausência de execução semântica de `SKILL.md` ou chamada a LLM.

---

## [0.4.0] — 2026-12-17 — Dependency Intelligence

### Resumo do fechamento formal

- **Release formalmente encerrada (`status: released`)** em `2026-12-17`, preservando `runtime_enabled: false`, os nove repositórios corporativos intactos (`9/9 CLEAN`) e todas as entregas das versões `v0.2.0` e `v0.3.0`.
- **Cobertura integral do workspace (`9/9` projetos):** `7` projetos Java/Maven (`fis`, `fis-service`, `fis-batch`, `gal-common`, `gal-service`, `gal-web`, `gal-batch`) e `2` projetos Flutter/Dart (`eon`, `gal-mobile`), consolidando `30` manifestos, `220` declarações de dependências (`120` Maven + `100` Flutter/Dart), `13` relações interprojetos (diferenciando `bom_import`, `build_library` e `rest_api`, incluindo a relação cross-domain `gal-mobile → fis-service`) e `12` anomalias/observações/limitações classificadas.
- **Validações, testes e determinismo:** `Dependency Validator` (`9/9 PASS`, `0` erros, `0` `[STALE]`, `12` avisos `[QUALITY]`), `Context Validator` (`9/9 PASSED`, `0` erros/avisos), `Skill Validator` (`16/16 PASS`, `0` erros/avisos), `15/15` testes `unittest` com fixtures sintéticas, `6/6` cenários supervisionados de integração `PASS` e `10/10` artefatos canônicos determinísticos comprovados por SHA-256 sobre a baseline final.
- **Aceite formal:** registrado em `.harness/evaluations/results/v0.4.0/RELEASE-ACCEPTANCE.md` e `.harness/evaluations/results/v0.4.0/dependency-intelligence-integration.md`.
- **Próxima versão planejada:** `v0.5.0 — Agent Runtime` (não iniciada).

### Added

- **Ferramenta `Dependency Intelligence` em Python 3.12 (`.harness/tools/dependency-intelligence/`):** `common.py`, `maven_extractor.py`, `flutter_extractor.py`, `graph_builder.py`, `extract_dependencies.py`, `validate_dependencies.py`, `query_dependencies.py` e suíte `unittest` com fixtures sintéticas (`tests/test_dependency_intelligence.py`), offline, estática e sem dependências Python adicionais.
- **Artefatos derivados e JSON Schemas Draft 2020-12 (`.harness/dependencies/`):** `schemas/project-inventory.schema.json`, `schemas/dependency-graph.schema.json`, `projects/{project_id}.json` (`9/9`), `graph.json` (`coverage_mode: "full"` com `source_hashes`), `README.md` e contrato compartilhado `USAGE-CONTRACT.md`.
- **Detecção de anomalias, constraints e staleness:** `VERSION_DRIFT` (`fis-batch` `2.4.9` vs `fis` `2.4.12`), `MULTIPLE_DECLARED_VERSIONS` (`jasperreports` em `fis`), `SNAPSHOT_DEPENDENCY` (`fis`), `RELATED_ARTIFACT_VERSION_OBSERVATION` (`poi`/`poi-ooxml` em `fis`), `UNUSED_PROPERTY` (`gal-common`), classificação estática de constraints SDK (`CONSTRAINT_PARTIAL_OVERLAP` em `eon` + `simple_rsa3`), `LOCKFILE_MISSING` e `FVM_CONFIG_MISSING` (`eon`, `gal-mobile`), além de verificação read-only de staleness por commit `HEAD`, working tree, SHA-256 de manifestos, `source_hashes` do grafo e aparecimento de `pubspec.lock`/FVM.
- **Consultas estruturadas read-only (`query_dependencies.py`):** subcomandos `deps`, `consumers`, `anomalies` e `summary` com saída JSON, travessia transitiva protegida contra ciclos e diferenciação explícita entre quantidade de relações diretas (`direct_relations_count`) e projetos únicos (`unique_direct_consumers_count` / `unique_direct_providers_count`).

### Changed

- **Registro declarativo e integração com skills:** seção `dependencies:` e `paths.dependencies` adicionados em `.harness/config.yaml`; skills `context-selection` (`active`/`approved`) e `impact-analysis` (`experimental`/`approved`) integradas de forma seletiva e declarativa ao `USAGE-CONTRACT.md`, com pré-validação de atualidade e fallback declarativo sem regeneração automática.
- **Metadados globais de release:** `workspace.yaml`, `.harness/config.yaml`, `.harness/skills/registry.yaml`, `README.md` e `CHANGELOG.md` atualizados para `0.4.0` (`status: released`), com regeneração controlada de `.harness/dependencies/graph.json` para sincronizar `source_hashes` de `workspace.yaml`.

### Security & Limitations

- Controles preservados: operação 100% offline, redact-by-default (`816` propriedades de `<profiles>` Maven redigidas), bloqueio de XML DTD/ENTITY, rejeição de chaves duplicadas YAML/JSON, proteção contra path traversal e symlinks/junctions, bloqueio de `$ref` remoto.
- Limitações explícitas mantidas: análise estática sem execução de Maven/Flutter/Dart (`transitive_tree_resolved: false`, `effective_runtime_version: null`), ausência de `pubspec.lock` e FVM em `eon` e `gal-mobile`, sem auditoria externa de vulnerabilidades, sem regeneração automática, sem enforcement por runtime (`runtime_enabled: false`).

---

## [0.3.0] — 2026-12-16 — Skills Engineering

### Resumo do fechamento formal

- **Release formalmente encerrada (`status: released`)** mediante aprovação explícita do coordenador humano em 2026-12-16, mantendo `runtime_enabled: false` e as condições de uso experimental supervisionado.
- **Catálogo consolidado de 16 skills** (`6 active/approved` preservadas da `v0.2.0` + `10 experimental/approved` adicionadas na `v0.3.0`, cobrindo `9/9` skills prioritárias: `skill-authoring`, `skill-selection`, `code-review`, `bug-investigation`, `unit-testing`, `java-rest-endpoint`, `flutter-feature`, `flutter-api-integration` e `impact-analysis`, além de `skill-audit`).
- **Validações e avaliações:** `Skill Validator` (`16/16 PASS`, `0` erros/avisos), `Context Validator` (`9/9 PASSED`, `0` erros/avisos), `19` suítes de avaliação manual e `4/4` cenários de composição e leitura operacional supervisionada (`COMP-01`..`COMP-04`, incluindo análise prática em leitura sobre `projects/gal/`) registrados em `.harness/evaluations/results/v0.3.0/skills-composition-validation.md` e `.harness/evaluations/results/v0.3.0/RELEASE-ACCEPTANCE.md`.
- **Próxima versão planejada:** `v0.4.0 — Dependency Intelligence`.

### Added (Etapa 1 — Skill Foundation & Hybrid Skills Engineering)

- Catálogo centralizado `.harness/skills/registry.yaml` com estratégia híbrida (`native`, `community`, `adapted`), caminhos relativos à raiz do workspace INF e as seis skills existentes cadastradas como `native`.
- JSON Schemas Draft 2020-12 em `.harness/skills/_schemas/skill-registry.schema.json` e `.harness/skills/_schemas/skills-lock.schema.json`.
- Template padronizado `.harness/skills/_templates/SKILL.md` compatível com Agent Skills (`agentskills.io/specification`) e *progressive disclosure*.
- Infraestrutura de vendoring controlado em `.harness/vendor/` (`README.md`, `skills.lock.yaml` vazio e diretório `skills/`), com registro de seis candidatas para avaliação futura (não instaladas e não aprovadas).
- Ferramenta `Skill Validator` em Python (`.harness/tools/skill-validator/validate_skills.py`), determinística, somente leitura e offline (*fail-closed*), com verificação de schemas, frontmatter, caminhos, procedência, consistência `registry.yaml` ↔ `skills.lock.yaml` e hash SHA-256.
- Suíte automatizada `unittest` do `Skill Validator` com fixtures sintéticas em `.harness/tools/skill-validator/tests/test_validate_skills.py`.
- Regras `.harness/rules/skill-quality.md` e `.harness/rules/external-skills.md`.
- `docs/adr/ADR-0004-skill-management.md` e `docs/adr/ADR-0005-external-skill-governance.md`.
- Quatro definições iniciais de avaliação de skills em `.harness/evaluations/` (`skill-structure-validation.yaml`, `skill-selection.yaml`, `skill-quality.yaml`, `skill-security-compliance.yaml`).

### Added (Etapa 2 — External Skill Governance)

- Meta-skill nativa `skill-audit` (`.harness/skills/skill-audit/SKILL.md`, cadastrada em `registry.yaml` como `meta`, `read-only`, `status: draft`, `security_review_state: pending`) para auditoria estática de skills externas e adaptadas tratando conteúdo externo como dado não confiável.
- Referência sob demanda `.harness/skills/skill-audit/references/audit-criteria.md` com rubrica de 100 pontos (mínimo inicial 85), critérios obrigatórios bloqueantes (Segurança, Licenciamento e Procedência) e ciclo operacional de aquisição em 12 etapas.
- Template padronizado de relatório de auditoria em `.harness/skills/skill-audit/assets/audit-report-template.md`.
- Avaliação dedicada `.harness/evaluations/skill-audit.yaml` com oito fixtures sintéticas tratadas estritamente como dados.
- Priorização formal do Community Skill Pilot (`1. skill-creator`, `2. find-skills`, `3. grill-me`) em `.harness/vendor/README.md`, mantendo `skills.lock.yaml` vazio e nenhuma skill externa instalada.

### Added (Etapas 3 e 4 — Skills Prioritárias e Validação de Composição)

- Meta-skills e skills de qualidade/engenharia em `.harness/skills/`: `skill-authoring` (`adapted`), `skill-selection`, `code-review`, `bug-investigation`, `unit-testing`, `java-rest-endpoint`, `flutter-feature`, `flutter-api-integration` e `impact-analysis` (todas aprovadas para uso experimental supervisionado em `registry.yaml`).
- Suítes individuais enxutas de avaliação (`trigger` e `behavioral`) em `.harness/evaluations/` (totalizando `19` avaliações manuais) e relatório consolidado de composição e leitura prática supervisionada em `.harness/evaluations/results/v0.3.0/skills-composition-validation.md`.

### Changed

- Configuração global (`workspace.yaml`, `.harness/config.yaml`, `.harness/skills/registry.yaml`, `README.md`, `CHANGELOG.md` e READMEs internos) consolidada para `0.3.0` (`status: released`), preservando integralmente a infraestrutura de contexto da `v0.2.0`, os nove repositórios corporativos e `runtime_enabled: false`.

### Limitations

- `runtime_enabled: false` — seleção, composição e Quality Gates permanecem declarativos e sem enforcement por runtime próprio.
- Modos de escrita controlada (`Endpoint`/`Feature`/`Integration Implementation`, `Test Authoring`), execução real de builds/testes (`Test Execution` — Nível 3) e chamadas HTTP reais permanecem pendentes de validação operacional.
- Comandos Git nos subagentes usados em `COMP-01` e `COMP-02` retornaram `Permission denied` (revisões Git efetivas não verificadas nesses casos; referências em `PROFILE.yaml` não equivalem a commits confirmados no `HEAD` atual); ausência de usos em busca estática (`gal-web`/`gal-batch`) não comprova ausência absoluta de impacto.
- `.harness/vendor/skills.lock.yaml` permanece vazio (`skills: []`) até aprovação humana de alguma skill externa; memória operacional, workflows automáticos e integrações externas permanecem desabilitados.

---

## [0.2.0] — Context Engineering

### Added

- Context Repository centralizado.
- Catálogo de contexto das nove aplicações.
- JSON Schema Draft 2020-12 para perfis técnicos.
- Templates padronizados de documentação.
- Skill project-discovery.
- Skill java-project-discovery.
- Skill flutter-project-discovery.
- Skill context-selection.
- Skill context-reconciliation.
- Regra context-quality.
- Context Validator em Python.
- Suíte automatizada de testes do validador.
- Estados independentes de descoberta, revisão, validação e atualidade.
- Rastreabilidade de evidências por arquivo, localizador e commit.
- Registro de descobertas técnicas e de segurança.
- ADR-0002 — Context Management.
- ADR-0003 — Local Harness Coexistence.
- Contexto técnico das nove aplicações do INF.

### Changed

- Carregamento progressivo de contexto.
- Hierarquia de instruções.
- Classificação de dependências.
- Estratégia de reconciliação de conhecimento.
- Avaliações de descoberta e qualidade.
- Documentação arquitetural compartilhada.

### Security

- Validação offline com abordagem fail-closed.
- Sanitização de mensagens de erro.
- Rejeição de propriedades YAML e JSON duplicadas.
- Validação segura de caminhos.
- Proteção contra path traversal.
- Preservação das restrições globais de segurança.

### Validation

- Nove aplicações documentadas.
- Perfis técnicos submetidos à validação formal.
- Avaliações de descoberta, seleção e reconciliação de contexto.
- Testes automatizados do Context Validator.
- Revisão humana do conhecimento produzido.

### Limitations

- Runtime próprio ainda não implementado.
- Seleção de contexto executada por procedimentos declarativos.
- Reconciliação supervisionada.
- Ausência de orquestração automática.
- Memória operacional e integrações externas ainda desabilitadas.

---

## [0.1.1] — 2026-12-01 — Context Reconciliation

Reconciliação do catálogo do workspace, das instruções de domínio e da
documentação arquitetural com evidências obtidas por inspeção estática
direta nos repositórios das aplicações.

### Adicionado

- Registro da integração REST **cross-domain** confirmada entre `GAL-MOBILE` (`fis-infotransito-mobile`) e `FIS-SERVICE` (`/fis-service`) em `workspace.yaml`, `docs/ARCHITECTURE.md`, `docs/DEPENDENCIES.md`, `docs/INTEGRATIONS.md` (`INT-003`), `projects/fis/AGENTS.md` e `projects/gal/AGENTS.md`.
- Inclusão de `GAL-MOBILE` nos critérios de análise de impacto de alterações em `FIS-SERVICE` e `FIS`.
- Registro preliminar de integrações externas observadas em configuração estática (`eon-service`, `sfc-rs`, `nfeweb`, WSO2, `token-service`, UCM, DTE, FTP e e-mail) em `docs/INTEGRATIONS.md`.
- Adição dos termos técnicos `Maven` e `EAR` e refinamento de `InfoTrânsito` em `docs/GLOSSARY.md`.
- Criação deste `CHANGELOG.md` e link correspondente no `README.md`.

### Alterado

- Versão do INF Harness atualizada de `0.1.0` para `0.1.1` em `workspace.yaml`, `.harness/config.yaml` (`stage: context-reconciliation`) e `README.md`.
- Caminhos dos nove repositórios padronizados em letras minúsculas no `workspace.yaml`, refletindo a estrutura física real em `projects/fis/` e `projects/gal/`.
- Status da integração REST `GAL-MOBILE → GAL-SERVICE` (`/infotransito-service`) atualizado de `pending-verification` para confirmada (`INT-002`).
- Diagrama Mermaid em `docs/ARCHITECTURE.md` atualizado com as integrações confirmadas e a aresta cross-domain `GAL-MOBILE → FIS-SERVICE`.
- Seção de tecnologias em `docs/ARCHITECTURE.md` atualizada com fatos confirmados nos `pom.xml` raiz e `pubspec.yaml` (Java 8, Maven, EAR, JavaEE SEFAZ `1.17.1`, Dart/Flutter).

### Corrigido

- Nomenclatura `FIS_INFOTRANSITO-SERVICE` corrigida para `FIS-INFOTRANSITO-SERVICE` em `README.md`, `docs/ARCHITECTURE.md` e `projects/gal/AGENTS.md`.
- Removida a duplicação integral de conteúdo existente em `docs/DEPENDENCIES.md`.

### Descobertas e Divergências Registradas (Sem Alteração nas Aplicações)

- **Divergência de versão Maven no domínio FIS:** O projeto `FIS` e o `FIS-SERVICE` utilizam a versão `2.4.12` do artefato `br.gov.go.sefaz:fis`, enquanto o `FIS-BATCH` referencia a versão `2.4.9`. Nenhuma dependência foi alterada nesta release.
- **Informações tecnológicas ainda pendentes de confirmação:**
  - Uso efetivo de Spring / Spring Batch nos `pom.xml` dos submódulos Java.
  - Versões exatas do Flutter SDK utilizadas em build/CI (`EON` e `GAL-MOBILE`).
  - Mapeamento de bancos de dados, schemas e tabelas compartilhadas por aplicação.
  - Contratos REST detalhados (endpoints, payloads, DTOs e autenticação/autorização).
  - Pipelines CI/CD, ambientes de implantação e levantamento detalhado de integrações externas.

### Riscos de Segurança Registrados (Sanitizado)

- **Credenciais e tokens em arquivos versionados (apps mobile):** Durante a inspeção estática de configurações de ambiente nos repositórios mobile (`EON` e `GAL-MOBILE`), foram observados valores sensíveis hardcoded (chaves/tokens de acesso e credenciais de teste) em arquivos de configuração de flavors/ambientes. Nenhum valor sensível é reproduzido aqui; recomenda-se revisão dedicada nos respectivos repositórios para migração a mecanismo seguro de gestão de segredos e revogação/rotação caso aplicável.

---

## [0.1.0] — Workspace Foundation

- Estrutura inicial do workspace multi-repository do ecossistema INF.
- Criação do catálogo `workspace.yaml`, configuração `.harness/config.yaml`, regras base (`.harness/rules/`), skill `workspace-analysis` e documentação inicial em `docs/`.
