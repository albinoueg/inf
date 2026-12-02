---
name: project-discovery
description: >
  Coordena o procedimento de descoberta técnica de uma aplicação do ecossistema
  INF e produz os artefatos estruturados no Context Repository central
  (.harness/context/projects/{project_id}/) sem modificar o repositório da aplicação.
---

# Project Discovery

## Objetivo

Orquestrar a inspeção estática e rastreável de uma aplicação do ecossistema INF para produzir e atualizar seu perfil técnico (`PROFILE.yaml`) e documentos complementares (`AGENTS.md`, `ARCHITECTURE.md`, `CONVENTIONS.md`, `INTEGRATIONS.md`, `BUILD-AND-TEST.md`) no Context Repository central, seguindo os padrões de qualidade e segurança do INF Harness.

## Entradas

- Identificador canônico da aplicação (`project_id`) conforme `workspace.yaml`.
- `workspace.yaml`, `.harness/config.yaml` e `.harness/context/index.yaml`.
- Schema `.harness/context/schemas/project-profile.schema.json`.
- Templates em `.harness/context/templates/`.
- Regra `.harness/rules/context-quality.md` e `.harness/rules/security.md`.
- Skill especializada conforme a tecnologia da aplicação:
  - `java-project-discovery` para projetos Java.
  - `flutter-project-discovery` para projetos Flutter/Dart.

## Procedimento

### 1. Preparação e verificação de escopo

1. Confirmar o `project_id`, o domínio (`fis` ou `gal`), a linguagem e o caminho do repositório em `workspace.yaml`.
2. Verificar o estado do repositório da aplicação apenas com comandos de leitura (`git status`, `git rev-parse HEAD`, `git branch --show-current`) quando disponíveis.
3. Registrar data da inspeção (`inspected_at`), hash do commit (`commit`) e estado da working tree (`working_tree_state`: `clean`, `dirty` ou `unknown`). Não tratar o commit como representação fiel de uma working tree `dirty`.
4. Ler `.harness/rules/context-quality.md`, `.harness/rules/security.md` e, quando a aplicação possuir harness/instruções locais (`AGENTS.md`, `.agents/`), observar `docs/adr/ADR-0003-local-harness-coexistence.md`.

### 2. Execução da descoberta especializada

1. Carregar a skill especializada correspondente (`java-project-discovery` ou `flutter-project-discovery`).
2. Executar a inspeção estática estritamente em modo somente leitura no repositório da aplicação.
3. Coletar evidências rastreáveis (`claim`, `field`, `path`, `locator`) para cada fato confirmado.
4. Classificar toda informação com um dos estados válidos: `confirmed`, `inferred`, `pending-verification`, `unknown`, `conflicting` ou `stale`.

### 3. Consolidação no Context Repository

1. Utilizar os templates em `.harness/context/templates/` como base para gerar os arquivos em `.harness/context/projects/{project_id}/`:
   - `PROFILE.yaml`
   - `AGENTS.md`
   - `ARCHITECTURE.md`
   - `CONVENTIONS.md`
   - `INTEGRATIONS.md`
   - `BUILD-AND-TEST.md`
2. Garantir conformidade estrutural de `PROFILE.yaml` com `.harness/context/schemas/project-profile.schema.json` e executar `.harness/tools/context-validator/validate_context.py` quando o ambiente Python autorizado estiver disponível; caso contrário, manter `schema_validation_state: not-run`.
3. Registrar explicitamente em `pending_information` tudo o que não pôde ser verificado estaticamente e registrar descobertas técnicas/segurança relevantes de forma sanitizada em `docs/findings/`.
4. Atualizar os estados separados (`discovery_state`, `human_review_state: pending`, `schema_validation_state`, `freshness_state`) em `.harness/context/index.yaml` somente quando autorizado.

### 4. Sanitização e encaminhamento para revisão humana

1. Revisar todos os arquivos gerados para assegurar ausência de credenciais, tokens, senhas, chaves ou dados sensíveis.
2. Manter `discovery.human_review_state: pending` até revisão e aprovação explícita por um desenvolvedor ou arquiteto. Autoavaliação do agente não confere aprovação.
3. Reportar divergências encontradas em relação a `workspace.yaml` ou `docs/` sem alterar automaticamente a documentação global sem autorização.

## Restrições

- **Não modificar** nenhum arquivo dentro do repositório da aplicação inspecionada (`projects/{domain}/{repo}/`).
- Não executar builds, testes ou scripts da aplicação.
- Não instalar dependências nem acessar ambientes externos ou de produção.
- Não inventar fatos, versões, contratos ou regras de negócio para preencher lacunas.
- Não reproduzir segredos ou credenciais eventualmente observados no código-fonte.
- Não realizar commits ou pushes sem autorização explícita.

## Saída esperada

- Artefatos gerados ou propostos em `.harness/context/projects/{project_id}/` (`PROFILE.yaml` + documentos Markdown).
- Relatório de descoberta contendo:
  - Identificação, commit e data da inspeção.
  - Fatos confirmados com evidências.
  - Divergências detectadas (ex.: versões conflitantes ou dependências não catalogadas).
  - Lacunas e informações pendentes (`unknown` / `pending-verification`).
  - Observações sanitizadas de segurança, se houver.
  - Solicitação explícita de revisão humana.

## Critérios de conclusão

- `PROFILE.yaml` sintaticamente válido e aderente ao `project-profile.schema.json`.
- Todas as afirmações relevantes sustentadas por evidências (`path` e `locator`).
- Nenhum dado fictício tratado como fato e nenhum dado sensível exposto.
- Repositório da aplicação completamente inalterado.
- Status de revisão humana explicitado (`human_reviewed: false` até aprovação).
