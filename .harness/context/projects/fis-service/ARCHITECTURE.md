# FIS-SERVICE — Arquitetura

> **Estado da descoberta:** `completed` | **Revisão humana:** `pending` | **Validação formal:** `passed`  
> **Projeto ID (`workspace.yaml`):** `fis-service`  
> **Última inspeção:** `2026-12-02` | **Commit:** `6d76a4f542531022351404a4f492c5660c9400ea` | **Working tree:** `clean`

## 1. Visão geral arquitetural

- **Estilo arquitetural:** API REST em camadas baseada em **Spring MVC** (configuração Java via `AbstractAnnotationConfigDispatcherServletInitializer`), com **separação de controllers em pacotes de consultas (`queries`) e operações (`operations`)**, documentação Swagger 2 desacoplada por interfaces (`*Documentable`) e delegação de negócio/persistência ao artefato interno `fis-domain:2.4.12` (`confirmed`).
- **Tipo de empacotamento / distribuição:** **EAR** (`fis-service-ear.ear`) contendo o WAR `fis-service-rest` publicado no context root `/fis-service` em **Oracle WebLogic** (`confirmed`).
- **Esclarecimento tecnológico:** Nenhuma evidência de bootstrap Spring Boot ou uso de Spring Batch foi observada no escopo analisado (`confirmed`).

## 2. Estrutura de módulos / diretórios

| Módulo / Diretório | Tipo / Empacotamento | Responsabilidade | Status | Evidência (`path#locator`) |
|---|---|---|---|---|
| `fis-service` (raiz) | `pom` | Parent POM, propriedades Java 8 / versões (`2.4.8`, `fis:2.4.12`, `javaee:1.17.1`), BOM `fis` (`scope=import`) e distribuição Nexus. | `confirmed` | `projects/fis/fis-service/pom.xml#modules` |
| `fis-service-ear` | `ear` | Empacotamento final `fis-service-ear.ear`, `contextRoot=/fis-service` e `weblogic-application.xml` (`prefer-application-packages` para `org.slf4j`). | `confirmed` | `projects/fis/fis-service/fis-service-ear/pom.xml#build` |
| `fis-service-rest` | `war` | Camada REST principal: bootstrap Spring/Security, controllers (`queries`, `operations`, `docs`, `errors`, `health`), validadores, DTO de log mobile e descritores `web.xml`/`weblogic.xml`. | `confirmed` | `projects/fis/fis-service/fis-service-rest/pom.xml#packaging` |
| `fis-service-resources` | `jar` (padrão) | Declara Jackson `2.7.5`, Dozer `5.5.1` e `spring-boot-devtools:2.4.3` (`runtime`/`optional`); contém apenas 6 classes HR de arquétipo não importadas em `fis-service-rest`. | `confirmed` | `projects/fis/fis-service/fis-service-resources/pom.xml#dependencies` |

## 3. Camadas e componentes principais

- **Bootstrap e configuração (`br.gov.go.sefaz.fis.service.rest.config`):**
  - `ApplicationInitializer`: estende `AbstractAnnotationConfigDispatcherServletInitializer`, registra `JwtRestSecurityInitializer.getRootConfigClasses()`, `DomainInitializer.getRootConfigClasses()` (de `fis-domain`) e `RestServiceJwtSecurityConfiguration`; registra `RestServiceWebMvcConfiguration` e `RestServiceSwaggerConfiguration` no DispatcherServlet (`/`); adiciona filtro `OpenEntityManagerInViewSupport` em `onStartup`.
  - `ApplicationSecurityInitializer`: estende `AbstractSecurityWebApplicationInitializer`.
  - `RestServiceWebMvcConfiguration`: `@EnableWebMvc`, `@EnableSpringDataWebSupport`, `@EnableGlobalMethodSecurity(prePostEnabled = true)`, `@EnableAspectJAutoProxy(proxyTargetClass = true)`, `MappingJackson2HttpMessageConverter` com `RestObjectMapperFactory` + `IgnoreHibernatePropertiesInJackson`.
  - `RestServiceJwtSecurityConfiguration`: estende `JwtPortalSefazRestSecurityConfiguration`, configura JWT stateless, filtro `jwtRestGrantAuthorizationFilter()`, chave pública RSA e rotas isentas.
  - `RestServiceSwaggerConfiguration`: `@EnableSwagger2` varrendo `controller.queries` e `controller.operations`.
