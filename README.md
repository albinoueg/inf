# INF — Development Workspace

## Visão geral

O INF é um ecossistema de aplicações corporativas
composto por projetos Java e Flutter, organizados
em repositórios independentes e interdependentes.

Este workspace centraliza a documentação técnica,
o conhecimento arquitetural, as regras de desenvolvimento
e a infraestrutura de desenvolvimento assistido por IA.

## INF Harness

Versão: 0.4.0 (released — Dependency Intelligence)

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
- `.harness/dependencies/`: inventários derivados de dependências (`9/9` projetos), grafo consolidado (`graph.json`), JSON Schemas Draft 2020-12 e contrato de utilização (`USAGE-CONTRACT.md`).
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
- [Dependency Intelligence (Artefatos)](.harness/dependencies/README.md)
- [Dependency Intelligence (Contrato de Utilização)](.harness/dependencies/USAGE-CONTRACT.md)
- [Dependency Intelligence (Ferramentas e CLI)](.harness/tools/dependency-intelligence/README.md)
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

Versão 0.4.0 — Dependency Intelligence (`released` em 2026-12-17, mantendo `runtime_enabled: false`). Próxima versão planejada: **v0.5.0 — Agent Runtime** (não iniciada).

A versão 0.4.0 consolidou a capacidade estática, offline e determinística de **Dependency Intelligence** cobrindo todos os **9/9 projetos** do ecossistema INF (`7` Java/Maven + `2` Flutter/Dart): extração determinística de `220` declarações de dependências em `30` manifestos, grafo consolidado com `13` relações interprojetos (diferenciando `bom_import`, `build_library` e `rest_api`, incluindo a relação cross-domain `gal-mobile → fis-service`), `12` anomalias/observações/limitações classificadas, JSON Schemas Draft 2020-12 (`Dependency Validator`: `9/9 PASS`, `0` erros, `0` `[STALE]`), CLI de consulta read-only (`query_dependencies.py`), detecção de staleness, `15/15` testes `unittest` com fixtures sintéticas e integração declarativa com fallback em `context-selection` e `impact-analysis` (`6/6` cenários supervisionados `PASS`). As limitações da análise estática (`transitive_tree_resolved: false`, ausência de `pubspec.lock`/FVM nos apps Flutter, ausência de enforcement por runtime e de regeneração automática) e o aceite consolidado estão registrados em [Release Acceptance 0.4.0](.harness/evaluations/results/v0.4.0/RELEASE-ACCEPTANCE.md).

As entregas das versões **0.2.0** (Context Engineering — `Context Validator`: `9/9` perfis válidos) e **0.3.0** (Skills Engineering — `Skill Validator`: `16/16` skills válidas, `6 active/approved` + `10 experimental/approved`, `skills.lock.yaml` vazio) permanecem integralmente preservadas.
