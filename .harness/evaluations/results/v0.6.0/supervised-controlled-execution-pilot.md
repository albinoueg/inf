# Supervised Controlled Execution Pilot — Relatório Formal de Evidências (P41-B)

## 1. Identificação, Escopo, Provenance e Limites

| Atributo | Valor |
|---|---|
| **Projeto** | INF Harness |
| **Release-alvo** | `v0.6.0 — Controlled Execution` (em andamento; este documento **não** conclui a release) |
| **Etapa** | Prompt 41-B — Consolidação Formal de Evidências do Piloto Supervisionado |
| **Decisão de Escopo** | Alternativa A (*write-only* em fixture sintético descartável) |
| **Cenário fixo** | `fixture_01_controlled_replace` |
| **Capacidade exercitada** | `fixture.file.replace` |
| **Ambiente de execução** | `synthetic_fixture_only` |
| **Escopo de autorização** | `p41_supervised_fixture_pilot_only` |
| **Data das evidências** | `2026-12-21` (ensaios manuais em console local e verificações automatizadas P41-A/P41.1) |
| **Data de consolidação (P41-B)** | `2026-12-21` (verificação read-only de Git e 39 hashes SHA-256 antes da escrita deste relatório) |
| **Provenance** | Relatos técnicos do Antigravity (P41-A, P41.1 e pré-check P41-B) + blocos JSON sanitizados e transcrições de console local encaminhados pelo coordenador Albino e revisados pelo ChatGPT |
| **Status do Piloto P41** | `PASS — SUPERVISED CONTROLLED FIXTURE WRITE VERIFIED (P41-B DOCUMENTED)` |
| **Separação de Aceite de Release** | Este parecer atesta exclusivamente o fechamento do piloto supervisionado P41 no cenário sintético fixo; **não** concede autorização operacional, **não** habilita `runtime_enabled`, **não** substitui `RELEASE-ACCEPTANCE.md` e **não** inicia o Prompt 42. |

**Limite de atestação humana:** A confirmação humana ocorreu na fronteira de confiança do console local do coordenador e foi relatada por meio das transcrições encaminhadas. Não houve autenticação criptográfica externa de identidade (`human_identity_verified: false`); os campos `interactive_console_verified` e `operator_confirmation_recorded` registram observações do software local, e a autoria humana é atestada no contexto da supervisão local e relato do coordenador.

---

## 2. Baseline e Integridade (Pré-Check Read-Only P41-B)

### 2.1 Estado Git e Governança Observados Antes da Criação deste Relatório

- **Harness central (`D:/projeto_harness/inf`):**
  - Branch: `main`
  - `HEAD`: `3701f7b8b845ee2d72769464f45d9ddafa41ef8f` (pai `dec00ccb911c8e714b571f912c009a50c866cd7f`, mensagem `v0.5.0 - Agent Runtime`)
  - Tag local em `HEAD`: `v0.5.0`
  - `origin/main` local: coincidente (`0	0`, remoto não consultado)
  - Working tree pré-P41-B: **1** arquivo rastreado modificado (`.harness/tools/agent-runtime/run_task.py`, edição cirúrgica autorizada em P41-A) e **17** arquivos untracked (7 P38 + 3 P39 + 4 P40 + 3 P41-A corrigidos em P41.1). Nenhum outro arquivo rastreado modificado.
- **9 repositórios corporativos** (resolvidos via `workspace.yaml`, todos em `master`, `status_lines=0`, `HEAD`s preservados):
  - `projects/fis/fis` (`eceec1be7dc328b307ec3118a1fd10572fdc0162`)
  - `projects/fis/fis-service` (`6d76a4f542531022351404a4f492c5660c9400ea`)
  - `projects/fis/fis-batch` (`9798afa0af329e3861b51cb2f91ed8b87b2fc666`)
  - `projects/fis/eon` (`4ab4c87a806c215ed1575ec199da73d444dcf95f`)
  - `projects/gal/fis-infotransito-common` (`c90bb7d5d40b918dcd2a5ca0094ea18472394bb3`)
  - `projects/gal/fis-infotransito-service` (`cc2b151d7090c0e15c6b85997bb4bd687104ca49`)
  - `projects/gal/fis-infotransito-web` (`c13d0c3b167dd3ad826137bed6e666ec1fe89e95`)
  - `projects/gal/fis-infotransito-batch` (`998eeafd036104da4e9a8cdab4946d9c86684534`)
  - `projects/gal/fis-infotransito-mobile` (`7c3f1b026408b2b91f1a9175cde264c84537e262`)
