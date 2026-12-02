# Resultado de Reconciliação Global — INF Harness v0.2.0

> **Data:** `2026-12-02`  
> **Versão do INF Harness:** `0.2.0` *(em desenvolvimento — Etapa 5)*  
> **Skills aplicadas:** `context-reconciliation`, `workspace-analysis`, `context-selection`  
> **Revisão humana:** `pending` *(autoavaliação do agente não equivale a aprovação humana)*

---

## 1. Escopo e Completude

Foram reconciliados os contextos técnicos das **9 aplicações** do ecossistema INF (**54 / 54 documentos** presentes: `PROFILE.yaml`, `AGENTS.md`, `ARCHITECTURE.md`, `CONVENTIONS.md`, `INTEGRATIONS.md`, `BUILD-AND-TEST.md`), confrontando perfis entre si, documentação global (`docs/`, `workspace.yaml`, `README.md`, `CHANGELOG.md`) e estado Git dos repositórios.

| Domínio | Projeto (`id`) | Commit Inspecionado | HEAD Atual | Working Tree | Freshness |
|---|---|---|---|---|---|
| `fis` | `fis` | `eceec1be7` | `eceec1be7` | `clean` | `current` |
| `fis` | `fis-service` | `6d76a4f` | `6d76a4f` | `clean` | `current` |
| `fis` | `fis-batch` | `9798afa` | `9798afa` | `clean` | `current` |
| `fis` | `eon` | `4ab4c87a` | `4ab4c87a` | `clean` | `current` |
| `gal` | `gal-common` | `c90bb7d5` | `c90bb7d5` | `clean` | `current` |
| `gal` | `gal-service` | `cc2b151` | `cc2b151` | `clean` | `current` |
| `gal` | `gal-web` | `c13d0c3` | `c13d0c3` | `clean` | `current` |
| `gal` | `gal-batch` | `998eeaf` | `998eeaf` | `clean` | `current` |
| `gal` | `gal-mobile` | `7c3f1b02` | `7c3f1b02` | `clean` | `current` |

---

## 2. Matriz de Reconciliação por Relacionamento

### Domínio FIS
- **`fis` ↔ `fis-service`:** **Alinhado (`2.4.12`).** `fis-service` importa BOM `br.gov.go.sefaz:fis:2.4.12` e consome `fis-domain:2.4.12`. Persistência delegada de `fis-service` reconciliada com `fis` (Oracle JNDI `jdbc/fis` via Spring `JdbcTemplate` + Apache Solr `8.11.1`, `0` `@Entity`).
- **`fis` ↔ `fis-batch`:** **Conflito preservado (`conflicting`).** `fis-batch` importa BOM `fis:2.4.9` e consome `fis-domain:2.4.9`, enquanto `fis` local está em `2.4.12` (`TF-001` / `TF-015`). Não classificado automaticamente como defeito; requer decisão humana.
- **`fis-service` ↔ `eon`:** **Confirmado (`INT-001`).** `eon` consome 36 URLs `/fis-service/` via `MyHttpClient` (`url_store_producao.dart`), autenticando via `eon-service` (CPF + RSA) e JWT stateless validado pelo `fis-service`.
- **`fis-service` ↔ `gal-mobile`:** **Confirmado cross-domain (`INT-003`).** `gal-mobile` consome `/fis-service` via `DioRestClientFis` (timeout 120s, header `Authorization-inf` emitido pelo login dual-token de `gal-service`, `MensagemRetornoParser`).

