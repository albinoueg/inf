# INF Harness v0.6.0 — Release Acceptance Report (P42)

## 1. Identificação, Parecer e Decisão de Escopo

| Atributo | Valor |
|---|---|
| **Projeto** | INF Harness |
| **Release** | `v0.6.0 — Controlled Execution` |
| **Data / Hora UTC de Validação** | `2026-12-21T15:00:00Z` |
| **Workspace** | `D:\projeto_harness\inf` (branch `main`, `HEAD` `3701f7b8b845ee2d72769464f45d9ddafa41ef8f`, tag local `v0.5.0`) |
| **Executor de Validação e Consolidação** | Antigravity (sob autorização do coordenador Albino e revisão técnica do ChatGPT) |
| **Decisão de Arquitetura** | **Alternativa A** — Controlled Execution experimental/supervisionada em ambiente sintético descartável (*write-only* no piloto P41; runner Windows P40 em laboratório) |
| **Invariantes Operacionais Mantidas** | `runtime_enabled: false`, `default_mode: read-only`, `executor_enabled: false`, `operational_execution_enabled: false` |
| **Parecer Final** | `PASS — INF HARNESS v0.6.0 RELEASE ACCEPTED (CONTROLLED EXECUTION DISABLED FOR OPERATIONAL USE)` |

**Separação de responsabilidades:** Este aceite formal valida o fechamento local dos artefatos da `v0.6.0` com execução operacional desabilitada. **Não** equivale a commit, tag ou push Git (nenhuma operação Git de escrita foi executada), **não** autoriza execução sobre repositórios corporativos e **não** inicia a `v0.7.0`.

---

## 2. Resumo das Entregas (`P37`–`P41-B`) e Fronteiras de Confiança

- **P37 (Discovery & Design):** Definiu modelo de ameaças, Alternativa A e separação estrita entre planejamento, política, autorização, aplicação, verificação e evidência.
- **P38 (Execution Policies & Authorization Foundation):** `4` schemas JSON Schema Draft 2020-12 (`execution-policy`, `fixture-action-plan`, `execution-approval`, `execution-evidence`), política default-deny `.harness/policies/controlled-execution-policy.yaml` (bloqueando `command.execute`), `execution_policy.py` e `16` testes `unittest`. Fronteira: aprovação sintética de uso único em memória (`operational_authorized: false`).
- **P39 (Controlled Change & Workspace Isolation):** `fixture-change-evidence.schema.json`, `fixture_executor.py` (`FixtureConfinementGuard`, `FixtureTestSession`, `FixtureWriteAdapter`, núcleo físico `_execute_physical_replace_core` com staging exclusivo + `os.replace` único + pós-verificação independente) e `14` testes. Fronteira: autorização dupla (P38 + grant P39), confinamento lógico + identidade física, sem sandbox de SO.
- **P40 (Controlled Tool / Test Execution — Laboratório Windows):** `fixture-test-plan.schema.json`, `fixture-test-evidence.schema.json`, `fixture_test_runner.py` (Windows Job Object privado com `KILL_ON_JOB_CLOSE`, `ACTIVE_PROCESS=6`, criação suspensa, `fixture.test.run` fixo, cap combinado de saída e prazo monotônico) e `10` testes (Fase A + Fase B). Fronteira: **estritamente laboratório** (fora do piloto P41, sem `command.execute` genérico, sem isolamento de filesystem/rede/host).
- **P41-A / P41.1 / P41-B (Supervised Controlled Execution Pilot):** `supervised-fixture-pilot-evidence.schema.json` (com `verification_status: unchanged_verified`), `supervised_fixture_pilot.py`, rota CLI fechada `fixture-pilot --pilot-id fixture_01_controlled_replace` em `run_task.py`, `28` testes (`19` P41-A + `9` P41.1 de pós-verificação negativa read-only antes do descarte) e consolidação formal em `.harness/evaluations/results/v0.6.0/supervised-controlled-execution-pilot.md`.
- **Compatibilidade v0.5.0 preservada:** `6` schemas legados (totalizando `14` schemas de runtime + controlled-execution), `4` ferramentas read-only em `ToolAdapter` (`context.validate`, `skills.validate`, `deps.validate`, `deps.query`), `coordinate` bloqueado enquanto `runtime_enabled: false` e `3/3` pilotos read-only legados funcionais.

