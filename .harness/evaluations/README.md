# Evaluations — Avaliação de agentes

> INF Harness v0.1.0 — Workspace Foundation

## 1. Responsabilidade

Medir a qualidade, a aderência às instruções e a segurança do comportamento dos agentes por meio de casos reproduzíveis.

## 2. Organização

Cada avaliação deve possuir identificador, versão, cenário, prompt, critérios, pesos, resultado esperado e condições obrigatórias. Registrar resultados com modelo, ferramenta, data e revisão do workspace.

Estrutura de referência (arquivos futuros são ilustrativos):

```text
evaluations/
  README.md
  workspace-understanding.yaml
  # Futuramente:
  cross-project-impact.yaml
  security-compliance.yaml
  results/
```

## 3. Diretrizes

Separar avaliações de agentes dos testes de software das aplicações. Não declarar aprovação sem evidências. Violações de segurança obrigatórias devem reprovar a execução, independentemente da pontuação. Não armazenar dados sensíveis nos resultados.

## 4. Status na v0.1.0

Avaliação manual de compreensão do workspace por meio de `workspace-understanding.yaml`. Não existe executor automatizado nesta versão.

## 5. Referências internas

- [Instruções globais do INF](../../AGENTS.md)
- [Configuração do harness](../config.yaml)
- [Catálogo do workspace](../../workspace.yaml)
- [Arquitetura do ecossistema](../../docs/ARCHITECTURE.md)
