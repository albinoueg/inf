---
name: skill-selection
description: >
  Seleciona declarativamente e compõe o conjunto mínimo de skills elegíveis do
  INF Harness a partir de .harness/skills/registry.yaml, avaliando intenção,
  contexto, linguagem, ciclo de vida, revisão de segurança, modo de execução e
  autorizações, sem executar as ações das skills selecionadas.
metadata:
  owner: inf-harness
  version: "0.1.0"
---

# Skill Selection

## Objetivo

Atuar como ponto de entrada declarativo e estritamente somente leitura para identificar, filtrar por elegibilidade e compor o conjunto mínimo de skills adequadas a uma solicitação no ecossistema INF — recomendando skill principal, skills auxiliares, ordem de uso, parâmetros/modos pertinentes, autorizações necessárias e eventuais bloqueios, **sem executar** as ações das skills recomendadas.

## Quando utilizar

- No início de uma tarefa convencional no INF quando for necessário decidir qual skill (ou composição de skills) aplicar a partir da intenção do desenvolvedor.
- Quando houver dúvida entre skills adjacentes do catálogo (ex.: `code-review` vs. `skill-audit`, `skill-authoring` vs. `Skill Validator`) ou necessidade de compor skill principal com [context-selection](../context-selection/SKILL.md).
- Quando for preciso verificar elegibilidade (`status`, `security_review_state`, `execution_mode`) e pré-condições de autorização antes de acionar uma skill.

## Quando não utilizar

- Para selecionar documentos, perfis e regras de aplicações Java/Flutter (utilize [context-selection](../context-selection/SKILL.md)).
- Para auditar skills externas candidatas (utilize [skill-audit](../skill-audit/SKILL.md)) ou criar/evoluir skills (utilize [skill-authoring](../skill-authoring/SKILL.md)).
- Para executar a ação da skill escolhida ou validar sintaxe/schema de catálogo (utilize o `Skill Validator` em `.harness/tools/skill-validator/validate_skills.py`).
- **Prevenção de recursão:** nunca selecionar `skill-selection` a partir de si mesma; ela é invocada apenas como ponto de entrada explícito de roteamento inicial.

## Entradas

- Solicitação ou intenção informada pelo desenvolvedor.
- Catálogo oficial em [registry.yaml](../registry.yaml).
- Projeto alvo, domínio ou escopo (quando aplicáveis, consultados em `workspace.yaml`).

## Contexto necessário

Aplicar carregamento progressivo (*progressive disclosure*):

- **Camada mínima global:** [AGENTS.md](../../../AGENTS.md), `workspace.yaml`, `.harness/config.yaml`, `.harness/context/index.yaml`.
- **Catálogo oficial:** [registry.yaml](../registry.yaml) (ler primeiro antes de abrir qualquer `SKILL.md`).
- **Rules aplicáveis:** [security.md](../../rules/security.md) (sempre obrigatória) e [skill-quality.md](../../rules/skill-quality.md).
- **Frontmatters/corpos sob demanda:** abrir `SKILL.md` **somente** das candidatas potencialmente relevantes filtradas no `registry.yaml` (nunca carregar integralmente todas as skills do workspace).

## Pré-condições

1. Consultar [registry.yaml](../registry.yaml) como única fonte de catálogo de skills.
2. Confirmar que o procedimento permanece em modo `read-only` (apenas recomendação de seleção, sem executar ações das skills selecionadas).
3. Solicitar esclarecimento ao desenvolvedor **somente** quando houver ambiguidade material que impeça identificar a intenção ou o escopo mínimo.

## Procedimento

### 1. Interpretar intenção e escopo

1. Identificar a intenção real do desenvolvedor (ex.: revisão de código, criação/refinamento de skill, auditoria de candidata externa, descoberta ou reconciliação de contexto, análise de impacto).
2. Identificar projeto, domínio, linguagem (`java`, `dart`, `any`) e escopo operacional quando aplicáveis via `workspace.yaml`.
3. Se nenhuma skill do ecossistema corresponder à necessidade (ex.: tarefa pontual ou validação puramente estrutural coberta pelo `Skill Validator`), preparar **seleção vazia** com justificativa objetiva.

### 2. Filtrar candidatas por metadados (sem ranking numérico arbitrário)

1. Inspecionar [registry.yaml](../registry.yaml) avaliando `category`, `languages`, `execution_mode`, `status`, `security_review_state` e `references_skills`.
2. Abrir apenas o frontmatter e as seções *Quando utilizar / Quando não utilizar* das candidatas compatíveis para confirmar aderência real — sem atribuir pontuações ou rankings numéricos arbitrários.

### 3. Verificar elegibilidade, políticas e autorizações

A elegibilidade depende **cumulativamente** de cinco fatores: ciclo de vida (`status`), revisão de segurança (`security_review_state`), compatibilidade (linguagem/escopo), pré-condições e autorizações aplicáveis. **Estados impeditivos de segurança prevalecem sempre sobre estados favoráveis do ciclo de vida** (ex.: uma skill `active` com `security_review_state: needs-revalidation` ou `rejected` é inelegível).

Aplicar essa verificação **à skill principal e a todas as skills auxiliares necessárias**, distinguindo **dependências obrigatórias** (se bloqueada/inelegível, bloqueia a composição) de **dependências opcionais** (registrar bloqueio sem ignorá-lo):

