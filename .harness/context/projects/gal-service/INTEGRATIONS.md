# FIS-INFOTRANSITO-SERVICE (`gal-service`) — Integrações

> **Estado da descoberta:** `completed` | **Revisão humana:** `pending` | **Validação formal:** `passed`  
> **Projeto ID (`workspace.yaml`):** `gal-service`  
> **Última inspeção:** `2026-12-02` | **Commit:** `cc2b151d7090c0e15c6b85997bb4bd687104ca49` | **Working tree:** `clean`

> **Aviso de segurança:** Nenhuma credencial, senha, token, chave privada, URL com segredo ou valor sensível é registrado neste documento.  
> **Regra de evidência:** Integrações cuja execução reside em `gal-common` são explicitamente separadas das integrações diretas de `gal-service`.

## 1. Dependências de compilação

| Artefato / Projeto | Tipo | Uso (`usage`) | Escopo de busca (`search_scope`) | Status | Evidência (`path#locator`) |
|---|---|---|---|---|---|
| `br.gov.go.sefaz:fis-infotransito-common:1.9.1` (`gal-common`) | `bom` | `managed-only` | `pom.xml#dependencyManagement` | `confirmed` | `projects/gal/fis-infotransito-service/pom.xml#L31-L41` |
| `br.gov.go.sefaz:fis-infotransito-common-domain:1.9.1` (`gal-common`) | `build` | `consumed` | `fis-infotransito-service-domain/pom.xml` + imports em `domain` e `rest` | `confirmed` | `fis-infotransito-service-domain/pom.xml#L19-L23`; `FisInfotransitoServiceDomainInitializer.java#L9` |
| `br.gov.go.sefaz:sefazgo-javaee-security-jwt-rest:1.17.1` | `library` | `consumed` | `fis-infotransito-service-rest/pom.xml` + `RestServiceJwtSecurityConfiguration` | `confirmed` | `fis-infotransito-service-rest/pom.xml#L32-L36` |
| `io.springfox:springfox-swagger2 / ui:2.8.0` | `library` | `consumed` | `RestServiceSwaggerConfiguration` + `rest/controller/docs/*.java` | `confirmed` | `fis-infotransito-service-rest/pom.xml#L38-L61` |
| `junit:4.13.2` / `mockito-core:4.11.0` / `spring-test:4.3.7.RELEASE` | `library` | `consumed` | `src/test/java/**/*.java` (`6` classes, `28 @Test`, `2` `MockMvc`) | `confirmed` | `domain/pom.xml#L25-L36`; `rest/pom.xml#L63-L90` |

## 2. Integrações diretas

### 2.1 APIs e serviços expostos diretamente

Context root: `/infotransito-service` (`pom.xml#L28`, `fis-infotransito-service-ear/pom.xml#L49`).

