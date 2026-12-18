# INF Harness — Agent Runtime (`.harness/tools/agent-runtime/`)

> **Escopo:** Fundação, Coordenação Determinística Offline e Tool Adapter Read-Only em Python 3.12 (`v0.5.0` — Prompts 33, 34 e 35, Alternativa B).  
> **Estado operacional:** `runtime_enabled: false` (preservado em `.harness/config.yaml`) e `executor_enabled: false`. O caminho operacional genérico `coordinate` permanece bloqueado enquanto `runtime_enabled: false`; a execução read-only real está restrita aos três cenários fixos supervisionados do subcomando `pilot` autorizados no Prompt 35.

## 1. Módulos

- [`contracts.py`](contracts.py) — parsing estrito JSON/YAML, validação offline Draft 2020-12 (`referencing.Registry`, *fail-closed*), sanitização *redact-by-default* (inclusive `field_path`), confinamento anti-symlink/junction, SHA-256 canônico e validação cruzada dos 6 contratos.
- [`state_machine.py`](state_machine.py) — máquina de estados com tabela fechada (`received`, `planned`, `awaiting_approval`, `running`, `completed`, `blocked`, `failed`), estados terminais imutáveis e bloqueio explícito de `controlled_write` e capacidades não implementadas.
- [`tool_adapter.py`](tool_adapter.py) — **novo no Prompt 35.** Allowlist estática fechada de 4 ferramentas determinísticas read-only (`context.validate`, `skills.validate`, `deps.validate`, `deps.query`), importação direta isolada via `importlib.util.spec_from_file_location` (sem poluir `sys.path` nem colidir `common.py`, sem `shell=True`, sem retry automático, `timeout_enforced: false` declarado explicitamente), gate de autorização no ponto de despacho, normalização sanitizada de resultados, `NoOpHandoffAdapter` e `SimulatedExecutorAdapter`.
- [`coordinator.py`](coordinator.py) — snapshot consistente em memória, resolução canônica (`workspace.yaml`, `config.yaml`, `index.yaml`, `PROFILE.yaml`, `registry.yaml`), seleção progressiva, elegibilidade/composição de skills, `TaskPlan` imutável, Authorization Gate, revalidação de integridade/drift antes de cada chamada, fallback declarativo de Dependency Intelligence (`USAGE-CONTRACT.md`) e os 3 pilotos supervisionados fixos (`FIXED_SUPERVISED_PILOTS`).
- [`run_task.py`](run_task.py) — CLI offline com `validate-contract`, `verify-plan-hash`, `demo-state-machine`, `plan`, `coordinate` (bloqueado com `runtime_enabled: false`; aceita `--simulate` exclusivamente sintético) e `pilot` (`--pilot-id` fechado, zero parâmetros livres).
- [`tests/test_agent_runtime.py`](tests/test_agent_runtime.py) — suíte `unittest` com fixtures sintéticas em memória e `tempfile.TemporaryDirectory`.

## 2. Catálogo Fechado de Ferramentas (`ToolAdapter`)

| Capability ID | Ferramenta canônica | Alcance de leitura | Argumentos permitidos | Efeitos colaterais |
|---|---|---|---|---|
| `context.validate` | `.harness/tools/context-validator/validate_context.py` (`validate_workspace`) | Global do Context Repository (declarado explicitamente) | `project_id` opcional (escopo de resumo) | Nenhum (offline read-only) |
| `skills.validate` | `.harness/tools/skill-validator/validate_skills.py` (`validate_skills_workspace`) | Global do Skill Registry e diretórios de skills | Nenhum | Nenhum (offline read-only) |
| `deps.validate` | `.harness/tools/dependency-intelligence/validate_dependencies.py` (`validate_all`) | Global de `.harness/dependencies/` + Git read-only interno (`rev-parse`/`status`) | `project_id` opcional (escopo/digest) | Nenhum (offline read-only; nunca regenera) |
| `deps.query` | `.harness/tools/dependency-intelligence/query_dependencies.py` (`query_deps`, `query_consumers`, `query_anomalies`, `query_summary`) | `graph.json` e inventário do projeto alvo | `query_kind` (`deps`\|`consumers`\|`anomalies`\|`summary`), `project_id`, `transitive` (somente para `deps`/`consumers`) | Nenhum (offline read-only) |

Identificadores declarativos (`plan_only`, `read_context`, `read_dependencies`, `propose_controlled_write`) e capacidades não implementadas (`controlled_write_execute`, `external_handoff`) **não** fazem parte da allowlist operacional do `ToolAdapter`.

## 3. Dependency Intelligence, Fallback e Handoff