### Domínio GAL
- **`gal-common` ↔ `gal-service` / `gal-web` / `gal-batch`:** **Alinhado (`1.9.1`).** Todos os três importam BOM `fis-infotransito-common:1.9.1`, consomem `fis-infotransito-common-domain:1.9.1`, inicializam `FisInfotransitoCommonInitializer` e compartilham Oracle JNDI `jdbc/tae` (62 `@Entity` JPA + Spring `JdbcTemplate`).
- **`gal-service` ↔ `gal-mobile`:** **Confirmado (`INT-002`).** Login dual-token em `POST /v1/auth/usuario` (`Authorization` + `Authorization-inf`), carga integral offline-first em 11/12 endpoints `GET /v2/informacoes-basicas/*` (isentos de JWT) e sincronização via fila `MinutaSyncHandler` (`POST /v2/minutas/cadastrar` e `/v2/minutas/emitir`, sem protocolo delta/ETag).

---

## 3. Divergências Corrigidas no Repositório Central INF

| ID | Alvo | Correção Aplicada |
|---|---|---|
| `REC-01` | `fis-service/PROFILE.yaml`, `ARCHITECTURE.md` | Confirmadas versões transitivas via `fis:2.4.12` (`Log4j2 2.24.3`, `Springfox 2.7.0`, `SolrJ 8.11.1`, `Spring Data Solr 2.1.8.RELEASE`, `Lombok 1.18.16`), mantendo apenas componentes da plataforma `sefazgo-javaee` como `pending-verification`. |
| `REC-02` | `fis-service/PROFILE.yaml`, `INTEGRATIONS.md` | Persistência delegada atualizada de `pending-verification` para `confirmed` com Oracle (`jdbc/fis`, Spring `JdbcTemplate`, `0` `@Entity`) e Apache Solr (`EV-014`). |
| `REC-03` | `fis-service/PROFILE.yaml`, `INTEGRATIONS.md` | Consumidores enriquecidos com referência às 36 URLs de `eon` e ao consumo cross-domain de `gal-mobile`. |
| `REC-04` | `gal-mobile/PROFILE.yaml`, `INTEGRATIONS.md` | Adicionada `EV-011` reconciliando contratos confirmados com `gal-service` (dual-token, 11/12 endpoints de tabelas básicas e `MinutaSyncHandler`). |
| `REC-05` | `gal-common/PROFILE.yaml` | Corrigido `commit` em `EV-012` para o commit real de `gal-service` (`cc2b151d...`). |
| `REC-06` | `gal-service/PROFILE.yaml` | Corrigido `commit` em `EV-011` para o commit real de `gal-mobile` (`7c3f1b02...`). |
| `REC-07` | `fis/PROFILE.yaml` | Preenchidos `commit` (`9798afa0...`) e `working_tree_state: clean` em `EV-016` (`fis-batch/pom.xml`). |
| `REC-08` | `gal-batch/PROFILE.yaml` | Removido `Log4j2` da lista de versões desconhecidas (gerenciado em `2.24.3` via BOM `gal-common:1.9.1`). |
| `DOC-01..04` | `docs/{ARCHITECTURE,DEPENDENCIES,INTEGRATIONS}.md`, `README.md`, `CHANGELOG.md` | Atualizada documentação global com fatos confirmados na v0.2.0, sem duplicar os perfis técnicos. |

---

## 4. Conflitos Legítimos e Pendências Mantidas Explicitamente

- **Conflitos preservados (`conflicting`, sem alterar aplicações):** `fis:2.4.12` vs `fis:2.4.9` (`fis-batch`); `JasperReports 6.15.0` vs `6.3.0` (`fis` e `gal-common`); `POI 3.17` vs `poi-ooxml 3.12` (`fis`); Dart `<3.0.0` vs `Readme.MD`/`docs/projeto.md` (`eon`); `applicationIdSuffix '.infotransito.homolog'` no flavor `prod` (`gal-mobile`, `TF-006`).
- **Pendências externas/runtime (`unknown` / `pending-verification`):** versões exatas do Flutter SDK em CI (`eon`/`gal-mobile`); versões transitivas de Spring/Hibernate/Spring Security no Nexus (`sefazgo-javaee:1.17.1`); versão exata do WebLogic em execução; template externo GitLab CI; auditorias de segredos sanitizados (`SEC-001` a `SEC-027`).
