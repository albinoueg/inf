# Sessions — Sessões de execução

> INF Harness v0.1.0 — Workspace Foundation

## 1. Responsabilidade

Armazenar futuramente o estado temporário de uma atividade para permitir acompanhamento, auditoria e retomada controlada.

## 2. Organização

Cada sessão poderá registrar identificador, objetivo, projetos envolvidos, etapas, aprovações, resultados de ferramentas, validações e estado final.

Estrutura de referência (arquivos futuros são ilustrativos):

```text
sessions/
  README.md
  # Estrutura futura (local):
  <session-id>/
    metadata.json
    state.json
    events.jsonl
    report.md
```

## 3. Diretrizes

Não armazenar raciocínio interno privado do modelo, credenciais ou dados sensíveis. Registrar planos explícitos, ações e evidências verificáveis. Manter os dados de sessão fora do Git, preservando este README.

## 4. Status na v0.1.0

Persistência de sessões desabilitada. Nenhum mecanismo de retomada automática está disponível.

## 5. Referências internas

- [Instruções globais do INF](../../AGENTS.md)
- [Configuração do harness](../config.yaml)
- [Catálogo do workspace](../../workspace.yaml)
- [Arquitetura do ecossistema](../../docs/ARCHITECTURE.md)
