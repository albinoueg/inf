# FIS-BATCH (`fis-batch`) — Arquitetura

> **Estado da descoberta:** `completed` | **Revisão humana:** `pending`  
> **Projeto ID (`workspace.yaml`):** `fis-batch`  
> **Última inspeção:** `2026-12-02` | **Commit:** `9798afa0af329e3861b51cb2f91ed8b87b2fc666` (`master`, working tree `clean`)

## 1. Visão geral arquitetural

- **Estilo arquitetural (`confirmed`):** aplicação Java/Maven multi-módulo em Spring Java Config puro, na qual os **19 processamentos reais de negócio** executam via **Spring Scheduling (`@Scheduled`) + `ExecutorService` dedicado por job**, com controle de ativação/host via **Apache Solr** (`DefaultJob`), enquanto a infraestrutura **Spring Batch** (`sefazgo-javaee-batch`, `jdbc/fisbatch`, API REST `/v1/job/*`) permanece instalada porém desabilitada (`fis-batch.schedule.enabled=false`) e contendo apenas jobs de exemplo Oracle HR.
- **Empacotamento / distribuição (`confirmed`):** Enterprise Archive (`fis-batch-ear.ear`) para Oracle WebLogic `12.2`, expondo `fis-batch-rest.war` no `contextRoot` `/fis-batch`.

## 2. Estrutura de módulos / diretórios

| Módulo / Diretório | Tipo / Empacotamento | Responsabilidade | Status | Evidência (`path#locator`) |
|---|---|---|---|---|
| `fis-batch` | Parent (`pom`) | Versão `2.4.6`, Java `1.8`, BOM `fis:2.4.9`, `context-service=/fis-batch` | `confirmed` | `projects/fis/fis-batch/pom.xml#L4-L65` |
| `fis-batch-domain` | Domain (`jar`) | 19 `@Scheduled` + `DefaultJob` + `EquipamentoCache`, 18 `*Task`, `ONEConsultaRegistrosProcessor`, 2 jobs HR Spring Batch (`63` `.java` main, `0` test) | `confirmed` | `projects/fis/fis-batch/fis-batch-domain/pom.xml#L10-L35` |
| `fis-batch-rest` | REST/Web (`war`) | Bootstrap Spring MVC/Security JWT, `/v1/job/*`, `/health`, `/error/*`, Swagger, MixIns, listener WebLogic (`29` `.java` main, `0` test) | `confirmed` | `projects/fis/fis-batch/fis-batch-rest/pom.xml#L10-L66` |
| `fis-batch-ear` | EAR (`ear`) | Empacotamento `fis-batch-ear.ear` e `weblogic-application.xml` | `confirmed` | `projects/fis/fis-batch/fis-batch-ear/pom.xml#L11-L52` |

## 3. Camadas e componentes principais

- **Bootstrap (`confirmed`):**
  - `AppApplicationInitializer` carrega `JwtRestSecurityInitializer`, `AppRestServiceJwtSecurityConfiguration` e `AppDomainJobsInitializer` no contexto raiz, e `AppRestServiceWebMvcConfiguration` + `AppRestServiceSwaggerConfiguration` no servlet.
  - `AppDomainJobsInitializer` carrega seletivamente `DomainServiceConfiguration` e `SolrConfiguration` de `fis-domain` (sem `DomainInitializer`), além de `AppDomainJobsDatabaseConfiguration`, `FisBatchScheduleConfiguration`, `AppDomainJobsConfiguration` e `BatchInitializer`.