- **Entrada REST (`br.gov.go.sefaz.fis.service.rest.controller`):**
  - `queries/v1` (13 controllers) e `queries/v2` (6 controllers): consultas (ex.: `PlacaQueriesRestController`, `DfeQueriesRestController`, `NotificacaoFiscalizacaoQueriesRestController`, `Nfe/Cte/MdfeQueriesRestController`, `AntenaQueriesRestControllerV2`, `BlacklistQueriesRestControllerV2`, `MonitoramentoQueriesRestControllerV2`).
  - `operations/v1` (4 controllers) e `operations/v2` (2 controllers): operações de escrita/registro (`AlertaOperationsRestController`, `FiscalOperationsRestController`, `LogsAplicativoMobileRestController`, `RegistroPassagemManualController`, `DfeOperationsRestControllerV2`, `RegistroPassagemOperationsRestControllerV2`).
  - `docs/{v1,v2,v3}`: 26 interfaces Swagger (`*Documentable`) implementadas pelos controllers.
  - `errors/`: `ErrorHandlerRestController` (`@ControllerAdvice`) e `ErrorRestController`.
  - `health/`: `HealthCheck` + `FisServiceHealthChecker` (`@Component implements HealthChecker`).
- **Validação (`rest/validation`):** `ValidatorFields`, `ValidationSupport`, `NotificacaoFiscalizacaoRestValidator`, `RegistroPassagemRestValidator`.
- **Negócio e Persistência:** delegados integralmente a `br.gov.go.sefaz:fis-domain:2.4.12` (serviços `br.gov.go.sefaz.fis.service.*`, entidades/DTOs `br.gov.go.sefaz.fis.model.*`, exceções `br.gov.go.sefaz.fis.exception.*`).

## 4. Fluxos principais observados

1. Requisição HTTP chega ao WebLogic sob `/fis-service` (`fis-service-ear/pom.xml`).
2. `OpenEntityManagerInViewSupport` (Servlet filter) e cadeia Spring Security (`jwtRestGrantAuthorizationFilter`) validam o token JWT RSA via PortalSEFAZ, exceto rotas configuradas em `WebSecurity.ignoring()`.
3. O `DispatcherServlet` roteia para um `@RestController` em `queries/{v1,v2}` ou `operations/{v1,v2}` (com verificação `@PreAuthorize` quando aplicável).
4. Validadores locais verificam entrada; o controller delega a execução aos serviços de `fis-domain`.
5. Respostas são serializadas via Jackson (`IgnoreHibernatePropertiesInJackson`); exceções são interceptadas por `ErrorHandlerRestController` (`@ControllerAdvice`) e convertidas em `ResponseEntity<MensagemRetorno>`.

## 5. Achados e possíveis defeitos observados (não reproduzidos)

- `fis-service-resources` contém 6 classes HR de exemplo sem imports observados em `fis-service-rest`, e declara `dozer:5.5.1` e `spring-boot-devtools:2.4.3` com `usage: no-usage-observed` (`docs/findings/TECHNICAL-FINDINGS.md#TF-004`).
- `web.xml` mantém `<display-name>SEFAZ-GO Human Resource Service Sample Project</display-name>` e `RestServiceSwaggerConfiguration.apiInfo()` referencia propriedades `eon-service.docs.api.*` (`confirmed`).
- **Possível defeito (não reproduzido):** `RestServiceWebMvcConfiguration.MESSAGE_RESOURCE_BASE_NAME` aponta para `fis-service-messages`, divergindo do arquivo existente `fis-service-rest-messages.properties` (`docs/findings/TECHNICAL-FINDINGS.md#TF-003`).
- **Possível defeito (não reproduzido):** `ErrorHandlerRestController.handleOperationException` declara `@ExceptionHandler(OperationException.class)` com parâmetro `NotFoundException ex` (`docs/findings/TECHNICAL-FINDINGS.md#TF-002`).

## 6. Lacunas e itens pendentes

- **Reconciliado com `fis:2.4.12` (commit `eceec1be7`):** a persistência delegada em `fis-domain` foi confirmada como **Oracle Database** (`jdbc/fis` principal + `jdbc/javaee_*`) via **Spring `JdbcTemplate`** (89 arquivos + `HistoryJdbcAspect`) e **Apache Solr** (`SolrJ 8.11.1` / `Spring Data Solr 2.1.8.RELEASE`), com **0 `@Entity`** apesar de `FisDomainJpaConfiguration`; também foram confirmadas as versões transitivas de `Log4j2 2.24.3`, `Springfox 2.7.0` e `Lombok 1.18.16` (ver `.harness/context/projects/fis/ARCHITECTURE.md`).
- **Ainda pendente (`pending-verification`):** versões exatas de `Spring Framework`, `Spring Security` (core/web), `Hibernate` e `Hystrix Javanica`, herdadas transitivamente via `sefazgo-javaee-*:1.17.1` no Nexus corporativo.
