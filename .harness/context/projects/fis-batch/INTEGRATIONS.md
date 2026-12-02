# FIS-BATCH (`fis-batch`) — Integrações

> **Estado da descoberta:** `completed` | **Revisão humana:** `pending`  
> **Projeto ID (`workspace.yaml`):** `fis-batch`  
> **Última inspeção:** `2026-12-02` | **Commit:** `9798afa0af329e3861b51cb2f91ed8b87b2fc666` | **Working tree:** `clean`

> **Aviso de segurança:** Não registrar credenciais, senhas, tokens, chaves de API, URLs internas com segredos ou dados sensíveis neste documento.  
> **Regra de evidência:** Integrações executadas via serviços/DAOs de `fis-domain` estão explicitamente separadas das integrações diretas desta aplicação.

## 1. Dependências de compilação

| Artefato / Projeto | Tipo | Uso (`usage`) | Escopo de busca (`search_scope`) | Status | Evidência (`path#locator`) |
|---|---|---|---|---|---|
| `br.gov.go.sefaz:fis:2.4.9` (`fis`) | `bom` | `managed-only` | `pom.xml#dependencyManagement` (divergente de `fis:2.4.12`) | `conflicting` | `projects/fis/fis-batch/pom.xml#L29,L41-L47` |
| `br.gov.go.sefaz:fis-domain:2.4.9` (`fis`) | `build` | `consumed` | Imports `br.gov.go.sefaz.fis.*` (exceto `fis.batch.*`) em `domain/src/main/java` (`43` arquivos) | `conflicting` | `fis-batch-domain/pom.xml#L19-L23` |
| `br.gov.go.sefaz:sefazgo-javaee-batch:1.17.1` | `library` | `consumed` | Imports `sefaz.javaee.batch.*` e `springframework.batch.*` em `{domain,rest}/src/main/java` (`23` arquivos) | `confirmed` | `fis-batch-domain/pom.xml#L25-L29` |
| `br.gov.go.sefaz:sefazgo-javaee-service-rest-client:1.17.1` | `library` | `no-usage-observed` | Imports `br.gov.go.sefaz.javaee.service.rest.client.*` em `{domain,rest}/src/main/java` (`0` de `92` arquivos) | `pending-verification` | `fis-batch-domain/pom.xml#L30-L34` |
| `br.gov.go.sefaz:sefazgo-javaee-security-jwt-rest:1.17.1` | `library` | `consumed` | Imports `sefaz.javaee.security.jwt.*` e `springframework.security.*` em `rest/src/main/java` (`9` arquivos) | `confirmed` | `fis-batch-rest/pom.xml#L30-L34` |
| `io.springfox:springfox-swagger2:2.8.0` / `springfox-swagger-ui:2.8.0` | `library` | `consumed` | `AppRestServiceSwaggerConfiguration` e ResourceHandlers Swagger | `confirmed` | `fis-batch-rest/pom.xml#L36-L59` |
| `com.oracle.weblogic:wls-api:12.2.1.1.0` | `runtime` (`provided`) | `consumed` | `AppBatchApplicationLifecycleListener` | `confirmed` | `fis-batch-rest/pom.xml#L60-L65` |

## 2. Integrações diretas

### 2.1 APIs e serviços expostos diretamente

| Contexto / Base Path | Protocolo | Autenticação | Status | Evidência (`path#locator`) |
|---|---|---|---|---|
| `/fis-batch/jwt/token` (`POST`) | HTTP/REST | `permitAll` (emite JWT `RS512`, `1800000 ms`) | `confirmed` | `AppRestServiceJwtSecurityConfiguration.java#L45`, `sefazgo-security-jwt.properties#L2-L12` |
| `/fis-batch/v1/job/{start,restart,stop,abandon,schedule,unschedule}` (`POST`) | HTTP/REST (JSON) | JWT `Bearer` + `@PreAuthorize("hasAnyRole('ADMIN')")` | `confirmed` | `JobOperationsRestController.java`, `ScheduleOperationsRestController.java` |
| `/fis-batch/v1/job/{running,id,schedule}` (`GET`) | HTTP/REST (JSON) | JWT `Bearer` + `@PreAuthorize("hasAnyRole('ADMIN', 'BASIC')")` | `confirmed` | `JobQueriesRestController.java`, `ScheduleQueriesRestController.java` |
| `/fis-batch/health` (`GET`) | HTTP/REST | Isento (`WebSecurity.ignoring`) | `confirmed` | `HealthCheck.java#L15-L42`, `AppRestServiceJwtSecurityConfiguration.java#L72` |
| `/fis-batch/error/{404,405,500}` e `/swagger-ui.html`, `/v2/api-docs` | HTTP/REST | Isento (`WebSecurity.ignoring`) | `confirmed` | `ErrorRestController.java`, `AppRestServiceJwtSecurityConfiguration.java#L73-L74` |

