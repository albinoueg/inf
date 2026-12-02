# FIS-INFOTRANSITO-BATCH (`gal-batch`) — Arquitetura

> **Estado da descoberta:** `completed` | **Revisão humana:** `pending`  
> **Projeto ID (`workspace.yaml`):** `gal-batch`  
> **Última inspeção:** `2026-12-02` | **Commit:** `998eeafd036104da4e9a8cdab4946d9c86684534` (`master`, working tree `clean`)

## 1. Visão geral arquitetural

- **Estilo arquitetural (`confirmed`):** aplicação Java/Maven multi-módulo em Spring Java Config puro, combinando **Spring Batch** (jobs orientados a chunk e tasklet persistidos no schema SBT), **Spring Scheduling** (`@Scheduled`) e **API REST Spring MVC + JWT** para operação e monitoramento dos jobs.
- **Empacotamento / distribuição (`confirmed`):** Enterprise Archive (`fis-infotransito-batch-ear.ear`) para Oracle WebLogic `12.2`, expondo o WAR `fis-infotransito-batch-rest.war` no `contextRoot` `/fis-infotransito-batch`.

## 2. Estrutura de módulos / diretórios

| Módulo / Diretório | Tipo / Empacotamento | Responsabilidade | Status | Evidência (`path#locator`) |
|---|---|---|---|---|
| `fis-infotransito-batch` | Parent (`pom`) | Versão `1.3.1`, Java `1.8`, BOM `gal-common:1.9.1`, `context-service=/fis-infotransito-batch` | `confirmed` | `projects/gal/fis-infotransito-batch/pom.xml#L3-L60` |
| `fis-infotransito-batch-domain` | Domain (`jar`) | Configs Spring Batch/Scheduling/DB, 2 Jobs Spring Batch, 2 `@Scheduled`, 5 serviços (`47` `.java` main, `2` test) | `confirmed` | `projects/gal/fis-infotransito-batch/fis-infotransito-batch-domain/pom.xml#L10-L43` |
| `fis-infotransito-batch-rest` | REST/Web (`war`) | Bootstrap Web/Security JWT, API `/v1/job/*`, `/health`, `/error/*`, Swagger, MixIns, listener WebLogic (`30` `.java` main, `0` test) | `confirmed` | `projects/gal/fis-infotransito-batch/fis-infotransito-batch-rest/pom.xml#L10-L69` |
| `fis-infotransito-batch-ear` | EAR (`ear`) | Empacotamento `fis-infotransito-batch-ear.ear` e `weblogic-application.xml` | `confirmed` | `projects/gal/fis-infotransito-batch/fis-infotransito-batch-ear/pom.xml#L11-L55` |

## 3. Camadas e componentes principais

- **Bootstrap e inicialização (`confirmed`):**
  - `FisInfotransitoBatchApplicationInitializer` (`AbstractAnnotationConfigDispatcherServletInitializer`): carrega no contexto raiz `JwtRestSecurityInitializer`, `FisInfotransitoBatchRestServiceJwtSecurityConfiguration` e `FisInfotransitoBatchDomainInitializer` (que agrega `FisInfotransitoCommonInitializer`, `FisInfotransitoBatchDomainJobsDatabaseConfiguration`, `FisInfotransitoBatchDomainJobsConfiguration`, `FisInfotransitoBatchScheduleConfiguration` e `BatchInitializer`); no servlet carrega `FisInfotransitoBatchRestServiceWebMvcConfiguration` e `FisInfotransitoBatchRestServiceSwaggerConfiguration`.
  - `AppBatchApplicationLifecycleListener` (declarado em `weblogic-application.xml`): no `postStart`, consulta `BatchExecutorService.getRegisteredJobNames()` e agenda cada job com os parâmetros de `fis-infotransito-batch-rest-jobs.properties`; no `preStop`, desagenda os jobs.
- **Entrada — Jobs Spring Batch (`confirmed`):**
  - `TAE_CARGA_ARQUIVO_CONSULTA_CONTRIBUINTE_JOB` (`CredenciamentoGalJobConfiguration`): cron `0 5 2 * * ?` (`stuck.fallback=240m`), parâmetro opcional `dataReferencia` (`yyyy-MM-dd`, default `D-1` em `America/Sao_Paulo`).
  - `VERIFICAR_CONEXAO_SBT_TAE_JOB` (`DatabaseConnectionCheckJobConfiguration`): cron `0 0/17 * * * ?` (`stuck.fallback=17m`).
- **Entrada — Tarefas `@Scheduled` (`confirmed`):**
  - `ProcessarPessoasNaoEncontradasJob` (`0 30 9 * * ?`, `America/Sao_Paulo`).
  - `A1VerificarPessoaNaoEncontradaNaRfbJob` (`0 20 16 * * ?`, `America/Sao_Paulo`).
- **Entrada — API REST (`confirmed`):**
  - `JobOperationsRestController` e `ScheduleOperationsRestController` (`/v1/job/{start,restart,stop,abandon,schedule,unschedule}`, role `ADMIN`).
  - `JobQueriesRestController` e `ScheduleQueriesRestController` (`/v1/job/{running,id,schedule}`, roles `ADMIN`/`BASIC`).
  - `HealthController` (`/health`, com `AppDatasourceHealthChecker` e `SbtDatasourceHealthChecker`) e `ErrorRestController` (`/error/{404,405,500}`).