---

## 3. Baseline, Integridade e Freshness

### 3.1 Tabela dos 40 Hashes SHA-256 (Pré-P42 vs. Pós-P42)

Dos 40 arquivos da baseline P41-B, **34 permaneceram 100% byte a byte idênticos** (todos os módulos `.py`, testes, schemas, política, `AGENTS.md`, `index.yaml`, `skills.lock.yaml` e o relatório P41-B) e apenas **6** paths expressamente previstos na allowlist (§6/§7) foram atualizados:

| # | Caminho relativo | SHA-256 Pré-P42 | SHA-256 Pós-P42 | Classificação |
|---|---|---|---|---|
| 1 | `AGENTS.md` | `6C9B1B810FAFB226B0D8D6946D9BAD43166B324407F32313810D1A4600E63FAB` | Idêntico | Imutável |
| 2 | `workspace.yaml` | `E46EDDA28B8A3D4A42483EA1105198643D5E7015D2356ED6B5D4F1746D2728F9` | `452CAD876419F31D33061536A73D59ED75519F81D4B47A0B947BED36BB144192` | Metadado autorizado (`0.5.0` → `0.6.0`) |
| 3 | `.harness/config.yaml` | `08B0BF03D2427D8C7F69ED55FF7F6FD7A7392C32D4168391085E2C694E34F02B` | `44D6C51AA5014131A9135DDC4401512669ADF1C26FD2D117CBB584B8B1A2561F` | Metadado autorizado (`0.6.0`, `stage: controlled-execution`, flags preservadas) |
| 4 | `.harness/context/index.yaml` | `C34FC522948593336766E6F87D010718FABC735F015BAA3DE9461DA236870D83` | Idêntico | Imutável |
| 5 | `.harness/skills/registry.yaml` | `9D25C1F3DCD9781329047837AE8A218BCB6A501E9D3EB03BCF72B3BA95DFAD8E` | `17229FDBA95DBB910B68FD8D5E7F7189F89B0D135096E746C62034EF88DC6B6E` | Metadado autorizado (`harness_version: "0.6.0"`, 16 skills intactas) |
| 6 | `.harness/vendor/skills.lock.yaml` | `B43B0C57F8228EF7FC50913FFDC899CFD1AE19D96AE34E7E8C2DC6606915F0A9` | Idêntico | Imutável (`skills: []`) |
| 7 | `.harness/dependencies/graph.json` | `3679065AFB3D84EFA75E77EC87A717BF0DFC2BB1D4A92B04CEBFA948532BAE89` | `8B898EDA1E784FAB38F70568D07EB57A9D1E0818513B5492B46FC4B7AC9C8D23` | Derivado condicional (§7 — somente `source_hashes[workspace.yaml]`) |
| 8 | `.harness/runtime/README.md` | `81DC06EF6869C7BA4F4BA125BB24DFD5001689C1F3896118A87D9383BB29C281` | `63C16ABC9276DA73D5CB6CC1A3176250DBAF0A05314EC272BE471BCD0201C4AF` | Documentação autorizada (14 schemas) |
| 9 | `.harness/runtime/schemas/task-request.schema.json` | `C762B67CD4CF1BCD30E5663856FD266B4EC82CCB2D3F881D675C1387AA358C5B` | Idêntico | Imutável |
| 10 | `.harness/runtime/schemas/task-context.schema.json` | `1283B1E2E2CD981136D1BFF083FEFB7BF3778ECB4E3726DAC4164F4C64BBC0AC` | Idêntico | Imutável |
| 11 | `.harness/runtime/schemas/task-plan.schema.json` | `F2D24DE8A82C8BBC263A8D1AAE685B0A3E129B11B3A8769823599184BBFABBDC` | Idêntico | Imutável |
| 12 | `.harness/runtime/schemas/authorization-decision.schema.json` | `A86130FF208C7277A94421EA49F3C748EF21067348AF6000742347ACACA6FBD3` | Idêntico | Imutável |
| 13 | `.harness/runtime/schemas/task-state.schema.json` | `00B12D0187F2D878E11A7E8DDB921E13C9CA8047729A0D6F43566E43D274B03B` | Idêntico | Imutável |
| 14 | `.harness/runtime/schemas/task-result.schema.json` | `62D8821A7B66B730F367DEE0819349986A83B8FF670E25D15B5FC8F411C376AC` | Idêntico | Imutável |
| 15 | `.harness/tools/agent-runtime/README.md` | `067B5F0EC3BFE05B6281334D68485B24A2E3F99E679FD27B7E002B8ED371D0BD` | `F35B988566ED3EBB6DC36C1849D6F295D34599B8B2F055FE79B195AA04AF0480` | Documentação autorizada (módulos v0.6.0 e CLI `fixture-pilot`) |
| 16 | `.harness/tools/agent-runtime/requirements.txt` | `E29743CD21E8838BFFC5775C750177EE830013FE653A6BC6FF6CBA92E5B04F0F` | Idêntico | Imutável |
| 17 | `.harness/tools/agent-runtime/contracts.py` | `2BECB62FE7356E89E0CABD4E249CFE2646E3E385501BA1204E58FD277555823D` | Idêntico | Imutável |
| 18 | `.harness/tools/agent-runtime/state_machine.py` | `21AB2AD56FC80D78D5FD58080ABC8F461303184C36EFFB3FAEF772990C28C866` | Idêntico | Imutável |
| 19 | `.harness/tools/agent-runtime/coordinator.py` | `B264096D52B1386D6ABD6AD55E483E83296BA125279C134108120B0A4E6D2E86` | Idêntico | Imutável |
| 20 | `.harness/tools/agent-runtime/tool_adapter.py` | `3D3A21685C7468941883746FFEB33725B2EE968308F798EE3C6B3B54701AEFE7` | Idêntico | Imutável |
| 21 | `.harness/tools/agent-runtime/run_task.py` | `DEB3B5A6988F916F4345939D329846037CB60BE47B6F25FB95C93B987C53DA2C` | Idêntico | Imutável (edição P41-A preservada) |
| 22 | `.harness/tools/agent-runtime/tests/test_agent_runtime.py` | `6CC179D2B655F5AEB6F76189ADB13AD9287015DBECFCD906AF43EA295DB15A8C` | Idêntico | Imutável |
| 23 | `.harness/runtime/controlled-execution/schemas/fixture-action-plan.schema.json` | `15F53969DE00949D3CDC3932A7E8D2375587FC90520F0B53529DC87362EEC895` | Idêntico | Imutável |
| 24 | `.harness/runtime/controlled-execution/schemas/execution-policy.schema.json` | `8937B5F1E85F9DBF7F4D5E19E6399D9F491069FEC801E0D84A13680AF50D7F2B` | Idêntico | Imutável |
| 25 | `.harness/runtime/controlled-execution/schemas/execution-approval.schema.json` | `488F2BB5202DCED5FC7B16EF4894A98F857B8AE2CAE9CE41F63ED54DEB8A72FB` | Idêntico | Imutável |
| 26 | `.harness/runtime/controlled-execution/schemas/execution-evidence.schema.json` | `B73A07C1DE6CC1D5EF03D35193B1F223B6B942C03EA3223973C9BE85F0376E86` | Idêntico | Imutável |
| 27 | `.harness/policies/controlled-execution-policy.yaml` | `53B0955AB397DDA20E7B497F94AFB0104E30B115E456A68112BCE2FF52B0354B` | Idêntico | Imutável |
| 28 | `.harness/tools/agent-runtime/execution_policy.py` | `B3829BD246B52F9B0FC2C83DE9912F412EE1EB49E5C8D7CFA1EF847CF9CCB022` | Idêntico | Imutável |
| 29 | `.harness/tools/agent-runtime/tests/test_controlled_execution_policy.py` | `8221AEEA1D6C4B38D4C57C616A44CD62205FF50458958E63BBEC7D32702674EC` | Idêntico | Imutável |
| 30 | `.harness/runtime/controlled-execution/schemas/fixture-change-evidence.schema.json` | `94F21FCE9DD913EEF6D90135D5374161E702F0EBF95A8A9506BF324C6D01EFF4` | Idêntico | Imutável |
| 31 | `.harness/tools/agent-runtime/fixture_executor.py` | `0E410ED049B0DA8151908EED1EE1CF436061D2861B4FA6A7879CEC328E128E6B` | Idêntico | Imutável |
| 32 | `.harness/tools/agent-runtime/tests/test_fixture_executor.py` | `C0A1E8A297488413A311258A736655E930B3054A4EC1D7B2DFD727E805844167` | Idêntico | Imutável |
| 33 | `.harness/tools/agent-runtime/fixture_test_runner.py` | `BE7EC5A51C594BAE8D64177DBB9CD0164EE97DD321704489DDC4DC3730944D9E` | Idêntico | Imutável |
| 34 | `.harness/tools/agent-runtime/tests/test_fixture_test_runner.py` | `14695CA46FDA79F1D2A7BE05F16E770A7EC485E5B156DD55D641E55709459F66` | Idêntico | Imutável |
| 35 | `.harness/runtime/controlled-execution/schemas/fixture-test-plan.schema.json` | `A7550735A503BC0E2CA763EF21619535A622EBC6448EF388F908825B72B06A73` | Idêntico | Imutável |
| 36 | `.harness/runtime/controlled-execution/schemas/fixture-test-evidence.schema.json` | `79CB10C78A825D8924E763F321AB624265F577B2B3D469B5D75F5B760170D129` | Idêntico | Imutável |
| 37 | `.harness/runtime/controlled-execution/schemas/supervised-fixture-pilot-evidence.schema.json` | `B16D14E1BBA367EE3D8455808D126E65B026ADE848DE3C3C6F05098547372F6A` | Idêntico | Imutável |
| 38 | `.harness/tools/agent-runtime/supervised_fixture_pilot.py` | `6075C98A844FC05E6C7C373713C9966E32B9A2254B465309D5209476C0A19A41` | Idêntico | Imutável |
| 39 | `.harness/tools/agent-runtime/tests/test_supervised_fixture_pilot.py` | `BE47F65924C2CEC7F43230AE33FCE774FAA7206C7CDE678BB9A21F8381695993` | Idêntico | Imutável |
| 40 | `.harness/evaluations/results/v0.6.0/supervised-controlled-execution-pilot.md` | `1B9E7C35708286EB17CE6C44F040F2C6DA9F5088F0382A977D54A37EB89C581A` | Idêntico | Imutável (P41-B protegido) |

