# FIS-INFOTRANSITO-BATCH (`gal-batch`) — Convenções de Código

> **Estado da descoberta:** `completed` | **Revisão humana:** `pending`  
> **Projeto ID (`workspace.yaml`):** `gal-batch`  
> **Última inspeção:** `2026-12-02` | **Commit:** `998eeafd036104da4e9a8cdab4946d9c86684534` (`master`, working tree `clean`)

## 1. Estrutura de pacotes / pastas

- **Pacote raiz (`confirmed`):** `br.gov.go.sefaz`.
- **Organização observada (`confirmed`):** híbrida — por **funcionalidade/job** dentro de `br.gov.go.sefaz.job.{credenciamento,conexaobanco}` (com subcamadas `steps`, `tasklet`, `reader`, `processor`, `writer`, `service`, `model`, `parameter`, `support`) e por **camada técnica** no restante (`config`, `config.init`, `exception`, `schedule`, `service`, `service.impl`, `rest.{config,controller,listener,mixin,support,userdetail}`).

## 2. Nomenclatura

- **Jobs e Steps Spring Batch (`confirmed`):** constantes em `UPPER_SNAKE_CASE` centralizadas em `FisInfotransitoBatchDomainConfigurationParameters` (`*_JOB_NAME`, `*_STEP_NAME`). Classes de configuração com sufixo `*JobConfiguration` e `*StepConfiguration`; componentes com sufixos `*Tasklet`, `*Reader`, `*LineMapper`, `*Processor`, `*Writer`, `*Service`.
- **Tarefas agendadas (`confirmed`):** pacote `br.gov.go.sefaz.schedule` com sufixo `*Job` (`ProcessarPessoasNaoEncontradasJob`, `A1VerificarPessoaNaoEncontradaNaRfbJob`), anotadas com `@Service` e visibilidade package-private.
- **Serviços de domínio (`confirmed`):** interfaces em `br.gov.go.sefaz.service` e implementações `*Impl` em `br.gov.go.sefaz.service.impl` (anotadas com `@Service`).
- **Controllers REST (`confirmed`):** separados em `controller.operations.v1`, `controller.queries.v1`, `controller.docs.v1` (interfaces `*Documentable` com anotações Swagger), `controller.health.checker` (`*HealthChecker`) e `controller.errors`.

## 3. Padrões de implementação

- **Tratamento de exceções e erros (`confirmed`):**
  - Camada REST: `@ControllerAdvice` (`ErrorHandlerRestController`) + `ErrorRestController` (`/error/404`, `/405`, `/500`) retornando `ResponseEntity<MensagemRetorno>` via `MensagemRetornoSupport`.
  - Job de credenciamento: validações de layout/negócio por registro retornam `CredenciamentoProcessado.invalido(...)` e são persistidas como `ErroCarga` sem abortar o chunk; erros de infraestrutura/FTP causam retry local (`3` tentativas no download) ou falha/rollback do chunk.
  - Tarefas `@Scheduled`: retry manual em loop (`10` tentativas, `1 min`) para falhas JDBC/Oracle (`GenericJDBCException`, `ORA-02399`, `ORA-01012`); em `ProcessarPessoasNaoEncontradasJob`, exceções não-JDBC por registro são capturadas e logadas para não interromper o lote.
- **Logging e auditoria (`confirmed`):**
  - Padrão dominante: **Log4j 2** (`org.apache.logging.log4j.LogManager`, `13` classes), configurado em `fis-infotransito-batch-rest/src/main/resources/log4j2.xml` (`RollingFile`, `Console`, `Gelf` Kibana/Graylog).
  - Exceção pontual: `DatabaseConnectionCheckTasklet` utiliza **SLF4J** (`org.slf4j.LoggerFactory`, `1` classe).
  - Auditoria de escrita no banco: propagação do usuário configurado na propriedade `cad.usuario.historico.integracao` (`FisInfotransitoCommonPropertiesSupport`).
- **Validação e serialização (`confirmed`):**
  - Validação posicional e de datas (`DateTimeFormatter.ofPattern("uuuuMMdd").withResolverStyle(ResolverStyle.STRICT)`) implementada diretamente em `CredenciamentoArquivoProcessor` e `CredenciamentoDataReferenciaResolver`.
  - Serialização REST em JSON com Jackson via `RestObjectMapperFactory.createObjectMapper()`, formato de data `BatchConfigurationParameters.BATCH_SIMPLE_DATE_FORMAT` e 5 MixIns (`JobExecutionMixIn`, `StepExecutionMixIn`, `JobInstanceMixIn`, `JobRequestMixIn`, `JobScheduledMixIn`).
- **Injeção de dependências (`confirmed`):**
  - Mista: injeção por construtor (`@Autowired`) nas classes mais recentes (`job.*`, `ProcessarPessoasNaoEncontradasJob`, `AtualizarDocumentosImpl`, `AtualizarTabelasPosCadastroImpl`) e injeção por campo (`@Autowired`) em serviços e controllers legados.
- **Lombok (`confirmed`):** `0` usos em `gal-batch` (`src/main/java` e `src/test/java`).

## 4. Estilo e formatação

- **Ferramentas de análise estática configuradas (`confirmed`):** integração ao **SonarQube** via GitLab CI/CD documentada em `README.md#L79-L117` (SonarQube 7.8 Community, SonarJava 5.14, Scanner Maven 3.3.0). Nenhum arquivo Checkstyle, PMD ou SpotBugs encontrado no repositório.

## 5. Evidências e pendências

- Evidências principais: `FisInfotransitoBatchDomainConfigurationParameters.java`, `FisInfotransitoBatchRestServiceWebMvcConfiguration.java`, `ErrorHandlerRestController.java`, `CredenciamentoArquivoProcessor.java`, `ProcessarPessoasNaoEncontradasJob.java`, `DatabaseConnectionCheckTasklet.java`, `log4j2.xml` e varredura estática em `77` arquivos Java (commit `998eeafd036104da4e9a8cdab4946d9c86684534`).
- Preservar os padrões existentes ao evoluir jobs; evitar introduzir Lombok ou novos frameworks sem alinhamento explícito.
