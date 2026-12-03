# Rules — Regras compartilhadas

> INF Harness v0.3.0 (in-development) — Skills Engineering

## 1. Responsabilidade

Centralizar restrições e convenções de desenvolvimento e de qualidade de contexto aplicáveis ao ecossistema INF, evitando duplicação entre repositórios.

## 2. Organização

Organizar regras por abrangência: globais, qualidade de contexto, tecnológicas e específicas de domínio quando necessário. Cada regra deve indicar escopo, obrigações e exceções autorizadas.

Estrutura atual (diretórios futuros são ilustrativos):

```text
rules/
  README.md
  security.md
  git.md
  cross-project.md
  context-quality.md
  skill-quality.md
  external-skills.md
  # Futuramente:
  java/
  flutter/
  database/
```

## 3. Diretrizes

Consultar `security.md`, `git.md`, `cross-project.md` e `context-quality.md` conforme a atividade. Instruções locais podem especializar regras gerais, mas não flexibilizar segurança. Em caso de conflito relevante, comunicar ao desenvolvedor. Rules não substituem verificações programáticas.

## 4. Status na v0.3.0 (in-development)

Seis regras compartilhadas ativas de forma declarativa:

- [security.md](security.md) — restrições obrigatórias de segurança e conteúdo não confiável.
- [git.md](git.md) — controle de operações Git em múltiplos repositórios.
- [cross-project.md](cross-project.md) — análise de impacto e coordenação entre aplicações.
- [context-quality.md](context-quality.md) — evidências, atualidade, incerteza, rastreabilidade, minimização de contexto, segurança e resolução de conflitos.
- [skill-quality.md](skill-quality.md) — qualidade, responsabilidade única, portabilidade Agent Skills, *progressive disclosure*, ciclo de vida, composição e segurança de skills.
- [external-skills.md](external-skills.md) — governança de skills externas (`community` e `adapted`), aquisição isolada, procedência, licenciamento, inspeção de scripts, vendoring e aprovação humana.

## 5. Referências internas

- [Instruções globais do INF](../../AGENTS.md)
- [Configuração do harness](../config.yaml)
- [Context Repository](../context/README.md)
- [Catálogo do workspace](../../workspace.yaml)
- [Arquitetura do ecossistema](../../docs/ARCHITECTURE.md)
