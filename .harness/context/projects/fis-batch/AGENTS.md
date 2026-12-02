# FIS-BATCH (`fis-batch`) — Contexto e Instruções da Aplicação

> **Estado da descoberta:** `completed` | **Revisão humana:** `pending`  
> **Projeto ID (`workspace.yaml`):** `fis-batch`  
> **Domínio:** `fis` (Fiscalização Inteligente Seletiva)  
> **Repositório:** `projects/fis/fis-batch`  
> **Última inspeção:** `2026-12-02` | **Commit:** `9798afa0af329e3861b51cb2f91ed8b87b2fc666` (`master`, working tree `clean`)

## 1. Hierarquia de instruções

Este documento complementa — e não flexibiliza — as instruções superiores:

1. Global: `AGENTS.md` (raiz do workspace INF).
2. Domínio: `projects/fis/AGENTS.md`.
3. Aplicação (Context Repository): `.harness/context/projects/fis-batch/AGENTS.md`.
4. Local no repositório: nenhum `AGENTS.md` ou `.agents/` encontrado em `projects/fis/fis-batch` na inspeção de `2026-12-02`.

Em caso de conflito, reportar ao desenvolvedor antes de prosseguir.

## 2. Escopo e responsabilidade da aplicação

- **Papel no ecossistema (`confirmed`):** aplicação Java 8 / Maven multi-módulo (`domain`, `rest`, `ear`) empacotada como EAR para Oracle WebLogic (`/fis-batch`), responsável pelos processamentos agendados e assíncronos do domínio FIS:
  - **19 rotinas `@Scheduled`** (9 `fixedDelay` de alta frequência + 10 `cron` diárias) + `EquipamentoCache`, cobrindo enriquecimento de alertas no Solr, envio Telegram, integração PRF, leitura SOAP ONE, replicação Solr, atualização de mapa, consultas Detran, publicação Kafka, atualização de grupos de envio, exportação/importação FTP de equipamentos/alertas e importação de arquivos SAS.
  - **Infraestrutura Spring Batch presente, porém inativa para negócio:** `fis-batch.schedule.enabled=false` e os 2 jobs Spring Batch registrados são exemplos do arquétipo Oracle HR (`HRS_EMPLOYEE_SALARY_INCREASE_*`).
  - **API REST administrativa:** `/fis-batch/v1/job/*` protegida por JWT (`RS512`, roles `ADMIN`/`BASIC`), `/health` e Swagger.
- **Perfil técnico estruturado:** consultar `PROFILE.yaml` nesta mesma pasta.

## 3. Dependências e consumidores críticos

- **Dependência interna direta (`conflicting`):** `fis` (`br.gov.go.sefaz:fis:2.4.9` BOM + `fis-domain:2.4.9`), **divergente** de `fis` e `fis-service` (`2.4.12`, `TF-001`/`TF-015`). Não atualizar a versão sem autorização explícita e análise de impacto.
- **Consumidores conhecidos (`pending-verification`):** nenhum projeto interno do workspace INF depende de `fis-batch`.

## 4. Regras e cuidados específicos da aplicação

- **Não assumir que o negócio roda via Spring Batch:** alterações em jobs de negócio devem inspecionar `br.gov.go.sefaz.fis.batch.schedule.*` e `br.gov.go.sefaz.fis.batch.task.*`, além dos parâmetros de controle no **Apache Solr** (`IP_SERVIDOR_BATCH`, `STATUS_{JOB_NAME}`) via `DefaultJob`.
- **Bootstrap seletivo de `fis-domain`:** `AppDomainJobsInitializer` carrega `DomainServiceConfiguration` e `SolrConfiguration` (sem usar `DomainInitializer`), herdando o `@ComponentScan` implícito de `SolrConfiguration` (`TF-012`).
- **Ausência de testes automatizados (`TF-039`):** não há arquivos `.java` em `src/test`; alterações exigem revisão cuidadosa e validação controlada.
- **Atenção a achados técnicos conhecidos (`docs/findings/TECHNICAL-FINDINGS.md`):** `TF-001`/`TF-015` (divergência `fis:2.4.9` vs `2.4.12`), `TF-036` (Spring Batch ocupado apenas por exemplos HR e `AtualizaDadosDetranItemProcessor` órfão), `TF-037` (`FisBatchDataSourceHealthChecker` e `/health`), `TF-038` (bootstrap seletivo, IP hardcoded em `DefaultJob` e `B1` sem guarda), `TF-039` (sem testes) e `TF-040` (resquícios HR/Web).

## 5. Segurança e informações sensíveis

- **Nunca** ler, copiar ou expor conteúdos de `app-service-private-key.der`, `fis-batch-rest-jwt-credentials.properties` ou `fis-batch.filter` (`SEC-022`).
- Lembrar que integrações delegadas a `fis-domain` herdam `SEC-007`, `SEC-008` e `SEC-009`.
- Não executar comandos destrutivos, builds automáticos ou acessos a ambientes externos sem autorização.

## 6. Pendências e incertezas conhecidas

- Diferenças efetivas e intencionalidade da divergência `fis:2.4.9` vs `2.4.12` (`conflicting`).
- Versões transitivas exatas de Spring, Hibernate, SolrJ e Kafka (`unknown`, Nexus corporativo).
- Uso runtime/transitivo de `sefazgo-javaee-service-rest-client:1.17.1` (`pending-verification`).
- Consumidores externos da API REST `/v1/job/*` e `/health` (`pending-verification`).
- Auditoria de segredos nos arquivos sensíveis versionados (`pending-verification`).
