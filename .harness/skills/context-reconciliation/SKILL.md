---
name: context-reconciliation
description: >
  Compara o conhecimento técnico registrado no Context Repository e na
  documentação central do INF com evidências atuais nos repositórios das
  aplicações, identifica divergências ou obsolescência e propõe atualizações.
---

# Context Reconciliation

## Objetivo

Garantir que o conhecimento mantido no Context Repository (`.harness/context/`), em `workspace.yaml` e em `docs/` permaneça fiel ao estado real dos repositórios das aplicações, detectando divergências (`conflicting`) e obsolescência (`stale`) e propondo atualizações rastreáveis para revisão humana.

## Entradas

- Escopo da reconciliação (um `project_id`, um domínio ou o ecossistema completo).
- `.harness/context/index.yaml`, `workspace.yaml` e `.harness/config.yaml`.
- Perfil e documentos atuais em `.harness/context/projects/{project_id}/` (quando existentes).
- Documentação global relevante (`docs/ARCHITECTURE.md`, `docs/DEPENDENCIES.md`, `docs/INTEGRATIONS.md`).
- Regras `.harness/rules/context-quality.md` e `.harness/rules/security.md`.

## Procedimento

### 1. Verificar metadados de atualidade e working tree

1. Ler `discovery.commit`, `discovery.inspected_at`, `discovery.working_tree_state` e os estados separados (`discovery_state`, `human_review_state`, `schema_validation_state`, `freshness_state`) no `PROFILE.yaml` e no `index.yaml`.
2. Comparar com o estado atual do repositório da aplicação (`git rev-parse HEAD`, `git status --short`, `git diff --name-only <commit_registrado>..HEAD`) usando apenas operações de leitura.
3. **Regra de working tree:** se `git status --short` indicar alterações locais (`working_tree_state: dirty`), registrar explicitamente que o commit `HEAD` não representa integralmente o estado inspecionado.

### 2. Revalidação seletiva de evidências (REF-003)

**Não classificar todo o perfil como `stale` apenas porque o commit `HEAD` mudou.** Aplicar matriz de impacto sobre os arquivos alterados desde `discovery.commit` para identificar **quais evidências** precisam ser revalidadas:

| Arquivos alterados desde `discovery.commit` | Evidências / Seções a revalidar |
|---|---|
| `pom.xml`, submódulos `*/pom.xml`, `pubspec.yaml`, `pubspec.lock`, `.fvm*`, `build.gradle` | `observed_version`, `language`, `build_tool`, `modules`, `dependencies`, `runtime`, `build_and_test` |
| Descritores (`web.xml`, `weblogic*.xml`, `persistence.xml`), migrations/DAOs (`database/`, `migrations/`) | `runtime`, `persistence`, `architecture` |
| Segurança (`*Security*`, `auth/`, `sefazgo-security-jwt.properties`, filtros/flavors) | `security`, `integrations` |
| Controllers REST, `RestControllerMapping`, `rest_client/`, handlers de sync (`offline/`, `sync/`) | `architecture`, `integrations`, `consumers`, `persistence.synchronization` |
| CI/CD (`.gitlab-ci.yml`, `Jenkinsfile`, `.agents/projeto.json`) e `test/` / `src/test/` | `build_and_test` |
| Alterações puramente locais em telas/regras internas sem impacto estrutural | Manter evidências não afetadas como `confirmed` e atualizar apenas metadados de verificação se necessário |

### 3. Confrontar fatos registrados e classificar achados

Confrontar apenas as evidências e seções impactadas (ou todo o escopo quando solicitado) e classificar:
- **`stale`**: evidência específica cuja fonte mudou e invalidou o fato anterior.
- **`needs-revalidation`** (no `freshness_state` do perfil): commit avançou tocando arquivos relevantes, aguardando revalidação pontual das evidências afetadas.
- **`conflicting`**: contradição entre fontes (ex.: `workspace.yaml` vs `pom.xml`, `docs/projeto.md` local vs `pubspec.yaml`, ou submódulos divergentes).
- **`confirmed`**: fato revalidado no estado atual.
- **`unknown` / `pending-verification`**: evidência anterior deixou de existir ou exige verificação adicional.

### 4. Propor atualizações controladas

1. Preparar uma proposta objetiva de atualização indicando exatamente:
   - Arquivos do Context Repository / documentação central a atualizar.
   - Evidência atual (`path`, `locator`, `commit`, `inspected_at`, `working_tree_state`) que justifica cada mudança.
   - Riscos ou impactos em consumidores decorrentes da divergência encontrada.
2. Aplicar atualizações no Context Repository somente após autorização explícita, mantendo `discovery.human_review_state: pending` até revisão humana final e `schema_validation_state: not-run` até execução efetiva do `context-validator`.

## Restrições

- **Não modificar** nenhum arquivo dentro dos repositórios das aplicações em `projects/`.
- Não alterar `workspace.yaml`, `docs/` ou `.harness/context/` sem autorização explícita quando a solicitação for apenas de verificação/análise.
- Não remover evidências válidas sem substituí-las por novas evidências verificadas.
- Não registrar credenciais, tokens ou dados sensíveis ao documentar divergências.
- Não realizar commits ou pushes sem autorização.

## Saída esperada

Relatório de reconciliação contendo:
- Escopo avaliado, commit registrado vs commit atual e data da verificação.
- Tabela de divergências detectadas (fonte registrada, evidência atual, classificação `stale`/`conflicting`, impacto).
- Proposta detalhada de atualizações no Context Repository e na documentação central.
- Recomendações para revisão humana.

## Critérios de conclusão

- Todos os itens do escopo confrontados com evidências atuais rastreáveis.
- Divergências claramente diferenciadas entre `stale`, `conflicting` e lacunas `pending-verification`.
- Nenhuma alteração realizada nos repositórios das aplicações.
- Proposta pronta para revisão e aprovação humana.