- **Negócio (`confirmed`):**
  - `CredenciamentoArquivoFtpService` e `CredenciamentoCargaService` (`job.credenciamento.service`).
  - `PessoaNaoEncontradaServiceImpl`, `AtualizarTabelasPosCadastroImpl`, `AtualizarTabelasTaeServiceImpl`, `AtualizarTabelasTldServiceImpl` e `AtualizarDocumentosImpl` (`br.gov.go.sefaz.service.impl`).
- **Persistência (`confirmed`):**
  - **SBT (`jdbc/tae_bach`):** `javaeeBatchDataSource` e `sbtJdbcTemplate` em `FisInfotransitoBatchDomainJobsDatabaseConfiguration` para metadados do Spring Batch (`SBT_JOB_INSTANCE`, etc.).
  - **TAE/GEN (`jdbc/tae`):** delegada aos repositórios JPA e JDBC de `gal-common` (`@EnableJpaRepositories` com `enableDefaultTransactions = false`).

## 4. Fluxos principais observados

1. **Carga de Credenciamento GAL (`TAE_CARGA_ARQUIVO_CONSULTA_CONTRIBUINTE_JOB`):**
   - **Step 1 (`DOWNLOAD_STEP`, `PROPAGATION_NOT_SUPPORTED`):** `BaixarArquivoCredenciamentoTasklet` resolve `dataReferencia` (`D-1` padrão), baixa `/fis/Dados_Mainframe/CREDW0000_yyyyMMdd.txt` via FTP (`CredenciamentoArquivoFtpService`) com arquivo `.part`, validação de tamanho antes/depois, cálculo de SHA-256 em streaming e até `3` tentativas locais (backoff `2s * tentativa`). Em restart, valida que o hash do arquivo não mudou.
   - **Step 2 (`INICIALIZAR_CARGA_STEP`, `@Transactional`):** `InicializarCargaCredenciamentoTasklet` cria o registro da carga via `CredenciamentoCargaJdbcRepository.criarCarga(...)` e salva `idCarga` no `JobExecutionContext`.
   - **Step 3 (`PROCESSAR_STEP`, chunk=`500`, sem retry/skip automático):** `CredenciamentoArquivoReader` (`FlatFileItemReader`, UTF-8, `strict=true`, `saveState=true`) -> `CredenciamentoArquivoProcessor` (valida layout posicional de `130` caracteres, datas estritas `uuuuMMdd`, situação `[1-9]`, 8 indicadores `[01]` -> `S/N`, SHA-256; linhas inválidas seguem encapsuladas sem lançar exceção) -> `CredenciamentoArquivoWriter` -> `CredenciamentoCargaService.processarChunk` (`@Transactional`: busca em lote IE/situações/termos, deduplica no chunk, insere novos, atualiza alterados, persiste erros por linha e incrementa contadores).
   - **Step 4 (`FINALIZAR_STEP`, `@Transactional(readOnly = true)`):** `FinalizarCargaCredenciamentoTasklet` consulta resumo, registra totalizadores em log e remove a cópia local.
2. **Verificação de Conectividade (`VERIFICAR_CONEXAO_SBT_TAE_JOB`):**
   - Step único com `PROPAGATION_NOT_SUPPORTED`: executa `SELECT COUNT(1)` com `ROWNUM = 1` em `SBT_JOB_INSTANCE` (`sbtJdbcTemplate`) e `TAE_PESSOA_NAO_ENCONTRADA` (`jdbcTemplate`). Sem retry/skip.
3. **Processamento de Pessoas Não Encontradas (`ProcessarPessoasNaoEncontradasJob`, `@Scheduled` 09:30):**
   - Carrega `TAE_PESSOA_NAO_ENCONTRADA` via JPA, ordena por ID, verifica/cadastra PF/PJ em `GEN` via `IntegracaoCADService` (`gal-common`), atualiza referências em tabelas `TAE`/`TLD` e documento CNH via repositórios JPA/JDBC de `gal-common`, e remove o registro pendente. Faz retry manual (`10` tentativas, `1 min`) para `GenericJDBCException`.
4. **Verificação RFB e Alerta por E-mail (`A1VerificarPessoaNaoEncontradaNaRfbJob`, `@Scheduled` 16:20):**
   - Consulta CPFs e CNPJs distintos em `TAE_PESSOA_NAO_ENCONTRADA` (retry manual `10` tentativas, `1 min`, para `ORA-02399`/`ORA-01012`), consulta API CAD/RFB e envia e-mail via `EnvioTermoApreeensaoEmailService` quando recebe HTTP `404`.

## 5. Decisões e padrões técnicos observados

- **Transações diferenciadas por natureza do step:** `PROPAGATION_NOT_SUPPORTED` em steps de I/O externo/leitura multi-datasource (download FTP e health check de banco); `@Transactional` por chunk (`500`) na persistência da carga de credenciamento; ausência de `@Transactional` nos serviços do fluxo `@Scheduled` de pessoas não encontradas (`TF-033`).
- **Thread pools:** `ThreadPoolTaskScheduler` com `poolSize = 1` e `ThreadPoolTaskExecutor` com `core = 5`, `max = 10` (`FisInfotransitoBatchDomainJobsConfiguration`).
- **Observação estrutural:** `RepositoryConfig.java` não é registrada no inicializador nem escaneada (`TF-034`).

## 6. Lacunas e itens pendentes

- Comportamento em runtime de `SbtDatasourceHealthChecker` (injeta `DataSource` sem `@Qualifier`) e impacto da serialização em `TASK_SCHEDULER_POOL_SIZE = 1` (`pending-verification`).
- Versões transitivas exatas de Spring Batch / Spring Framework / Hibernate (`unknown`).
- Eventuais consumidores externos da API REST `/v1/job/*` (`pending-verification`).
