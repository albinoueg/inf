# FIS-INFOTRANSITO-WEB (`gal-web`) — Contexto e Instruções da Aplicação

> **Estado da descoberta:** `completed` | **Revisão humana:** `pending` | **Validação formal:** `passed`  
> **Projeto ID (`workspace.yaml`):** `gal-web`  
> **Domínio:** `gal`  
> **Repositório:** `projects/gal/fis-infotransito-web`  
> **Última inspeção:** `2026-12-02` | **Commit:** `c13d0c3b167dd3ad826137bed6e666ec1fe89e95` | **Working tree:** `clean`

## 1. Hierarquia de instruções

Este documento complementa — e não flexibiliza — as instruções superiores:

1. Global: `AGENTS.md` (raiz do workspace INF).
2. Domínio: `projects/gal/AGENTS.md`.
3. Aplicação (Context Repository): `.harness/context/projects/gal-web/AGENTS.md`.
4. Local no repositório: não existe `AGENTS.md` nem `.agents/` em `projects/gal/fis-infotransito-web/`.

Em caso de conflito, reportar ao desenvolvedor antes de prosseguir.

## 2. Escopo e responsabilidade da aplicação

- **Papel no ecossistema (`confirmed`):** Aplicação web Java/Maven do domínio **Gestão de Apreensões e Liberações (GAL)**, empacotada em EAR/WAR para **Oracle WebLogic** sob o context root `/infotransito`.
- **Responsabilidades principais:**
  - Interface web Spring MVC + Thymeleaf (Bootstrap/jQuery) para auditores fiscais autenticados via Portal SEFAZ.
  - Monitoramento e consulta de minutas, termos de apreensão, termos de liberação e documentos fiscais (DF-e).
  - Gestão de 8 cadastros administrativos de parâmetros (`/cadastro-parametros/*`), utilizados inclusive nas tabelas básicas do ecossistema GAL.
  - Geração de relatórios CSV (UTF-8 BOM em Base64) e exportações PDF via JasperReports.
  - Páginas públicas de autenticação de Termo de Apreensão e Termo de Liberação (`/publico/**`).
- **Perfil técnico estruturado:** consultar `PROFILE.yaml` nesta mesma pasta.

## 3. Dependências e consumidores críticos

- **Dependência interna de compilação (`confirmed`):** `gal-common` (`br.gov.go.sefaz:fis-infotransito-common:1.9.1` como BOM e `fis-infotransito-common-domain:1.9.1` em compilação). Toda camada de entidades JPA v1/v2, Specifications, repositórios JPA/JDBC, serviços de negócio, relatórios Jasper e clientes externos reside em `gal-common`.
- **Consumidores diretos (`confirmed`):** aplicação final de usuários (auditores fiscais via navegador e público externo nas rotas `/publico/**`). Alterações em cadastros de parâmetros gravados no Oracle impactam os dados lidos por `gal-service` e `gal-mobile`.

## 4. Regras e cuidados específicos da aplicação

- Preservar Java `1.8`, empacotamento multi-módulo (`domain` JAR, `web` WAR, `ear` EAR), context root `/infotransito` e alinhamento com `gal-common:1.9.1`.
- Preservar os templates Thymeleaf sob `classpath:/views/` e os dialetos configurados (`SefazgoDialect`, `LayoutDialect`, `SpringSecurityDialect`).
- Atenção à ausência de testes automatizados Java (`0` arquivos em `src/test/java`) — qualquer refatoração exige validação manual cuidadosa.
- Atenção às inconsistências de `@PreAuthorize` (`TF-027`), condições duplicadas em `RelatorioMercadoriaLiberadaController` (`TF-026`) e uso de `@GetMapping` em rotas mutáveis (`TF-029`) — não alterar silenciosamente fora de tarefa dedicada e autorizada.

## 5. Segurança e informações sensíveis

- Não registrar nem expor credenciais, tokens, senhas ou chaves observadas em `Readme.MD`, `sefazgo-security.properties` ou `src/main/filters/infotransito-web.properties`.
- Consultar observações sanitizadas `SEC-016`, `SEC-017` e `SEC-018` em `docs/findings/SECURITY.md`.
- Não executar comandos destrutivos, builds automáticos ou acessos a ambientes externos sem autorização.

## 6. Pendências e incertezas conhecidas

- Versões transitivas exatas de Spring Framework, Spring Security, Hibernate, Thymeleaf e Jackson resolvidas via Nexus (`unknown`).
- Versão exata do Maven no CI/CD (`pending-verification`).
- Uso efetivo do bean `JwtAuthorizationTokenClientFactory` (`resourceApp="FIS"`) configurado em `FisInfotransitoCommonRestTemplateConfiguration` (`pending-verification`).
- Auditoria dedicada de segredos em `src/main/filters/infotransito-web.properties` (`pending-verification`).
