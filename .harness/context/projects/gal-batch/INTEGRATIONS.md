# FIS-INFOTRANSITO-BATCH (`gal-batch`) — Integrações

> **Estado da descoberta:** `completed` | **Revisão humana:** `pending`  
> **Projeto ID (`workspace.yaml`):** `gal-batch`  
> **Última inspeção:** `2026-12-02` | **Commit:** `998eeafd036104da4e9a8cdab4946d9c86684534` | **Working tree:** `clean`

> **Aviso de segurança:** Não registrar credenciais, senhas, tokens, chaves de API, URLs internas com segredos ou dados sensíveis neste documento.  
> **Regra de evidência:** Integrações cuja execução, datasource ou cliente reside em `gal-common` estão explicitamente separadas das integrações diretas desta aplicação.

## 1. Dependências de compilação

| Artefato / Projeto | Tipo | Uso (`usage`) | Escopo de busca (`search_scope`) | Status | Evidência (`path#locator`) |
|---|---|---|---|---|---|
| `br.gov.go.sefaz:fis-infotransito-common:1.9.1` (`gal-common`) | `bom` | `managed-only` | `pom.xml#dependencyManagement` | `confirmed` | `projects/gal/fis-infotransito-batch/pom.xml#L34-L44` |
| `br.gov.go.sefaz:fis-infotransito-common-domain:1.9.1` (`gal-common`) | `build` | `consumed` | Imports `br.gov.go.sefaz.*` de `gal-common` em `domain/src/main/java/**/*.java` (`14` arquivos) | `confirmed` | `fis-infotransito-batch-domain/pom.xml#L21-L25` |
| `br.gov.go.sefaz:sefazgo-javaee-batch:1.17.1` | `library` | `consumed` | Imports `sefaz.javaee.batch.*` e `springframework.batch.*` em `{domain,rest}/src/main/java` (`28` arquivos) | `confirmed` | `fis-infotransito-batch-domain/pom.xml#L26-L30` |
| `br.gov.go.sefaz:sefazgo-javaee-security-jwt-rest:1.17.1` | `library` | `consumed` | Imports `sefaz.javaee.security.jwt.*` e `springframework.security.*` em `rest/src/main/java` (`10` arquivos) | `confirmed` | `fis-infotransito-batch-rest/pom.xml#L33-L37` |
| `io.springfox:springfox-swagger2:2.8.0` / `springfox-swagger-ui:2.8.0` | `library` | `consumed` | Imports `springfox.*` (`1` arquivo) e ResourceHandlers Swagger | `confirmed` | `fis-infotransito-batch-rest/pom.xml#L39-L62` |
| `com.oracle.weblogic:wls-api:12.2.1.1.0` | `runtime` (`provided`) | `consumed` | Imports `weblogic.application.*` em `rest/src/main/java` (`1` arquivo) | `confirmed` | `fis-infotransito-batch-rest/pom.xml#L63-L68` |
| `junit:junit:4.13.2` / `org.mockito:mockito-core:4.11.0` | `library` (`test`) | `consumed` | `domain/src/test/java/**/*.java` (`2` arquivos, `9` `@Test`, não executados) | `confirmed` | `fis-infotransito-batch-domain/pom.xml#L31-L42` |

## 2. Integrações diretas

### 2.1 APIs e serviços expostos diretamente

| Contexto / Base Path | Protocolo | Autenticação | Status | Evidência (`path#locator`) |
|---|---|---|---|---|
| `/fis-infotransito-batch/jwt/token` (`POST`) | HTTP/REST | `permitAll` (emite JWT `RS512`, expiração `1800000 ms`) | `confirmed` | `FisInfotransitoBatchRestServiceJwtSecurityConfiguration.java#L45`, `sefazgo-security-jwt.properties#L3-L13` |
| `/fis-infotransito-batch/v1/job/{start,restart,stop,abandon,schedule,unschedule}` (`POST`) | HTTP/REST (JSON) | JWT `Bearer` + `@PreAuthorize("hasAnyRole('ADMIN')")` | `confirmed` | `JobOperationsRestController.java#L29-L103`, `ScheduleOperationsRestController.java#L29-L78` |
| `/fis-infotransito-batch/v1/job/{running,id,schedule}` (`GET`) | HTTP/REST (JSON) | JWT `Bearer` + `@PreAuthorize("hasAnyRole('ADMIN', 'BASIC')")` | `confirmed` | `JobQueriesRestController.java#L25-L64`, `ScheduleQueriesRestController.java#L25-L53` |
| `/fis-infotransito-batch/health` (`GET`) | HTTP/REST | Isento (`WebSecurity.ignoring`) | `confirmed` | `HealthController.java#L13-L35`, `FisInfotransitoBatchRestServiceJwtSecurityConfiguration.java#L69-L70` |
| `/fis-infotransito-batch/error/{404,405,500}` e `/swagger-ui.html`, `/v2/api-docs` | HTTP/REST | Isento (`WebSecurity.ignoring`) | `confirmed` | `ErrorRestController.java#L14-L30`, `FisInfotransitoBatchRestServiceSwaggerConfiguration.java#L36` |

