# INF Harness — Agent Runtime Contracts (`.harness/runtime/`)

> **Escopo:** Contratos do Agent Runtime (`v0.5.0` — Prompts 33 e 34, Alternativa B: runtime determinístico offline em Python 3.12).  
> **Estado operacional:** `runtime_enabled: false` (preservado em `.harness/config.yaml`) e `executor_enabled: false`. Estes contratos suportam validação, planejamento determinístico offline e avaliação local do Authorization Gate; **não habilitam execução operacional de ferramentas, skills ou escrita controlada.**

## 1. Contratos JSON Schema (Draft 2020-12)

Todos os schemas utilizam `schema_version: 1`, enums fechados, `additionalProperties: false` em todos os objetos estruturados (inclusive aninhados) e resolução estritamente offline via `referencing.Registry` (sem acesso HTTP).

| Contrato | Arquivo | Finalidade |
|---|---|---|
| `TaskRequest` | [`schemas/task-request.schema.json`](schemas/task-request.schema.json) | Representa a solicitação de tarefa (`task_id`, `project_id`, `objective`, `requested_mode`, restrições e `candidate_skills`). Proíbe comandos, credenciais, código ou aprovação embutida. |
| `TaskContext` | [`schemas/task-context.schema.json`](schemas/task-context.schema.json) | Representa o contexto selecionado por referências relativas seguras (`context_references` com camada, status e SHA-256), os 4 estados de qualidade (`context_quality_states`) e `dependency_check_status` (`not_required` \| `required_pending`). |
| `TaskPlan` | [`schemas/task-plan.schema.json`](schemas/task-plan.schema.json) | Plano determinístico **imutável após o cálculo de `plan_hash`**, vinculado a `context_digest`, `context_sources` (SHA-256), `selected_skills`, `eligibility_decisions` tipadas, `required_capabilities`, `authorized_capabilities` (sempre `[]`) e `planned_steps` com pré-condições e argumentos tipados. |
| `AuthorizationDecision` | [`schemas/authorization-decision.schema.json`](schemas/authorization-decision.schema.json) | **Novo no Prompt 34.** Contrato independente emitido pelo Authorization Gate local (`decision`, `allowed_mode`, `executor_enabled: false`, `scope`, `required_capabilities`, `prospective_capabilities`, `authorized_capabilities`, `reason_codes`, `approval_status`, `source_digests`, `pending_actions`), sem mutar `TaskPlan` e sem duplicar `approval_decision`. |
| `TaskState` | [`schemas/task-state.schema.json`](schemas/task-state.schema.json) | Contrato independente para o estado atual, `plan_hash`, histórico encadeado de transições UTC, motivos de bloqueio codificados e `approval_decision`. |
| `TaskResult` | [`schemas/task-result.schema.json`](schemas/task-result.schema.json) | Resultado final sanitizado (`final_state`, `execution_kind`, `outcome`), evidências mínimas tipadas, avisos/erros codificados e `pending_actions`. |

## 2. Separação entre Validação Estrutural, Semântica e Autorização

- **Validação estrutural (JSON Schema):** verifica tipos, campos obrigatórios, limites proporcionais, padrões de identificadores e enums fechados. Caminhos de campo (`field_path`) em diagnósticos de erro emitem apenas índices numéricos e nomes de propriedades confiáveis do schema, redigindo chaves controladas pelo usuário como `[REDACTED_KEY]`.
- **Validação semântica e cruzada (`contracts.py`):** verifica caminhos relativos seguros, recálculo de `plan_hash` (SHA-256 canônico), vínculo `Request ↔ Context ↔ Plan ↔ State ↔ Decision` (incluindo `task_id`, `project_id`, `requested_mode`, `constraints`, `context_digest`, `plan_hash` e capacidades), imutabilidade de `TaskPlan` (`authorized_capabilities == []`) e matriz de consistência de `TaskResult`.
- **Authorization Gate (`coordinator.py`):** avalia fontes confiáveis (`.harness/config.yaml`), reconcilia digests de fontes em disco (*drift detection*), aplica allowlist fechada de capacidades e emite `AuthorizationDecision` separada. Um `plan_hash` válido comprova apenas integridade local dos bytes do plano, nunca autenticidade ou autorização humana.

## 3. Matriz Modo / Decisão / Estado (Prompts 34–35)

| `requested_mode` / Contexto | `AuthorizationDecision.decision` | `authorized_capabilities` | `TaskState.current_state` | `TaskResult` |
|---|---|---|---|---|
| `plan_only` (`plan`) | `authorized_plan_only` | `["plan_only"]` | `completed` | `completed` / `plan_only` / `plan_ready` |
| `read_only` (`plan`) | `planned_pending_execution` | `[]` | `planned` | `null` (envelope de planejamento) |
| `read_only` (`coordinate` real com `runtime_enabled: false`) | `denied` (`RUNTIME_DISABLED_IN_CONFIG`) | `[]` | `blocked` | `blocked` / `blocked` / `blocked_by_policy` (`0` chamadas reais) |
| `read_only` (`coordinate --simulate`) | `authorized_simulated` | `["simulate_execution"]` | `completed` | `completed` / `simulated` / `simulation_completed` (`0` chamadas reais) |
| `read_only` (`pilot` fixo autorizado) | `authorized_supervised_pilot` (`pilot_id` vinculado) | Subconjunto exato em `OPERATIONAL_TOOL_CAPABILITIES` | `completed` | `completed` / `deterministic_read_only` / `read_only_completed` ou `read_only_fallback_completed` |
| `controlled_write` (qualquer fluxo) | `blocked_capability` | `[]` | `blocked` | `blocked` / `blocked` / `blocked_by_capability` (`0` chamadas reais) |

## 4. Limites desta Etapa (Prompt 35 → Prompt 36 / v0.6.0)

- **Implementado no Prompt 35:** `tool_adapter.py` (allowlist fechada de 4 ferramentas read-only com importação isolada), `NoOpHandoffAdapter`, `SimulatedExecutorAdapter`, revalidação de integridade/drift antes de cada chamada, fallback declarativo de Dependency Intelligence, subcomandos `coordinate` (respeitando `runtime_enabled: false`) e `pilot` (3 cenários fixos).
- **Reservado para Prompt 36 / v0.6.0:** `RELEASE-ACCEPTANCE.md`, canal autenticado de aprovação humana, decisão formal sobre `runtime_enabled` e Controlled Execution (`controlled_write_execute` / integração externa real).
