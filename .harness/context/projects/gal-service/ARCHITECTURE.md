# FIS-INFOTRANSITO-SERVICE (`gal-service`) — Arquitetura

> **Estado da descoberta:** `completed` | **Revisão humana:** `pending` | **Validação formal:** `passed`  
> **Projeto ID (`workspace.yaml`):** `gal-service`  
> **Última inspeção:** `2026-12-02` | **Commit:** `cc2b151d7090c0e15c6b85997bb4bd687104ca49` | **Working tree:** `clean`

## 1. Visão geral arquitetural

- **Estilo arquitetural (`confirmed`):** API REST corporativa multi-módulo em **Spring MVC + Spring Security JWT** com **Java Config** (sem Spring Boot, sem EJB, sem JAX-RS real), delegando domínio, entidades JPA, repositórios e integrações externas corporativas à biblioteca compartilhada `gal-common`.
- **Tipo de empacotamento / distribuição (`confirmed`):** EAR (`fis-infotransito-service-ear.ear`) contendo `fis-infotransito-service-rest.war` sob `contextRoot=/infotransito-service` para **Oracle WebLogic**.

## 2. Estrutura de módulos / diretórios

| Módulo / Diretório | Tipo / Empacotamento | Responsabilidade | Status | Evidência (`path#locator`) |
|---|---|---|---|---|
| `fis-infotransito-service` | `parent` (`pom`) | POM pai: versão `1.8.1`, Java `1.8`, `context-service=/infotransito-service`, BOM `fis-infotransito-common:1.9.1` | `confirmed` | `projects/gal/fis-infotransito-service/pom.xml#L5-L57` |
| `fis-infotransito-service-domain` | `domain` (`jar`) | `100` arquivos Java (`49 @Service`, `5` DTOs SEFAZ, bootstrap `FisInfotransitoServiceDomainInitializer`, bean `ecmExecutor`) e `2` testes (`12 @Test`) | `confirmed` | `fis-infotransito-service-domain/pom.xml`; `FisInfotransitoServiceDomainServiceConfiguration.java` |
| `fis-infotransito-service-rest` | `rest-api` (`war`) | `44` arquivos Java (`17 @RestController`, `ErrorRestController`, `ErrorHandlerRestController`, segurança JWT, Swagger 2, `2` DTOs, `1` mapper), descritores `web.xml`/`weblogic.xml`, chaves RSA `.der` e `5` arquivos de teste (`16 @Test`) | `confirmed` | `fis-infotransito-service-rest/pom.xml`; `ApplicationInitializer.java`; `weblogic.xml` |
| `fis-infotransito-service-ear` | `ear` (`ear`) | Empacotamento `fis-infotransito-service-ear.ear` com `fis-infotransito-service-rest.war` em `/infotransito-service` | `confirmed` | `fis-infotransito-service-ear/pom.xml#L10-L54` |

## 3. Camadas e componentes principais

- **Bootstrap e configuração (`confirmed`):**
  - `ApplicationInitializer` (`AbstractAnnotationConfigDispatcherServletInitializer`) carrega no Root Context: `JwtRestSecurityInitializer` → `FisInfotransitoServiceDomainInitializer` (que encadeia `FisInfotransitoCommonInitializer` de `gal-common` + `FisInfotransitoServiceDomainServiceConfiguration`) → `RestServiceJwtSecurityConfiguration`.
  - No Servlet Context: `RestServiceWebMvcConfiguration` (`@EnableWebMvc`, `@EnableSpringDataWebSupport`, `@EnableGlobalMethodSecurity(prePostEnabled = true)`, `@EnableAspectJAutoProxy(proxyTargetClass = true)`) e `RestServiceSwaggerConfiguration` (`@EnableSwagger2`).
  - `onStartup` registra `OpenEntityManagerInViewSupport.addFilter(...)`.
  - `ApplicationSecurityInitializer` registra a cadeia de filtros do Spring Security.
- **Entrada REST (`confirmed` — `17 @RestController` + `1 @Controller`):**
  - **v1 (`8` controllers):** `ApplicationAuthRestController` (`/v1/auth/usuario`), `AutosInfracaoContribuinteController` (`/v1/contribuintes/autos-infracao`), `CnpjCpfStadualRegisterController` (`/v1/consultar-cnpj-cpf-inscricao-estadual`), `ConsultaContribuinteCceController` (`/v1/cce/contribuintes`), `ConsultaContribuinteController` (`/v1/consulta-contribuinte`), `LogsMobileController` (`/v1/logs-erro-aplicativo`), `MinutaController` (`/v1/minutas`), `NcmController` (`/v1/consultar-ncm`).
  - **v2 (`8` controllers):** `ConsultaDocumentoFiscalController` (`/v2/consulta-documento-fiscal`), `ConsultaDocumentosController` (`/v2/consulta-documentos`), `InformacoesBasicasController` (`/v2/informacoes-basicas`, 12 endpoints GET), `MinutaControllerV2` (`/v2/minutas`, 8 endpoints), `SefazController` (`/v2/sefaz`, 3 endpoints), `TermoControllerV2` (`/v2/termos`, 5 endpoints), `TermoLiberacaoController` (`/v2/termos-liberacao`, 8 endpoints), `TipoVeiculoPadraoSeedController` (`/v2/seed/tipos-veiculo-padrao`, 1 endpoint POST).
  - **Infraestrutura (`2`):** `HealthController` (`/health`, estendendo `HealthRestController` com `AppDatasourceHealthChecker`) e `ErrorRestController` (`/error/{404,405,500}`).
