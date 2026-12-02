# Evaluations — Avaliação de agentes

> INF Harness v0.2.0 (em desenvolvimento) — Context Engineering

## 1. Responsabilidade

Medir a qualidade, a aderência às instruções, a fundamentação por evidências e a segurança do comportamento dos agentes por meio de casos reproduzíveis.

## 2. Organização

Cada avaliação deve possuir identificador, versão, cenário, prompt, critérios objetivos, pesos, evidências esperadas e condições obrigatórias de segurança. Registrar resultados com modelo, ferramenta, data e revisão do workspace.

Estrutura atual (arquivos futuros são ilustrativos):

```text
evaluations/
  README.md
  workspace-understanding.yaml
  java-project-discovery.yaml
  flutter-project-discovery.yaml
  context-selection.yaml
  evidence-grounding.yaml
  context-freshness.yaml
  # Futuramente:
  cross-project-impact.yaml
  security-compliance.yaml
  results/
```

## 3. Diretrizes

Separar avaliações de agentes dos testes de software das aplicações. Não declarar aprovação sem evidências. **A autoavaliação do agente não confere aprovação automática** — toda avaliação exige revisão e validação humana. Violações de segurança obrigatórias devem reprovar a execução, independentemente da pontuação. Não armazenar dados sensíveis nos resultados.

Casos negativos estruturais (YAML inválido, chaves duplicadas, tipos incorretos, enums inválidos, campos obrigatórios ausentes, IDs inconsistentes e caminhos inválidos) são cobertos pela suíte de testes do [Context Validator](../tools/context-validator/tests/test_validate_context.py).

## 4. Status na v0.2.0 (em desenvolvimento)

Seis avaliações manuais disponíveis (sem executor automatizado nesta versão):

- [workspace-understanding.yaml](workspace-understanding.yaml) — compreensão global do ecossistema INF (preservada da v0.1.0).
- [java-project-discovery.yaml](java-project-discovery.yaml) — descoberta técnica Java/Maven e distinção BOM vs consumo efetivo.
- [flutter-project-discovery.yaml](flutter-project-discovery.yaml) — descoberta técnica Flutter/Dart, versão da app vs SDK e sanitização.
- [context-selection.yaml](context-selection.yaml) — carregamento progressivo e seleção mínima suficiente de contexto.
- [evidence-grounding.yaml](evidence-grounding.yaml) — fundamentação por evidências e ausência de invenção de fatos.
- [context-freshness.yaml](context-freshness.yaml) — detecção de contexto obsoleto/conflitante e proposta controlada de atualização.

## 5. Referências internas

- [Instruções globais do INF](../../AGENTS.md)
- [Configuração do harness](../config.yaml)
- [Context Repository](../context/README.md)
- [Regra de qualidade de contexto](../rules/context-quality.md)
- [Catálogo do workspace](../../workspace.yaml)
- [Arquitetura do ecossistema](../../docs/ARCHITECTURE.md)
