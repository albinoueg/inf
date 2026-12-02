# FIS — Arquitetura

> **Estado da descoberta:** `completed` | **Revisão humana:** `pending`  
> **Projeto ID (`workspace.yaml`):** `fis`  
> **Última inspeção:** `2026-12-02` | **Commit:** `eceec1be7dc328b307ec3118a1fd10572fdc0162` | **Working tree:** `clean`

## 1. Visão geral arquitetural

- **Estilo arquitetural:** aplicação web Java/Maven multi-módulo em camadas com **Spring MVC + Thymeleaf + Spring Security**, empacotada em EAR para Oracle WebLogic (`confirmed`). O módulo `fis-domain` atua simultaneamente como núcleo de domínio da aplicação web e biblioteca compartilhada para `fis-service` e `fis-batch`.
- **Tipo de empacotamento / distribuição:** `EAR` (`fis-ear.ear`, `contextRoot: /fis`) contendo `fis-web.war`, além da publicação dos artefatos Maven `fis` (POM) e `fis-domain` (JAR) no Nexus corporativo (`confirmed`).
- **Frameworks não observados no escopo analisado:** nenhuma evidência de bootstrap **Spring Boot** (`0` ocorrências) ou **Spring Batch** (`0` ocorrências) em `projects/fis/fis`.

## 2. Estrutura de módulos / diretórios

| Módulo / Diretório | Tipo / Empacotamento | Responsabilidade | Status | Evidência (`path#locator`) |
|---|---|---|---|---|
| `fis` (raiz) | Parent / BOM (`pom`) | Define Java `1.8`, versão `2.4.12`, propriedades corporativas (`sefazgo-javaee`, `portalsefaz`, `context-web=/fis`) e `dependencyManagement` para Log4j2 `2.24.3`. | `confirmed` | `projects/fis/fis/pom.xml#modules,properties,dependencyManagement` |
| `fis-domain` | Biblioteca compartilhada (`jar`) | Regras de negócio (`122` arquivos em `service`, `95` `@Service`), modelos (`357` arquivos, `18` `@SolrDocument`), persistência Oracle JDBC (`89` arquivos em `oraclerepository/jdbc`), Solr (`16` `SolrCrudRepository` + `14` `solrservice`), ONE/SOAP (`42` `one`, `156` `xsd`), FTP, Kafka, S3/OBS, Telegram e `DomainInitializer`. | `confirmed` | `projects/fis/fis/fis-domain/pom.xml`, `DomainInitializer.java` |
| `fis-security` | Biblioteca (`jar`) | Contém `FisX509AuthenticationUserDetailsService` estendendo `X509AuthenticationUserDetailsService` (`sefazgo-javaee-security-x509-portalsefaz:1.17.1`). `0` imports estáticos observados em `fis-web`. | `confirmed` | `projects/fis/fis/fis-security/pom.xml`, `FisX509AuthenticationUserDetailsService.java` |
| `fis-web` | Aplicação Web (`war`) | Controllers Spring MVC (`30` `@Controller`, `3` `@RestController`), views Thymeleaf (`views/`), relatórios Jasper, segurança web configurável (`JWT` ativo), `FisRestClient` com Hystrix e `ApplicationInitializer`. | `confirmed` | `projects/fis/fis/fis-web/pom.xml`, `ApplicationInitializer.java`, `FisWebMvcConfiguration.java` |
| `fis-ear` | Empacotamento (`ear`) | Empacota `fis-web.war` em `fis-ear.ear` com `contextRoot: /fis` e `weblogic-application.xml` priorizando `org.slf4j`. | `confirmed` | `projects/fis/fis/fis-ear/pom.xml`, `weblogic-application.xml` |

## 3. Camadas e componentes principais

- **Entrada (`fis-web`):**
  - `ApplicationInitializer` (`AbstractAnnotationConfigDispatcherServletInitializer`, mapping `/`) e `ApplicationSecurityInitializer` (`CharacterEncodingFilter` UTF-8).
  - `30` `@Controller` (alertas, antenas, consultas DF-e/NF-e/CT-e/MDF-e/PJ, divisões regionais, grupos de envio, monitoramento de equipamentos, motivos, notificações de fiscalização, regiões, relatórios, auth/user) e `3` `@RestController` (`HealthCheck` em `/health`, `ConsultaInformacoesController`, `InfoTransitoController`).
  - Servlets adicionais registrados programaticamente: `/hystrix.stream` (`HystrixMetricsStreamServlet`) e `/certificates/test` (`CertificadoDigitalTester`).
  - Tratamento global de erros via `ControllerAdviceHandler` (`@ControllerAdvice`) e `<error-page>` em `web.xml`.