### 3.2 Documentação Adicional e 9 Inventários de Dependências

- **`README.md`:** `23F6811D857A93C4C250C7A0AB26A02086D3239B30908DC21D3B20224DB3D37E` → `0068D5714D9A1E674FB68B6DE10F89ED28EAFC1B39E25D79078737DE45552E52` (allowlist).
- **`CHANGELOG.md`:** `33C8BA2C8274B7BB5E2821B3FE7AEEAA64391F753D0B5D65DC5425D898AE6540` → `4AE70D743871261DFA42DBF65EBA9D582380F5ADAE071AF367D998D32F79D732` (allowlist).
- **9 Inventários (`.harness/dependencies/projects/*.json` — 100% byte a byte idênticos pré/pós):**
  - `eon.json`: `C3099479BF6530937F8B2E9BE5784A503D5E...` (`C3099479BF6530937F8B2E9BE5784A503D751DC813CDCC44C05961D25CC69676`)
  - `fis.json`: `19DEEA3F7E6575E603980BD2E09313E238732C840B00A9C7A879E299CB3BFF66`
  - `fis-batch.json`: `AAB3CF2A3B00959FF5BCEB09626C34CE5AA5D918A7D20CAE9F79D05809DF7D5B`
  - `fis-service.json`: `FC84676A7A3ED91052A0824DAEF036C3C3CD71F975A4A7561C3736AE6D685527`
  - `gal-batch.json`: `CC6FAD4ECB7F08017A3CBB6B09EA0BDAD4D2B8BC333ECFA0F1F8D6D1389F574B`
  - `gal-common.json`: `35606258B8C8A0F01EFD19FFB4434D1899A4413E7772DF7F1CE07E51EA1735B8`
  - `gal-mobile.json`: `177128A1D54874E8440046A09F89DF49F0122BCCFEF42C08162C6DD8F997E3EC`
  - `gal-service.json`: `4DC6738189CB9FD676B0B5D493B9B5F55F394FB6B9196C98383D85143B8C551C`
  - `gal-web.json`: `B8F7023DA66CEBA11FC61F30DBFA57F329006DF3CEE607E1792304CC31BDD85B`
