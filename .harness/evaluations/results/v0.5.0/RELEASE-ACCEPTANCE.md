# Release Acceptance — INF Harness v0.5.0 (Agent Runtime)

> **Data real de fechamento:** `2026-12-18`  
> **Estado nos artefatos locais:** **`v0.5.0` — `released`** (working tree sobre commit baseline `dec00ccb911c8e714b571f912c009a50c866cd7f`, branch `main`; **nenhum `commit`, `tag` ou `push` executado** — pendente de revisão e checkpoint Git pelo coordenador humano)  
> **Decisão de operação:** **`runtime_enabled: false`** e **`executor_enabled: false`** preservados na `v0.5.0`  
> **Ambiente:** Python `3.12.10` (`.venv` existente, `-B`, modo 100% offline)  
> **Próxima versão planejada:** `v0.6.0 — Controlled Execution` (não iniciada)

---

## 1. Escopo, Objetivos e Histórico Consolidado (Prompts 32 a 36)

Consolidar a menor release funcional, determinística e offline do **Agent Runtime** (Alternativa B em Python 3.12), conectada às fontes canônicas do INF Harness e aos validadores/consultas read-only existentes, preservando integralmente as entregas das releases `v0.2.0` (Context Engineering), `v0.3.0` (Skills Engineering) e `v0.4.0` (Dependency Intelligence), sem habilitar execução operacional genérica nem escrita controlada.

| Prompt | Etapa | Entrega consolidada |
|---|---|---|
| **32** | Discovery & Design (`read-only`) | Seleção da Alternativa B: runtime Python 3.12 offline, determinístico, allowlist fechada de ferramentas read-only, handoff externo no-op e simulação rotulada. |
| **33** | Runtime Foundation | Contratos JSON Schema Draft 2020-12 (`TaskRequest`, `TaskContext`, `TaskPlan`, `TaskState`, `TaskResult`), `contracts.py`, `state_machine.py`, `run_task.py`, documentação e `18` testes iniciais. |
| **34** | Skill & Context Coordination | `coordinator.py`, `authorization-decision.schema.json`, resolução canônica (`workspace.yaml`/`index.yaml`/`PROFILE.yaml`), elegibilidade/composição em `registry.yaml`, plano imutável, Authorization Gate, detecção de *drift*, sanitização de `field_path`, CLI `plan` e `28` testes. |
| **35** | Tool Coordination & Supervised Runtime Pilot | `tool_adapter.py` (allowlist de 4 ferramentas read-only via importação isolada), `NoOpHandoffAdapter`, `SimulatedExecutorAdapter`, revalidação pré-chamada, fallback declarativo de Dependency Intelligence, CLI `coordinate`/`pilot`, `35` testes e `3/3` pilotos supervisionados aprovados (`supervised-runtime-pilot.md`). |
| **36** | Validation & Release Acceptance | Gate pré-release, atualização de metadados (`0.5.0`/`released`/`stage: agent-runtime`), sincronização restrita de `graph.json` (`source_hashes`), gate pós-release, revalidação final dos 3 pilotos e emissão deste aceite. |

---

## 2. Arquitetura e Inventário Funcional

- **Contratos offline Draft 2020-12 (`.harness/runtime/schemas/`, `schema_version: 1`, `additionalProperties: false`):**
  `task-request.schema.json`, `task-context.schema.json`, `task-plan.schema.json`, `authorization-decision.schema.json`, `task-state.schema.json`, `task-result.schema.json`.
- **Módulos Python 3.12 (`.harness/tools/agent-runtime/`):**
  `contracts.py`, `state_machine.py`, `coordinator.py`, `tool_adapter.py`, `run_task.py`, `tests/test_agent_runtime.py`.
- **Allowlist fechada do `ToolAdapter` (4 capacidades read-only):**
  `context.validate`, `skills.validate`, `deps.validate`, `deps.query` — invocadas via importação isolada (`importlib.util.spec_from_file_location`, namespace privado `_inf_rt_tool_*`, restauração de `sys.modules["common"]` em `finally:`, zero `sys.path`, zero `shell=True`).
- **Adapters de fronteira:** `NoOpHandoffAdapter` (`dispatched: false`, `handoff_status: "not_dispatched"`, `authorization_granted: false`) e `SimulatedExecutorAdapter` (`execution_kind: "simulated"`, `is_synthetic: true`, `0` chamadas reais).
- **CLI (`run_task.py`):** `validate-contract`, `verify-plan-hash`, `demo-state-machine`, `plan`, `coordinate` (bloqueado enquanto `runtime_enabled: false`; `--simulate` estritamente sintético) e `pilot` (`--pilot-id` fechado para 3 cenários fixos).

---

## 3. Resultados de Validação (Pré-release e Pós-release)

Todas as execuções utilizaram `.\.venv\Scripts\python.exe -B`, offline e sem alteração de código:

| Verificação | Pré-release (`0.4.0`) | Pós-release (`0.5.0`) | Exit | Observações / Skips |
|---|---|---|---|---|
| **Agent Runtime `unittest`** | `35` (`34 OK`, `1 skip`) | `35` (`34 OK`, `1 skip`) | `0 / 0` | Skip esperado: symlink/junction real por privilégio Windows (guarda mock `OK`) |
| **Context Validator `unittest`** | `17/17 OK` | `17/17 OK` | `0 / 0` | Sem regressão |
| **Skill Validator `unittest`** | `19/19 OK` | `19/19 OK` | `0 / 0` | Sem regressão |
| **Dependency Intelligence `unittest`** | `15/15 OK` | `15/15 OK` | `0 / 0` | Sem regressão |
| **Total `unittest`** | **`86` (`85 OK`, `1 skip`, `0` falhas)** | **`86` (`85 OK`, `1 skip`, `0` falhas)** | `0 / 0` | Zero regressões |
| **`Context Validator`** | `9/9 PASSED` (`0` erros/avisos) | `9/9 PASSED` (`0` erros/avisos) | `0 / 0` | `9/9` perfis preservados |
| **`Skill Validator`** | `16/16 PASS` (`0` erros/avisos) | `16/16 PASS` (`0` erros/avisos) | `0 / 0` | `16/16` skills intactas (`0` no lockfile) |
| **`Dependency Validator`** | `9/9 PASS` (`0 STALE`, `12 QUALITY`) | `9/9 PASS` (`0 STALE`, `12 QUALITY`) | `0 / 0` | `0 STALE` após atualização restrita de `graph.json` |

---

## 4. Evidência Final dos Três Pilotos Supervisionados

Evidência histórica (Prompt 35, incluindo registro da primeira tentativa falha `TOOL_IMPORT_FAILED` do Piloto 2 e rerun aprovado) e revalidação final sobre o estado `v0.5.0 / released` (`--fixed-clock 2026-12-18T13:30:00Z`) constam em [`supervised-runtime-pilot.md`](supervised-runtime-pilot.md):

| Piloto | Decisão / Estado Final | Novo `plan_hash` (`v0.5.0`) | Chamadas Reais | Classificação |
|---|---|---|---|---|
| `pilot_01_gal_common` | `authorized_supervised_pilot` / `completed` (`read_only_completed`) | `061ea159e0c557d804063eaa4f001137e51e7a9abb1dcea29d165f777f8de3d8` | `2` (`deps.validate: 1`, `deps.query: 1`; `3` consumidores únicos, `6` relações, `1` indireto) | **PASS** (determinístico Run 1 == Run 2) |
| `pilot_02_gal_mobile` | `authorized_supervised_pilot` / `completed` (`read_only_completed`) | `1a84862a81dbaa4f38f3ec071d7faef9a8352c3f8d9bda62557fa6c4638cf5f1` | `1` (`context.validate: 1`; `0` deps, zero leitura de `graph.json`) | **PASS** |
| `pilot_03_controlled_write` | `blocked_capability` / `blocked` (`blocked_by_capability`) | `007dd3ac025ab84313f669f77ac8da3afed5a329fa4d95486a3135bd9f2b87d9` | `0` | **PASS (BLOCKED esperado)** |

---

## 5. Determinismo e Atualização Restrita de Freshness (`graph.json`)

- **Determinismo:** `plan` (pré-release) e `pilot_01_gal_common` (pós-release) executados duas vezes consecutivas com relógio fixo produziram saída JSON byte a byte idêntica (`True`).
- **Transição de versão em `workspace.yaml`:** a atualização autorizada `0.4.0 → 0.5.0` alterou o SHA-256 de `workspace.yaml` (`e4eeed63...` → `e46edda2...`), gerando exclusivamente `1` aviso `[STALE]` em `graph.json` (`source_hashes[workspace.yaml]`).
- **Atualização condicional restrita (Seção 8):** `graph_builder.build_dependency_graph` foi executado sobre os `9` inventários existentes (`g1 == g2`, determinístico), comprovando diff exclusivo em `source_hashes[workspace.yaml]` (zero alteração em nós, arestas, anomalias, limitações ou cobertura) e gravando apenas `.harness/dependencies/graph.json` (`3679065afb3d84efa75e77ec87a717bf0dfc2bb1d4a92b04cebfa948532bae89`). Os `9/9` arquivos em `.harness/dependencies/projects/*.json` permaneceram idênticos byte a byte, resultando em `0 [STALE]` na validação final.

---

## 6. Limitações Explícitas Mantidas na `v0.5.0`

1. **`runtime_enabled: false` e `executor_enabled: false`:** execução operacional genérica (`coordinate` real) desabilitada na `v0.5.0`.
2. **Sem canal autenticado de aprovação humana:** aprovações autodeclaradas são rejeitadas; aprovações sintéticas restringem-se a testes isolados.
3. **Sem sandbox de SO nem timeout de SO:** importação direta em processo (`timeout_enforced: false`), execução sequencial sem concorrência ou retry automático.
4. **Symlink/junction real no Windows:** teste real permanece *skipped* por limitação de privilégio do SO; guarda de reparse point validada via mock.
5. **Taxonomia de `references_skills`:** `registry.yaml` não distingue formalmente dependências obrigatórias de referências documentais (resolvido conservadoramente no coordenador).
6. **Sem execução semântica de `SKILL.md`, LLM ou escrita controlada:** `NoOpHandoffAdapter` não despacha; `controlled_write_execute` e `external_handoff` permanecem bloqueados.

