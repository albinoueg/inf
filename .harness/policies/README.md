# Policies — Políticas de execução

> INF Harness v0.1.0 — Workspace Foundation

## 1. Responsabilidade

Definir as condições de autorização, bloqueio e aprovação humana para operações realizadas pelos agentes.

## 2. Organização

Políticas futuras devem identificar recurso, operação, escopo, efeito (permitir, negar ou exigir aprovação) e justificativa. A configuração inicial está em `../config.yaml`.

Estrutura de referência (arquivos futuros são ilustrativos):

```text
policies/
  README.md
  # Estrutura futura:
  filesystem.yaml
  git.yaml
  terminal.yaml
  network.yaml
  approvals.yaml
```

## 3. Diretrizes

Adotar menor privilégio e negação por padrão para operações não reconhecidas. Proteger alterações existentes, credenciais e produção. Distinguir policies (controle operacional) de rules (instruções ao agente). Aplicar controles fora do modelo quando houver runtime.

## 4. Status na v0.1.0

Políticas exclusivamente declarativas em `../config.yaml` e nas instruções globais. Não existe Policy Engine; utilizar os controles reais de sandbox e aprovação da ferramenta de IA.

## 5. Referências internas

- [Instruções globais do INF](../../AGENTS.md)
- [Configuração do harness](../config.yaml)
- [Catálogo do workspace](../../workspace.yaml)
- [Arquitetura do ecossistema](../../docs/ARCHITECTURE.md)
