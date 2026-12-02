# FIS-INFOTRANSITO-COMMON (`gal-common`) — Integrações

> **Estado da descoberta:** `completed` | **Revisão humana:** `pending`  
> **Projeto ID (`workspace.yaml`):** `gal-common`  
> **Última inspeção:** `2026-12-02` | **Commit:** `c90bb7d5d40b918dcd2a5ca0094ea18472394bb3` | **Working tree:** `clean`

> **Aviso de segurança:** Não registrar credenciais, senhas, tokens, chaves de API, URLs internas com segredos ou dados sensíveis neste documento.  
> **Regra de evidência:** Classificações de `usage` refletem busca estática no escopo documentado; `no-usage-observed` não comprova desnecessidade em runtime.

## 1. Dependências de compilação

| Artefato / Projeto | Tipo | Uso (`usage`) | Escopo de busca (`search_scope`) | Status | Evidência (`path#locator`) |
|---|---|---|---|---|---|
| `br.gov.go.sefaz:sefazgo-javaee-domain:1.17.1` | `library` | `consumed` | `imports br.gov.go.sefaz.javaee.*` em `src/main/java/**/*.java` (`35` arq.) | `confirmed` | `fis-infotransito-common-domain/pom.xml#L19-L23` |
| `br.gov.go.sefaz:sefazgo-javaee-domain-historico:1.17.1` | `library` | `consumed` | `imports br.gov.go.sefaz.javaee.repository.history.*` em `src/main/java/**/*.java` (`26` arq.) | `confirmed` | `fis-infotransito-common-domain/pom.xml#L24-L28` |
| `br.gov.go.sefaz:portalsefaz-apps-web-client:1.22.1` | `library` | `consumed` | `imports br.gov.go.sefaz.portalsefaz.*` em `src/main/java/**/*.java` (`2` arq.) | `confirmed` | `fis-infotransito-common-domain/pom.xml#L29-L33` |
| `br.gov.go.sefaz:sefazgo-javaee-web-thymeleaf:1.17.1` | `library` | `consumed` | `imports org.thymeleaf.*` em `src/main/java/**/*.java` (`2` arq.) | `confirmed` | `fis-infotransito-common-domain/pom.xml#L34-L44` |
| `br.gov.go.sefaz:sefazgo-ucm-oracle:1.3.1` e `sefazgo-ucm-api:1.3.1` | `library` | `consumed` | `imports br.gov.go.sefaz.ucm.*` em `src/main/java/**/*.java` (`3` arq.) | `confirmed` | `fis-infotransito-common-domain/pom.xml#L46-L75` |
| `br.gov.go.sefaz:crede-core-lib-model:1.0.37` | `library` | `consumed` | `imports br.gov.go.sefaz.crede.*` em `src/main/java/**/*.java` (`3` arq.) | `confirmed` | `fis-infotransito-common-domain/pom.xml#L178-L188` |
| `org.projectlombok:lombok:1.18.16` (`scope: compile`) | `library` | `consumed` | `imports lombok.*` em `src/main/java/**/*.java` (`273` arq.) | `confirmed` | `fis-infotransito-common-domain/pom.xml#L172-L177` |
| `com.netflix.hystrix:hystrix-metrics-event-stream:1.5.12` | `library` | `consumed` | `imports com.netflix.hystrix.*` / `@HystrixCommand` em `src/main/java/**/*.java` (`12` arq.) | `confirmed` | `fis-infotransito-common-domain/pom.xml#L88-L110` |
| `net.sf.jasperreports:jasperreports:6.15.0` *(parent prop `6.3.0`)* | `library` | `consumed` | `imports net.sf.jasperreports.*` em `src/main/java/**/*.java` (`4` arq.) | `conflicting` | `fis-infotransito-common-domain/pom.xml#L128-L166` vs `pom.xml#L28` |
| `commons-net:commons-net:3.6` | `library` | `consumed` | `imports org.apache.commons.net.*` em `src/main/java/**/*.java` (`3` arq.) | `confirmed` | `fis-infotransito-common-domain/pom.xml#L117-L121` |
| `org.json:json:20180813` | `library` | `consumed` | `imports org.json.*` em `src/main/java/**/*.java` (`5` arq.) | `confirmed` | `fis-infotransito-common-domain/pom.xml#L122-L126` |
| `org.apache.logging.log4j:log4j-{core,api,slf4j-impl}:2.24.3` | `bom` | `managed-only` | `dependencyManagement` + `imports org.apache.logging.log4j.*` (`35` arq.) | `confirmed` | `pom.xml#L36-L54` |
| `org.mapstruct:mapstruct:1.4.2.Final` | `library` | `no-usage-observed` | `imports org.mapstruct.*` e `@Mapper` em `src/main/java` e `src/test/java` (`0` ocorr.) | `pending-verification` | `fis-infotransito-common-domain/pom.xml#L167-L171` |
| `com.google.code.gson:gson:2.2.4` | `library` | `no-usage-observed` | `imports com.google.gson.*` em `src/main/java` e `src/test/java` (`0` ocorr.) | `pending-verification` | `fis-infotransito-common-domain/pom.xml#L112-L116` |
| `junit:junit:4.13.2` e `org.mockito:mockito-core:4.11.0` (`test`) | `library` | `consumed` | `src/test/java/**/*.java` (`21` arq. JUnit / `4` arq. Mockito) | `confirmed` | `fis-infotransito-common-domain/pom.xml#L76-L87` |

