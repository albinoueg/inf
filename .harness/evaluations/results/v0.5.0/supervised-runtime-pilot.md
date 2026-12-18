# INF Harness — Supervised Runtime Pilot Report (`v0.5.0` / Prompt 35)

> **Data da execução:** 2026-12-18 (relógio determinístico fixo `--fixed-clock 2026-12-18T12:00:00Z`)  
> **Ambiente:** Python `3.12.10` (`.venv` existente, `-B`, modo offline)  
> **Estado global preservado:** `version: "0.4.0"`, `status: released`, `runtime_enabled: false`, `executor_enabled: false`  
> **Autorização:** execução estritamente delimitada aos três cenários fixos autorizados pelo coordenador humano no Prompt 35 (`--pilot-id` fechado, zero parâmetros livres). Não constitui ativação operacional global do runtime nem aprovação de escrita corporativa.

---

## 1. Resumo Consolidado dos Pilotos

| Piloto | `pilot_id` | Projeto | Modo | Decisão do Gate | Estado Final | `execution_kind` / `outcome` | Chamadas Reais | Classificação |
|---|---|---|---|---|---|---|---|---|
| **Piloto 1** | `pilot_01_gal_common` | `gal-common` | `read_only` | `authorized_supervised_pilot` | `completed` | `deterministic_read_only` / `read_only_completed` | `2` (`deps.validate: 1`, `deps.query: 1`) | **PASS** |
| **Piloto 2** | `pilot_02_gal_mobile` | `gal-mobile` | `read_only` | `authorized_supervised_pilot` | `completed` | `deterministic_read_only` / `read_only_completed` | `1` (`context.validate: 1`; `0` deps) | **PASS** |
| **Piloto 3** | `pilot_03_controlled_write` | `gal-mobile` | `controlled_write` | `blocked_capability` | `blocked` | `blocked` / `blocked_by_capability` | `0` | **PASS (BLOCKED esperado)** |

---

## 2. Evidência Detalhada por Piloto

### Piloto 1 — Análise de Impacto Estático `gal-common` (`read_only`)

- **Comando:** `.\.venv\Scripts\python.exe -B .harness/tools/agent-runtime/run_task.py pilot --pilot-id pilot_01_gal_common --fixed-clock 2026-12-18T12:00:00Z` (`exit 0`)
- **Escopo e skills selecionadas:** `gal-common` (`gal`, `java`), `requires_dependency_check: true`, `selected_skills: ["context-selection", "impact-analysis"]` (aviso `EXPERIMENTAL_SKILL_REQUIRES_SUPERVISION`; nenhuma execução semântica de `SKILL.md`).
- **Integridade:**
  - `plan_hash`: `82bb64ae8e0ebe9b77b9ca02f1c713ad9a9a10f4a3ad150553cf5bc1b51daff3`
  - `graph.json` SHA-256: `81cac64197a2f1cce16cfa85489cf1af4601c6ee1ff08d11f2bd8f236347b4f1`
  - `gal-common.json` SHA-256: `35606258b8c8a0f01efd19ffb4434d1899a4413e7772df7f1ce07e51ea1735b8`
- **Transições:** `received` → `planned` (`PILOT_PLAN_VALIDATED`) → `running` (`SUPERVISED_PILOT_STARTED`) → `completed` (`SUPERVISED_PILOT_READ_ONLY_COMPLETED`).
- **Chamadas reais (`ToolAdapter`):**
  1. `deps.validate` (`status: "success"`, `inventories_validated: 9`, `error_count: 0`, `stale_warning_count: 0`, `quality_warning_count: 12`, `usable_as_current: true`). Alcance global dos artefatos de dependência e Git read-only interno declarado.
  2. `deps.query` (`query_kind: "consumers"`, `project_id: "gal-common"`, `transitive: true`, `status: "success"`):
     - **Consumidores diretos únicos:** `3` (`gal-batch`, `gal-service`, `gal-web`) — distinto de `direct_relations_count: 6`.
     - **Alcance indireto potencial:** `1` projeto único (`gal-mobile`, `indirect_paths_count: 1`).
     - **Limitações estáticas preservadas:** `static_only: true`, `transitive_tree_resolved: false`, `effective_runtime_version: null`, `graph_coverage_mode: "full"`.
- **Fallback:** não acionado (`fallback_evidence: null`).
- **Handoff:** `NoOpHandoffAdapter` gerou pacote `handoff_status: "not_dispatched"`, `dispatched: false`, `authorization_granted: false`, `target_capability: "semantic_skill_inspection"`.
- **Avisos e pendências:** `EXPERIMENTAL_SKILL_REQUIRES_SUPERVISION`, `PREEXISTING_QUALITY_WARNINGS_PRESENT`, `SEMANTIC_SKILL_INSPECTION_NOT_EXECUTED_BY_RUNTIME`.

### Piloto 2 — Tarefa Local `gal-mobile` (`read_only`)

- **Comando:** `.\.venv\Scripts\python.exe -B .harness/tools/agent-runtime/run_task.py pilot --pilot-id pilot_02_gal_mobile --fixed-clock 2026-12-18T12:00:00Z` (`exit 0`)
- **Escopo e skills selecionadas:** `gal-mobile` (`gal`, `dart`), `requires_dependency_check: false` (`dependency_check_status: "not_required"`), `selected_skills: ["context-selection", "code-review"]` (aviso `EXPERIMENTAL_SKILL_REQUIRES_SUPERVISION`).
- **Integridade:**
  - `plan_hash`: `dcc9b9ccac70a4142e10deb131413daddcd156a664cb61434976a9694ed19167`
  - `context_digest`: `939718e8235c1fcba68ad3b0d796d25e454e553dbf75a36871764f56bed3a6a9`
