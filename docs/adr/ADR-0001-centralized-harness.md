# ADR-0001 — Harness centralizado para o INF

## Status

Proposto para adoção.

## Data

2026-12-01

## Contexto

O ecossistema INF possui múltiplas aplicações
Java e Flutter distribuídas em repositórios
independentes.

Existem dependências técnicas e funcionais
entre essas aplicações.

A utilização isolada de agentes de IA em cada
repositório dificulta a compreensão da arquitetura
global e a análise de impactos.

## Decisão

Adotar um workspace centralizado para o INF,
mantendo os repositórios das aplicações
independentes.

Centralizar a infraestrutura de desenvolvimento
assistido por IA no diretório .harness.

Organizar o contexto em três níveis:

1. Global.
2. Domínio.
3. Aplicação.

Manter um catálogo estruturado de aplicações
e dependências no arquivo workspace.yaml.

## Alternativas consideradas

### Harness independente por aplicação

Vantagens:

- Maior isolamento.
- Configuração local simplificada.

Desvantagens:

- Duplicação de conhecimento.
- Dificuldade de análise entre aplicações.

### Monorepo

Vantagens:

- Visibilidade centralizada do código.

Desvantagens:

- Alteração na estratégia atual de versionamento.
- Impactos nos processos existentes.

### Workspace multi-repository

Vantagens:

- Preserva os repositórios existentes.
- Centraliza conhecimento.
- Facilita análises de impacto.
- Permite compartilhar rules e skills.

Desvantagens:

- Exige gerenciamento explícito de contexto.
- Exige controle de operações entre repositórios.

## Consequências

O INF possuirá um repositório central dedicado
ao harness e à documentação compartilhada.

As aplicações continuarão utilizando seus
próprios repositórios Git.

A hierarquia de contexto deverá ser interpretada
pelo runtime ou seguida explicitamente pelos agentes.

## Revisão

Reavaliar conforme a evolução do INF Harness.