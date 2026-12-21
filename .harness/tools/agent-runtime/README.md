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

## 6. Controlled Execution (`v0.6.0` — Alternativa A, Escopo Sintético)

Mantendo **`runtime_enabled: false`**, **`executor_enabled: false`**, **`operational_execution_enabled: false`** e **`default_mode: read-only`**, a `v0.6.0` adicionou quatro módulos estritamente confinados a fixtures sintéticos descartáveis (nenhum acesso a repositórios corporativos):

- [`execution_policy.py`](execution_policy.py) (P38) — política default-deny (`.harness/policies/controlled-execution-policy.yaml`), plano canônico imutável, elegibilidade, sessão de aprovação sintética de uso único e bloqueio de `command.execute`.
- [`fixture_executor.py`](fixture_executor.py) (P39) — `FixtureConfinementGuard` (identidade física, ancestrais, anti-symlink/junction/hard-link), `FixtureTestSession`, `FixtureWriteAdapter` e núcleo físico `_execute_physical_replace_core` (staging exclusivo no mesmo diretório → `1` `os.replace` → pós-verificação independente).
- [`fixture_test_runner.py`](fixture_test_runner.py) (P40) — runner de laboratório Windows (`fixture.test.run`) com Job Object privado (`KILL_ON_JOB_CLOSE`, `ACTIVE_PROCESS=6`, criação suspensa, cap combinado de saída e prazo monotônico); **não** integrado à rota do piloto P41 e **não** habilitado operacionalmente.
- [`supervised_fixture_pilot.py`](supervised_fixture_pilot.py) (P41-A / P41.1) — piloto supervisionado local por console interativo (`fixture_01_controlled_replace`, `fixture.file.replace`, `synthetic_fixture_only`, `p41_supervised_fixture_pilot_only`) com verificação TTY pré-setup, preview em português, desafio efêmero com TTL `180s` (UTC + relógio monotônico), consumo único sob lock, pós-verificação negativa read-only independente (`verification_status: unchanged_verified`) antes do descarte e tratamento fail-closed de drift/erro/cleanup.

### Rota CLI fechada do piloto supervisionado (opt-in local por ação)

```powershell
.\.venv\Scripts\python.exe -B .harness\tools\agent-runtime\run_task.py fixture-pilot --pilot-id fixture_01_controlled_replace
```

- **Interpretação de resultados:** `completed` / `fixture_write_verified` (`exit 0`, `dispatch_count: 1`, `verification_status: passed`) indica substituição verificada e fixture descartado; `blocked` (`exit 1`, `dispatch_count: 0`) indica bloqueio sem escrita pelo adaptador (`verification_status: unchanged_verified` pós-setup ou `not_run` pré-setup); `failed` (`exit 1`) indica falha de staging, drift, erro de verificação ou limpeza não verificada (`manual_inspection_required`).
- **Riscos residuais e limites:** `operational_authorized: false`, `human_identity_verified: false` (console local sem autenticação criptográfica externa), `filesystem_sandbox_verified: false`, `network_isolation_verified: false`, `full_host_isolation_verified: false` e janela residual de TOCTOU do SO.

## 7. Testes (`unittest`) e Relatórios Formais

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s .harness\tools\agent-runtime\tests -p test_agent_runtime.py -v
.\.venv\Scripts\python.exe -B -m unittest discover -s .harness\tools\agent-runtime\tests -p test_controlled_execution_policy.py -v
.\.venv\Scripts\python.exe -B -m unittest discover -s .harness\tools\agent-runtime\tests -p test_fixture_executor.py -v
.\.venv\Scripts\python.exe -B -m unittest discover -s .harness\tools\agent-runtime\tests -p test_fixture_test_runner.py -v
.\.venv\Scripts\python.exe -B -m unittest discover -s .harness\tools\agent-runtime\tests -p test_supervised_fixture_pilot.py -v
```

- Relatórios consolidados da `v0.6.0`: `.harness/evaluations/results/v0.6.0/supervised-controlled-execution-pilot.md` e `.harness/evaluations/results/v0.6.0/RELEASE-ACCEPTANCE.md`.
