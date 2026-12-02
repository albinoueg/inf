# FIS — Integrações

> **Estado da descoberta:** `completed` | **Revisão humana:** `pending`  
> **Projeto ID (`workspace.yaml`):** `fis`  
> **Última inspeção:** `2026-12-02` | **Commit:** `eceec1be7dc328b307ec3118a1fd10572fdc0162` | **Working tree:** `clean`

> **Aviso de segurança:** Nenhuma credencial, senha, token, chave privada ou valor de arquivo `.filter` é reproduzido neste documento.  
> **Regra de evidência:** Dependências com `no-usage-observed` indicam apenas ausência de imports estáticos no escopo inspecionado, não comprovando desnecessidade em runtime.

## 1. Dependências de compilação

| Artefato / Projeto | Tipo | Uso (`usage`) | Escopo de busca (`search_scope`) | Status | Evidência (`path#locator`) |
|---|---|---|---|---|---|
| `br.gov.go.sefaz:fis-domain:2.4.12` | `build` (intra-projeto) | `consumed` | `fis-web/pom.xml`, `fis-security/pom.xml` e imports em `fis-web` | `confirmed` | `projects/fis/fis/fis-web/pom.xml#dependencies` |
| `br.gov.go.sefaz:fis-security:2.4.12` | `build` (intra-projeto) | `no-usage-observed` | busca por `br.gov.go.sefaz.fis.security` em `fis-web/src/main/java` (`0` ocorrências) | `confirmed` | `projects/fis/fis/fis-web/pom.xml#dependencies` |
| `br.gov.go.sefaz:fis-web:2.4.12` | `build` (intra-projeto) | `consumed` | `fis-ear/pom.xml#dependencies` (`type=war`) | `confirmed` | `projects/fis/fis/fis-ear/pom.xml#dependencies` |
| `org.apache.logging.log4j:log4j-*:2.24.3` | `bom` / `library` | `managed-only` | `pom.xml#dependencyManagement` + imports `org.apache.logging.log4j` | `confirmed` | `projects/fis/fis/pom.xml#dependencyManagement` |
| `br.gov.go.sefaz:sefazgo-javaee-*:1.17.1` | `library` | `consumed` | `fis-domain`, `fis-web`, `fis-security` POMs e classes Java | `confirmed` | `projects/fis/fis/pom.xml#properties` |
| `br.gov.go.sefaz:portalsefaz-*:1.22.0 / 1.22.1` | `library` | `consumed` | `fis-domain/pom.xml`, `fis-web/pom.xml` e segurança web | `confirmed` | `projects/fis/fis/fis-web/pom.xml#dependencies` |
| `spring-data-solr:2.1.8.RELEASE` / `solr-solrj:8.11.1` | `library` | `consumed` | `fis-domain/pom.xml`, `repository/` (`16`) e `solrservice/` (`14`) | `confirmed` | `projects/fis/fis/fis-domain/pom.xml#dependencies` |
| `axis2-*:1.7.6` / `xmlbeans:2.6.0` | `library` | `consumed` | `fis-domain/pom.xml`, `one/` (`19`) e `xsd/` (`93`) | `confirmed` | `projects/fis/fis/fis-domain/pom.xml#dependencies` |
| `org.apache.kafka:connect-api:2.1.0` | `library` | `consumed` | `fis-domain/pom.xml` e imports `org.apache.kafka` (`4`) | `confirmed` | `projects/fis/fis/fis-domain/pom.xml#dependencies` |
| `springfox-swagger{2,-ui}:2.7.0` | `library` | `consumed` | `fis-domain/pom.xml`; `0` `io.springfox`, `3` `io.swagger` (transitivamente em `fis-service`) | `confirmed` | `projects/fis/fis/fis-domain/pom.xml#dependencies` |
| `net.sf.jasperreports:jasperreports:6.15.0 / 6.3.0` | `library` | `consumed` | `fis-domain/pom.xml` (`6.15.0`, `5`) vs `fis-web/pom.xml` (`6.3.0`, `1`) | `conflicting` | `projects/fis/fis/fis-domain/pom.xml`, `fis-web/pom.xml` |
| `org.projectlombok:lombok:1.18.16` | `library` | `consumed` | `fis-domain/pom.xml` e `7` arquivos em `fis-domain` | `confirmed` | `projects/fis/fis/fis-domain/pom.xml#dependencies` |
| `com.netflix.hystrix:hystrix-metrics-event-stream:1.5.12` | `library` | `consumed` | `fis-web/pom.xml`, `ApplicationInitializer` e `@HystrixCommand` | `confirmed` | `projects/fis/fis/fis-web/pom.xml#dependencies` |
| `org.springframework.security:spring-security-config:4.2.2.RELEASE` | `library` | `consumed` | `fis-web/pom.xml` e classes `*SecurityConfiguration` | `confirmed` | `projects/fis/fis/fis-web/pom.xml#dependencies` |
| `economia-s3-obs:1.0.0.RC01-SNAPSHOT` / `templates-thymeleaf:1.0.0.RC1-SNAPSHOT` | `library` | `consumed` | `S3ServiceSefazConfiguration`, `FisWebMvcConfiguration` | `confirmed` | `fis-domain/pom.xml`, `fis-web/pom.xml` |
| `java-telegram-bot-api:7.2.1` | `library` | `consumed` | `TelegramBotConfiguration` (`2` arquivos em `fis-domain`) | `confirmed` | `projects/fis/fis/fis-domain/pom.xml#dependencies` |
| `org.springframework:spring-jms:3.2.12.RELEASE` | `library` | `no-usage-observed` | busca por `org.springframework.jms` em `fis-domain` e `fis-web` (`0`) | `confirmed` | `projects/fis/fis/fis-domain/pom.xml#dependencies` |
| `org.apache.poi:poi:3.17` / `poi-ooxml:3.12` | `library` | `no-usage-observed` | busca por `org.apache.poi` em `fis-domain` e `fis-web` (`0`) | `conflicting` | `projects/fis/fis/fis-domain/pom.xml#dependencies` |
| `ca.juliusdavies:not-yet-commons-ssl:0.3.9` | `library` | `no-usage-observed` | busca por `ca.juliusdavies`/`org.apache.commons.ssl` em `fis-domain` (`0`) | `confirmed` | `projects/fis/fis/fis-domain/pom.xml#dependencies` |

