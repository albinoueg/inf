# FIS-INFOTRANSITO-COMMON (`gal-common`) — Contexto e Instruções da Aplicação

> **Estado da descoberta:** `completed` | **Revisão humana:** `pending`  
> **Projeto ID (`workspace.yaml`):** `gal-common`  
> **Domínio:** `gal` (Gestão de Apreensões e Liberações)  
> **Repositório:** `projects/gal/fis-infotransito-common`  
> **Última inspeção:** `2026-12-02` | **Commit:** `c90bb7d5d40b918dcd2a5ca0094ea18472394bb3` (`master`, working tree `clean`)

## 1. Hierarquia de instruções

Este documento complementa — e não flexibiliza — as instruções superiores:

1. Global: `AGENTS.md` (raiz do workspace INF).
2. Domínio: `projects/gal/AGENTS.md`.
3. Aplicação (Context Repository): `.harness/context/projects/gal-common/AGENTS.md`.
4. Local no repositório: nenhum `AGENTS.md` ou `.agents/` encontrado em `projects/gal/fis-infotransito-common` na data da inspeção.

Em caso de conflito, reportar ao desenvolvedor antes de prosseguir.

## 2. Escopo e responsabilidade da aplicação

- **Papel no ecossistema (`confirmed`):** biblioteca Java/Maven compartilhada (`br.gov.go.sefaz:fis-infotransito-common-domain:1.9.1`, empacotamento `jar`) que centraliza o núcleo de domínio do GAL: bootstrap Spring (`FisInfotransitoCommonInitializer`), persistência Oracle (JPA 2/Hibernate/Spring Data JPA e Spring JDBC sobre `jdbc/tae`), entidades v1/v2 (`62 @Entity`), DTOs, mappers manuais, serviços de negócio (`60 @Service`), relatórios JasperReports, templates de e-mail Thymeleaf e integrações externas (WSO2, Portal SEFAZ, CAD, CCE, CRED-E, Oracle UCM, FTP, SMTP e DTE).
- **Perfil técnico estruturado:** consultar `PROFILE.yaml` nesta mesma pasta.

## 3. Dependências e consumidores críticos

- **Dependências internas do workspace INF:** nenhuma (`dependencies: []` em `workspace.yaml`).
- **Dependências corporativas externas críticas:** `sefazgo-javaee-domain:1.17.1`, `sefazgo-javaee-domain-historico:1.17.1`, `sefazgo-javaee-web-thymeleaf:1.17.1`, `portalsefaz-apps-web-client:1.22.1`, `sefazgo-ucm-oracle:1.3.1`, `sefazgo-ucm-api:1.3.1`, `crede-core-lib-model:1.0.37`.
- **Consumidores diretos obrigatórios para análise de impacto (`confirmed`):**
  - `gal-service` (`FIS-INFOTRANSITO-SERVICE`, versão `1.9.1`) — também impacta indiretamente `gal-mobile` caso altere DTOs/regras expostas via REST.
  - `gal-web` (`FIS-INFOTRANSITO-WEB`, versão `1.9.1`).
  - `gal-batch` (`FIS-INFOTRANSITO-BATCH`, versão `1.9.1`).

## 4. Regras e cuidados específicos da aplicação

- Preservar Java `1.8`, versões corporativas (`sefazgo-javaee-* 1.17.1`, `portalsefaz-apps-web-client 1.22.1`) e alinhamento de versão com `gal-service`, `gal-web` e `gal-batch`.
- Avaliar obrigatoriamente os três consumidores diretos (`gal-service`, `gal-web`, `gal-batch`) e o consumidor indireto (`gal-mobile`, via `gal-service`) antes de alterar entidades JPA, DTOs, assinaturas de `@Service`, exceções ou `FisInfotransitoCommonInitializer`.
- Respeitar a coexistência entre entidades/mappers legados (`model/*`) e `model.v2/*`; quatro tabelas (`TAE_MINUTA_TERMO_APREENSAO`, `TAE_MOTIVO_LIBERACAO`, `TAE_UNIDADE_ADM_UTILIZADA`, `GEN_MUNICIPIO`) possuem entidades duplicadas entre v1 e v2.
- Não presumir uso de MapStruct: apesar de declarado no `pom.xml`, todos os mappers observados são manuais e `mapstruct-processor` não está configurado.
- Não remover dependências sem uso estático observado (`mapstruct`, `gson`) nem alterar o `<scope>compile</scope>` do Lombok sem validar impacto em runtime e nos três projetos consumidores.
- Atenção à duplicação do bean `DataSource dataSource()` (`jdbc/tae`) entre `FisInfotransitoCommonJpaConfiguration` e `FisInfotransitoCommonJdbcConfiguration` ao modificar configurações Spring.
- Não confiar em `Readme.MD` como fonte única de verdade (desatualizado: menciona empacotamento `EAR` e Jaspersoft Studio `6.11.0`, além de conter credenciais de desenvolvimento em texto claro).

## 5. Segurança e informações sensíveis

- **Não ler nem reproduzir** o conteúdo dos 8 arquivos em `src/main/filters/` (`filter.properties`, `ftp.filter`, `cad.filter`, `ucm.filter`, `smtp.filter`, `dte.filter`, `cce.filter`, `crede.filter`).
- **Não reproduzir** as credenciais de banco de dados de desenvolvimento presentes em `Readme.MD#L44-L50`.
- Registrar atenção para `SEC-011`: clientes `RestTemplate` em `FisInfotransitoCommonServiceConfiguration` e `RestTemplateBuilder` desabilitam verificação SSL/TLS (e hostname em `RestTemplateBuilder`).
- Não executar builds, testes, commits, pushes ou acessos a serviços externos sem autorização explícita.

## 6. Pendências e incertezas conhecidas

- Versões transitivas exatas de Spring Framework, Hibernate, Spring Data JPA, Jackson e EhCache (`unknown` — resolvidas no Nexus corporativo via `sefazgo-javaee-domain:1.17.1`).
- Resultado atual da suíte de testes (`22` arquivos / `145` métodos `@Test` em `src/test/java` — `pending-verification`, não executados).
- Eventual dependência em runtime ou pelos consumidores sobre `mapstruct:1.4.2.Final` e `gson:2.2.4` (`pending-verification`).
- Auditoria de segredos nos 8 arquivos `.filter` (`pending-verification`).
