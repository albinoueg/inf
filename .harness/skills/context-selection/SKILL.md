---
name: context-selection
description: >
  Seleciona progressivamente o conjunto mínimo e suficiente de documentos,
  perfis, regras e skills do INF Harness para uma atividade, considerando
  projeto principal, domínio, dependências, consumidores e objetivo da tarefa.
---

# Context Selection

## Objetivo

Aplicar **carregamento progressivo** (*progressive disclosure*) para montar o pacote de contexto estritamente necessário a uma atividade no ecossistema INF, maximizando precisão técnica e evitando leitura indiscriminada de documentos irrelevantes.

## Entradas

- Solicitação ou objetivo da atividade.
- `.harness/context/index.yaml`.
- `workspace.yaml` e `.harness/config.yaml`.
- `AGENTS.md` (instruções globais).

## Procedimento

### 1. Carregar camada mínima global

Ler sempre apenas a base indispensável:
- `AGENTS.md`
- `workspace.yaml`
- `.harness/config.yaml`
- `.harness/context/index.yaml`

### 2. Identificar escopo da atividade

1. Identificar o **projeto principal** (`project_id`) e o **domínio** (`fis`, `gal` ou ambos).
2. Consultar `workspace.yaml` para identificar:
   - Dependências diretas do projeto principal.
   - Consumidores diretos e indiretos (incluindo integrações cross-domain, como `gal-mobile → fis-service`).
3. Classificar a natureza da atividade (ex.: análise arquitetural, manutenção de código, alteração de contrato REST, descoberta técnica, reconciliação, documentação).

### 3. Selecionar contexto por camadas (carregamento progressivo)

Carregar somente o necessário em cada nível:

1. **Nível Global (sob demanda):**
   - `docs/ARCHITECTURE.md` e `docs/DEPENDENCIES.md` quando a atividade envolver visão sistêmica ou impacto entre projetos.
   - `docs/INTEGRATIONS.md`, `docs/BUSINESS-DOMAIN.md`, `docs/GLOSSARY.md` e `docs/adr/` apenas quando pertinentes ao escopo.
2. **Nível de Domínio:**
   - `projects/{domain}/AGENTS.md` do domínio principal (e do domínio consumidor, se houver impacto cross-domain).
3. **Nível de Projeto (Context Repository):**
   - Consultar `index.yaml` para o `project_id` principal:
     - Carregar `PROFILE.yaml` e `AGENTS.md` primeiro (quando já descobertos).
     - Carregar seletivamente `ARCHITECTURE.md`, `CONVENTIONS.md`, `INTEGRATIONS.md` ou `BUILD-AND-TEST.md` conforme o tipo de tarefa.
   - Para projetos dependentes ou consumidores afetados, carregar inicialmente apenas o `PROFILE.yaml` ou `INTEGRATIONS.md` (quando existentes), evitando carregar toda a documentação de projetos não modificados.
   - Se o projeto ainda estiver com `discovery_status: pending-verification`, consultar diretamente apenas os arquivos mínimos necessários no repositório da aplicação (ex.: `pom.xml`, `pubspec.yaml`, arquivos-alvo).
4. **Rules obrigatórias e aplicáveis:**
   - Sempre considerar `.harness/rules/security.md`.
   - Carregar `.harness/rules/git.md` antes de qualquer análise/operação Git ou alteração de arquivos.
   - Carregar `.harness/rules/cross-project.md` quando houver consumidores ou dependências afetadas.
   - Carregar `.harness/rules/context-quality.md` em atividades de descoberta, documentação ou reconciliação.
5. **Skills aplicáveis:**
   - Selecionar apenas a(s) skill(s) diretamente relacionadas à tarefa (ex.: `workspace-analysis`, `project-discovery`, `context-reconciliation`).

### 4. Verificar atualidade e conflitos

1. Conferir `discovery.status`, `discovery.inspected_at` e `discovery.commit` no `PROFILE.yaml` carregado.
2. Caso o perfil esteja marcado como `stale`, `conflicting` ou desatualizado em relação ao código inspecionado, sinalizar explicitamente e considerar a execução de `context-reconciliation`.

## Restrições

- Não carregar indiscriminadamente todos os arquivos de `docs/` ou de todas as nove aplicações.
- Não pular regras obrigatórias de segurança (`.harness/rules/security.md`).
- Não modificar arquivos durante a seleção de contexto.
- Não presumir que um perfil `pending-verification` ou `stale` substitui a verificação direta no código-fonte quando a tarefa exige precisão.

## Saída esperada

Plano ou manifesto conciso de contexto selecionado contendo:
- Projeto principal, domínio(s), dependências e consumidores considerados.
- Lista dos arquivos carregados e justificativa breve de seleção.
- Rules e skills selecionadas.
- Eventuais alertas de contexto ausente (`pending-verification`), obsoleto (`stale`) ou conflitante (`conflicting`).

## Critérios de conclusão

- Contexto mínimo suficiente selecionado de forma rastreável a partir de `index.yaml` e `workspace.yaml`.
- Nenhum documento irrelevante carregado sem justificativa.
- Regras obrigatórias de segurança e escopo respeitadas.
- Lacunas ou alertas de atualidade comunicados explicitamente.