## 2. Integrações diretas

### 2.1 APIs e serviços expostos diretamente

| Contexto / Base Path | Protocolo | Autenticação | Status | Evidência (`path#locator`) |
|---|---|---|---|---|
| N/A (biblioteca JAR sem camada web/REST própria) | N/A | N/A | `confirmed` | `pom.xml#L7`, `fis-infotransito-common-domain/pom.xml#L9`, ausência de `@Controller`/`@RestController`/`web.xml` |

### 2.2 APIs, serviços e bancos consumidos diretamente

| Destino | Escopo | Protocolo / Client | Autenticação | Status | Evidência (`path#locator`) |
|---|---|---|---|---|---|
| **Oracle Database** (`jdbc/tae`) | Corporativo / Banco | JNDI + JPA/Hibernate (`Oracle12cDialect`) + `JdbcTemplate` | Pool JNDI WebLogic | `confirmed` | `FisInfotransitoCommonJpaConfiguration.java#L41-L45`, `FisInfotransitoCommonJdbcConfiguration.java#L27-L31` |
| **WSO2 — API XML DocFis** (NFe, CTe, MDFe) e **NFeWeb DANFE PDF** | Externo / Corporativo | HTTP/REST (`documentoFiscalRestTemplate` / `RestTemplate`, `@HystrixCommand`) | Basic auth -> Bearer token via `GetTokenWSO2UtilImpl` | `confirmed` | `Consulta{Nfe,Cte,Mdfe}PorChaveWso2ServiceImpl.java`, `BaixarPdfNfeServiceImpl.java`, `GetTokenWSO2UtilImpl.java#L24-L38` |
| **Portal SEFAZ** (auth usuário/sistema e responsáveis) | Externo / Corporativo | HTTP/REST (`RestTemplateBuilder` / `RestTemplate`) | JWT / credenciais (`portalsefaz-apps-web-client`) | `confirmed` | `IntegracaoPortalSefazImpl.java#L28-L45`, `IntegracaoPortalSefazCADServiceImpl.java#L43-L111` |
| **CAD** (Cadastro RFB/GEN Pessoa Física, Jurídica, Empresa) | Externo / Corporativo | HTTP/REST (`RestTemplate`) | JWT obtido via Portal SEFAZ (`authSistemaJwt`) | `confirmed` | `IntegracaoCADServiceImpl.java#L46-L200` |
| **CCE / SOFIA / InfoTrânsito** (Contribuintes e sócios) | Externo / Corporativo | HTTP/REST (`cceRestTemplate`, `@HystrixCommand`) | Header `Authorization` (`cce.contribuinte.authorization`) | `confirmed` | `RestTemplateCceContribuinteClient.java#L65-L139` |
| **CRED-E** (Consulta de Autos de Infração) | Externo / Corporativo | HTTP/REST (`credeRestTemplate`, `crede-core-lib-model`) | Token via `CredeTokenPortalServiceImpl` | `confirmed` | `RestTemplateCredeAutosClient.java#L48-L70`, `ConsultaAutosInfracaoServiceImpl.java` |
| **Oracle UCM / WebCenter Content** | Externo / Corporativo | Oracle IDC (`OracleUcmDocumentRepository`) | Usuário/IDC (`ucm.properties`) | `confirmed` | `OracleWebcontentManagerConfiguration.java#L20-L32`, `PersistenciaDeArquivosServiceImpl.java#L44-L49` |
| **Servidor FTP** | Externo / Corporativo | FTP (`org.apache.commons.net.ftp.FTPClient`) | Usuário/senha (`ftp.properties`) | `confirmed` | `FtpClientImpl.java#L20-L87`, `PersistenciaDeArquivosServiceImpl.java#L49` |
| **Servidor SMTP** | Externo / Corporativo | SMTP (`JavaMailSenderImpl` + Thymeleaf HTML) | Usuário/senha/STARTTLS (`smtp.properties`) | `confirmed` | `MailSenderConfiguration.java#L20-L36`, `MailServiceImpl.java#L24` |
| **DTE** (Domicílio Tributário Eletrônico) | Corporativo / Banco | Persistência em tabelas `DTE_*` e `TAE_COMUNICADO_ELETRONICO_DTE` | Pool JNDI `jdbc/tae` + parâmetros `dte.properties` | `confirmed` | `IntegracaoDteServiceImpl.java#L188`, `service/dte/impl/*`, `dte/*` |