### 2.2 APIs, serviços e bancos consumidos diretamente

| Destino | Escopo | Protocolo / Client | Autenticação | Status | Evidência (`path#locator`) |
|---|---|---|---|---|---|
| Oracle SBT (`JNDI jdbc/tae_bach`) | Banco de metadados Spring Batch (`SBT_JOB_INSTANCE`, etc.) | JDBC via WebLogic JNDI (`javaeeBatchDataSource` / `sbtJdbcTemplate`) | Pool JNDI WebLogic | `confirmed` | `FisInfotransitoBatchDomainJobsDatabaseConfiguration.java#L18-L29`, `DatabaseConnectionCheckTasklet.java#L16-L17` |
| Filesystem local (`${path.arquivos.temp}/credenciamento-gal` ou `java.io.tmpdir`) | Local | `java.nio.file.Files` + `FlatFileItemReader` (UTF-8) | Permissão de sistema operacional | `confirmed` | `CredenciamentoArquivoFtpService.java#L37-L97`, `CredenciamentoArquivoReader.java#L24-L29` |
| Kibana / Graylog (`elkapp-node02.economia.go.gov.br:1515`) | Infraestrutura de logs | GELF 1.1 via Log4j2 (`facility=${logs.facility}`) | Não observada no XML | `confirmed` | `fis-infotransito-batch-rest/src/main/resources/log4j2.xml#L9-L52` |

## 3. Integrações delegadas a bibliotecas internas

| Biblioteca interna | Recurso / Serviço delegado | Evidência indireta observada nesta aplicação | Status |
|---|---|---|---|
| `gal-common` (`1.9.1`) | Oracle TAE/GEN (`JNDI jdbc/tae`, JPA/Hibernate + `JdbcTemplate`) | `FisInfotransitoCommonInitializer`, `@EnableJpaRepositories`, `CredenciamentoCargaJdbcRepository`, `Tae*`/`Gen*` repositories e `DatabaseConnectionCheckTasklet` (`jdbcTemplate`) | `confirmed` |
| `gal-common` (`1.9.1`) | FTP Mainframe (`/fis/Dados_Mainframe/CREDW0000_yyyyMMdd.txt`) | `CredenciamentoArquivoFtpService` injeta `FtpClient` e propriedades `ftp-url`, `ftp-user`, `ftp-password` de `FisInfotransitoCommonPropertiesSupport` | `confirmed` |
| `gal-common` (`1.9.1`) | API CAD / Receita Federal (RFB/RFE e cadastro GEN) | `PessoaNaoEncontradaServiceImpl` e `A1VerificarPessoaNaoEncontradaNaRfbJob` injetam `IntegracaoCADService` | `confirmed` |
| `gal-common` (`1.9.1`) | SMTP / Templates de e-mail | `A1VerificarPessoaNaoEncontradaNaRfbJob` injeta `EnvioTermoApreeensaoEmailService` | `confirmed` |

## 4. Consumidores conhecidos

| Consumidor (`project_id`) | Domínio | Protocolo / Contrato | Status | Evidência (`path#locator`) |
|---|---|---|---|---|
| Nenhum projeto interno do workspace INF | N/A | N/A | `confirmed` | `workspace.yaml`, `docs/DEPENDENCIES.md` |
| Operadores / ferramentas externas (API `/v1/job/*` e `/health`) | `external` | HTTP/REST (JWT) | `pending-verification` | `JobOperationsRestController.java`, `HealthController.java` |

## 5. Integrações externas ainda não verificadas e lacunas

- Origem operacional/agendamento do arquivo `CREDW0000_yyyyMMdd.txt` no servidor FTP `/fis/Dados_Mainframe` (Mainframe externo) — contrato verificado apenas no layout posicional de `130` caracteres em `CredenciamentoArquivoProcessor.java` (`pending-verification`).
- Eventuais consumidores externos (ex.: monitoramento Big-IP no `/health`, consoles administrativos chamando `/v1/job/*`) não são verificáveis apenas pelo código-fonte (`pending-verification`).
- As integrações HTTP/FTP/SMTP delegadas a `gal-common` herdam as observações de segurança `SEC-011` e `SEC-012` documentadas em `docs/findings/SECURITY.md`.
