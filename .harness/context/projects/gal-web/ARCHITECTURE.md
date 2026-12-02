# FIS-INFOTRANSITO-WEB (`gal-web`) — Arquitetura

> **Estado da descoberta:** `completed` | **Revisão humana:** `pending` | **Validação formal:** `passed`  
> **Projeto ID (`workspace.yaml`):** `gal-web`  
> **Última inspeção:** `2026-12-02` | **Commit:** `c13d0c3b167dd3ad826137bed6e666ec1fe89e95` | **Working tree:** `clean`

## 1. Visão geral arquitetural

- **Estilo arquitetural (`confirmed`):** Aplicação web MVC multi-módulo em **Spring MVC + Thymeleaf + Spring Security (Portal SEFAZ)** com **Java Config** (sem Spring Boot, sem EJB, sem JAX-RS real), delegando domínio, entidades JPA, repositórios e integrações corporativas integralmente à biblioteca compartilhada `gal-common`.
- **Tipo de empacotamento / distribuição (`confirmed`):** EAR (`fis-infotransito-web-ear.ear`) contendo `fis-infotransito-web-web.war` sob `contextRoot=/infotransito` para **Oracle WebLogic**.

## 2. Estrutura de módulos / diretórios

| Módulo / Diretório | Tipo / Empacotamento | Responsabilidade | Status | Evidência (`path#locator`) |
|---|---|---|---|---|
| `fis-infotransito-web` | `parent` (`pom`) | POM pai: versão `1.8.1`, Java `1.8`, `context-web=/infotransito`, BOM `fis-infotransito-common:1.9.1` | `confirmed` | `projects/gal/fis-infotransito-web/pom.xml#L6-L58` |
| `fis-infotransito-web-domain` | `domain` (`jar`) | Bootstrap enxuto (`4` classes de configuração Java, `0 @Service/@Repository/@Entity`): `FisInfotransitoWebDomainInitializer`, `FisInfotransitoWebDomainServiceConfiguration`, `FisInfotransitoCommonRestTemplateConfiguration` | `confirmed` | `fis-infotransito-web-domain/pom.xml`; `FisInfotransitoWebDomainInitializer.java` |
| `fis-infotransito-web-web` | `web` (`war`) | `39` classes Java (`20 @Controller`, `3 @RestController`, `2 @ControllerAdvice`), `73` templates HTML Thymeleaf (`69` em `views/`), `771` assets estáticos (`webapp/resources/`), chaves RSA `.der`, `web.xml`/`weblogic.xml`, `0` testes Java | `confirmed` | `fis-infotransito-web-web/pom.xml`; `FisInfotransitoWebMvcConfiguration.java` |
| `fis-infotransito-web-ear` | `ear` (`ear`) | Empacotamento `fis-infotransito-web-ear.ear` com `fis-infotransito-web-web.war` em `/infotransito` | `confirmed` | `fis-infotransito-web-ear/pom.xml#L10-L54` |

## 3. Camadas e componentes principais

- **Bootstrap e configuração (`confirmed`):**
  - `FisInfotransitoWebApplicationInitializer` encadeia no Root Context: `FisInfotransitoWebDomainInitializer` (que agrega `FisInfotransitoCommonInitializer` de `gal-common` + `FisInfotransitoWebDomainServiceConfiguration` + `FisInfotransitoCommonPropertiesSupport` + `FisInfotransitoCommonRestTemplateConfiguration`) + `FisInfotransitoWebJwtSecurityConfiguration` + `PortalSefazAppsWebClientInitializer`.
  - No Servlet Context: `FisInfotransitoWebMvcConfiguration` (`ThymeleafViewResolver`, `SpringTemplateEngine` com `SefazgoDialect`, `LayoutDialect` e `SpringSecurityDialect`, `CommonsMultipartResolver`, `FixedLocaleResolver("pt","BR")`, `PageableHandlerMethodArgumentResolver` 1-indexado).
  - Em `onStartup`: `RequestContextListener`, `FisInfotransitoWebHttpSessionListener` (`60` min), `SessionCookieConfig` (`httpOnly`/`secure`/`maxAge=-1`), `OpenEntityManagerInViewSupport` e servlet `CertificadoDigitalTester` em `/certificates/test`.