- **Metadados e guardrails preservados:** `workspace.yaml` e `.harness/config.yaml` em `v0.5.0` (`released`), `runtime_enabled: false`, `default_mode: read-only`, `outside_workspace: denied`, `production_access: denied`, `executor_enabled: false`, `operational_execution_enabled: false`, `.harness/context/index.yaml` em `v0.2.0`, 16 skills em `.harness/skills/registry.yaml`, `.harness/vendor/skills.lock.yaml` com `skills: []` e `.harness/dependencies/graph.json` inalterado.
- **Limite da evidência Git:** `git status` não cobre arquivos ignorados nem efeitos externos ao repositório no host. O hash SHA-256 deste próprio relatório é calculado após sua gravação e informado exclusivamente na resposta de entrega (sem autorreferência interna).

### 2.2 Tabela Completa dos 39 Hashes SHA-256 Verificados no Pré-Check P41-B

Todos os **39/39** artefatos da baseline pós-P41.1 foram recalculados em modo read-only e corresponderam integralmente (`MISMATCHES=0`):

| # | Caminho relativo | SHA-256 Observado (Pré-P41-B) | Origem / Proteção |
|---|---|---|---|
| 1 | `AGENTS.md` | `6C9B1B810FAFB226B0D8D6946D9BAD43166B324407F32313810D1A4600E63FAB` | Baseline preservada |
| 2 | `workspace.yaml` | `E46EDDA28B8A3D4A42483EA1105198643D5E7015D2356ED6B5D4F1746D2728F9` | Baseline preservada |
| 3 | `.harness/config.yaml` | `08B0BF03D2427D8C7F69ED55FF7F6FD7A7392C32D4168391085E2C694E34F02B` | Baseline preservada |
| 4 | `.harness/context/index.yaml` | `C34FC522948593336766E6F87D010718FABC735F015BAA3DE9461DA236870D83` | Baseline preservada |
| 5 | `.harness/skills/registry.yaml` | `9D25C1F3DCD9781329047837AE8A218BCB6A501E9D3EB03BCF72B3BA95DFAD8E` | Baseline preservada |
| 6 | `.harness/vendor/skills.lock.yaml` | `B43B0C57F8228EF7FC50913FFDC899CFD1AE19D96AE34E7E8C2DC6606915F0A9` | Baseline preservada |
| 7 | `.harness/dependencies/graph.json` | `3679065AFB3D84EFA75E77EC87A717BF0DFC2BB1D4A92B04CEBFA948532BAE89` | Baseline preservada |
| 8 | `.harness/runtime/README.md` | `81DC06EF6869C7BA4F4BA125BB24DFD5001689C1F3896118A87D9383BB29C281` | Baseline preservada |
| 9 | `.harness/runtime/schemas/task-request.schema.json` | `C762B67CD4CF1BCD30E5663856FD266B4EC82CCB2D3F881D675C1387AA358C5B` | Baseline preservada |
| 10 | `.harness/runtime/schemas/task-context.schema.json` | `1283B1E2E2CD981136D1BFF083FEFB7BF3778ECB4E3726DAC4164F4C64BBC0AC` | Baseline preservada |
| 11 | `.harness/runtime/schemas/task-plan.schema.json` | `F2D24DE8A82C8BBC263A8D1AAE685B0A3E129B11B3A8769823599184BBFABBDC` | Baseline preservada |
| 12 | `.harness/runtime/schemas/authorization-decision.schema.json` | `A86130FF208C7277A94421EA49F3C748EF21067348AF6000742347ACACA6FBD3` | Baseline preservada |
| 13 | `.harness/runtime/schemas/task-state.schema.json` | `00B12D0187F2D878E11A7E8DDB921E13C9CA8047729A0D6F43566E43D274B03B` | Baseline preservada |
| 14 | `.harness/runtime/schemas/task-result.schema.json` | `62D8821A7B66B730F367DEE0819349986A83B8FF670E25D15B5FC8F411C376AC` | Baseline preservada |
| 15 | `.harness/tools/agent-runtime/README.md` | `067B5F0EC3BFE05B6281334D68485B24A2E3F99E679FD27B7E002B8ED371D0BD` | Baseline preservada |
| 16 | `.harness/tools/agent-runtime/requirements.txt` | `E29743CD21E8838BFFC5775C750177EE830013FE653A6BC6FF6CBA92E5B04F0F` | Baseline preservada |
| 17 | `.harness/tools/agent-runtime/contracts.py` | `2BECB62FE7356E89E0CABD4E249CFE2646E3E385501BA1204E58FD277555823D` | Baseline preservada |
| 18 | `.harness/tools/agent-runtime/state_machine.py` | `21AB2AD56FC80D78D5FD58080ABC8F461303184C36EFFB3FAEF772990C28C866` | Baseline preservada |
| 19 | `.harness/tools/agent-runtime/coordinator.py` | `B264096D52B1386D6ABD6AD55E483E83296BA125279C134108120B0A4E6D2E86` | Baseline preservada |
| 20 | `.harness/tools/agent-runtime/tool_adapter.py` | `3D3A21685C7468941883746FFEB33725B2EE968308F798EE3C6B3B54701AEFE7` | Baseline preservada |
| 21 | `.harness/tools/agent-runtime/run_task.py` | `DEB3B5A6988F916F4345939D329846037CB60BE47B6F25FB95C93B987C53DA2C` | Edição autorizada P41-A (imutável em P41.1/P41-B) |
| 22 | `.harness/tools/agent-runtime/tests/test_agent_runtime.py` | `6CC179D2B655F5AEB6F76189ADB13AD9287015DBECFCD906AF43EA295DB15A8C` | Baseline preservada |
| 23 | `.harness/runtime/controlled-execution/schemas/fixture-action-plan.schema.json` | `15F53969DE00949D3CDC3932A7E8D2375587FC90520F0B53529DC87362EEC895` | P38 preservado |
| 24 | `.harness/runtime/controlled-execution/schemas/execution-policy.schema.json` | `8937B5F1E85F9DBF7F4D5E19E6399D9F491069FEC801E0D84A13680AF50D7F2B` | P38 preservado |
| 25 | `.harness/runtime/controlled-execution/schemas/execution-approval.schema.json` | `488F2BB5202DCED5FC7B16EF4894A98F857B8AE2CAE9CE41F63ED54DEB8A72FB` | P38 preservado |
| 26 | `.harness/runtime/controlled-execution/schemas/execution-evidence.schema.json` | `B73A07C1DE6CC1D5EF03D35193B1F223B6B942C03EA3223973C9BE85F0376E86` | P38 preservado |
| 27 | `.harness/policies/controlled-execution-policy.yaml` | `53B0955AB397DDA20E7B497F94AFB0104E30B115E456A68112BCE2FF52B0354B` | P38 preservado |
| 28 | `.harness/tools/agent-runtime/execution_policy.py` | `B3829BD246B52F9B0FC2C83DE9912F412EE1EB49E5C8D7CFA1EF847CF9CCB022` | P38 preservado |
| 29 | `.harness/tools/agent-runtime/tests/test_controlled_execution_policy.py` | `8221AEEA1D6C4B38D4C57C616A44CD62205FF50458958E63BBEC7D32702674EC` | P38 preservado |
| 30 | `.harness/runtime/controlled-execution/schemas/fixture-change-evidence.schema.json` | `94F21FCE9DD913EEF6D90135D5374161E702F0EBF95A8A9506BF324C6D01EFF4` | P39 preservado |
| 31 | `.harness/tools/agent-runtime/fixture_executor.py` | `0E410ED049B0DA8151908EED1EE1CF436061D2861B4FA6A7879CEC328E128E6B` | Refatoração autorizada P41-A (imutável em P41.1/P41-B) |
| 32 | `.harness/tools/agent-runtime/tests/test_fixture_executor.py` | `C0A1E8A297488413A311258A736655E930B3054A4EC1D7B2DFD727E805844167` | P39 preservado |
| 33 | `.harness/tools/agent-runtime/fixture_test_runner.py` | `BE7EC5A51C594BAE8D64177DBB9CD0164EE97DD321704489DDC4DC3730944D9E` | P40 preservado (fora da rota P41) |
| 34 | `.harness/tools/agent-runtime/tests/test_fixture_test_runner.py` | `14695CA46FDA79F1D2A7BE05F16E770A7EC485E5B156DD55D641E55709459F66` | P40 preservado (fora da rota P41) |
| 35 | `.harness/runtime/controlled-execution/schemas/fixture-test-plan.schema.json` | `A7550735A503BC0E2CA763EF21619535A622EBC6448EF388F908825B72B06A73` | P40 preservado |
| 36 | `.harness/runtime/controlled-execution/schemas/fixture-test-evidence.schema.json` | `79CB10C78A825D8924E763F321AB624265F577B2B3D469B5D75F5B760170D129` | P40 preservado |
| 37 | `.harness/runtime/controlled-execution/schemas/supervised-fixture-pilot-evidence.schema.json` | `B16D14E1BBA367EE3D8455808D126E65B026ADE848DE3C3C6F05098547372F6A` | P41-A + correção P41.1 (imutável em P41-B) |
| 38 | `.harness/tools/agent-runtime/supervised_fixture_pilot.py` | `6075C98A844FC05E6C7C373713C9966E32B9A2254B465309D5209476C0A19A41` | P41-A + correção P41.1 (imutável em P41-B) |
| 39 | `.harness/tools/agent-runtime/tests/test_supervised_fixture_pilot.py` | `BE47F65924C2CEC7F43230AE33FCE774FAA7206C7CDE678BB9A21F8381695993` | P41-A + correção P41.1 (imutável em P41-B) |

