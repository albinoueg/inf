# FIS-INFOTRANSITO-SERVICE (`gal-service`) — Convenções de Código

> **Estado da descoberta:** `completed` | **Revisão humana:** `pending` | **Validação formal:** `passed`  
> **Projeto ID (`workspace.yaml`):** `gal-service`  
> **Última inspeção:** `2026-12-02` | **Commit:** `cc2b151d7090c0e15c6b85997bb4bd687104ca49` | **Working tree:** `clean`

## 1. Estrutura de pacotes / pastas

- **Pacote raiz (`confirmed`):** `br.gov.go.sefaz`
- **Organização observada (`confirmed`):** por módulo Maven e camada técnica:
  - `fis-infotransito-service-domain`: `config`, `config.init`, `dto`, `servicerest`, `servicerest.impl`, `servicerest.jdbc`, `servicerest.jdbc.impl`, `support`.
  - `fis-infotransito-service-rest`: `rest.config`, `rest.config.init`, `rest.constants`, `rest.controller.{docs,errors,health,health.checker,v1,v2}`, `rest.dto.consultacontribuinte`, `rest.exception`, `rest.mapper`, `rest.mixin`, `rest.support`, `rest.validation`.

## 2. Nomenclatura

- **Controllers (`confirmed`):** sufixo `*Controller` ou `*RestController` (`ApplicationAuthRestController`, `MinutaController`, `MinutaControllerV2`, `TermoControllerV2`, `TermoLiberacaoController`, `TipoVeiculoPadraoSeedController`).
- **Interfaces de documentação Swagger (`confirmed`):** sufixo `*Documentable` em `br.gov.go.sefaz.rest.controller.docs` (`7` interfaces implementadas por parte dos controllers v1 e v2).
- **Serviços (`confirmed`):** interfaces `*Service` / `*JdbcService` com implementações `*ServiceImpl` / `*JdbcServiceImpl` (exceções: `PessoaEnvolvidaServiceImpl` no pacote raiz `servicerest`, `SefazService`, `RestTaeEstabelecimentoService`, `CarregarDadosDoTermoDeLiberacao`, `CarregarDadosHelper`, `TermoApreensaoHelper`).
- **DTOs e Mappers (`confirmed`):** sufixo `*DTO` / `*Dto` (maioria importada de `gal-common`; `5` DTOs locais em `domain.dto` e `2` em `rest.dto.consultacontribuinte`) e mapper manual (`ConsultaContribuinteResponseMapper`, `0` ocorrências de MapStruct).
- **Mapeamento de rotas (`confirmed`):** constantes centralizadas parcialmente em `RestControllerMapping.java` (v1 e parte de v2) e strings literais em `@RequestMapping` nos controllers v2 mais recentes (`/v2/minutas`, `/v2/termos`, `/v2/termos-liberacao`, `/v2/sefaz`, `/v2/seed/tipos-veiculo-padrao`).

## 3. Padrões de implementação

- **Versionamento REST (`confirmed`):** prefixos `/v1/...` e `/v2/...` nos controllers.
- **Autorização e usuário autenticado (`confirmed`):** `@PreAuthorize("hasAnyRole('ROLE_APP_...')")` em `8` controllers e injeção de `@AuthenticationPrincipal JwtAuthenticatedUser` para extração de `getUsuarioHistorico()` (auditoria/histórico).
- **Tratamento de exceções (`confirmed`):** centralizado em `ErrorHandlerRestController` (`@ControllerAdvice`) retornando `ResponseEntity<MensagemRetorno>` via `MensagemRetornoSupport`. Observações:
  - `Exception.class` genérica retorna `HttpStatus.BAD_REQUEST` (400) com `ex.getMessage()` (`ErrorHandlerRestController.java#L80-L84`).
  - `SefazController` captura `Exception` localmente em `try/catch` e retorna `500` com corpo `String` (fora do padrão `MensagemRetorno`).
  - `NotFoundException`, `OperationException` e `UsuarioHistoricoException` (`br.gov.go.sefaz.rest.exception`) não possuem `@ExceptionHandler` dedicado.
- **Logging (`confirmed`):** Log4j 2 (`org.apache.logging.log4j.LogManager` / `Logger`) em `28` arquivos Java e `log4j2.xml`; `LogsMobileController` utiliza SLF4J (`org.slf4j.LoggerFactory`).
- **Serialização e validação (`confirmed`):** `MappingJackson2HttpMessageConverter` com `RestObjectMapperFactory` + `IgnoreHibernatePropertiesInJackson` (`RestServiceWebMvcConfiguration.java#L36-L45`); `BindingResultSupport` e `ValidationSupport` disponíveis na camada REST.
- **Injeção de dependências (`confirmed`):** predominantemente `@Autowired` em campos (`field injection`); injeção por construtor observada em `SefazController` e `SefazService`.
- **Lombok (`confirmed`):** uso pontual (`3` arquivos em `src/main/java`), herdado transitivamente de `gal-common`.
- **Desvios observados em relação a convenções REST (`confirmed`):** uso de `@GetMapping` em rotas mutáveis (`excluir`, `cancelar`, `substituir`, `delete/pessoa`) e constante `javax.ws.rs.core.MediaType.APPLICATION_JSON` em `MinutaController.java#L53`.

## 4. Estilo e formatação

- **Ferramentas de lint / análise estática configuradas (`confirmed`):** nenhum arquivo dedicado de Checkstyle, PMD ou SpotBugs encontrado no repositório; encoding `UTF-8` em `pom.xml#L21-L22`.

## 5. Evidências e pendências

- Evidências em `RestControllerMapping.java`, `ErrorHandlerRestController.java`, `RestServiceWebMvcConfiguration.java`, `SefazController.java` e varredura de `144` arquivos `src/main/java` (commit `cc2b151d7090c0e15c6b85997bb4bd687104ca49`).
- Não impor convenções externas que quebrem contratos ativos consumidos pelo `gal-mobile`.
