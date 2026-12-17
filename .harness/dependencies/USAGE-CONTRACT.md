# Contrato de Utilização — Dependency Intelligence

> **Contrato declarativo compartilhado para consumo read-only pelas skills do INF Harness** (`context-selection`, `impact-analysis` e futuras consumidoras).  
> **Escopo:** procedimento declarativo (`runtime_enabled: false`); não concede permissões automáticas de execução nem autoriza regeneração automática de inventários ou edição de código corporativo.

---

## 1. Quando consultar (e quando NÃO consultar)

- **Consultar seletivamente** somente quando a tarefa apresentar potencial impacto interprojetos, incluindo:
  - alteração de DTOs, entidades ou classes compartilhadas (`gal-common`, `fis`);
  - alteração de contratos REST (`fis-service`, `gal-service`);
  - atualização ou conflito de dependências em `pom.xml` / `pubspec.yaml`;
  - investigação ou refatoração envolvendo múltiplas aplicações ou módulos compartilhados.
- **NÃO consultar** em tarefas estritamente locais sem evidência inicial de alcance interprojetos (ex.: ajuste interno de layout/widget, correção isolada de lógica privada sem impacto em contratos ou módulos compartilhados).
- **NÃO carregar** indiscriminadamente os nove arquivos em `.harness/dependencies/projects/*.json`; consultar apenas os recortes estritamente necessários via `query_dependencies.py` (saída JSON compacta).

---

## 2. Seleção do `project_id`

1. Identificar o `project_id` canônico exclusivamente a partir de [workspace.yaml](../../workspace.yaml) (`fis`, `fis-service`, `fis-batch`, `eon`, `gal-common`, `gal-service`, `gal-web`, `gal-batch`, `gal-mobile`).
2. Nunca inferir ou inventar identificadores fora de `workspace.yaml`.

---

## 3. Validação de disponibilidade, validade e atualidade (antes de usar como fonte atual)

Antes de aceitar o inventário como fonte atual, verificar disponibilidade dos artefatos e inspecionar o relatório JSON de `validate_dependencies.py` (não confiar apenas no `exit code`, pois avisos `[STALE]` não retornam `exit 1`):

| Estado identificado | Critério objetivo | Ação permitida |
|---|---|---|
| **Válido e atualizado** | `status: PASS`, `error_count: 0`, nenhum aviso `[STALE]` para os projetos/grafo envolvidos | Utilizar normalmente via `query_dependencies.py`. |
| **Válido com limitações** | `status: PASS`, `error_count: 0`, apenas avisos `[QUALITY]` (ex.: `LOCKFILE_MISSING`, `FVM_CONFIG_MISSING`) | Utilizar normalmente, reportando explicitamente as limitações registradas. |
| **Desatualizado (`stale`)** | `status: PASS` com aviso(s) `[STALE]` (commit `HEAD` divergente, working tree `dirty`, hash de manifesto alterado, `source_hashes` divergente ou aparecimento de `pubspec.lock`/FVM) | **Não utilizar como fonte atual**; acionar fallback declarativo (Seção 5) e sinalizar desatualização. **Nunca regenerar automaticamente.** |
| **Inexistente** | `graph.json` ou inventário do projeto ausente | Acionar fallback declarativo (Seção 5). |
| **Inválido** | `validate_dependencies.py` retorna `FAIL` (`error_count > 0`) ou JSON malformado | Recusar como fonte confiável (*fail-closed*) e acionar fallback declarativo (Seção 5). |
| **Atualidade indeterminada** | Verificação de hash/Git não pôde ser concluída (ex.: permissão negada no ambiente) | Tratar como `pending-verification`; não declarar como atualizado e complementar via fallback quando material. |
| **Ferramenta indisponível** | Python/`.venv` ou CLI indisponível/bloqueada por política | Acionar fallback declarativo (Seção 5) sem contornar permissões. |

---

## 4. Interpretação rigorosa dos resultados

1. **Relações vs. projetos únicos:** utilizar `metrics.unique_direct_consumers_count` / `unique_direct_providers_count` para contar projetos afetados e `metrics.direct_relations_count` para contar arestas distintas (`bom_import` + `build_library` entre dois projetos = `2` relações, `1` projeto único).
2. **Semântica distinta:** preservar rigorosamente a diferença entre `bom_import` (gerenciamento de versões), `build_library` (dependência de compilação), `rest_api` (consumo HTTP/REST), `module_aggregation`, `parent_inheritance` e `local_package`.
3. **Alcance potencial ≠ impacto confirmado:** uma relação ou caminho transitivo (`indirect_potential_reach` / `indirect_potential_consumers`) comprova apenas **alcance potencial no grafo estático**; impacto semântico exige confirmação dirigida em código-fonte read-only.
4. **Versão própria ≠ versão consumida ≠ incompatibilidade:** distinguir a versão declarada do próprio projeto (`project.declared_version`), a versão declarada/resolvida estaticamente de cada dependência e a versão observada no repositório alvo. Divergência de versão (`VERSION_DRIFT`) não comprova falha em runtime.
5. **Limites estáticos:** `static_only: true`, `transitive_tree_resolved: false` e `effective_runtime_version: null` devem ser preservados no relatório; ausência de consumidor no grafo não prova ausência absoluta de consumidores externos ou uso via *reflection*.

---

## 5. Procedimento de fallback declarativo

Quando a Dependency Intelligence estiver indisponível, inválida, desatualizada ou insuficiente:

1. Informar explicitamente a condição (quando material para a tarefa), sem ocultar erros, warnings ou limitações.
2. Utilizar [workspace.yaml](../../workspace.yaml) e o Context Repository (`.harness/context/projects/{project_id}/PROFILE.yaml` e `INTEGRATIONS.md`).
3. Consultar manifestos (`pom.xml`, `pubspec.yaml`) e fontes de código autorizadas de forma estritamente dirigida e read-only.
4. Preservar integralmente `.harness/rules/security.md` e `.harness/rules/git.md`.
5. Registrar as limitações e lacunas remanescentes no relatório.
6. Prosseguir com a análise quando as evidências alternativas forem suficientes; caso contrário, reportar a necessidade de verificação adicional.

**Proibido:** executar `extract_dependencies.py` automaticamente a partir de `context-selection` ou `impact-analysis`. A regeneração de inventários é operação separada sob autorização específica.