---

## 3. Desenho de Execução e Fronteiras de Confiança

```mermaid
flowchart TD
    A["CLI fechada: fixture-pilot --pilot-id fixture_01_controlled_replace"] --> B["Console interativo TTY + invariantes config/P38"]
    B -->|"Falha pre-setup"| B0["blocked sem fixture (verification_status: not_run)"]
    B --> C["Fixture sintetico descartavel + baseline_manifest via FixtureConfinementGuard (P39)"]
    C --> D["CanonicalFixturePlan + evaluate_policy_eligibility (P38)"]
    D --> E["Preview em portugues + desafio efemero (TTL 180s UTC+monotonico)"]
    E -->|"NEGAR / Expiracao / Invalido"| F["Verificacao read-only independente: alvo + manifesto integral (P41.1)"]
    F -->|"Intacto"| F1["Descarte seguro + evidence blocked (unchanged_verified, dispatch_count: 0)"]
    F -->|"Drift / Erro / Cleanup falho"| F2["Fail-closed failed (manual_inspection_required)"]
    E -->|"APROVAR <challenge>"| G["Grant P41 uso unico em memoria -> consumo atomico sob lock"]
    G --> H["Nucleo fisico P39: staging exclusivo -> 1 os.replace -> pos-verificacao"]
    H --> I["Descarte seguro + evidence completed (fixture_write_verified, dispatch_count: 1)"]
```