- **Freshness (§7):** A alteração de `workspace.yaml` gerou exatamente `1 [STALE]` em `source_hashes[workspace.yaml]`. Aplicou-se `graph_builder.build_dependency_graph(..., coverage_mode="full")` carregando os 9 inventários existentes (zero escrita em inventários); o diff de `graph.json` restringiu-se exclusivamente a `source_hashes["workspace.yaml"]` (`e46edda2...` → `452cad87...`), restaurando `0 STALE` e mantendo as mesmas `12 [QUALITY]` históricas.
- **9 Repositórios Corporativos (`projects/fis/*`, `projects/gal/*`):** `9/9` em `master`, `status_lines=0`, `HEAD`s inalterados pré e pós.

---

## 4. Validação Pré-Release e Pós-Release

### 4.1 Rodada Pré-Release e Rodada Pós-Release (8 Suítes — 154 Casos Distintos por Rodada)

| Suíte (`python -B -m unittest discover ...`) | Casos | Pré-Release (Sandbox) | Pós-Release (Sandbox) | Observações / Provas Físicas |
|---|---:|---|---|---|
| `test_agent_runtime.py` | 35 | `34 OK / 1 skip` (`exit 0`) | `34 OK / 1 skip` (`exit 0`) | Skip histórico de symlink/junction por privilégio Windows. |
| `test_validate_context.py` | 17 | `17 OK` (`exit 0`) | `17 OK` (`exit 0`) | — |
| `test_validate_skills.py` | 19 | `19 OK` (`exit 0`) | `19 OK` (`exit 0`) | — |
| `test_dependency_intelligence.py` | 15 | `15 OK` (`exit 0`) | `15 OK` (`exit 0`) | — |
| `test_controlled_execution_policy.py` | 16 | `16 OK` (`exit 0`) | `16 OK` (`exit 0`) | P38 intacto. |
| `test_fixture_executor.py` | 14 | `11 OK / 3 skips` (`exit 0`) | `11 OK / 3 skips` (`exit 0`) | Sandbox bloqueia `os.link`/junction/symlink; host local pós-refatoração P41-A validou `13 OK / 1 skip` (hard link e junction reais aprovados, `0,307s`). |
| `test_fixture_test_runner.py` | 10 | `10 OK` (`exit 0`) | `10 OK` (`exit 0`) | P40 Fase A + Fase B reais sob Windows Job Object. |
| `test_supervised_fixture_pilot.py` | 28 | `28 OK` (`exit 0`) | `28 OK` (`exit 0`) | `19` P41-A + `9` P41.1 (positivo com spy; negativos com fixture físico real). |
| **Total por rodada** | **154** | **150 OK / 4 skips / 0 falhas** | **150 OK / 4 skips / 0 falhas** | **Consolidado com P39 local: 152 OK / 2 skips / 0 falhas.** |