| Contexto / Base Path | Protocolo | Autenticação / Autorização | Status | Evidência (`path#locator`) |
|---|---|---|---|---|
| `POST /v1/auth/usuario` | HTTP/REST JSON | Isento de JWT (`WebSecurity.ignoring()`); retorna headers `Authorization` + `Authorization-inf` | `confirmed` | `ApplicationAuthRestController.java#L23-L35`; `AuthenticationServiceImpl.java#L28-L34` |
| `GET /v2/informacoes-basicas/*` (12 rotas) | HTTP/REST JSON | Isento de JWT (`WebSecurity.ignoring()`) | `confirmed` | `InformacoesBasicasController.java#L22-L109`; `RestServiceJwtSecurityConfiguration.java#L61` |
| `POST /v1/logs-erro-aplicativo` | HTTP/REST JSON | Isento de JWT (`WebSecurity.ignoring()`) | `confirmed` | `LogsMobileController.java#L12-L21`; `RestServiceJwtSecurityConfiguration.java#L60` |
| `/v1/minutas` (`POST ""`, `GET /emitentes`, `GET /auditores`) | HTTP/REST JSON | JWT + `@PreAuthorize(ROLE_APP_GAL_MINUTAS_*)` | `confirmed` | `MinutaController.java#L40-L89` |
| `/v2/minutas/*` (8 rotas: `cadastrar`, `listar`, `{id}`, `{id}/anexos`, `excluir/{id}`, `replicar/{id}`, `emitir`, `numero-sequencial`) | HTTP/REST JSON | JWT + `@PreAuthorize(ROLE_APP_GAL_MINUTAS_*)` | `confirmed` | `MinutaControllerV2.java#L34-L137` |
| `/v2/termos/*` (5 rotas: `listar`, `cancelar/{idMinuta}`, `substituir/{idMinuta}`, `imagem/termo/{idMinuta}`, `dpo/enviar-email`) | HTTP/REST JSON | JWT + `@PreAuthorize(ROLE_APP_GAL_TERMOAPREENSAO_*)` | `confirmed` | `TermoControllerV2.java#L31-L101` |
| `/v2/termos-liberacao/*` (8 rotas: `POST ""`, `POST /emitir`, `GET /{idTermo}`, `/lista`, `/imagem/{idTermo}`, `/cancelar/{idTermo}`, `/excluir/{idTermo}`, `/delete/pessoa/{id}`) | HTTP/REST JSON | JWT + `@PreAuthorize(ROLE_APP_GAL_TERMOLIBERACAO_*)` parcial (sem `@PreAuthorize` em `POST ""`, `POST /emitir` e `GET /delete/pessoa/{id}`) | `confirmed` | `TermoLiberacaoController.java#L33-L143` |
| `/v1/consulta-contribuinte`, `/v1/cce/contribuintes`, `/v1/contribuintes/autos-infracao`, `/v2/consulta-documento-fiscal` | HTTP/REST JSON | JWT + `@PreAuthorize(ROLE_APP_FIS_CONSULTA*)` | `confirmed` | `ConsultaContribuinteController.java`; `ConsultaContribuinteCceController.java`; `AutosInfracaoContribuinteController.java`; `ConsultaDocumentoFiscalController.java` |
| `/v1/consultar-cnpj-cpf-inscricao-estadual/motorista`, `/v1/consultar-ncm`, `/v2/consulta-documentos` (`""`, `/pessoa/{documento}`) | HTTP/REST JSON | JWT (sem `@PreAuthorize` específico) | `confirmed` | `CnpjCpfStadualRegisterController.java`; `NcmController.java`; `ConsultaDocumentosController.java` |
| `/v2/sefaz/*` (`GET /funcionario/{cpf}`, `GET/POST /foto/{cpf}`) | HTTP/REST JSON | JWT (sem `@PreAuthorize` específico) | `confirmed` | `SefazController.java#L15-L89` |
| `POST /v2/seed/tipos-veiculo-padrao` | HTTP/REST JSON | JWT (sem `@PreAuthorize` específico) | `confirmed` | `TipoVeiculoPadraoSeedController.java#L29-L44` |
| `/health`, `/error/{404,405,500}`, `/swagger-ui.html`, `/v2/api-docs` | HTTP/REST | Isentos de JWT (`WebSecurity.ignoring()`) | `confirmed` | `HealthController.java`; `ErrorRestController.java`; `RestServiceSwaggerConfiguration.java` |

### 2.2 APIs, serviços e bancos consumidos diretamente

| Destino | Escopo | Protocolo / Client | Autenticação | Status | Evidência (`path#locator`) |
|---|---|---|---|---|---|
| Portal SEFAZ (`{portalsefazUrlBase}v1/auth/sistema/jwt`, `v1/usuario/{cpf}/funcionario`, `infra/v1/usuario/{cpf}/identificacao`) | Corporativo / Externo | HTTP/REST via `RestTemplate` (bean injetado de `gal-common`) | Bearer JWT usuário → JWT sistema (`username=INF`, `resourceApp=PTA`, senha via `fis-infotransito-service.security.password`) | `confirmed` | `SefazService.java#L22-L167`; `SefazController.java#L18-L22` |

## 3. Integrações delegadas a bibliotecas internas

