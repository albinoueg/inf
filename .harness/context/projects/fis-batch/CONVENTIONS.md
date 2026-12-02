# FIS-BATCH (`fis-batch`) — Convenções de Código

> **Estado da descoberta:** `completed` | **Revisão humana:** `pending`  
> **Projeto ID (`workspace.yaml`):** `fis-batch`  
> **Última inspeção:** `2026-12-02` | **Commit:** `9798afa0af329e3861b51cb2f91ed8b87b2fc666` (`master`, working tree `clean`)

## 1. Estrutura de pacotes / pastas

- **Pacote raiz (`confirmed`):** `br.gov.go.sefaz.fis.batch`.
- **Organização observada (`confirmed`):** por camada/papel técnico (`config`, `config.init`, `job.{config,listener,processor,reader,writter}`, `model`, `processor`, `repository.jdbc.mapper`, `schedule`, `schedule.cache`, `task`, `rest.{config,controller,health,listener,mixin,support,userdetail}`).

## 2. Nomenclatura

- **Agendamentos (`confirmed`):** prefixos alfanuméricos sequenciais `A1..A9` (alta frequência `fixedDelay`) e `B1..B6` + `Exporta*`/`Importa*` (diários `cron`), com sufixos `*JobSchedule` ou `*Schedule`, estendendo `DefaultJob` e anotados com `@Service`.
- **Tarefas (`confirmed`):** pacote `br.gov.go.sefaz.fis.batch.task` com sufixo `*Task` (`implements Runnable`, instanciadas a cada disparo pelo respectivo `*Schedule`).
- **Controllers REST (`confirmed`):** `controller.operations.v1`, `controller.queries.v1`, `controller.docs.v1` (`*Documentable`), `controller.health` e `controller.errors`.
- **Observação histórica:** grafia `writter` (`job.writter`, `EmployeeSalaryIncreaseItemWritter`) e `JobsChunckListener` preservadas do arquétipo original.

## 3. Padrões de implementação

- **Tratamento de exceções e erros (`confirmed`):**
  - Schedules/Tasks capturam `FisBatchException` em nível `DEBUG` (evitando poluição quando o host não é o servidor batch ou o job está inativo) e demais `Exception` em nível `ERROR`, sem propagar para o `TaskScheduler`.
  - Camada REST usa `@ControllerAdvice` (`ErrorHandlerRestController`) e `ErrorRestController` (`/error/{404,405,500}`) retornando `MensagemRetorno`.
- **Logging e auditoria (`confirmed`):**
  - Exclusivamente **Log4j 2** (`org.apache.logging.log4j.LogManager`, `54` classes; `0` usos diretos de SLF4J), configurado em `fis-batch-rest/src/main/resources/log4j2.xml` (`RollingFile`, `Console`, `Gelf` Kibana/Graylog).
  - Uso pontual de `ThreadContext` (MDC) em `A1AtualizaDadosAlertasJobSchedule` (`jobId`, `jobName`).
- **Serialização e validação (`confirmed`):**
  - REST JSON via `RestObjectMapperFactory.createObjectMapper()`, `BatchConfigurationParameters.BATCH_SIMPLE_DATE_FORMAT` e 5 Jackson MixIns (`JobExecutionMixIn`, `StepExecutionMixIn`, `JobInstanceMixIn`, `JobRequestMixIn`, `JobScheduledMixIn`).
  - Validação de servidor e status de job centralizada em `DefaultJob` consultando o Apache Solr.
- **Injeção de dependências (`confirmed`):**
  - Construtores (com ou sem `@Autowired`) nas classes `*Schedule` que passam dependências manualmente às `*Task`, e injeção por campo `@Autowired` em `DefaultJob`, `EquipamentoCache`, configs, health checkers e controllers REST.

## 4. Estilo e formatação

- **Ferramentas de análise estática configuradas (`confirmed`):** integração ao **SonarQube** via GitLab CI/CD documentada em `README.md#L5-L43` (SonarQube 7.8 Community, SonarJava 5.14, Scanner Maven 3.3.0). Nenhum arquivo Checkstyle, PMD ou SpotBugs encontrado.

## 5. Evidências e pendências

- Evidências: `DefaultJob.java`, `A1AtualizaDadosAlertasJobSchedule.java`, `A4ONEConsultaRegistrosJobSchedule.java`, `B1AtualizaInformacaoBuscaAlertaJobSchedule.java`, `AppRestServiceWebMvcConfiguration.java`, `log4j2.xml` e varredura estática em `92` arquivos Java (commit `9798afa0af329e3861b51cb2f91ed8b87b2fc666`).
- Evitar renomeações cosméticas em pacotes/constantes legadas (`writter`, `JOB_NAME`) sem verificar correspondência nos parâmetros `STATUS_*` cadastrados no Solr.