## 3. Integrações delegadas a bibliotecas internas

| Biblioteca interna | Recurso / Serviço delegado | Evidência indireta observada nesta aplicação | Status |
|---|---|---|---|
| `sefazgo-javaee-domain:1.17.1` *(corporativa Nexus)* | Domínio corporativo (`CorporativoDomainInitializer`) e cliente REST corporativo (`RestClientServiceInitializer`) | Registrados em `FisInfotransitoCommonInitializer.java#L15,L29` | `confirmed` |
| `sefazgo-javaee-domain-historico:1.17.1` *(corporativa Nexus)* | Persistência de auditoria/histórico JPA e JDBC | `HistoryJpaAspect` e `HistoryJdbcAspect` em `FisInfotransitoCommonJpaConfiguration.java#L105` e `FisInfotransitoCommonJdbcConfiguration.java#L52` | `confirmed` |

## 4. Consumidores conhecidos

| Consumidor (`project_id`) | Domínio | Protocolo / Contrato | Status | Evidência (`path#locator`) |
|---|---|---|---|---|
| `gal-service` | `gal` | `build` — `fis-infotransito-common-domain:1.9.1` + `FisInfotransitoCommonInitializer` | `confirmed` | `projects/gal/fis-infotransito-service/pom.xml#L25`, `FisInfotransitoServiceDomainInitializer.java#L9` |
| `gal-web` | `gal` | `build` — `fis-infotransito-common-domain:1.9.1` + `FisInfotransitoCommonInitializer` | `confirmed` | `projects/gal/fis-infotransito-web/pom.xml#L26`, `FisInfotransitoWebDomainInitializer.java#L11` |
| `gal-batch` | `gal` | `build` — `fis-infotransito-common-domain:1.9.1` + `FisInfotransitoCommonInitializer` | `confirmed` | `projects/gal/fis-infotransito-batch/pom.xml#L26`, `FisInfotransitoBatchDomainInitializer.java#L16` |

## 5. Integrações externas ainda não verificadas e lacunas

- Contratos completos (schemas de erro, rate limits, SLA) das APIs externas WSO2, CAD, CCE/SOFIA, CRED-E e Portal SEFAZ (`pending-verification` — sem acesso a ambientes externos).
- Conteúdo efetivo dos 8 arquivos de filtro em `src/main/filters/` (`pending-verification` — não inspecionados por política de segurança).
- Eventual impacto da desabilitação de validação SSL/TLS (`FisInfotransitoCommonServiceConfiguration` e `RestTemplateBuilder`) nas chamadas dos três consumidores (`SEC-011`).
