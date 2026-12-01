# Agents — Agentes especializados

> INF Harness v0.1.0 — Workspace Foundation

## 1. Responsabilidade

Definir papéis, responsabilidades, competências e limites dos agentes que atuarão no INF.

## 2. Organização

Cada definição deve indicar objetivo, contexto necessário, ferramentas permitidas, skills relevantes, entregáveis e condições de parada. Um papel não precisa corresponder a um modelo de IA diferente.

Estrutura de referência (arquivos futuros são ilustrativos):

```text
agents/
  README.md
  architect.md
  planner.md
  java-developer.md
  flutter-developer.md
  code-reviewer.md
  qa-engineer.md
```

## 3. Diretrizes

Manter agentes reutilizáveis entre FIS e GAL. Não duplicar regras globais; referenciar `../rules/`. Permissões declaradas não concedem acesso real.

## 4. Status na v0.1.0

Apenas documentação estrutural. Os agentes especializados e seu registro serão implementados posteriormente.

## 5. Referências internas

- [Instruções globais do INF](../../AGENTS.md)
- [Configuração do harness](../config.yaml)
- [Catálogo do workspace](../../workspace.yaml)
- [Arquitetura do ecossistema](../../docs/ARCHITECTURE.md)