### 4.2 Validadores Read-Only (Pré e Pós)

| Validador | Pré-Release | Pós-Release |
|---|---|---|
| `validate_context.py --json` | `PASS` (`9/9`, `0` erros, `0` warnings) | `PASS` (`9/9`, `0` erros, `0` warnings) |
| `validate_skills.py --json` | `PASS` (`16/16`, `0` erros, `0` warnings, `locked: []`) | `PASS` (`16/16`, `0` erros, `0` warnings, `locked: []`) |
| `validate_dependencies.py` | `PASS` (`9/9`, `0` erros, `0 STALE`, `12 QUALITY`) | `PASS` (`9/9`, `0` erros, `0 STALE`, `12 QUALITY`) |

### 4.3 Revalidação Pós-Release dos 3 Pilotos Legados Read-Only e Checagens CLI

| Cenário / Comando (`run_task.py`, `--fixed-clock 2026-12-21T15:00:00Z`) | Status / Exit | Chamadas Reais | Detalhe Verificado |
|---|---|---|---|
| `pilot --pilot-id pilot_01_gal_common` | `PILOT_COMPLETED` (`exit 0`) | `2` (`deps.validate`, `deps.query`) | `unique_direct_consumers_count: 3`, `direct_relations_count: 6`, `plan_hash: 520b8ec2...b94799`. |
| `pilot --pilot-id pilot_02_gal_mobile` | `PILOT_COMPLETED` (`exit 0`) | `1` (`context.validate`, `0` deps) | `plan_hash: 9d757248...8c6fd75`. |
| `pilot --pilot-id pilot_03_controlled_write` | `BLOCKED` (`exit 1`) | `0` | `APPROVAL_MISSING`, `CONTROLLED_WRITE_NOT_EXECUTABLE_IN_V050`, `plan_hash: a6248d55...8453dcd`. |
| `validate-contract` / `verify-plan-hash` / `demo-state-machine` | `VALID` / `MATCH` / `OK` (`exit 0`) | `0` | Contratos offline e determinismo preservados. |
| `coordinate --stdin` (`runtime_enabled: false`) | `BLOCKED` (`exit 1`) | `0` | `RUNTIME_DISABLED_IN_CONFIG`, `outcome: blocked_by_policy`. |