### 2.2 APIs, serviços e bancos consumidos diretamente

| Destino | Escopo | Protocolo / Client | Autenticação | Status | Evidência (`path#locator`) |
|---|---|---|---|---|---|
| Oracle FIS (`JNDI jdbc/fis`) | Aplicação (`appDataSource`) | JDBC via WebLogic JNDI | Pool JNDI WebLogic | `confirmed` | `AppDomainJobsDatabaseConfiguration.java#L18-L23` |
| Oracle SBT (`JNDI jdbc/fisbatch`) | Metadados Spring Batch (`javaeeBatchDataSource`) | JDBC via WebLogic JNDI | Pool JNDI WebLogic | `confirmed` | `AppDomainJobsDatabaseConfiguration.java#L26-L36` |
| Kibana / Graylog (`elkapp-node02.economia.go.gov.br:1515`) | Infraestrutura de logs | GELF 1.1 via Log4j2 | Não observada no XML | `confirmed` | `fis-batch-rest/src/main/resources/log4j2.xml#L9-L51` |

## 3. Integrações delegadas a bibliotecas internas

| Biblioteca interna | Recurso / Serviço delegado | Evidência indireta observada nesta aplicação | Status |
|---|---|---|---|
| `fis-domain` (`2.4.9`) | Apache Solr (parâmetros, notificações, passagens, replicação, placas, cache Detran) | `DefaultJob` (`FisParametroSolrService`), `A1`, `A2`, `A3`, `A5`, `A7`, `A8`, `A9`, `AtualizaDadosDetranItemProcessor` | `confirmed` |
| `fis-domain` (`2.4.9`) | Oracle JDBC (`UnidadeAdministrativaDAO`, `FisEquipamentoCapturaImagemDAO`, `FisGrupoEnvioAlertaDAO`, `FisInformacaoBuscaAlertaDAO`, `FisMotivoFiscalizacaoDAO`, `AlertaPlacaDAO`) | `A1`, `A2`, `B1`, `B2`, `B3`, `EquipamentoCache` | `confirmed` |
| `fis-domain` (`2.4.9`) | Apache Kafka (`SefazKafkaProducer`) | `A9EnvioRegistroPassagemKafkaJobSchedule` / `EnvioRegistroPassagemKafkaTask` | `confirmed` |
| `fis-domain` (`2.4.9`) | ONE / SOAP (`OneDistLeituraProcessamentoService`) | `A4ONEConsultaRegistrosJobSchedule` / `ONEConsultaRegistrosTask` / `ONEConsultaRegistrosProcessor` | `confirmed` |
| `fis-domain` (`2.4.9`) | PRF (`IntegracaoPRFService`) | `A3EnvioRegistroPassagemPrfJobSchedule` / `EnvioRegistroPassagemPrfTask` | `confirmed` |
| `fis-domain` (`2.4.9`) | Detran (`ConsultaInformacoesVeiculosService`, `FisControleDetranService`, `DetranService`, `OAuth2RestService`) | `A7`, `A8`, `AtualizaDadosDetranItemProcessor` | `confirmed` |
| `fis-domain` (`2.4.9`) | Telegram (`TelegramSender`) | `A2EnvioAlertasTelegramJobSchedule` / `A2EnvioAlertasTelegramTask` | `confirmed` |
| `fis-domain` (`2.4.9`) | FTP (`FtpExportaImportaEquipamentos`, `FtpClientImpl`, `FileDigest`) | `B2`, `B3`, `B4`, `B5`, `ExportaAlerta*` | `confirmed` |
| `fis-domain` (`2.4.9`) | SAS (`ImportaArquivosSASService`) | `B6ImportaArquivosSASSchedule` / `B6Task` | `confirmed` |

## 4. Consumidores conhecidos

| Consumidor (`project_id`) | Domínio | Protocolo / Contrato | Status | Evidência (`path#locator`) |
|---|---|---|---|---|
| Nenhum projeto interno do workspace INF | N/A | N/A | `confirmed` | `workspace.yaml`, `docs/DEPENDENCIES.md` |
| Operadores / monitoramento externo (`/v1/job/*`, `/health`) | `external` | HTTP/REST | `pending-verification` | `JobOperationsRestController.java`, `HealthCheck.java` |

## 5. Integrações externas ainda não verificadas e lacunas

- Contratos detalhados e eventuais diferenças de implementação entre `fis-domain:2.4.9` (consumido aqui) e `fis-domain:2.4.12` (repositório atual de `fis`) exigem verificação humana (`conflicting`).
- Integrações delegadas a `fis-domain` herdam as observações de segurança `SEC-007`, `SEC-008` e `SEC-009` (`docs/findings/SECURITY.md`).
