# FIS-INFOTRANSITO-WEB (`gal-web`) — Integrações

> **Estado da descoberta:** `completed` | **Revisão humana:** `pending` | **Validação formal:** `passed`  
> **Projeto ID (`workspace.yaml`):** `gal-web`  
> **Última inspeção:** `2026-12-02` | **Commit:** `c13d0c3b167dd3ad826137bed6e666ec1fe89e95` | **Working tree:** `clean`

> **Aviso de segurança:** Nenhuma credencial, senha, token, chave privada, URL com segredo ou valor sensível é registrado neste documento.  
> **Regra de evidência:** Integrações cuja execução reside em `gal-common` são explicitamente separadas das integrações diretas de `gal-web`.

## 1. Dependências de compilação

| Artefato / Projeto | Tipo | Uso (`usage`) | Escopo de busca (`search_scope`) | Status | Evidência (`path#locator`) |
|---|---|---|---|---|---|
| `br.gov.go.sefaz:fis-infotransito-common:1.9.1` (`gal-common`) | `bom` | `managed-only` | `pom.xml#dependencyManagement` | `confirmed` | `projects/gal/fis-infotransito-web/pom.xml#L32-L42` |
| `br.gov.go.sefaz:fis-infotransito-common-domain:1.9.1` (`gal-common`) | `build` | `consumed` | `fis-infotransito-web-domain/pom.xml` + imports nos controllers | `confirmed` | `fis-infotransito-web-domain/pom.xml#L19-L23`; `FisInfotransitoWebDomainInitializer.java#L11` |
| `br.gov.go.sefaz:sefazgo-javaee-security-x509-portalsefaz:1.17.1` | `library` | `consumed` | `fis-infotransito-web-web/pom.xml` + `FisInfotransitoWebApplicationInitializer` | `confirmed` | `fis-infotransito-web-web/pom.xml#L26-L30` |

## 2. Integrações diretas

### 2.1 APIs e serviços expostos diretamente

Context root: `/infotransito` (`pom.xml#L29`, `fis-infotransito-web-ear/pom.xml#L49`).

| Contexto / Base Path | Protocolo | Autenticação / Autorização | Status | Evidência (`path#locator`) |
|---|---|---|---|---|
| `/`, `/monitoramento-apreensoes`, `/cadastro-parametros`, `/relatorios`, `/redirect-fis` | HTTP HTML (Thymeleaf) | Cookie Portal SEFAZ + sessão HTTP | `confirmed` | `IndexController.java#L19-L80` |
| `/monitoramento-apreensoes/{minutas,termo-apreensao,termo-liberacao}` | HTTP HTML + AJAX (`@ResponseBody` CSV/PDF) | Cookie Portal SEFAZ + `@PreAuthorize` | `confirmed` | `MinutaController.java`; `TermoApreensaoController.java`; `TermoLiberacaoController.java` |
| `/monitoramento-apreensoes/consulta-informacoes/consulta-doc`, `/consulta-informacoes-termo/consulta-doc` | HTTP JSON (`@RestController`) | Cookie Portal SEFAZ | `confirmed` | `ConsultaDocumentosFiscaisController.java`; `ConsultaDocumentosFiscaisTermoApreensaoController.java` |
| `/cadastro-parametros/{categoria-mercadoria,delegacias,motivos-apreensao,motivos-liberacao,tipo-anexo,tipo-logradouro,tipos-veiculo,unidade-medida}` | HTTP HTML + AJAX JSON | Cookie Portal SEFAZ + `@PreAuthorize` | `confirmed` | `CategoriaMercadoriaController.java` .. `UnidadeMedidaController.java` |
| `/monitoramento-apreensoes/{relatorio-mercadoria-apreendida,relatorio-mercadoria-liberada}` | HTTP HTML (CSV em Base64 no bean) | Cookie Portal SEFAZ + `@PreAuthorize` | `confirmed` | `RelatorioMercadoriaApreendidaController.java`; `RelatorioMercadoriaLiberadaController.java` |
| `/publico/pesquisa-termo-apreensao`, `/publico/pesquisa-termo-liberacao` | HTTP HTML (Thymeleaf) | Público (`WEB_IGNORING_PATHS`) | `confirmed` | `AutenticadorTermoApreensao.java`; `AutenticadorTermoLiberacao.java`; `FisInfotransitoWebConfigurationParameters.java#L9` |
| `/health`, `/auth/*`, `/errors/*`, `/certificates/test`, `/hystrix**` | HTTP | Isentos em `WEB_IGNORING_PATHS` ou `permitAll()` | `confirmed` | `HealthCheck.java`; `AuthController.java`; `ErrorsController.java`; `FisInfotransitoWebApplicationInitializer.java#L86-L87`; `FisInfotransitoWebJwtSecurityConfiguration.java#L43` |

### 2.2 APIs, serviços e bancos consumidos diretamente

| Destino | Escopo | Protocolo / Client | Autenticação | Status | Evidência (`path#locator`) |
|---|---|---|---|---|---|
| Portal SEFAZ (Login / Pre-Auth / Logout / JWT Sistema) | Corporativo / Externo | HTTP/REST via `PortalSefazAppsWebClientConfiguration` e `JwtAuthorizationTokenClientFactory` | Cookie pré-autenticado + validação RSA (`keypairs/portalsefaz-public-key-*.der`) + credenciais de sistema (`INF`) | `confirmed` | `FisInfotransitoWebJwtSecurityConfiguration.java`; `FisInfotransitoCommonRestTemplateConfiguration.java`; `sefazgo-security.properties` |

## 3. Integrações delegadas a bibliotecas internas

| Biblioteca interna | Recurso / Serviço delegado | Evidência indireta observada nesta aplicação | Status |
|---|---|---|---|
| `gal-common` (`fis-infotransito-common-domain:1.9.1`) | Oracle (`jdbc/tae` via JPA/Hibernate/Specifications + Spring JDBC), JasperReports, Thymeleaf, WSO2, CAD, CCE, CRED-E, Oracle UCM, FTP, SMTP e DTE | Bootstrap `FisInfotransitoCommonInitializer`, injeção direta de `MinutaService`, `CceContribuinteService`, `MinutaRepositoryJpa`, `TaeItemTermoApreensaoJpaRepository`, `TaeMinutaTermoDeLiberacaoJpaRepository`, `GenPessoaJpaRepository`, `FisInfotransitoCommonPropertiesSupport` | `confirmed` |

## 4. Consumidores conhecidos

- N/A — aplicação web final consumida por auditores fiscais via navegador (e cidadãos/contribuintes nos autenticadores públicos `/publico/**`). Não há outro projeto do workspace INF que dependa de `gal-web` em compilação ou via REST.

## 5. Integrações externas ainda não verificadas e lacunas

- `FisInfotransitoCommonRestTemplateConfiguration.java#L23,L30` configura `JwtAuthorizationTokenClientFactory` com `AUTHENTICATION_SERVICE_NAME = "FIS"` além do Portal SEFAZ default; o uso efetivo desse cliente REST em runtime para chamadas ao domínio FIS não foi observado diretamente nos controllers de `gal-web` (`pending-verification`).
- Observações sanitizadas de segurança registradas em `docs/findings/SECURITY.md` (`SEC-016`, `SEC-017`, `SEC-018`).
