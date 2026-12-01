# Hooks — Eventos de execução

> INF Harness v0.1.0 — Workspace Foundation

## 1. Responsabilidade

Definir rotinas que poderão ser acionadas em pontos específicos do ciclo de execução do harness.

## 2. Organização

Cada hook deverá declarar evento, condições de disparo, operação, timeout, comportamento em caso de falha e permissões necessárias.

Estrutura de referência (arquivos futuros são ilustrativos):

```text
hooks/
  README.md
  # Estrutura futura:
  before-task.py
  before-tool-call.py
  after-file-change.py
  after-validation.py
  after-task.py
```

## 3. Diretrizes

Hooks devem ser previsíveis, limitados e auditáveis. Não executar comandos arbitrários recebidos do modelo. Uma falha em uma verificação obrigatória deverá impedir a operação correspondente.

## 4. Status na v0.1.0

Diretório reservado. Nenhum hook é registrado ou executado automaticamente na v0.1.0.

## 5. Referências internas

- [Instruções globais do INF](../../AGENTS.md)
- [Configuração do harness](../config.yaml)
- [Catálogo do workspace](../../workspace.yaml)
- [Arquitetura do ecossistema](../../docs/ARCHITECTURE.md)
