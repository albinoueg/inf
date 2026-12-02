# FIS-SERVICE — Convenções de Código

> **Status do documento:** `confirmed` (descoberta estática concluída; pendente revisão humana — `human_reviewed: false`)  
> **Projeto ID (`workspace.yaml`):** `fis-service`  
> **Última inspeção:** `2026-12-02` | **Commit:** `6d76a4f542531022351404a4f492c5660c9400ea`

## 1. Estrutura de pacotes / pastas

- **Pacote raiz (`fis-service-rest`):** `br.gov.go.sefaz.fis.service.rest` (`confirmed`).
- **Organização observada:** por responsabilidade técnica e versão de API (`confirmed`):
  - `config` e `config.init`
  - `controller.queries.{v1,v2}`
  - `controller.operations.{v1,v2}`
  - `controller.docs.{v1,v2,v3}`
  - `controller.errors` e `controller.health`
  - `dto` e `dto.mapper`
  - `exception`, `health`, `mixin`, `support`, `validation`

## 2. Nomenclatura

- **Controllers REST:** sufixo `RestController` (ex.: `PlacaQueriesRestController`, `AlertaOperationsRestController`), com sufixo de versão (`V1`, `V2`) nos endpoints mais recentes (`AntenaQueriesRestControllerV2`, `AlertaContribuinteRestControllerV1`).
- **Documentação Swagger:** interfaces com sufixo `Documentable` (ou `DocumentableV2`/`V3`) em `controller.docs.*` implementadas pelos respectivos controllers.
- **Rotas e constantes:** centralizadas em `RestControllerMapping` (ex.: `V1_PLACA_QUERIES_PATH_ROOT`, `V1_ALERTAS_OPERATIONS_PATH_ROOT`, `PATH_ACTION_SAVE`).
- **Validadores:** sufixo `RestValidator` em `rest.validation` (ex.: `NotificacaoFiscalizacaoRestValidator`, `RegistroPassagemRestValidator`) e utilitário estático `ValidatorFields`.
- **Exceções locais:** `BadRequestException`, `HeaderValidationException`, `NotFoundException`, `OperationException`, `ValidationException` em `rest.exception`.

## 3. Padrões de implementação

- **Tratamento de exceções e erros:** centralizado em `ErrorHandlerRestController` (`@ControllerAdvice`), retornando `ResponseEntity<MensagemRetorno>` via `MensagemRetornoSupport.createResponseEntity(...)` com categorias `MensagemRetornoCategoria.{ERRO, ALERTA, CONFIRMACAO}` (`confirmed`).
- **Respostas HTTP:** uso combinado de `ResponseEntity.ok(...)`, `ResponseEntity.noContent().build()` e `ResponseEntitySupport.buildResponse(...)` da biblioteca SEFAZ-GO (`confirmed`).
- **Logging:** Apache Log4j 2 (`org.apache.logging.log4j.LogManager` / `Logger`), configurado em `src/main/resources/log4j2.xml` com propriedades filtradas por ambiente (`logs.graylog.facility`, `logs.kibana.ambiente`) (`confirmed`).
- **Serialização JSON:** Jackson (`MappingJackson2HttpMessageConverter` criado por `RestObjectMapperFactory.createObjectMapper()` com mixin `IgnoreHibernatePropertiesInJackson`) (`confirmed`).
- **Injeção de dependências:** Spring `@Autowired` em atributos (e `@AllArgsConstructor` do Lombok em controllers mais recentes, ex.: `PlacaQueriesRestController`), com `@ComponentScan` nos pacotes `controller`, `validation` e `service` (`confirmed`).
- **Segurança em métodos:** `@PreAuthorize("hasAnyRole(...)")` + `@AuthenticationPrincipal JwtAuthenticatedUser` nos endpoints autenticados (`confirmed`).

## 4. Estilo e formatação

- **Análise estática configurada:** integração com **SonarQube 7.8 Community** (`SonarJava 5.14.0`, `Scanner Maven plugin 3.3.0`) via GitLab CI/CD (`projects/fis/fis-service/README.md`) (`confirmed`).
- **Checkstyle / SpotBugs / EditorConfig local:** não observados no repositório (`unknown` / não configurados).

## 5. Evidências e pendências

- Evidências principais: `RestServiceWebMvcConfiguration.java`, `RestControllerMapping.java`, `ErrorHandlerRestController.java`, `PlacaQueriesRestController.java`, `AlertaOperationsRestController.java`, `PlacaQueriesDocumentable.java`, `README.md`.
- Não impor convenções de Spring Boot ou refatorar a estrutura de pacotes existente sem autorização.