## 2. Integrações diretas

### 2.1 APIs e serviços expostos diretamente

| Contexto / Base Path | Protocolo | Autenticação | Status | Evidência (`path#locator`) |
|---|---|---|---|---|
| `/fis/*` (interface web MVC + Thymeleaf + relatórios) | HTTP/HTTPS | JWT PortalSEFAZ (ativo) / PORTALSEFAZ / X509 / X509_PORTALSEFAZ + `@PreAuthorize` | `confirmed` | `fis-ear/pom.xml#contextRoot`, `FisWebJwtSecurityConfiguration.java` |
| `/fis/health` (`HealthCheck`) | HTTP/REST | Isento em `WEB_IGNORING_PATHS` (`/health/**`) | `confirmed` | `HealthCheck.java#@RequestMapping`, `WebConfigurationParameters.java` |
| `ConsultaInformacoesController` e `InfoTransitoController` (`@RestController`) | HTTP/REST | Spring Security (conforme modo ativo) | `confirmed` | `fis-web/.../controller/infotransito/` |
| `/fis/hystrix.stream` | HTTP (SSE) | `permitAll()` em `FisWebJwtSecurityConfiguration` e `FisWebPortalSefazSecurityConfiguration` | `confirmed` | `ApplicationInitializer.java#L169-170`, `FisWebJwtSecurityConfiguration.java#L54` |
| `/fis/certificates/test` (`CertificadoDigitalTester`) | HTTP/HTTPS | Servlet registrado em `ApplicationInitializer` | `confirmed` | `ApplicationInitializer.java#L173-174` |

### 2.2 APIs, serviços e bancos consumidos diretamente

