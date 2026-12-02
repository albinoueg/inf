# Skills — Procedimentos especializados

> INF Harness v0.2.0 (em desenvolvimento) — Context Engineering

## 1. Responsabilidade

Organizar conhecimentos procedurais reutilizáveis e independentes de ferramenta que ensinam os agentes a realizar tarefas específicas no INF.

## 2. Organização

Cada skill deve possuir uma pasta com `SKILL.md`, incluindo front matter YAML com `name` e `description`, objetivo, entradas, procedimento, restrições, saída esperada e critérios de conclusão. Recursos complementares podem ser separados em `references/`, `scripts/` e `assets/` quando necessários.

Estrutura atual (pastas futuras são ilustrativas):

```text
skills/
  README.md
  workspace-analysis/
    SKILL.md
  project-discovery/
    SKILL.md
  java-project-discovery/
    SKILL.md
  flutter-project-discovery/
    SKILL.md
  context-selection/
    SKILL.md
  context-reconciliation/
    SKILL.md
  # Futuramente:
  code-review/
  rest-endpoint/
  vera/
```

## 3. Diretrizes

Utilizar nomes estáveis em kebab-case. Carregar somente as skills pertinentes à tarefa (*progressive disclosure*). Não duplicar regras globais nem conceder permissões por meio de uma skill. Validar scripts antes de executá-los.

## 4. Status na v0.2.0 (em desenvolvimento)

Seis skills disponíveis em modo declarativo/procedural:

- [workspace-analysis](workspace-analysis/SKILL.md) — análise do ecossistema, dependências e impactos entre projetos.
- [project-discovery](project-discovery/SKILL.md) — coordenação da descoberta técnica e geração de documentos no Context Repository.
- [java-project-discovery](java-project-discovery/SKILL.md) — descoberta técnica especializada para aplicações Java/Maven.
- [flutter-project-discovery](flutter-project-discovery/SKILL.md) — descoberta técnica especializada para aplicações Flutter/Dart.
- [context-selection](context-selection/SKILL.md) — seleção progressiva de contexto a partir de `index.yaml` e `workspace.yaml`.
- [context-reconciliation](context-reconciliation/SKILL.md) — verificação de atualidade, detecção de divergências e proposta de atualizações.

## 5. Referências internas

- [Instruções globais do INF](../../AGENTS.md)
- [Configuração do harness](../config.yaml)
- [Context Repository](../context/README.md)
- [Regra de qualidade de contexto](../rules/context-quality.md)
- [Catálogo do workspace](../../workspace.yaml)
- [Arquitetura do ecossistema](../../docs/ARCHITECTURE.md)