- **Separação de controles:** P38 valida plano canônico e elegibilidade estática (`policy_digest`); P39 provê confinamento (`FixtureConfinementGuard`) e núcleo físico (`_execute_physical_replace_core`); P41 exige sessão efêmera própria (`SupervisedFixturePilotSession`) com `_session_nonce` privado e rejeita grants P38/P39/P40, JSONs forjados e previews.
- **Fora do escopo do piloto:** P40 (`fixture.test.run`) permanece estritamente em laboratório/regressão (não invocado pela rota P41); `command.execute` bloqueado; `runtime_enabled: false`, `executor_enabled: false`, `operational_execution_enabled: false`, `operational_authorized: false`.
- **Fronteiras e riscos residuais:** Confiança no operador e no processo Python local; `human_identity_verified: false`; janela residual de TOCTOU do SO entre preflight e `os.replace`; nenhuma comprovação de isolamento de SO/filesystem/rede (`filesystem_sandbox_verified: false`, `network_isolation_verified: false`, `full_host_isolation_verified: false`); nenhuma autorização em repositórios corporativos. Evidências registradas são observações pós-fato e nunca grants reutilizáveis.

---

## 4. Histórico das 5 Interações Manuais e Evidências de Aceite

**Cenário invariável e digests de referência:**
- Alvo relativo: `data/settings.txt` (fontes/sentinelas: `manifest.txt`, `sentinel.txt`).
- Conteúdo original UTF-8 LF (`mode=initial` + LF, 13 bytes): `d18f7a0ddc592361a4ce92b8e9d475f841d0be65527b1b7e3cd1386b152e2d66`
- Proposta UTF-8 LF (`mode=verified` + LF, 14 bytes): `3225996ecda2273487c9bf662a5f4b79b47f58afee927cd758c7a0220e4a002c`
- `policy_digest` canônico P38 (reportado nos 5 ensaios): `252cc17d568231ac11801bd3c4bf6fd1efd64eb2cc22ab4c7b831f3914bc698e`