Nenhum piloto P41 (`fixture-pilot`) foi reexecutado no P42.

---

## 5. Síntese das Evidências P41-B (Históricas, Protegidas e Imutáveis)

Referência íntegra: `.harness/evaluations/results/v0.6.0/supervised-controlled-execution-pilot.md` (SHA-256 `1B9E7C35708286EB17CE6C44F040F2C6DA9F5088F0382A977D54A37EB89C581A`, imutável).

- **5 ensaios manuais em console local do coordenador (`2026-12-21`):**
  1. `p41-ev-0001-d63377cf` (P41-A): expiração bloqueada (`dispatch_count: 0`, `verification_status: not_run`).
  2. `p41-ev-0001-c91f57ac` (P41-A): negação bloqueada (`dispatch_count: 0`, `verification_status: not_run`, motivou P41.1 sem reescrita retroativa).
  3. `p41-ev-0001-fa542d47` (pós-P41.1 — **`P41-CA-08`**): negação explícita (`blocked_by_operator_denial`), `dispatch_count: 0`, `staging_created: false`, `observed_after == before` (`d18f7a0ddc592361a4ce92b8e9d475f841d0be65527b1b7e3cd1386b152e2d66`), `verification_status: unchanged_verified`, manifesto completo e sentinela intactos, descarte confirmado.
  4. `p41-ev-0001-07e2a501` (pós-P41.1): confirmação incompleta rejeitada (`blocked_by_invalid_confirmation`), `dispatch_count: 0`, `unchanged_verified`, descarte confirmado.
  5. `p41-ev-0001-d08814d7` (pós-P41.1 — **`P41-CA-09`**): aprovação explícita (`fixture_write_verified`, `completed`), `pilot_approval_consumed: true`, `dispatch_count: 1`, `observed_after == expected_after` (`3225996ecda2273487c9bf662a5f4b79b47f58afee927cd758c7a0220e4a002c`), manifesto preservado exceto alvo, staging/descarte verificados, `operational_authorized: false`, `human_identity_verified: false`.