- **Entrada Web (`confirmed` — `20 @Controller` + `3 @RestController` + `2 @ControllerAdvice`):**
  - **Monitoramento de Apreensões:** `MinutaController`, `TermoApreensaoController`, `TermoLiberacaoController`, `ConsultaDocumentosFiscaisController` (`@RestController`), `ConsultaDocumentosFiscaisTermoApreensaoController` (`@RestController`).
  - **Cadastros de Parâmetros (`/cadastro-parametros/*`):** `CategoriaMercadoriaController`, `DelegaciasController`, `MotivoApreensaoController`, `MotivoLiberacaoController`, `TipoAnexoController`, `TipoLogradouroController`, `TiposVeiculoPadraoController`, `UnidadeMedidaController`.
  - **Relatórios:** `RelatorioMercadoriaApreendidaController`, `RelatorioMercadoriaLiberadaController` (CSV UTF-8 BOM em Base64) + exportações CSV/PDF JasperReports nos controllers de monitoramento.
  - **Autenticadores Públicos (`/publico/**`):** `AutenticadorTermoApreensao`, `AutenticadorTermoLiberacao`.
  - **Infraestrutura e Navegação:** `IndexController`, `AuthController`, `ErrorsController`, `HealthCheck` (`@RestController`), `SideBarControllerAdvice`, `ControllerAdviceHandler`.
- **Negócio e Persistência (`confirmed`):** **100% delegados a `gal-common`** (`0 @Service`, `0 @Repository`, `0 @Entity` próprias em `gal-web`). Controllers injetam diretamente serviços e repositórios JPA (`MinutaRepositoryJpa`, `TaeItemTermoApreensaoJpaRepository`, `TaeMinutaTermoDeLiberacaoJpaRepository`, `GenPessoaJpaRepository`) de `gal-common`.

## 4. Fluxos principais observados

1. **Acesso autenticado via Portal SEFAZ:** `PortalSefazAppsCookiePreAuthenticationFilter` valida cookie/JWT com chave pública RSA (`keypairs/portalsefaz-public-key-*.der`), estabelece sessão HTTP (60 min, `maximumSessions=1`) e carrega roles traduzidas para `@PreAuthorize`.
2. **Monitoramento e exportação:** listagens paginadas com filtros (`GET`/`POST`), consultas AJAX de documentos fiscais (`@RestController`), visualização de detalhes e exportação CSV/PDF (JasperReports).
3. **Relatórios de Mercadorias Apreendidas/Liberadas:** validação de janela máxima de 30 dias → consulta JPA por `Specification` (`MinutaSpecification` / `TermoLiberacaoSpecification`) → geração de CSV UTF-8 BOM em `path.arquivos.temp` → retorno em Base64 no bean da view e remoção do temporário.
4. **Validação pública de autenticidade (`/publico/**`):** consulta sem login por número do termo, data/hora de emissão e código verificador, mascarando nome e CPF/CNPJ antes de renderizar `publico/dados-termo-*.html`.

## 5. Decisões e padrões técnicos observados

- Forte centralização da lógica de negócio e persistência no `gal-common`, mantendo `gal-web` focado na camada de apresentação Thymeleaf e controle de acesso por tela.
- Achados técnicos documentados em `docs/findings/TECHNICAL-FINDINGS.md`: condições duplicadas em `RelatorioMercadoriaLiberadaController` (`TF-026`), inconsistências de `@PreAuthorize` (`TF-027`), ausência de testes Java (`TF-028`), `HealthCheck` duplicado + `@GetMapping` em ações mutáveis (`TF-029`) e resquícios HR + 4 templates fora de `classpath:/views/` (`TF-030`).

## 6. Lacunas e itens pendentes

- Versões transitivas exatas de Spring/Hibernate/Thymeleaf no Nexus (`unknown`).
- Uso efetivo do bean `JwtAuthorizationTokenClientFactory` (`resourceApp="FIS"`) em `FisInfotransitoCommonRestTemplateConfiguration` (`pending-verification`).