### 4.1 Linha do Tempo dos 5 Ensaios Manuais (Sem Dupla Contabilização)

| # | Instante UTC (JSON) | Fase / Decisão | Session ID / Fixture ID | Evidence ID | `plan_hash` | Resultado e Limite |
|---|---|---|---|---|---|---|
| 1 | `2026-12-21T13:45:44Z` | P41-A, janela expirada | `p41-sess-3796adeabbae` / `p41_fix_451f74d8` | `p41-ev-0001-d63377cf` | `14d76ec1b3995fe48ff5bce5343a9564b40b743cc739754084d0046ffd0bdaeb` | `blocked_by_expiration` (`P41_APPROVAL_EXPIRED`), `dispatch_count: 0`, `staging_created: false`, cleanup ok; `verification_status: not_run`, `observed_after_sha256: null`. Prova de bloqueio, não de manifesto verificado. |
| 2 | `2026-12-21T13:47:27Z` | P41-A, negação explícita | `p41-sess-06b207533b75` / `p41_fix_d72998c1` | `p41-ev-0001-c91f57ac` | `437f7909c40c02f1d6d244ca95e5819229ee7626797c4828c622d2c2003fd855` | `blocked_by_operator_denial` (`OPERATOR_DENIED_PILOT`), `dispatch_count: 0`, `staging_created: false`, cleanup ok; `verification_status: not_run`, `observed_after_sha256: null`. Lacuna que motivou P41.1 (sem alteração física constatada). |
| 3 | `2026-12-21T14:22:52Z` | Pós-P41.1, reteste negativo explícito | `p41-sess-a0dad9b3011e` / `p41_fix_c902c94f` | `p41-ev-0001-fa542d47` | `80031c959e0497e4835f2246f0dc750d0744f69fe8b73381962bd9799ff96191` | `blocked_by_operator_denial` (`OPERATOR_DENIED_PILOT`), `verification_status: unchanged_verified`, `observed_after == before`, manifesto completo e sentinela intactos, descarte confirmado. **Atende P41-CA-08.** |
| 4 | `2026-12-21T14:26:10Z` | Pós-P41.1, confirmação incompleta | `p41-sess-3a352eed2f58` / `p41_fix_5547732c` | `p41-ev-0001-07e2a501` | `36efb2561175fefdfb4ed05984d3c37461dd8d6eb24916edef11e021ac0c3b7b` | `blocked_by_invalid_confirmation` (`INVALID_OPERATOR_CONFIRMATION`), `dispatch_count: 0`, `unchanged_verified`, `observed_after == before`, manifesto/sentinela/descarte verificados. Rejeição complementar (não é replay nem piloto positivo). |
| 5 | `2026-12-21T14:28:28Z` | Pós-P41.1, aprovação explícita correta | `p41-sess-9293177e62ef` / `p41_fix_90d068f4` | `p41-ev-0001-d08814d7` | `20170b9db50fce76326000256a876d36c6cdb6e63cfa151fc7c2b4b65d9eec53` | `fixture_write_verified` (`FIXTURE_WRITE_VERIFIED_P41_SUPERVISED_PILOT`), `completed`, `dispatch_count: 1`, `observed_after == expected_after`, manifesto preservado exceto alvo, staging/descarte verificados. **Atende P41-CA-09.** |

Os ensaios #1 e #2 são mantidos intactos como registros históricos de bloqueio (sem conversão retroativa). Em todos os quatro ensaios negativos houve criação e descarte de infraestrutura temporária, sem qualquer staging ou substituição pelo adaptador (`effect_status: none`, `dispatch_count: 0`). Nenhum desafio, nonce, resposta crua ou caminho absoluto temporário é reproduzido neste relatório.