| Destino | Escopo | Protocolo / Client | Autenticação | Status | Evidência (`path#locator`) |
|---|---|---|---|---|---|
| Oracle Database (`jdbc/fis`) | Interno SEFAZ | JNDI / Spring `JdbcTemplate` (+ config JPA) | Pool WebLogic | `confirmed` | `FisDomainJdbcConfiguration.java#dataSource` |
| Apache Solr (HTTP, Cloud/TDP, Cloudera) | Interno SEFAZ | `Spring Data Solr` + `SolrJ` (`CloudSolrClient`/`HttpSolrClient`) | Kerberos/SPNEGO, Basic Auth ou sem auth | `confirmed` | `SolrConfiguration.java`, `SolrKerberosConfiguration.java`, `SolrBasicAuthConfiguration.java`, `AbstractSolrService.java` |
| Apache Kafka | Interno SEFAZ | `KafkaProducer<String, String>` | `SASL_PLAINTEXT` + Kerberos JAAS | `confirmed` | `KafkaConfiguration.java`, `JaasConfiguration.java` |
| ONE (Operador Nacional dos Estados) | Externo | SOAP (`Axis2` + `XMLBeans` + SSL/keystore) | Certificado / Keystore (`one-socket-factory`) | `confirmed` | `fis-domain/pom.xml#profiles`, `br.gov.go.sefaz.fis.one`, `resources/services/*.wsdl` |
| Detran (WSO2 + API direta) | Externo | HTTP/REST | OAuth2/Consumer Key + Bearer Token | `confirmed` | `fis-domain/pom.xml#profiles (wso2.detran.*, detran.*)` |
| PRF | Externo | HTTP/REST | Authorization Key | `confirmed` | `fis-domain/pom.xml#profiles (prf.*)` |
| DF-e / API-FIS-DOC / API-XML-DOC-FIS / NFeWeb (DANFE EON) | Interno SEFAZ | HTTP/REST | Token / Authorization Header | `confirmed` | `fis-domain/pom.xml#profiles (url.consulta.*)` |
| CCE / CCE Sócios / CAD API | Interno SEFAZ | HTTP/REST | Token (`cce.token.consulta.cnpj`) | `confirmed` | `fis-domain/pom.xml#profiles (cce.*, url.cad.api)` |
| Google Maps / Geocoding / Reverse Geocoding | Externo | HTTP/REST (`GeocodingRestClientImpl`) | API Key (`google.api.key`) | `confirmed` | `GeocodingRestClientImpl.java`, `fis-domain/pom.xml#profiles` |
| Google FCM (Android/iOS) e EON Push Notification | Externo / Intra-domínio | HTTP/REST | FCM Server Key | `confirmed` | `fis-domain/pom.xml#profiles (google.fcm.*, eon.service.url.push.notification)` |
| Servidor FTP (blacklist, alertas, equipamentos) | Interno/Externo | FTP (`commons-net`) | Usuário/Senha (`ftp.*`) | `confirmed` | `br.gov.go.sefaz.fis.ftp.*`, `fis-domain/pom.xml#profiles` |
| Object Storage S3/OBS | Interno/Externo | `ObsS3ServiceAdapter` (`economia-s3-obs`) | Access Key / Secret Key | `confirmed` | `S3ServiceSefazConfiguration.java` |
| Telegram Bot API | Externo | `com.pengrad.telegrambot.TelegramBot` | Bot Token (`EnumInfoTelegram.BOT_TOKEN`) | `confirmed` | `TelegramBotConfiguration.java` |
| PortalSEFAZ (login, preAuth, logout, identificação pessoa) | Interno SEFAZ | `portalsefaz-apps-web-client` + JWT RSA | Cookie JWT / Chave pública RSA | `confirmed` | `sefazgo-security.properties`, `FisWebJwtSecurityConfiguration.java` |
| Serviço REST configurado em `FisRestClient` | Interno SEFAZ | `RestTemplate` + `@HystrixCommand` + JWT | `JwtAuthorizationTokenClientFactory` | `confirmed` | `FisRestClient.java`, `FisRestTemplateConfiguration.java` |

## 3. Integrações delegadas a bibliotecas internas

| Biblioteca interna | Recurso / Serviço delegado | Evidência indireta observada nesta aplicação | Status |
|---|---|---|---|
| `br.gov.go.sefaz:sefazgo-javaee-*:1.17.1` | Datasources corporativos (`jdbc/javaee_corporativo`, `jdbc/javaee_portalsefaz`, `jdbc/javaee_cce`, `jdbc/javaee_srh`), histórico JDBC/JPA e fluxos de segurança X509/PortalSEFAZ | `fis-web/src/main/resources/sefazgo-repository.properties`, `HistoryJdbcAspect`, `ApplicationInitializer.java` | `confirmed` |

## 4. Consumidores conhecidos

| Consumidor (`project_id`) | Domínio | Protocolo / Contrato | Status | Evidência (`path#locator`) |
|---|---|---|---|---|
| `fis-service` | `fis` | Maven BOM `br.gov.go.sefaz:fis:2.4.12` + `fis-domain:2.4.12` | `confirmed` | `projects/fis/fis-service/pom.xml`, `fis-service-rest/pom.xml` |
| `fis-batch` | `fis` | Maven BOM `br.gov.go.sefaz:fis:2.4.9` + `fis-domain:2.4.9` | `conflicting` | `projects/fis/fis-batch/pom.xml#L29-48`, `fis-batch-domain/pom.xml#L21-22` |

## 5. Integrações externas ainda não verificadas e lacunas

- Contratos detalhados (schemas/endpoints) dos serviços externos consumidos por `fis-domain` (ONE, Detran, PRF, DF-e, CCE, CAD, S3/OBS) não foram validados contra ambientes vivos (`pending-verification`).
- Alvo efetivo das propriedades `fis.client.resource.application.*` usadas por `FisRestClient` depende do arquivo `fis-client.properties` (não inspecionado por conter possíveis credenciais) (`pending-verification`).
- Integração com `fis-batch` utiliza `fis:2.4.9`; compatibilidade com `2.4.12` não foi verificada (`conflicting`).
