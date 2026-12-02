# FIS-INFOTRANSITO-BATCH (`gal-batch`) — Contexto e Instruções da Aplicação

> **Estado da descoberta:** `completed` | **Revisão humana:** `pending`  
> **Projeto ID (`workspace.yaml`):** `gal-batch`  
> **Domínio:** `gal` (Gestão de Apreensões e Liberações)  
> **Repositório:** `projects/gal/fis-infotransito-batch`  
> **Última inspeção:** `2026-12-02` | **Commit:** `998eeafd036104da4e9a8cdab4946d9c86684534` (`master`, working tree `clean`)

## 1. Hierarquia de instruções

Este documento complementa — e não flexibiliza — as instruções superiores:

1. Global: `AGENTS.md` (raiz do workspace INF).
2. Domínio: `projects/gal/AGENTS.md`.
3. Aplicação (Context Repository): `.harness/context/projects/gal-batch/AGENTS.md`.
4. Local no repositório: nenhum `AGENTS.md` ou `.agents/` encontrado em `projects/gal/fis-infotransito-batch` na inspeção de `2026-12-02`.

Em caso de conflito, reportar ao desenvolvedor antes de prosseguir.

## 2. Escopo e responsabilidade da aplicação

- **Papel no ecossistema (`confirmed`):** aplicação Java 8 / Maven multi-módulo (`domain`, `rest`, `ear`) empacotada como EAR para Oracle WebLogic (`/fis-infotransito-batch`), responsável pelos processamentos em lote e rotinas agendadas do domínio GAL:
  - **Spring Batch (2 jobs):** carga diária do arquivo de credenciamento do Mainframe via FTP (`TAE_CARGA_ARQUIVO_CONSULTA_CONTRIBUINTE_JOB`, 4 steps, chunk=500) e verificação periódica de conectividade dos bancos SBT e TAE (`VERIFICAR_CONEXAO_SBT_TAE_JOB`).
  - **Spring Scheduling (`@Scheduled`, 2 rotinas):** processamento diário de pessoas não encontradas (`ProcessarPessoasNaoEncontradasJob`, 09:30) e verificação/alerta por e-mail de pessoas não encontradas na RFB (`A1VerificarPessoaNaoEncontradaNaRfbJob`, 16:20).
  - **API REST administrativa:** endpoints `/v1/job/*` protegidos por JWT (RS512, roles `ADMIN` e `BASIC`), `/health` e Swagger.
- **Perfil técnico estruturado:** consultar `PROFILE.yaml` nesta mesma pasta.

## 3. Dependências e consumidores críticos

- **Dependência interna direta (`confirmed`):** `gal-common` (`br.gov.go.sefaz:fis-infotransito-common:1.9.1` como BOM + `fis-infotransito-common-domain:1.9.1` em `compile`), que provê bootstrap Spring (`FisInfotransitoCommonInitializer`), repositórios JPA/JDBC (`jdbc/tae`), cliente FTP, integração CAD/RFB e serviço de e-mail.
- **Consumidores conhecidos (`pending-verification`):** nenhum projeto interno do workspace INF depende de `gal-batch`. Operadores/ferramentas externas podem acionar `/fis-infotransito-batch/v1/job/*` e `/health`.

## 4. Regras e cuidados específicos da aplicação

- Preservar Java `1.8`, empacotamento EAR para WebLogic `12.2` e alinhamento de versão com `gal-common` (`1.9.1`).
- **Coexistência de dois modelos de agendamento:** alterações de schedule exigem verificar tanto `fis-infotransito-batch-rest-jobs.properties` (Spring Batch via `AppBatchApplicationLifecycleListener`) quanto anotações `@Scheduled` em `br.gov.go.sefaz.schedule.*`.
- **Dois datasources Oracle distintos:** não confundir `jdbc/tae_bach` (`javaeeBatchDataSource` / `sbtJdbcTemplate`, metadados Spring Batch SBT) com `jdbc/tae` (`dataSource` / `jdbcTemplate` / JPA de `gal-common`, dados TAE/TLD/GEN).
- **Idempotência e restart:** no job `TAE_CARGA_ARQUIVO_CONSULTA_CONTRIBUINTE_JOB`, preservar o controle por hash SHA-256, `ExecutionContext` e `saveState=true` no `FlatFileItemReader`.
- **Contratos REST administrativos:** não alterar rotas `/v1/job/*`, roles `@PreAuthorize` (`ADMIN` / `BASIC`) ou Jackson MixIns sem avaliar operadores/ferramentas consumidoras.
- **Atenção a achados técnicos conhecidos (`docs/findings/TECHNICAL-FINDINGS.md`):** `TF-031` (possível defeito em `AtualizarTabelasTaeServiceImpl#atualizarEstabelecimento`), `TF-032` (health checkers sem fechamento de conexão e sem `@Qualifier`), `TF-033` (código morto e ausência de `@Transactional` no fluxo de pessoas não encontradas), `TF-034` (`RepositoryConfig` não registrada e `TASK_SCHEDULER_POOL_SIZE=1`) e `TF-035` (`README.md` desatualizado e baixa cobertura de testes).

## 5. Segurança e informações sensíveis

- **Nunca** ler, copiar ou expor conteúdos de `app-service-private-key.der`, `fis-infotransito-batch-rest-jwt-credentials.properties`, `fis-infotransito-batch.filter` ou das credenciais em texto claro presentes em `README.md` (`SEC-019`, `SEC-020`).
- Não executar comandos destrutivos, builds automáticos ou acessos a ambientes externos sem autorização.
- Lembrar que integrações delegadas a `gal-common` herdam `SEC-011` e `SEC-012`.

## 6. Pendências e incertezas conhecidas

- Versões transitivas exatas de Spring Framework, Spring Batch, Spring Security e Hibernate (`unknown`, Nexus corporativo).
- Versão exata do Maven em CI/CD (`pending-verification`).
- Resultado da execução dos `2` arquivos de teste unitário (`9` `@Test`, não executados).
- Consumidores externos da API REST `/v1/job/*` e `/health` (`pending-verification`).
- Auditoria de segredos nos arquivos sensíveis versionados (`pending-verification`).