### 4.2 Campos Decisivos dos Dois Ensaios de Aceite Pós-P41.1

| Campo | Negação Real (#3 — `P41-CA-08`) | Aprovação Real (#5 — `P41-CA-09`) |
|---|---|---|
| `approval_origin` | `local_interactive_console` | `local_interactive_console` |
| `interactive_console_verified` / `operator_confirmation_recorded` | `true` / `false` | `true` / `true` |
| `approval_id` *(identificador sanitizado, não grant)* | `null` | `p41-app-ea663ef048ca` |
| `authorization_scope` / `policy_eligible` | `none` / `true` | `p41_supervised_fixture_pilot_only` / `true` |
| `pilot_approval_decision` / `pilot_approval_consumed` | `denied` / `false` | `approved` / `true` |
| `operational_authorized` / `human_identity_verified` | `false` / `false` | `false` / `false` |
| `final_state` / `execution_kind` | `blocked` / `blocked` | `completed` / `controlled_fixture_write` |
| `dispatch_count` / `effect_status` / `partial_effects_detected` | `0` / `none` / `false` | `1` / `observed` / `false` |
| `staging_created` / `staging_cleaned` | `false` / `false` | `true` / `true` |
| `before_sha256` | `d18f7a0ddc592361a4ce92b8e9d475f841d0be65527b1b7e3cd1386b152e2d66` | `d18f7a0ddc592361a4ce92b8e9d475f841d0be65527b1b7e3cd1386b152e2d66` |
| `expected_after_sha256` | `3225996ecda2273487c9bf662a5f4b79b47f58afee927cd758c7a0220e4a002c` | `3225996ecda2273487c9bf662a5f4b79b47f58afee927cd758c7a0220e4a002c` |
| `observed_after_sha256` | `d18f7a0ddc592361a4ce92b8e9d475f841d0be65527b1b7e3cd1386b152e2d66` | `3225996ecda2273487c9bf662a5f4b79b47f58afee927cd758c7a0220e4a002c` |
| `verification_status` | `unchanged_verified` | `passed` |
| `sentinel_preserved` / `manifest_unchanged_except_target` | `true` / `true` *(alvo também inalterado)* | `true` / `true` *(somente alvo modificado)* |
| `fixture_created` / `fixture_cleanup_verified` / `recovery_status` | `true` / `true` / `fixture_discarded_verified` | `true` / `true` / `fixture_discarded_verified` |
| `filesystem_sandbox_verified` / `network_isolation_verified` / `full_host_isolation_verified` | `false` / `false` / `false` | `false` / `false` / `false` |

---

## 5. Evidências Automatizadas e de Regressão (Históricas — Não Reexecutadas em P41-B)

Os resultados abaixo provêm das rodadas executadas nas etapas P41-A, P41.1 e na validação local P39 pós-refatoração; **nenhuma suíte unittest ou validador foi reexecutado nesta etapa documental P41-B**:

| Suíte / Validador | Casos | Resultado Histórico | Observações |
|---|---:|---|---|
| `test_supervised_fixture_pilot.py` (P41-A + P41.1) | 28 | **28/28 OK** | 19 casos originais P41-A (positivo apenas com spy) + 9 casos novos P41.1 (fixture físico real + console mockado + prova de ordem verificação → descarte + drift/OSError/cleanup). |
| `test_fixture_test_runner.py` (P40) | 10 | **10/10 OK** | Escopo de laboratório/regressão; não invocado pela rota P41. |
| `test_fixture_executor.py` (P39) | 14 | **11 OK / 3 skips (sandbox)**; **13 OK / 1 skip (host local pós-refatoração)** | Host local validou hard link e junction reais em `0,307s`; skip conhecido de symlink por privilégio do SO. |
| `test_controlled_execution_policy.py` (P38) | 16 | **16/16 OK** | Contratos, elegibilidade e anti-replay P38 intactos. |
| 4 suítes legadas (`agent-runtime` 35, `context` 17, `skills` 19, `deps` 15) | 86 | **85 OK / 1 skip histórico** | Skip histórico de symlink/junction no sandbox; zero regressão. |
| **Total consolidado de casos distintos** | **154** | **150 OK / 4 skips (sandbox)**; **152 OK / 2 skips (consolidado com P39 local)** | Zero falhas; ensaios manuais humanos não são somados como casos unittest. |
| Validadores read-only (`validate_context`, `validate_skills`, `validate_dependencies`) | 3/3 | **PASS** | Context `9/9`, Skills `16/16`, Dependencies `9/9` (`0 STALE`, `12 QUALITY` históricas). |

**Não executado em P41-B:** Python, unittest, validadores, `run_task.py fixture-pilot`, pilotos legados `v0.5.0` (reservados ao P42), subprocessos, comandos de projetos corporativos e qualquer operação Git de escrita.

---

## 6. Matriz de Critérios de Aceite (`P41-CA-01..10`) e Decisão Final

| ID | Status | Evidência Consolidada |
|---|---|---|
| `P41-CA-01` | **PASS** | Baseline P41-A/P41.1 com `39/39` hashes verificados no pré-check P41-B, 9 repos corporativos limpos em `master`, flags/skills/lockfile/graph preservados e único relatório formal criado na allowlist. |
| `P41-CA-02` | **PASS** | Rota CLI fechada `fixture-pilot --pilot-id fixture_01_controlled_replace` implementada em P41-A, `28/28` testes P41, rotas legadas preservadas, zero processo/P40/`command.execute` na rota do piloto. |
| `P41-CA-03` | **PASS** | Preview dos 5 ensaios apresentou cenário, alvo, bytes/digests antes/depois, `plan_hash` distinto por sessão, `policy_digest` idêntico e elegibilidade P38; preview nunca atua como grant. |
| `P41-CA-04` | **PASS** | Interações em console local com negação explícita (#3), expiração (#1), entrada incompleta (#4) e aprovação correta (#5) em sessões distintas; `human_identity_verified: false` mantido explicitamente. |
| `P41-CA-05` | **PASS** | Consumo único em memória por sessão P41 comprovado em testes anti-replay/concorrência (P41-A/P41.1) e refletido nos ensaios reais (`pilot_approval_consumed: true`, `dispatch_count: 1` no #5; `false` / `0` nos negativos). |
| `P41-CA-06` | **PASS** | Reuso do guard e núcleo físico P39 (`13/14` local pós-refatoração com hard link e junction reais), verificação read-only P41.1 antes do descarte e tratamento fail-closed de drift/erro/cleanup com riscos residuais declarados. |
| `P41-CA-07` | **PASS** | Schema fechado `supervised-fixture-pilot-evidence.schema.json` (com `unchanged_verified`), sanitização estrita, distinção `blocked`/`controlled_fixture_write`/`failed` e todas as flags operacionais e de isolamento em `false`. |
| `P41-CA-08` | **PASS** | Ensaio manual #3 (`p41-ev-0001-fa542d47`, pós-P41.1): `blocked_by_operator_denial`, `dispatch_count: 0`, `staging_created: false`, `observed_after == before`, `unchanged_verified`, manifesto completo e sentinela intactos, descarte confirmado. |
| `P41-CA-09` | **PASS** | Ensaio manual #5 (`p41-ev-0001-d08814d7`, pós-P41.1): `fixture_write_verified`, `completed`, `dispatch_count: 1`, `pilot_approval_consumed: true`, `observed_after == expected_after`, manifesto preservado exceto alvo, staging/descarte verificados, `operational_authorized: false`. |
| `P41-CA-10` | **PASS** | Evidências históricas de regressão (`154` casos distintos, `152 OK / 2 skips` consolidado, `3/3` validadores com `0 STALE`), rechecagem atual de `39/39` hashes, 9 repos e flags, e este relatório formal criado (com pós-check reportado na entrega P41-B). |

### Decisão Final Técnica

- **Parecer P41:** `PASS — SUPERVISED CONTROLLED FIXTURE WRITE VERIFIED (P41-B DOCUMENTED)`
- **Encaminhamento:** **GO técnico exclusivamente para propor o Prompt 42 — Validation & Release Acceptance**, condicionado à revisão técnica do ChatGPT e autorização expressa do coordenador.
- **Pendências fora do escopo de P41:** Validação final da release `v0.6.0`, reavaliação dos 3 pilotos legados `v0.5.0`, elaboração de `RELEASE-ACCEPTANCE.md` e decisão humana sobre versionamento/Git. Nenhuma permissão operacional foi promovida.