| Biblioteca interna | Recurso / Serviço delegado | Evidência indireta observada nesta aplicação | Status |
|---|---|---|---|
| `gal-common` (`fis-infotransito-common-domain:1.9.1`) | Oracle (`jdbc/tae` via JPA/Hibernate + Spring JDBC), Portal SEFAZ (`IntegracaoPortalSefaz`), WSO2, CAD, CCE, CRED-E, Oracle UCM, FTP, SMTP, DTE e JasperReports | Bootstrap `FisInfotransitoCommonInitializer`, `IntegracaoPortalSefaz` em `AuthenticationServiceImpl`, `InformacoesBasicasMobileService`, `ErrorHandlerRestController` tratando `IntegracaoCadException`, `PersistenciaDeArquivosException`, `CceIntegrationException`, `CredeIntegrationException`, `FisInfotransitoIntegracaoException` | `confirmed` |

## 4. Consumidores conhecidos e comparação de contratos com `gal-mobile`

| Consumidor (`project_id`) | Domínio | Protocolo / Contrato | Status | Evidência (`path#locator`) |
|---|---|---|---|---|
| `gal-mobile` | `gal` | HTTP/REST `/infotransito-service` via `DioRestClient` (240s, header `Authorization`) — `INT-002` | `confirmed` | `projects/gal/fis-infotransito-mobile/lib/core/rest_client/dio/dio_rest_client.dart`; `workspace.yaml` |

### Matriz de paridade de contratos (`gal-service` vs `gal-mobile`)
- **Autenticação dual-token (`confirmed`):** `gal-mobile` (`login_service_impl.dart`) chama `POST /v1/auth/usuario` e consome exatamente os headers `Authorization` (para `gal-service`) e `Authorization-inf` (para `fis-service`) retornados por `AuthenticationServiceImpl`.
- **Sincronização offline-first (`confirmed`):**
  - *Pull de tabelas básicas:* `TabelasBasicasReporitoryImpl` chama `11` dos `12` endpoints de `GET /v2/informacoes-basicas/*` com `unAuth()` (alinhado com `WebSecurity.ignoring()`). Observação: `buscarTipoLogradouro()` chama `/tipo-endereco` em vez de `/tipo-logradouro` (ambos retornam `List<GenTipoLogradouroJpaModel>`).
  - *Push da fila offline:* `MinutaSyncHandler` envia `minuta.salvar` para `POST /v2/minutas/cadastrar` e `minuta.emitir_pdf` para `POST /v2/minutas/emitir` com `auth()`. Não há protocolo dedicado de delta sync/ETag no `gal-service`.
- **Operações online GAL e consultas fiscais (`confirmed`):** confirmadas chamadas em `gal-mobile` para `/v1/minutas`, `/v1/minutas/auditores`, `/v2/minutas/*`, `/v2/termos/*`, `/v2/termos-liberacao/*`, `/v2/sefaz/*`, `/v1/logs-erro-aplicativo`, `/v1/consultar-cnpj-cpf-inscricao-estadual/motorista`, `/v1/consultar-ncm`, `/v2/consulta-documentos`, `/v1/consulta-contribuinte`, `/v1/consulta-contribuinte/situacoes-termo-credenciamento`, `/v1/cce/contribuintes/detalhamento`, `/v1/contribuintes/autos-infracao` e `/v2/consulta-documento-fiscal`.
- **Rotas sem referência observada no `gal-mobile` (`pending-verification`):** `POST /v2/seed/tipos-veiculo-padrao`, `GET /v1/minutas/emitentes`, `GET /v2/informacoes-basicas/tipo-logradouro`, `GET /v1/cce/contribuintes`, `GET /v1/cce/contribuintes/sofia`, `GET /v2/termos-liberacao/delete/pessoa/{id}`.

## 5. Integrações externas ainda não verificadas e lacunas

- Contratos detalhados de erro/payload das APIs do Portal SEFAZ consumidas diretamente por `SefazService` (`pending-verification`).
- Possíveis consumidores externos ou administrativos das rotas sem referência no `gal-mobile` (`pending-verification`).
- Observações sanitizadas de segurança registradas em `docs/findings/SECURITY.md` (`SEC-013`, `SEC-014`, `SEC-015`).