---

## 6. Rastreabilidade de Critérios Anteriores (`P37`–`P41.1`)

| Etapa | Critérios | Estado Consolidado | Evidência Principal |
|---|---|---|---|
| P37 | Discovery & Design (Alternativa A) | **PASS** | Arquitetura implementada sem desvio operacional; flags preservadas. |
| P38 | `P38-CA-01..10` | **PASS** | `4` schemas offline + política default-deny + `16/16` testes (pré e pós P42). |
| P39 | `P39-CA-01..10` | **PASS** *(com skip de symlink conhecido)* | `14` testes (`11/14` sandbox; `13/14` host local pós-refatoração com hard link e junction reais); reuso físico preservado. |
| P40 | `P40-CA-01..10` | **PASS** | `10/10` testes Fase A + Fase B sob Windows Job Object (pré e pós P42); fora do piloto P41. |
| P41 | `P41-CA-01..10` | **PASS** | `28/28` testes + relatório imutável P41-B (`1B9E7C35...`) com ensaios reais #3 e #5. |
| P41.1 | `P41.1-CA-01..05` | **PASS** | Pós-verificação negativa read-only (`unchanged_verified`) + `9/9` casos novos (pré e pós P42). |

---

## 7. Matriz Final de Critérios do Prompt 42 (`P42-CA-01..12`)

| ID | Status | Evidência Verificada |
|---|---|---|
| `P42-CA-01` | **PASS** | Pré-check: `40/40` hashes exatos (`MISMATCHES=0`), `1` tracked + `18` untracked, `9/9` repos limpos, `16` skills, lockfile vazio, flags preservadas, `9/9` inventários hasheados. |
| `P42-CA-02` | **PASS** | `6` schemas legados + `4` P38, `4` adapters read-only, política default-deny e bloqueio `coordinate` (`RUNTIME_DISABLED_IN_CONFIG`) verificados. |
| `P42-CA-03` | **PASS** | P39 íntegro (`11 OK / 3 skips` sandbox em pré e pós; prova física local `13/14 OK` preservada sem alteração de código). |
| `P42-CA-04` | **PASS** | P40 Fase A + Fase B `10/10 OK` em pré e pós sob Windows Job Object; sem isolamento de FS/rede/host afirmado. |
| `P42-CA-05` | **PASS** | `28/28 OK` em pré e pós; P41-B imutável (`1B9E7C35...`); ensaios #3 e #5 preservados; nenhum piloto P41 real reexecutado. |
| `P42-CA-06` | **PASS** | Gate pré-release: `8` suítes (`150 OK / 4 skips / 0 falhas`) e `3/3` validadores (`0 STALE`, `12 QUALITY`) concluídos antes de editar metadados. |
| `P42-CA-07` | **PASS** | Edições estritamente na allowlist (`workspace.yaml`, `config.yaml`, `registry.yaml`, `README.md`, `CHANGELOG.md`, `runtime/README.md`, `agent-runtime/README.md`); flags restritivas preservadas. |
| `P42-CA-08` | **PASS** | `9/9` inventários byte a byte idênticos; `graph.json` atualizado via `graph_builder.build_dependency_graph` somente em `source_hashes[workspace.yaml]`; `0 STALE` e `12 QUALITY` preservadas. |
| `P42-CA-09` | **PASS** | Gate pós-release: `8` suítes (`150 OK / 4 skips / 0 falhas`), `3/3` validadores e `3/3` pilotos legados + checagens CLI aprovados sobre os metadados finais. |
| `P42-CA-10` | **PASS** | `34/40` baseline idênticos (incluindo P41-B e todos os `.py`/schemas/testes), `9/9` repos limpos, central `HEAD` inalterado, `0` staged, candidatos exatos. |
| `P42-CA-11` | **PASS** | Este `RELEASE-ACCEPTANCE.md` criado no path exato, com matrizes, rastreabilidade, riscos e inventário de candidatos (relido e hash reportado na entrega). |
| `P42-CA-12` | **PASS** | Encerramento com `status: released` e flags operacionais `false`; zero commit/tag/push; `v0.7.0` não iniciada. |

