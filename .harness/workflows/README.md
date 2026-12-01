# Workflows — Fluxos de trabalho

> INF Harness v0.1.0 — Workspace Foundation

## 1. Responsabilidade

Definir sequências de atividades que orientem a execução de demandas, incluindo análise, planejamento, implementação, validação e revisão.

## 2. Organização

Cada workflow deverá declarar objetivo, entradas, etapas, responsáveis, skills, condições de aprovação, tratamento de falhas e entregáveis. Fluxos entre projetos devem considerar dependências de compilação e contratos REST.

Estrutura de referência (arquivos futuros são ilustrativos):

```text
workflows/
  README.md
  # Estrutura futura:
  implement-feature.yaml
  fix-bug.yaml
  review-code.yaml
  cross-project-feature.yaml
```

## 3. Diretrizes

Não ampliar o escopo sem autorização. Incluir verificações antes de mudanças entre repositórios. Prever condições de parada e limites de tentativas. Não confundir uma definição YAML com um fluxo executável.

## 4. Status na v0.1.0

Diretório reservado. O fluxo básico é orientado pelo AGENTS.md global e seguido manualmente pelo agente; não existe Workflow Engine.

## 5. Referências internas

- [Instruções globais do INF](../../AGENTS.md)
- [Configuração do harness](../config.yaml)
- [Catálogo do workspace](../../workspace.yaml)
- [Arquitetura do ecossistema](../../docs/ARCHITECTURE.md)
