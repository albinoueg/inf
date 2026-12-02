# INF — Development Workspace

## Visão geral

O INF é um ecossistema de aplicações corporativas
composto por projetos Java e Flutter, organizados
em repositórios independentes e interdependentes.

Este workspace centraliza a documentação técnica,
o conhecimento arquitetural, as regras de desenvolvimento
e a infraestrutura de desenvolvimento assistido por IA.

## INF Harness

Versão: 0.2.0 (Context Engineering)

O INF Harness é uma iniciativa de Harness Engineering
voltada à utilização de agentes de inteligência
artificial no desenvolvimento, manutenção, análise
e evolução das aplicações do ecossistema INF.

## Objetivos

- Centralizar o conhecimento das aplicações.
- Padronizar instruções para agentes de IA.
- Facilitar análises de impacto entre projetos.
- Preservar padrões arquiteturais.
- Melhorar a qualidade das implementações.
- Apoiar revisões de código.
- Automatizar progressivamente atividades de desenvolvimento.

## Domínios

### FIS - Fiscalização Inteligente Seletiva

- FIS
- FIS-SERVICE
- FIS-BATCH
- EON

### GAL — Gestão de Apreensões e Liberações

- FIS-INFOTRANSITO-COMMON
- FIS-INFOTRANSITO-SERVICE
- FIS-INFOTRANSITO-WEB
- FIS-INFOTRANSITO-BATCH
- FIS-INFOTRANSITO-MOBILE

## Organização

- `.harness/`: configuração e infraestrutura dos agentes.
- `.harness/context/`: Context Repository central (índice, schema, templates e perfis por aplicação).
- `docs/`: documentação global do ecossistema.
- `projects/`: repositórios das aplicações.
- `AGENTS.md`: instruções globais para agentes de IA.
- `workspace.yaml`: catálogo de projetos e dependências.

## Utilização

Abrir o arquivo INF.code-workspace no VS Code
ou utilizar o diretório INF como raiz do ambiente
de desenvolvimento assistido por IA.

Cada aplicação mantém seu próprio repositório Git,
histórico de alterações e processo de implantação.

## Documentação

- [Arquitetura](docs/ARCHITECTURE.md)
- [Domínio de negócio](docs/BUSINESS-DOMAIN.md)
- [Dependências](docs/DEPENDENCIES.md)
- [Integrações](docs/INTEGRATIONS.md)
- [Glossário](docs/GLOSSARY.md)
- [ADR-0001 — Harness centralizado](docs/adr/ADR-0001-centralized-harness.md)
- [ADR-0002 — Gestão de contexto](docs/adr/ADR-0002-context-management.md)
- [ADR-0003 — Coexistência de harnesses locais](docs/adr/ADR-0003-local-harness-coexistence.md)
- [Context Repository](.harness/context/README.md)
- [Context Validator](.harness/tools/context-validator/README.md)
- [Registro de Descobertas (Findings)](docs/findings/README.md)
- [Changelog](CHANGELOG.md)

## Segurança

O workspace não deve armazenar credenciais,
tokens de acesso, senhas ou dados sensíveis.

Operações destrutivas, commits, pushes e acessos
a ambientes externos exigem autorização explícita.

## Status

Versão 0.2.0 — Context Engineering (concluída).

As nove aplicações do ecossistema INF possuem contexto técnico completo e revisado no Context Repository (54 documentos validados pelo `Context Validator` com 0 erros e 0 avisos, 17/17 testes automatizados aprovados), reconciliado com a documentação global e avaliado em cenários práticos e avaliações finais (`.harness/evaluations/results/v0.2.0/`).

O runtime próprio de execução de agentes (`runtime_enabled: false`) será desenvolvido em versões posteriores.