- **Entrada — 19 rotinas `@Scheduled` + `EquipamentoCache` (`confirmed`):**
  - **Grupo A (`fixedDelay`, `initialDelay = 5 min`):** `A1AtualizaDadosAlertasJobSchedule` (`20s`), `A2EnvioAlertasTelegramJobSchedule` (`30s`), `A3EnvioRegistroPassagemPrfJobSchedule` (`1s`), `A4ONEConsultaRegistrosJobSchedule` (`1s`), `A5ReplicacaoRegistroPassagemJobSchedule` (`1s`), `A6UpdateInformacoesMapaJobSchedule` (`1h`), `A7AtualizaDadosDetranJobSchedule` (`1min`), `A8AtualizaDadosPlacaVeiculoTransporteJobSchedule` (`1min`), `A9EnvioRegistroPassagemKafkaJobSchedule` (`1s`).
  - **Grupo B e Exporta/Importa (`cron` diário):** `B1AtualizaInformacaoBuscaAlertaJobSchedule` (`02:30`, sem `zone`), `B2EnvioAlertaContribuintesSchedule` (`02:00`), `B3EnvioAlertaPlacasSchedule` (`01:00`), `B4ExportaEquipamentosSchedule` (`07:00`), `B5ImportaEquipamentosSchedule` (`13:00`), `B6ImportaArquivosSASSchedule` (`05:00`), `ExportaAlertaContribuintesSchedule` (`07:00`), `ExportaAlertaPlacasSchedule` (`07:00`), `ImportaAlertaContribuintesSchedule` (`13:00`), `ImportaAlertaPlacasSchedule` (`13:00`).
  - **Cache agendado:** `EquipamentoCache#renovarCache` (`01:00`).
- **Entrada — Spring Batch (`confirmed`, inativo para negócio):**
  - `HRS_EMPLOYEE_SALARY_INCREASE_SINGLE_THREAD_JOB` (chunk=`20`) e `HRS_EMPLOYEE_SALARY_INCREASE_MULTI_THREAD_JOB` (chunk=`50`, throttle=`10`, `preventRestart()`). Agendamento desabilitado (`fis-batch.schedule.enabled=false`).
  - `AtualizaDadosDetranItemProcessor` (`ItemProcessor`) órfão sem job/step associado.
- **Entrada — API REST (`confirmed`):**
  - `/v1/job/*` (`JobOperationsRestController`, `ScheduleOperationsRestController`, `JobQueriesRestController`, `ScheduleQueriesRestController`), `/health` (`HealthCheck`), `/error/*` (`ErrorRestController`).
- **Persistência (`confirmed`):**
  - `appDataSource` (`jdbc/fis`) e `javaeeBatchDataSource` (`jdbc/fisbatch`, vinculado ao `DataSourceTransactionManager`) em `AppDomainJobsDatabaseConfiguration`.
  - Persistência real de negócio delegada aos DAOs Oracle JDBC e serviços Solr de `fis-domain`.

## 4. Fluxos principais observados

1. **Guarda de execução (`DefaultJob`):** antes de submeter tarefas (exceto em `B1`, que não invoca a guarda), os schedules verificam `validarServidorBatch()` (compara IP local com `IP_SERVIDOR_BATCH` no Solr, liberando o IP fixo de desenvolvimento `10.7.35.147`) e `validaBatchAtivo(JOB_NAME)` (`STATUS_{JOB_NAME} == "ATIVO"` no Solr).
2. **Desacoplamento de concorrência:** cada `*Schedule` cria seu próprio `Executors.newSingleThreadExecutor()` em `@PostConstruct` (e encerra em `@PreDestroy`), verificando `runningTask == null || runningTask.isDone()` antes de submeter a `*Task` correspondente (e em `A1`, um `fixedThreadPool(5)` processa até `1000` notificações com timeout de `60s` por item).
3. **Pipeline de dados FIS:** captura passagens (ONE/SOAP em `A4`), replica no Solr (`A5`), envia para PRF (`A3`) e Kafka (`A9`), atualiza mapa (`A6`), enriquece alertas com antena/UA/Detran (`A1`, `A7`, `A8`), dispara alertas Telegram (`A2`), e sincroniza grupos/equipamentos/alertas/SAS via FTP/CSV (`B1..B6`, `Exporta*`, `Importa*`).

## 5. Decisões e padrões técnicos observados

- **Ausência de `@Transactional` em `fis-batch`:** todas as operações transacionais (quando existentes) ficam a cargo de `fis-domain`; o `DataSourceTransactionManager` local aponta para `jdbc/fisbatch`.
- **Health check padrão:** `HealthCheck#check()` retorna apenas `application` (`true` fixo), embora `FisBatchDataSourceHealthChecker` também esteja registrado (`TF-037`).

## 6. Lacunas e itens pendentes

- Divergência `fis-domain:2.4.9` vs `2.4.12` (`conflicting`).
- Versões transitivas exatas de Spring, SolrJ, Kafka e Hibernate (`unknown`).
- Consumidores externos da API REST `/v1/job/*` e `/health` (`pending-verification`).
