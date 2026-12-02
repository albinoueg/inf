# FIS-INFOTRANSITO-SERVICE (`gal-service`) — Contexto e Instruções da Aplicação

> **Estado da descoberta:** `completed` | **Revisão humana:** `pending` | **Validação formal:** `passed`  
> **Projeto ID (`workspace.yaml`):** `gal-service`  
> **Domínio:** `gal`  
> **Repositório:** `projects/gal/fis-infotransito-service`  
> **Última inspeção:** `2026-12-02` | **Commit:** `cc2b151d7090c0e15c6b85997bb4bd687104ca49` | **Working tree:** `clean`

## 1. Hierarquia de instruções

Este documento complementa — e não flexibiliza — as instruções superiores:

1. Global: `AGENTS.md` (raiz do workspace INF).
2. Domínio: `projects/gal/AGENTS.md`.
3. Aplicação (Context Repository): `.harness/context/projects/gal-service/AGENTS.md`.
4. Local no repositório: não existe `AGENTS.md` nem `.agents/` em `projects/gal/fis-infotransito-service/`.

Em caso de conflito, reportar ao desenvolvedor antes de prosseguir.

## 2. Escopo e responsabilidade da aplicação

- **Papel no ecossistema (`confirmed`):** API REST Java/Maven do domínio **Gestão de Apreensões e Liberações (GAL)**, empacotada em EAR/WAR para **Oracle WebLogic** sob o context root `/infotransito-service`.
- **Responsabilidades principais:**
  - Autenticação dual-token via Portal SEFAZ (`POST /v1/auth/usuario`), emitindo `Authorization` (usuário para `gal-service`) e `Authorization-inf` (sistema `INF` para `fis-service`).
  - Exposição de tabelas básicas sem JWT (`/v2/informacoes-basicas/**`) para sincronização offline-first do aplicativo mobile.
  - Endpoints REST v1 e v2 de minutas, termos de apreensão, termos de liberação, consultas fiscais/contribuinte/DF-e, dados/fotos de funcionários SEFAZ e recepção de logs do mobile.
- **Perfil técnico estruturado:** consultar `PROFILE.yaml` nesta mesma pasta.

## 3. Dependências e consumidores críticos

- **Dependência interna de compilação (`confirmed`):** `gal-common` (`br.gov.go.sefaz:fis-infotransito-common:1.9.1` como BOM e `fis-infotransito-common-domain:1.9.1` em compilação). Toda persistência Oracle (`jdbc/tae`), entidades JPA v1/v2, repositórios e clientes WSO2/CAD/CCE/CRED-E/UCM/FTP/SMTP/DTE são delegados ao `gal-common`.
- **Consumidor crítico (`confirmed`):** `gal-mobile` (`FIS-INFOTRANSITO-MOBILE`), via `DioRestClient` (`/infotransito-service`), incluindo autenticação dual-token, carga offline de tabelas básicas e fila `MinutaSyncHandler`.

## 4. Regras e cuidados específicos da aplicação

- Preservar Java `1.8`, empacotamento multi-módulo (`domain` JAR, `rest` WAR, `ear` EAR) e alinhamento com `gal-common:1.9.1`.
- **Não alterar contratos REST v1/v2, headers (`Authorization` e `Authorization-inf`), códigos HTTP ou payloads JSON** sem avaliar impacto direto no `gal-mobile`, especialmente:
  - `POST /v1/auth/usuario` (autenticação dual-token usada também pelo cliente `fis-service` do mobile);
  - `GET /v2/informacoes-basicas/**` (carga offline de tabelas básicas em SQLite);
  - `POST /v2/minutas/cadastrar` e `POST /v2/minutas/emitir` (consumidos pela fila `MinutaSyncHandler`);
  - Consultas fiscais servidas ao módulo `fis` do `gal-mobile` (`/v1/consulta-contribuinte`, `/v1/cce/contribuintes/detalhamento`, `/v1/contribuintes/autos-infracao`, `/v2/consulta-documento-fiscal`).
- Atenção a rotas mutáveis atualmente expostas via `HTTP GET` (`excluir`, `cancelar`, `substituir`, `delete/pessoa`) — não alterar o verbo HTTP sem coordenação com `gal-mobile`.
- Considerar a ausência de `@PreAuthorize` em rotas específicas (`TipoVeiculoPadraoSeedController`, parte de `TermoLiberacaoController` e `SefazController`) e o fallback de `ErrorHandlerRestController` (`Exception.class` -> `400 BAD_REQUEST`) ao evoluir endpoints.

## 5. Segurança e informações sensíveis

- Não registrar nem expor credenciais, tokens, senhas ou chaves observadas em `README.md`, `sefazgo-security-jwt.properties` ou `src/main/filters/`.
- Consultar observações sanitizadas `SEC-013`, `SEC-014` e `SEC-015` em `docs/findings/SECURITY.md`.
- Não executar comandos destrutivos, builds automáticos ou acessos a ambientes externos sem autorização.

## 6. Pendências e incertezas conhecidas

- Versões transitivas exatas de Spring Framework, Spring Security, Hibernate e Jackson resolvidas via `sefazgo-javaee-*:1.17.1` no Nexus (`unknown`).
- Versão exata do Maven executada no CI/CD (`pending-verification`).
- Resultado de execução dos `28 @Test` em `src/test/java` (`pending-verification` — não executados).
- Auditoria dedicada de segredos em `src/main/filters/fis-infotransito-service.properties` e `domain/src/main/filters/filter.properties` (`pending-verification`).
- Confirmação de eventuais consumidores para rotas sem referência observada no `gal-mobile` (`pending-verification`).
