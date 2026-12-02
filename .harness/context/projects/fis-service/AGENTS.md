# FIS-SERVICE — Contexto e Instruções da Aplicação

> **Estado da descoberta:** `completed` | **Revisão humana:** `pending` | **Validação formal:** `passed`  
> **Projeto ID (`workspace.yaml`):** `fis-service`  
> **Domínio:** `fis`  
> **Repositório:** `projects/fis/fis-service`  
> **Última inspeção:** `2026-12-02` | **Commit:** `6d76a4f542531022351404a4f492c5660c9400ea` | **Working tree:** `clean`

## 1. Hierarquia de instruções

Este documento complementa — e não flexibiliza — as instruções superiores:

1. Global: `AGENTS.md` (raiz do workspace INF).
2. Domínio: `projects/fis/AGENTS.md`.
3. Aplicação (Context Repository): `.harness/context/projects/fis-service/AGENTS.md`.
4. Local no repositório: `projects/fis/fis-service/AGENTS.md` (inexistente na data da inspeção).

Em caso de conflito, reportar ao desenvolvedor antes de prosseguir.

## 2. Escopo e responsabilidade da aplicação

- **Papel no ecossistema:** API REST corporativa (`/fis-service`) do domínio FIS (Fiscalização Inteligente Seletiva), empacotada em EAR (`fis-service-ear.ear`) para Oracle WebLogic, construída com **Spring MVC + Spring Security (JWT) + Springfox Swagger 2** sobre Java 8 e Maven.
- **Delegação de negócio e persistência:** O `fis-service` atua como fachada REST; serviços de negócio, entidades JPA/Hibernate e integrações de domínio são providos por `br.gov.go.sefaz:fis-domain:2.4.12` (projeto `fis`).
- **Perfil técnico estruturado:** consultar [PROFILE.yaml](PROFILE.yaml) nesta mesma pasta.

## 3. Dependências e consumidores críticos

- **Dependência interna crítica:** `fis` (`br.gov.go.sefaz:fis:2.4.12` como BOM `managed-only` e `br.gov.go.sefaz:fis-domain:2.4.12` como dependência `consumed`).
- **Consumidores diretos a avaliar em qualquer alteração de contrato REST:**
  - `eon` (domínio `fis`, aplicativo mobile Flutter — `INT-001`).
  - `gal-mobile` (domínio `gal`, aplicativo mobile Flutter — integração **cross-domain** `INT-003`).

## 4. Regras e cuidados específicos da aplicação

- Preservar Java 8 (`1.8`), empacotamento EAR/WAR para WebLogic e arquitetura Spring MVC (não presumir nem introduzir Spring Boot ou Spring Batch).
- Não alterar URIs (`/v1`, `/v2`, `/v3`), DTOs, serialização Jackson (`IgnoreHibernatePropertiesInJackson`), códigos HTTP ou formato de erro (`MensagemRetorno`) sem avaliar impacto em `eon` e `gal-mobile`.
- Seguir a separação existente entre `controller/queries/*`, `controller/operations/*` e interfaces Swagger `controller/docs/*Documentable`.
- Considerar que alterações de segurança em `RestServiceJwtSecurityConfiguration` ou `RestControllerMapping` afetam autenticação JWT stateless e rotas públicas/isentas.
- Não utilizar `fis-service-resources` para novas classes de negócio sem validação arquitetural prévia (o módulo atual contém apenas classes HR de arquétipo não importadas em `fis-service-rest`).
- Observar que não há testes automatizados (`src/test` ausente) no repositório; toda alteração exige plano explícito de validação.

## 5. Segurança e informações sensíveis

- Nunca ler, reproduzir ou versionar valores sensíveis de `fis-service-rest/src/main/filters/fis-service.filter` (propriedades `fis-service.security.password.*`).
- Nunca alterar chaves públicas RSA (`portalsefaz-public-key-*.der`), regras de `WebSecurity.ignoring()` ou `@PreAuthorize` sem autorização explícita.
- Não executar builds (`mvn`), deploys ou acessos ao Nexus/WebLogic/ambientes externos sem autorização.

## 6. Pendências e incertezas conhecidas

- Versões exatas de dependências transitivas (Spring, Hibernate, Springfox, Hystrix, SolrJ) dependem da descoberta do projeto `fis`.
- Persistência (bancos de dados, schemas, datasources) pertence ao `fis-domain` (`pending-verification`).
- Divergências observadas no código (sem alteração): `fis-service-messages` vs `fis-service-rest-messages.properties`, assinatura de `handleOperationException` em `ErrorHandlerRestController`, divergência `fis:2.4.12` vs `fis:2.4.9` no `fis-batch`.