- **Negócio (`confirmed`):** `49 @Service` em `br.gov.go.sefaz.servicerest` (camada JPA/orquestração e `servicerest.jdbc` para operações JDBC) delegando entidades, repositórios e integrações ao `gal-common`, além de `SefazService` (integração HTTP direta com Portal SEFAZ) e `ecmExecutor` (`ThreadPoolTaskExecutor`, core 5, max 10, queue 30).
- **Persistência (`confirmed`):** **delegada integralmente a `gal-common`** (`0 @Entity` e `0 @Repository` próprios em `gal-service`; Oracle via JNDI `jdbc/tae`). Exceção arquitetural: `TipoVeiculoPadraoSeedController` injeta e persiste diretamente via `TaeTipoVeiculoPadraoJpaRepository` e `TaeVeiculoApreensaoJpaRepository` no controller (`@Transactional`).

## 4. Fluxos principais observados

1. **Autenticação dual-token (`POST /v1/auth/usuario`):** `ApplicationAuthRestController#auth` → `AuthenticationServiceImpl#authenticationUser` → `IntegracaoPortalSefaz.authUsuarioJwt` (token do usuário retornado no header `Authorization`) + `IntegracaoPortalSefaz.authSistemaJwt` com sigla `INF` (token de sistema retornado no header `Authorization-inf` para consumo do `fis-service` pelo `gal-mobile`).
2. **Carga de tabelas básicas offline-first (`GET /v2/informacoes-basicas/*`):** rota isenta de JWT em `RestServiceJwtSecurityConfiguration#configure(WebSecurity)`, delegando para `InformacoesBasicasMobileService` (de `gal-common`) para popular o SQLite local do `gal-mobile`.
3. **Ciclo de minutas, termos de apreensão e termos de liberação (`/v2/minutas/*`, `/v2/termos/*`, `/v2/termos-liberacao/*`):** requisições autenticadas por JWT + `@PreAuthorize` e `@AuthenticationPrincipal JwtAuthenticatedUser` (`getUsuarioHistorico()`), orquestrando serviços locais e persistência/ECM/e-mail de `gal-common`.
4. **Integração direta Portal SEFAZ (`/v2/sefaz/*`):** `SefazController` → `SefazService` autentica sistema com `resourceApp="PTA"` via `RestTemplate` e consulta funcionário/foto ou salva/atualiza foto (PUT/POST).
5. **Tratamento de exceções:** `ErrorHandlerRestController` (`@ControllerAdvice`) converte exceções em `ResponseEntity<MensagemRetorno>` via `MensagemRetornoSupport`.

## 5. Decisões e padrões técnicos observados

- Reutilização massiva dos DTOs e serviços de `gal-common`, mantendo `gal-service` enxuto como fachada REST e adaptador de casos de uso mobile.
- Serialização Jackson customizada com `RestObjectMapperFactory.createObjectMapper()` + MixIn `IgnoreHibernatePropertiesInJackson` (`RestServiceWebMvcConfiguration.java#L36-L45`).
- Observações técnicas registradas para revisão em `docs/findings/TECHNICAL-FINDINGS.md`: `AppDatasourceHealthChecker` retornando `true` fixo (`TF-021`), `ErrorHandlerRestController` retornando `400` para `Exception.class` (`TF-022`), verbos `GET` em operações mutáveis (`TF-023`), acesso direto a repositórios no `TipoVeiculoPadraoSeedController` (`TF-024`) e resquícios HR/`README.md` desatualizado (`TF-025`).

## 6. Lacunas e itens pendentes

- Versões exatas transitivas de Spring/Hibernate/Jackson resolvidas via `sefazgo-javaee-*:1.17.1` no Nexus (`unknown`).
- Comportamento em runtime de `ReloadableResourceBundleMessageSource` (`fis-infotransito-service-messages` em `domain` vs `fis-infotransito-service-service-rest-messages` em `rest`) (`pending-verification`).
- Verificação de uso efetivo de rotas sem referência no `gal-mobile` (`pending-verification`).