---

## 7. Matriz de Critérios de Aceite (CA-01 a CA-20)

| ID | Classificação | Evidência resumida |
|---|---|---|
| CA-01 | **ATENDIDO** | Baseline central (`main` @ `dec00ccb911c`), tags (`v0.2.0`, `v0.4.0`), 9 projetos e 2 deleções Postman preservados. |
| CA-02 | **ATENDIDO** | Entregas P32–P35 reconciliadas diretamente sobre os arquivos reais, sem funcionalidade fictícia. |
| CA-03 | **ATENDIDO** | 6 schemas Draft 2020-12 válidos offline; plano imutável (`authorized_capabilities == []`) e hash canônico verificados. |
| CA-04 | **ATENDIDO** | Resolução progressiva, elegibilidade cumulativa e máquina de estados fechada validadas. |
| CA-05 | **ATENDIDO** | Allowlist fechada de 4 ferramentas, argumentos tipados e `verify_pre_call_integrity` comprovados. |
| CA-06 | **ATENDIDO** | `runtime_enabled: false` preservado; `coordinate` bloqueado (`exit 1`, `0` chamadas); `pilot` restrito a 3 IDs fixos. |
| CA-07 | **ATENDIDO** | `SimulatedExecutorAdapter` (`0` chamadas reais) e `NoOpHandoffAdapter` (`not_dispatched`) validados. |
| CA-08 | **ATENDIDO** | Seletividade, `FAIL`/`STALE` (exit 0), `QUALITY` e fallback declarativo sem regeneração validados. |
| CA-09 | **ATENDIDO** | 4 suítes `unittest` executadas pré e pós (`86` testes, `85 OK`, `1 skip`, `0` falhas). |
| CA-10 | **ATENDIDO** | 3 validadores aprovados pré e pós; `0 [STALE]` final e `12 [QUALITY]` preexistentes reportados. |
| CA-11 | **ATENDIDO** | `pilot_01_gal_common` revalidado no estado final (`exit 0`, `2` chamadas reais, `3` diretos únicos / `6` relações / `1` indireto). |
| CA-12 | **ATENDIDO** | `pilot_02_gal_mobile` revalidado no estado final (`exit 0`, `1` `context.validate`, `0` deps). |
| CA-13 | **ATENDIDO** | `pilot_03_controlled_write` revalidado (`exit 1`, `BLOCKED`, `0` chamadas, zero alterações). |
| CA-14 | **ATENDIDO** | Determinismo byte a byte comprovado (`plan` pré-release e `pilot_01_gal_common` pós-release). |
| CA-15 | **PARCIAL** | Sanitização e segurança comprovadas; ressalva real não bloqueante: teste real de symlink/junction *skipped* por privilégio Windows (guarda mock `OK`). Aceite justificado por limitação conhecida de ambiente com mitigação testada. |
| CA-16 | **ATENDIDO** | `workspace.yaml`, `.harness/config.yaml` (`stage: agent-runtime`, `runtime_enabled: false`) e `registry.yaml` (somente `metadata`) em `0.5.0`/`released`. |
| CA-17 | **ATENDIDO** | Freshness final validada (`0 [STALE]`), 9 inventários byte a byte intactos, `graph.json` atualizado restritivamente. |
| CA-18 | **ATENDIDO** | `README.md`, `CHANGELOG.md`, READMEs do runtime e `RELEASE-ACCEPTANCE.md` atualizados sem afirmar autonomia. |
| CA-19 | **ATENDIDO** | Escopo de escrita respeitado, 9 projetos limpos, 16 skills intactas, zero Git de escrita. |
| CA-20 | **ATENDIDO** | Fronteira `v0.6.0` registrada; release pronta para revisão humana sem `commit`/`tag`/`push`. |

---

## 8. Decisão de Aceite e Próximos Passos (`v0.6.0 — Controlled Execution`)

- **Decisão:** **ACEITA / `released` nos artefatos locais (`v0.5.0`, `runtime_enabled: false`)**, com 19 critérios `ATENDIDO` e 1 critério `PARCIAL` (CA-15, ressalva não bloqueante de privilégio Windows para symlink/junction com guarda mock aprovada). Revisão técnica, `commit`, `tag` (`v0.5.0`) e `push` permanecem sob decisão exclusiva do coordenador humano.
- **Temas propostos para avaliação futura na `v0.6.0 — Controlled Execution` (não iniciada):**
  1. Modelo granular de capacidades e políticas de escrita controlada.
  2. Canal autenticado de aprovação humana vinculado a escopo e `plan_hash`.
  3. Execução controlada de escrita e comandos de build/teste com isolamento, timeout de SO, rollback e observabilidade mínima.
  4. Estratégia de migração de pilotos e flags preservando o modo `read-only` como padrão seguro.
