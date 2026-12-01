# Skills — Procedimentos especializados

> INF Harness v0.1.0 — Workspace Foundation

## 1. Responsabilidade

Organizar conhecimentos procedurais reutilizáveis que ensinam os agentes a realizar tarefas específicas no INF.

## 2. Organização

Cada skill deve possuir uma pasta com `SKILL.md`, incluindo front matter YAML com `name` e `description`, objetivo, entradas, procedimento, entregáveis e restrições. Recursos complementares podem ser separados em `references/`, `scripts/` e `assets/` quando necessários.

Estrutura de referência (arquivos futuros são ilustrativos):

```text
skills/
  README.md
  workspace-analysis/
    SKILL.md
  # Futuramente:
  project-discovery/
  code-review/
  rest-endpoint/
  vera/
```

## 3. Diretrizes

Utilizar nomes estáveis em kebab-case. Carregar somente as skills pertinentes à tarefa (progressive disclosure). Não duplicar regras globais nem conceder permissões por meio de uma skill. Validar scripts antes de executá-los.

## 4. Status na v0.1.0

Skill inicial prevista: `workspace-analysis/SKILL.md`, destinada à análise do workspace e de dependências em modo somente leitura. A descoberta automática depende da ferramenta utilizada.

## 5. Referências internas

- [Instruções globais do INF](../../AGENTS.md)
- [Configuração do harness](../config.yaml)
- [Catálogo do workspace](../../workspace.yaml)
- [Arquitetura do ecossistema](../../docs/ARCHITECTURE.md)