- **`active`:** elegível, sempre subordinada às políticas globais e autorizações exigidas pelo seu `execution_mode`.
- **`experimental`:** elegível somente sob as condições vigentes de uso supervisionado (declarar essa condição explicitamente).
- **`draft`:** **não elegível** para uso operacional fora de fluxo autorizado de avaliação.
- **`deprecated`:** não recomendar para novos fluxos.
- **`security_review_state` em `pending`, `in-review`, `rejected` ou `needs-revalidation`:** **não elegível automaticamente**; registrar explicitamente o bloqueio ou pendência de aprovação humana.
- **Separação seleção ≠ autorização:** recomendar uma skill nunca concede permissão de escrita, terminal, Git ou rede. Se a skill adequada exigir autorização ainda não concedida (ex.: `controlled-write`, `Deep Review` ou escrita fora do workspace), marcá-la como **bloqueada / aguardando autorização** e **nunca substituí-la por outra skill para contornar restrições**.

### 4. Definir composição, parâmetros e ordem de uso

1. Distinguir claramente **skill principal** (responsável pelo objetivo central) de **skills auxiliares obrigatórias e opcionais** (somente quando realmente necessárias, ex.: [context-selection](../context-selection/SKILL.md) para carregar contexto mínimo de um projeto), verificando a elegibilidade de cada dependência sem ignorar bloqueios.
2. Respeitar `references_skills` no [registry.yaml](../registry.yaml), evitando ciclos, duplicações e carregamento excessivo.
3. Identificar parâmetros e modos pertinentes à skill selecionada (ex.: `Standard Review` como padrão vs. `Deep Review` somente quando solicitado/autorizado na `code-review`; escopo Git; alvo de auditoria).

### 5. Consolidar recomendação declarativa

Emitir a saída concisa da seção *Saída esperada*, deixando explícito que a execução posterior permanece sujeita às permissões globais e à autorização humana aplicável.

## Restrições

- Modo estritamente **`read-only`**: **nunca** executar as ações das skills selecionadas nem modificar arquivos do workspace ou das aplicações corporativas.
- **Nunca** importar, instalar, promover ou ativar skills automaticamente.
- **Nunca** substituir uma skill bloqueada ou inelegível por outra para contornar restrições de segurança ou governança.
- Não duplicar responsabilidades de [context-selection](../context-selection/SKILL.md), [skill-audit](../skill-audit/SKILL.md), [skill-authoring](../skill-authoring/SKILL.md) ou do Context Repository.
- Não conceder permissões adicionais nem flexibilizar [security.md](../../rules/security.md) ou [AGENTS.md](../../../AGENTS.md).

## Quality Gates

> *Nota: enquanto `runtime_enabled: false`, estes Quality Gates são controles declarativos e procedimentais, não impostos por um runtime.*

- **Carregamento progressivo:** [registry.yaml](../registry.yaml) consultado antes de abrir `SKILL.md` e apenas candidatas relevantes inspecionadas.
- **Elegibilidade respeitada:** `status` e `security_review_state` verificados sem promover ou contornar bloqueios.
- **Seleção mínima e sem ciclos:** apenas skills necessárias selecionadas, sem ranking numérico arbitrário e sem auto-seleção recursiva.
- **Somente leitura preservado:** zero execuções de skills selecionadas e zero alterações em arquivos.

## Tratamento de falhas

- **`.harness/skills/registry.yaml` ausente, inválido ou inacessível:** interromper imediatamente (*fail-closed*) e reportar a indisponibilidade do catálogo; **nunca** improvisar catálogo, metadados ou elegibilidade de skills.
- **Ambiguidade material na intenção ou escopo:** solicitar esclarecimento objetivo ao desenvolvedor antes de recomendar a skill.
- **Nenhuma skill adequada no catálogo:** retornar **seleção vazia** com justificativa clara (indicando ferramenta do harness, como `Skill Validator`, quando pertinente).
- **Skill principal ou dependência auxiliar obrigatória inelegível (`draft`/`pending`/`needs-revalidation`/`rejected`) ou sem autorização:** registrar explicitamente como **bloqueada / aguardando autorização**, sem contornar políticas.

## Saída esperada

- **Modo compacto (tarefas convencionais sem bloqueios ou ambiguidades):** apresentar de forma enxuta intenção, projeto/escopo, skill principal, auxiliares necessárias (obrigatórias/opcionais), modo/parâmetros, elegibilidade e autorizações aplicáveis.
- **Modo detalhado (obrigatório quando houver ambiguidades, bloqueios, composição complexa ou solicitação explícita):** apresentar explicitamente:

1. **Intenção identificada**
2. **Projeto e escopo** *(quando aplicáveis)*
3. **Skill principal** *(ou `nenhuma — seleção vazia`)*
4. **Skills auxiliares necessárias** *(obrigatórias e opcionais, ou `nenhuma`)*
5. **Ordem de utilização** *(quando houver composição)*
6. **Parâmetros ou modo de execução pertinentes**
7. **Justificativa da seleção** *(resumida)*
8. **Elegibilidade** (`status`, `security_review_state` e condições de uso — principal e auxiliares)
9. **Autorizações necessárias**
10. **Bloqueios ou ausência de skill adequada** *(quando aplicáveis)*

## Critérios de conclusão

- Catálogo [registry.yaml](../registry.yaml) consultado com *progressive disclosure*.
- Elegibilidade, políticas de segurança e autorizações avaliadas sem contorno de restrições.
- Saída estruturada entregue em modo estritamente `read-only`, sem executar as ações das skills selecionadas.

## Referências

- [Instruções globais do INF](../../../AGENTS.md)
- [Skill Registry](../registry.yaml)
- [Seleção de contexto](../context-selection/SKILL.md)
- [Regra de qualidade de skills](../../rules/skill-quality.md)
- [Regra de segurança](../../rules/security.md)