- **Seletividade:** tarefas locais nunca invocam `deps.validate`/`deps.query` nem leem `graph.json`.
- **Gate antes de consulta:** `deps.validate` é obrigatório antes de `deps.query`, interpretando o relatório completo (não apenas `exit code`). `FAIL`, `[STALE]` (mesmo com `status: PASS`), atualidade indeterminada ou indisponibilidade acionam **fallback declarativo** sobre `workspace.yaml` e Context Repository (`outcome: "read_only_fallback_completed"`), sem consultar inventários obsoletos e sem regeneração automática. Avisos `[QUALITY]` preexistentes são preservados em `warning_codes` e `limitations`.
- **Drift entre gate e query:** os digests SHA-256 de `graph.json` e `projects/{project_id}.json` são verificados novamente antes de `deps.query`; qualquer alteração bloqueia a consulta (`DEPENDENCY_ARTIFACT_DRIFT_DETECTED`).
- **`NoOpHandoffAdapter`:** produz pacote sanitizado `handoff_status: "not_dispatched"` sem invocar LLM, executar `SKILL.md` ou conceder autorização externa.
- **`SimulatedExecutorAdapter`:** opera apenas sobre fixtures sintéticas em memória (`execution_kind: "simulated"`, `is_synthetic: true`, `real_tool_invocations: 0`).

## 4. Comandos da CLI (`run_task.py`)

Executar sempre com `-B` usando a `.venv` existente (Python 3.12):

```powershell
# Planejamento offline via stdin (P34)
'{"schema_version":1,"task_id":"task-plan-01","project_id":"fis","objective":"Plan check","requested_mode":"plan_only","candidate_skills":["context-selection"],"constraints":["offline-only"],"requires_dependency_check":false}' | .\.venv\Scripts\python.exe -B .harness/tools/agent-runtime/run_task.py plan --stdin --fixed-clock 2026-01-01T00:00:00Z

# Coordenação genérica: bloqueada enquanto runtime_enabled=false (exit 1, 0 chamadas reais)
'{"schema_version":1,"task_id":"task-coord-01","project_id":"fis","objective":"Blocked real run","requested_mode":"read_only","candidate_skills":["context-selection"],"constraints":["offline-only"],"requires_dependency_check":false}' | .\.venv\Scripts\python.exe -B .harness/tools/agent-runtime/run_task.py coordinate --stdin --fixed-clock 2026-01-01T00:00:00Z

# Coordenação em modo exclusivamente sintético (exit 0, is_synthetic=true, 0 chamadas reais)
'{"schema_version":1,"task_id":"task-sim-01","project_id":"fis","objective":"Synthetic run","requested_mode":"read_only","candidate_skills":["context-selection"],"constraints":["offline-only"],"requires_dependency_check":false}' | .\.venv\Scripts\python.exe -B .harness/tools/agent-runtime/run_task.py coordinate --stdin --simulate --fixed-clock 2026-01-01T00:00:00Z

# Pilotos supervisionados fixos autorizados no Prompt 35 (IDs fechados, zero parâmetros livres)
.\.venv\Scripts\python.exe -B .harness/tools/agent-runtime/run_task.py pilot --pilot-id pilot_01_gal_common --fixed-clock 2026-12-18T12:00:00Z
.\.venv\Scripts\python.exe -B .harness/tools/agent-runtime/run_task.py pilot --pilot-id pilot_02_gal_mobile --fixed-clock 2026-12-18T12:00:00Z
.\.venv\Scripts\python.exe -B .harness/tools/agent-runtime/run_task.py pilot --pilot-id pilot_03_controlled_write --fixed-clock 2026-12-18T12:00:00Z
```

## 5. Códigos de Saída

| Código | Significado |
|---|---|
| `0` | Operação concluída (`VALID`, `MATCH`, `OK`, `PLANNED_OK`, `SIMULATED_OK`, `PILOT_COMPLETED` ou `PILOT_FALLBACK_COMPLETED`). |
| `1` | Falha de validação, divergência de hash, bloqueio (`BLOCKED`, inclusive `coordinate` com `runtime_enabled: false` e `pilot_03_controlled_write`) ou falha operacional do piloto (`FAILED`). |
| `2` | Erro de entrada ou operacional (JSON malformado, tamanho excedido, caminho inseguro, projeto desconhecido, fonte ausente). |
| `4` | Plano válido com pendência (`PLANNED_PENDING_EXECUTION` em `plan` para `read_only`, ou `AWAITING_APPROVAL`). |

## 6. Testes (`unittest`) e Fronteira com Prompt 36 / v0.6.0

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s .harness/tools/agent-runtime/tests -v
```

- **Fronteira com Prompt 36 / v0.6.0:** liberação/aceite formal de release (`RELEASE-ACCEPTANCE.md`), eventual decisão humana sobre `runtime_enabled`, canal autenticado de aprovação humana e Controlled Execution (`controlled_write`) permanecem fora do escopo do Prompt 35.
