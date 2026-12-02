# FIS — Contexto e Instruções da Aplicação

> **Estado da descoberta:** `completed` | **Revisão humana:** `pending`  
> **Projeto ID (`workspace.yaml`):** `fis`  
> **Domínio:** `fis`  
> **Repositório:** `projects/fis/fis`  
> **Última inspeção:** `2026-12-02` | **Commit:** `eceec1be7dc328b307ec3118a1fd10572fdc0162` | **Working tree:** `clean`

## 1. Hierarquia de instruções

Este documento complementa — e não flexibiliza — as instruções superiores:

1. Global: `AGENTS.md` (raiz do workspace INF).
2. Domínio: `projects/fis/AGENTS.md`.
3. Aplicação (Context Repository): `.harness/context/projects/fis/AGENTS.md`.
4. Local no repositório: inexistente em `projects/fis/fis` na data da inspeção (`2026-12-02`).

Em caso de conflito, reportar ao desenvolvedor antes de prosseguir.

## 2. Escopo e responsabilidade da aplicação

- **Papel no ecossistema:** aplicação corporativa web (`/fis`) do domínio **Fiscalização Inteligente Seletiva (FIS)**, empacotada em EAR para Oracle WebLogic (`fis-ear.ear`), e provedora do artefato compartilhado `br.gov.go.sefaz:fis-domain` (regras de negócio, persistência Oracle JDBC, Apache Solr, Kafka, ONE/SOAP, FTP, S3/OBS, Telegram e integrações REST).
- **Perfil técnico estruturado:** consultar `PROFILE.yaml` nesta mesma pasta.

## 3. Dependências e consumidores críticos

- **Dependências diretas internas:** submódulos intra-projeto (`fis-domain`, `fis-security`, `fis-web`, `fis-ear`). Não depende de outros projetos do `workspace.yaml`.
- **Consumidores diretos (compilação Maven):**
  - `fis-service` (`2.4.8`, domínio `fis`): importa BOM `br.gov.go.sefaz:fis:2.4.12` e consome `br.gov.go.sefaz:fis-domain:2.4.12` (`confirmed`).
  - `fis-batch` (`2.4.6`, domínio `fis`): importa BOM `br.gov.go.sefaz:fis:2.4.9` e consome `br.gov.go.sefaz:fis-domain:2.4.9` (`conflicting` com `2.4.12` local — ver `TF-001` e `TF-015`).
- **Consumidores indiretos a avaliar em alterações de `fis-domain`:** `eon` (domínio `fis`) e `gal-mobile` (domínio `gal`), ambos consumidores REST de `fis-service`.

## 4. Regras e cuidados específicos da aplicação

- Preservar Java `1.8`, empacotamento EAR para Oracle WebLogic e versões existentes de dependências.
- **Avaliação obrigatória de impacto:** qualquer alteração em `fis-domain` (assinaturas de serviços, modelos/DTOs, exceções, `DomainInitializer`, `PropertiesSupport`, dependências transitivas) exige avaliação prévia em `fis-service` e `fis-batch`, considerando a divergência de versão (`2.4.12` vs `2.4.9`).
- **Persistência Oracle:** validar diretamente em `br.gov.go.sefaz.fis.oraclerepository.jdbc` (`JdbcTemplate`); não presumir uso ativo de entidades `@Entity` JPA apenas pelo `README.md` ou `FisDomainJpaConfiguration` (`TF-011`).
- **Apache Solr:** considerar a coexistência de `Spring Data Solr` (`repository/`) e `SolrJ` direto (`solrservice/` com Kerberos e Basic Auth) e observar a URL hardcoded em `SolrConfiguration.java#L27` (`TF-012`).
- **Dependências sem uso estático observado (`no-usage-observed`):** não remover `fis-security`, `spring-jms`, `poi`/`poi-ooxml` ou `not-yet-commons-ssl` sem validação em runtime/DI/JasperReports.
- **Conflitos internos conhecidos:** observar a divergência de versão do `jasperreports` (`6.15.0` em `fis-domain` vs `6.3.0` em `fis-web`) e as dependências `SNAPSHOT` (`economia-s3-obs`, `templates-thymeleaf`) (`TF-013`).

## 5. Segurança e informações sensíveis

- **Nunca reproduzir** credenciais do `projects/fis/fis/README.md` (`SEC-006`), o valor de `EnumInfoTelegram.BOT_TOKEN` (`SEC-007`), nem ler/reproduzir o conteúdo de `fis-service-private-key-local.der`, `tdpfishomol.keytab` ou dos arquivos Maven `.filter`/`filter.properties` (`SEC-008`).
- Observar que `DomainServiceConfiguration.java#L49` desabilita a validação SSL/TLS no `RestTemplate` (`SEC-009`) e que `sefazgo-security.properties` controla o modo de autenticação ativo (`JWT`).
- Não executar comandos destrutivos, builds automáticos ou acessos a ambientes externos sem autorização explícita.

## 6. Pendências e incertezas conhecidas

- Versões exatas de Spring Framework, Spring Security (core/web), Hibernate e Hystrix Javanica herdadas de `sefazgo-javaee-*:1.17.1` (Nexus corporativo, fora do workspace INF).
- Diferenças efetivas entre `fis:2.4.9` (usado por `fis-batch`) e `fis:2.4.12` (local e `fis-service`).
- Versão exata do Oracle WebLogic em execução (`unknown`) e template CI externo `pipeline/project-java/build-deploy.yml` (`unknown`).
- Resultado da execução dos 4 testes JUnit de `fis-domain/src/test` (`pending-verification`).
