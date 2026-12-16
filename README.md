# INF — Development Workspace

## Visão geral

O INF é um ecossistema de aplicações corporativas
composto por projetos Java e Flutter, organizados
em repositórios independentes e interdependentes.

Este workspace centraliza a documentação técnica,
o conhecimento arquitetural, as regras de desenvolvimento
e a infraestrutura de desenvolvimento assistido por IA.

## INF Harness

Versão: 0.3.0 (released — Skills Engineering)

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
- `.harness/skills/`: catálogo (`registry.yaml`), schemas, template e skills `native`/`adapted`.
- `.harness/vendor/`: infraestrutura de vendoring controlado e manifesto `skills.lock.yaml` para skills `community`.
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
- [ADR-0004 — Gestão de skills](docs/adr/ADR-0004-skill-management.md)
- [ADR-0005 — Governança de skills externas](docs/adr/ADR-0005-external-skill-governance.md)
- [Context Repository](.harness/context/README.md)
- [Context Validator](.harness/tools/context-validator/README.md)
- [Skill Registry e Skills](.harness/skills/README.md)
- [Vendor de Skills Externas](.harness/vendor/README.md)
- [Skill Validator](.harness/tools/skill-validator/README.md)
- [Registro de Descobertas (Findings)](docs/findings/README.md)
- [Changelog](CHANGELOG.md)

## Segurança

O workspace não deve armazenar credenciais,
tokens de acesso, senhas ou dados sensíveis.

Operações destrutivas, commits, pushes e acessos
a ambientes externos exigem autorização explícita.

## Status

Versão 0.3.0 — Skills Engineering (`released` em 2026-12-16). Próxima versão planejada: **v0.4.0 — Dependency Intelligence**.

A versão 0.2.0 (Context Engineering) permanece ativa e preservada: as nove aplicações do ecossistema INF possuem contexto técnico completo no Context Repository (`Context Validator`: 9/9 perfis válidos, 0 erros e 0 avisos).

A versão 0.3.0 consolidou a fundação híbrida de Skills Engineering (`registry.yaml`, JSON Schemas Draft 2020-12, template `SKILL.md`, infraestrutura `.harness/vendor/` com `skills.lock.yaml` vazio, regras `skill-quality.md` e `external-skills.md`, `ADR-0004`, `ADR-0005` e `Skill Validator`: 16/16 skills válidas, 0 erros e 0 avisos) e implementou todas as nove skills prioritárias.

O catálogo consolidado contém **16 skills**: **6 `active`/`approved`** (contexto da v0.2.0) e **10 `experimental`/`approved`** (uso supervisionado condicionado: `skill-audit`, `skill-authoring`, `skill-selection`, `code-review`, `bug-investigation`, `unit-testing`, `java-rest-endpoint`, `flutter-feature`, `flutter-api-integration` e `impact-analysis`). O fechamento formal, as evidências de composição (`4/4 PASS`) e as limitações operacionais remanescentes (`runtime_enabled: false`, escrita/builds/testes/HTTP reais pendentes de validação operacional) estão registrados em [Release Acceptance 0.3.0](.harness/evaluations/results/v0.3.0/RELEASE-ACCEPTANCE.md) e [Skills Composition Validation](.harness/evaluations/results/v0.3.0/skills-composition-validation.md).
