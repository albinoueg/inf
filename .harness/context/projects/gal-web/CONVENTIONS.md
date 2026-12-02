# FIS-INFOTRANSITO-WEB (`gal-web`) — Convenções de Código

> **Estado da descoberta:** `completed` | **Revisão humana:** `pending` | **Validação formal:** `passed`  
> **Projeto ID (`workspace.yaml`):** `gal-web`  
> **Última inspeção:** `2026-12-02` | **Commit:** `c13d0c3b167dd3ad826137bed6e666ec1fe89e95` | **Working tree:** `clean`

## 1. Estrutura de pacotes / pastas

- **Pacote raiz (`confirmed`):** `br.gov.go.sefaz`
- **Organização observada (`confirmed`):**
  - `fis-infotransito-web-domain`: `br.gov.go.sefaz.config`, `br.gov.go.sefaz.config.init`.
  - `fis-infotransito-web-web`: `br.gov.go.sefaz.web.{config,config.init,constants,controller,controller.controlleradvice,controller.handler,controller.health,enums,support,utils}` e `br.gov.go.sefaz.infotransito.web.dto`.
  - Views Thymeleaf: `src/main/resources/views/` agrupadas por módulo funcional (`auth`, `cadastro-parametros/*`, `consulta-{cte,mdfe,nfe}`, `delegacias`, `layout`, `monitoramento-apreensoes/*`, `publico`, `relatorios/*`, `user`).
  - Assets estáticos: `src/main/webapp/resources/{css,fonts,images,js,vendors}`.

## 2. Nomenclatura

- **Controllers (`confirmed`):** sufixo `*Controller` na maioria das classes (exceções: `AutenticadorTermoApreensao`, `AutenticadorTermoLiberacao`, `HealthCheck`).
- **DTOs locais (`confirmed`):** apenas `2` DTOs próprios (`ResponseMessageDto`, `SideBarDto`); beans de formulário e entidades vêm de `gal-common`.
- **Constantes e menus (`confirmed`):** rotas e nomes de views centralizados em `ControllerMapping.java`; itens de menu lateral em `EnumMenuGAL.java`; chaves de mensagem em `Messages.java`, `EnumMessageAction.java` e `EnumMessageKey.java`.
- **Templates HTML (`confirmed`):** `kebab-case` (`index.html`, `cadastro.html`, `consulta.html`, `layout-master.html`, `dados-termo-apreensao.html`; há arquivos com typo `cosulta-cte-*.html`, `cosulta-mdfe-*.html`, `cosulta-nfe-*.html`).

## 3. Padrões de implementação

- **Fluxo MVC (`confirmed`):** controllers retornam `ModelAndView` (`21` arquivos) com atributos de página (`page`), formulário (`objeto` / `*Bean`), estado do menu (`SideBarControllerAdvice`) e mensagens via `MessageElementTagParameters`; chamadas AJAX retornam `ResponseEntity` (`10` arquivos) ou `@ResponseBody`.
- **Autorização (`confirmed`):** `@PreAuthorize("hasAnyRole('ROLE_...')")` em `13` controllers + `@AuthenticationPrincipal UsuarioAutenticadoDetails`. Observadas inconsistências de role em `MinutaController#L357` e nos controllers de relatório (`TF-027`).
- **Tratamento de erros (`confirmed`):** `ControllerAdviceHandler` (`@ControllerAdvice`) trata `AccessDeniedException` (403 → `auth/access-denied`), `HttpRequestMethodNotSupportedException` (405 → `errors/method-not-supported`) e `Throwable` (500 → `errors/internal-error` com stacktrace no modelo), complementado por `ErrorsController` e `web.xml#error-page`.
- **Logging (`confirmed`):** Log4j 2 (`LogManager`/`Logger`) em `3` classes Java + `log4j2.xml` (`0` usos diretos de SLF4J).
- **Injeção de dependências (`confirmed`):** `@Autowired` em campos (`field injection`), frequentemente sem modificador `private` nos controllers de relatório/autenticação.
- **Desvios observados (`confirmed`):** uso generalizado de `@GetMapping` em rotas mutáveis (`/save`, `/update`, `/acao`, `/excluir/{id}`, `/deletar/{id}`, `/situacao/{id}/{isAtivo}`, `/ativar`, `/inativar`), uso de `javax.ws.rs.core.MediaType` em `8` controllers Spring MVC e apenas `1` arquivo usando `@Valid`.

## 4. Estilo e formatação

- **Ferramentas de lint / análise estática configuradas (`confirmed`):** nenhum arquivo dedicado de Checkstyle, PMD ou SpotBugs encontrado no repositório; encoding `UTF-8` em `pom.xml#L22-L23`.

## 5. Evidências e pendências

- Evidências em `FisInfotransitoWebMvcConfiguration.java`, `ControllerMapping.java`, `ControllerAdviceHandler.java`, `SideBarControllerAdvice.java`, `EnumMenuGAL.java` e varredura de `43` arquivos Java e `73` templates HTML (commit `c13d0c3b167dd3ad826137bed6e666ec1fe89e95`).
- Não alterar nomes de rotas ou templates sem verificar referências nos arquivos `.html` e `.js` em `webapp/resources/js/`.