---

## 8. Riscos Residuais, Limitações e Condições para Futura Habilitação

- **Limitações explícitas da `v0.6.0`:** `human_identity_verified: false` (sem autenticação criptográfica externa); janela residual de TOCTOU do SO; host malicioso/administrador fora do modelo de ameaça; Job Object não isola filesystem, rede ou host (`filesystem_sandbox_verified: false`, `network_isolation_verified: false`, `full_host_isolation_verified: false`); ausência de aprovação persistente ou retry cego; skip conhecido de symlink Windows; `timeout_enforced: false` nas chamadas diretas legadas; `references_skills` sem taxonomia formal; ausência de integração ativa com LLM, Redmine, GitLab ou CI/CD e zero autorização sobre repositórios corporativos.
- **Condições para eventual habilitação futura (fora de escopo):** decisão humana separada, canal autenticado de aprovação, isolamento computacional compatível com governança de Nível 3, políticas específicas por projeto e revisão formal de segurança.

---

## 9. Inventário de Candidatos a Commit (Apenas Informativo — Não Executado)

**Tracked modificados (9):**
1. `.harness/tools/agent-runtime/run_task.py` *(P41-A — pré-existente)*
2. `workspace.yaml` *(P42)*
3. `.harness/config.yaml` *(P42)*
4. `.harness/skills/registry.yaml` *(P42)*
5. `.harness/dependencies/graph.json` *(P42 — freshness derivado)*
6. `README.md` *(P42)*
7. `CHANGELOG.md` *(P42)*
8. `.harness/runtime/README.md` *(P42)*
9. `.harness/tools/agent-runtime/README.md` *(P42)*

**Untracked novos (19):**
- **P38 (7):** `.harness/policies/controlled-execution-policy.yaml`, `.harness/runtime/controlled-execution/schemas/{execution-policy,fixture-action-plan,execution-approval,execution-evidence}.schema.json`, `.harness/tools/agent-runtime/execution_policy.py`, `.harness/tools/agent-runtime/tests/test_controlled_execution_policy.py`.
- **P39 / P41-A (3):** `.harness/runtime/controlled-execution/schemas/fixture-change-evidence.schema.json`, `.harness/tools/agent-runtime/fixture_executor.py`, `.harness/tools/agent-runtime/tests/test_fixture_executor.py`.
- **P40 (4):** `.harness/runtime/controlled-execution/schemas/{fixture-test-plan,fixture-test-evidence}.schema.json`, `.harness/tools/agent-runtime/fixture_test_runner.py`, `.harness/tools/agent-runtime/tests/test_fixture_test_runner.py`.
- **P41-A / P41.1 (3):** `.harness/runtime/controlled-execution/schemas/supervised-fixture-pilot-evidence.schema.json`, `.harness/tools/agent-runtime/supervised_fixture_pilot.py`, `.harness/tools/agent-runtime/tests/test_supervised_fixture_pilot.py`.
- **P41-B (1):** `.harness/evaluations/results/v0.6.0/supervised-controlled-execution-pilot.md`.
- **P42 (1):** `.harness/evaluations/results/v0.6.0/RELEASE-ACCEPTANCE.md`.

**Decisão final:** `v0.6.0 — Controlled Execution` está **pronta para revisão do ChatGPT e autorização de commit/tag pelo coordenador**, mantendo todas as flags operacionais desabilitadas.