- **Negócio (`fis-domain`):**
  - `122` classes em `br.gov.go.sefaz.fis.service` (`95` `@Service`), `12` validadores (`validation`), `20` conversores (`converter`), `44` enums (`enums`), `17` exceções (`exception`).
- **Persistência (`fis-domain` + `fis-web`):**
  - **Oracle JDBC (efetiva):** `FisDomainJdbcConfiguration` (`@Primary DataSource` JNDI `jdbc/fis`, `JdbcTemplate`, `@Primary DataSourceTransactionManager`, `HistoryJdbcAspect`) escaneando `br.gov.go.sefaz.fis.oraclerepository.jdbc` (`89` arquivos: `14` `impl`, `33` `mapper`, `21` `model`, `6` `dto`, `15` interfaces DAO).
  - **JPA/Hibernate (configurada, sem entidades locais):** `FisDomainJpaConfiguration` declara `Oracle12cDialect`, `WeblogicTransactionManagerLookup`, EhCache e `@EnableJpaRepositories("br.gov.go.sefaz.fis.oraclerepository.jpa")` / `setPackagesToScan("br.gov.go.sefaz.model")`, mas `oraclerepository/jpa` não existe e há `0` `@Entity` em `fis-domain/src/main/java` (`TF-011`).
  - **Datasources corporativos (`sefazgo-javaee`):** `sefazgo-repository.properties` declara `jdbc/javaee_corporativo`, `jdbc/javaee_portalsefaz`, `jdbc/javaee_cce` e `jdbc/javaee_srh`.
  - **Apache Solr (camada híbrida):** `Spring Data Solr` (`16` `SolrCrudRepository` em `repository/` + `18` `@SolrDocument` em `model/`) e `SolrJ` direto (`14` classes em `solrservice/` estendendo `AbstractSolrService<T>`, com clientes Kerberos/SPNEGO `CloudSolrClient` e Basic Auth `HttpSolrClient`).
- **Gerenciamento de estado / navegação (mobile):** N/A.

## 4. Fluxos principais observados

1. **Inicialização web (`ApplicationInitializer.getRootConfigClasses`):** carrega `DomainInitializer.getRootConfigClasses()` (`DomainServiceConfiguration`, `JaasConfiguration`, `SolrConfiguration`, `KafkaConfiguration`, `SolrKerberosConfiguration`, `SolrBasicAuthConfiguration`, `S3ServiceSefazConfiguration`), soma `FisRestTemplateConfiguration` e `RestClientServiceInitializer`, e seleciona dinamicamente a configuração de segurança conforme `sefazgo-security.properties#context.security.config.type` (`JWT` no estado atual).
2. **Inicialização compartilhada com `fis-service`:** `DomainInitializer.getRootConfigClasses()` é invocado diretamente pelo `ApplicationInitializer` do `fis-service`, propagando beans de serviço, JDBC/JPA (via `@ComponentScan` sem `basePackages` em `SolrConfiguration`), Solr, JAAS/Kerberos, Kafka e S3.
3. **Renderização web e relatórios (`FisWebMvcConfiguration`):** resolve primeiro `JasperReportsViewResolver` (`order=0`, sufixo `*-report` -> `/jasper/*.jasper`, formato PDF) e em seguida `ThymeleafViewResolver` (`order=1`, `classpath:/views/*.html` e fallback `templates/*.html`).

## 5. Decisões e padrões técnicos observados

- **Java Config integral:** sem `applicationContext.xml` ou `persistence.xml`.
- **Segurança multi-estratégia:** suporte em código a `JWT`, `PORTALSEFAZ`, `X509` e `X509_PORTALSEFAZ` (`CAS` lança `UnsupportedOperationException`).
- **Resiliência:** uso de `@HystrixCommand` (`15` arquivos em `fis-domain`, `8` em `fis-web`) e exposição de `/hystrix.stream`.
- **Descobertas arquiteturais:** `@ComponentScan` sem `basePackages` em `SolrConfiguration.java#L19` escaneia implicitamente todo o pacote `br.gov.go.sefaz.fis.config` (registrando `FisDomainJdbcConfiguration`, `FisDomainJpaConfiguration` e `TelegramBotConfiguration`); URL Solr hardcoded em `SolrConfiguration.java#L27` (`TF-012`).

## 6. Lacunas e itens pendentes

- Versões exatas de Spring Framework, Spring Security (core/web), Hibernate e Hystrix Javanica (`pending-verification`, herdadas de `sefazgo-javaee-*:1.17.1`).
- Verificação de uso efetivo em runtime do `EntityManagerFactory` configurado em `FisDomainJpaConfiguration` (ex.: se entidades são carregadas de JARs corporativos `br.gov.go.sefaz.model`).
- Diferenças arquiteturais entre `fis:2.4.9` (consumido por `fis-batch`) e `fis:2.4.12` local (`pending-verification`).