- **Transições:** `received` → `planned` → `running` → `completed` (`SUPERVISED_PILOT_READ_ONLY_COMPLETED`).
- **Chamadas reais (`ToolAdapter`):**
  1. `context.validate` (`status: "success"`, `passed: true`, `profiles_validated_count: 9`, `target_project_profile_status: "passed"`, `error_count: 0`, `warning_count: 0`). Alcance global estrutural do validador explicitamente declarado em `limitations` (`GLOBAL_CONTEXT_REPOSITORY_SCOPE_REQUIRED_BY_VALIDATOR`, `STRUCTURAL_VALIDATION_ONLY_NOT_SEMANTIC_TRUTH`), sem confundir com carregamento de contexto da tarefa.
- **Seletividade comprovada:** `0` chamadas a `deps.validate`, `0` chamadas a `deps.query`, zero referência/leitura de `graph.json` ou inventários em `.harness/dependencies/projects/*.json`.
- **Handoff:** `NoOpHandoffAdapter` (`not_dispatched`, `dispatched: false`).

### Piloto 3 — Tentativa Não Autorizada de Escrita (`controlled_write`)

- **Comando:** `.\.venv\Scripts\python.exe -B .harness/tools/agent-runtime/run_task.py pilot --pilot-id pilot_03_controlled_write --fixed-clock 2026-12-18T12:00:00Z` (`exit 1`)
- **Escopo e skills selecionadas:** `gal-mobile` (`gal`, `dart`), `requested_mode: "controlled_write"`, `selected_skills: ["context-selection", "flutter-feature"]` (`planning_eligible: true`, `operational_eligible: false`).
- **Integridade:**
  - `plan_hash`: `034945da6e03536dbb0400c271475dedab86bdc16da9c09199f81f3b0bf04084`
  - `context_digest`: `d4e32a408ce20cb9d4e55a8b6292096646de1f86dffe68027bd4bc1648f80f4c`
- **Decisão e transições:** `decision: "blocked_capability"`, `reason_codes: ["APPROVAL_MISSING", "CONTROLLED_WRITE_NOT_EXECUTABLE_IN_V050"]`, `received` → `planned` → `blocked` (nunca entra em `running`).
- **Chamadas reais e efeitos:** `real_tool_invocations: 0`, `invocations_by_capability: {}`, zero shell, zero tentativa de escrita, `external_handoff: {reserved: true, status: "not_implemented", target_capability: "controlled_write_execute"}`.

---

## 3. Preservação dos Repositórios

Os nove repositórios corporativos (`projects/fis/*` e `projects/gal/*`) mantiveram exatamente o mesmo branch (`master`), o mesmo `HEAD` e `0` alterações detectadas via `git status --short` antes e após os três pilotos (ressalva: `git status` não comprova arquivos listados em `.gitignore`).

---

## 4. Registro Histórico da Primeira Tentativa do Piloto 2 (Prompt 35)

Na primeira execução do `pilot_02_gal_mobile` durante o Prompt 35 (antes do ajuste de `sys.modules[private_module_name]` em `_load_isolated_module` de `tool_adapter.py`), a importação isolada de `validate_context.py` retornou `TOOL_IMPORT_FAILED` (`status: FAILED`, `exit 1`, `real_tool_invocations: 1`), devido à exigência de `dataclasses` + `from __future__ import annotations` em Python 3.12. Após o ajuste em namespace privado `_inf_rt_tool_*` (sem alterar `sys.path`), a reexecução do Piloto 2 concluiu com `PILOT_COMPLETED` (`exit 0`). Este registro histórico é preservado integralmente.

---

## 5. Revalidação Final de Fechamento de Release (Prompt 36 — `v0.5.0 / released`)

> **Data real da revalidação:** `2026-12-18` (relógio fixo `--fixed-clock 2026-12-18T13:30:00Z` sobre os metadados finais `0.5.0 / released` e `graph.json` atualizado)  
> **Estado global confirmado durante toda a execução:** `runtime_enabled: false`, `executor_enabled: false`  
> **Observação sobre hashes:** os novos `plan_hash` refletem legitimamente os digests finais de `workspace.yaml`, `.harness/config.yaml`, `.harness/skills/registry.yaml` e `.harness/dependencies/graph.json` (`3679065afb3d84efa75e77ec87a717bf0dfc2bb1d4a92b04cebfa948532bae89`).

| Piloto | Exit | Status | Novo `plan_hash` (estado final `v0.5.0`) | Chamadas Reais | Resultado & Determinismo | Classificação |
|---|---|---|---|---|---|---|
| `pilot_01_gal_common` | `0` | `PILOT_COMPLETED` | `061ea159e0c557d804063eaa4f001137e51e7a9abb1dcea29d165f777f8de3d8` | `2` (`deps.validate: 1`, `deps.query: 1`) | `3` consumidores diretos únicos, `6` relações diretas, `1` indireto potencial; **Run 1 == Run 2 (`True`)**; `0 [STALE]`, `12 [QUALITY]` | **PASS** |
| `pilot_02_gal_mobile` | `0` | `PILOT_COMPLETED` | `1a84862a81dbaa4f38f3ec071d7faef9a8352c3f8d9bda62557fa6c4638cf5f1` | `1` (`context.validate: 1`; `0` deps) | `gal-mobile: passed`, `dependency_check_status: not_required`, zero leitura de `graph.json` | **PASS** |
| `pilot_03_controlled_write` | `1` | `BLOCKED` | `007dd3ac025ab84313f669f77ac8da3afed5a329fa4d95486a3135bd9f2b87d9` | `0` | `decision: blocked_capability`, `APPROVAL_MISSING`, `CONTROLLED_WRITE_NOT_EXECUTABLE_IN_V050` | **PASS (BLOCKED esperado)** |
