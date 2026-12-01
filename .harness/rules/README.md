# Rules — Regras compartilhadas

> INF Harness v0.1.0 — Workspace Foundation

## 1. Responsabilidade

Centralizar restrições e convenções de desenvolvimento aplicáveis ao ecossistema INF, evitando duplicação entre repositórios.

## 2. Organização

Organizar regras por abrangência: globais, tecnológicas e específicas de domínio quando necessário. Cada regra deve indicar escopo, obrigações e exceções autorizadas.

Estrutura de referência (arquivos futuros são ilustrativos):

```text
rules/
  README.md
  security.md
  git.md
  cross-project.md
  # Futuramente:
  java/
  flutter/
  database/
```

## 3. Diretrizes

Consultar `security.md`, `git.md` e `cross-project.md` conforme a atividade. Instruções locais podem especializar regras gerais, mas não flexibilizar segurança. Em caso de conflito relevante, comunicar ao desenvolvedor. Rules não substituem verificações programáticas.

## 4. Status na v0.1.0

Três regras iniciais previstas: segurança, Git e análise entre projetos. A seleção e leitura das regras são explícitas nesta versão.

## 5. Referências internas

- [Instruções globais do INF](../../AGENTS.md)
- [Configuração do harness](../config.yaml)
- [Catálogo do workspace](../../workspace.yaml)
- [Arquitetura do ecossistema](../../docs/ARCHITECTURE.md)
