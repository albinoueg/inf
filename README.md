# INF — Development Workspace

## Visão geral

O INF é um ecossistema de aplicações corporativas
composto por projetos Java e Flutter, organizados
em repositórios independentes e interdependentes.

Este workspace centraliza a documentação técnica,
o conhecimento arquitetural, as regras de desenvolvimento
e a infraestrutura de desenvolvimento assistido por IA.

## INF Harness

Versão: 0.6.0 (released — Controlled Execution; `runtime_enabled: false`, `executor_enabled: false`, `operational_execution_enabled: false`)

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
- `.harness/runtime/`: contratos estruturais JSON Schema Draft 2020-12 do Agent Runtime (`6` schemas legados) e de Controlled Execution (`8` schemas em `.harness/runtime/controlled-execution/schemas/`, totalizando `14` schemas) + política default-deny em `.harness/policies/controlled-execution-policy.yaml`.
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
- [Agent Runtime (Contratos)](.harness/runtime/README.md)
- [Agent Runtime (Ferramentas e CLI)](.harness/tools/agent-runtime/README.md)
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

Versão 0.6.0 — Controlled Execution (`released` em 2026-12-21, mantendo **`runtime_enabled: false`**, **`executor_enabled: false`**, **`operational_execution_enabled: false`** e **`default_mode: read-only`**). Próxima versão planejada: **v0.7.0 — Multi-Repository Workflows** (não iniciada).

A versão 0.6.0 consolidou a camada experimental/supervisionada de **Controlled Execution** sob a **Alternativa A** (*write-only* em fixture sintético descartável, sem execução operacional em repositórios corporativos): política default-deny e autorização sintética de uso único (P38 — `execution_policy.py` e `4` schemas), adaptador de substituição controlada em fixture físico descartável com confinamento `FixtureConfinementGuard` e autorização dupla (P39 — `fixture_executor.py`), runner de testes de laboratório Windows com Job Object privado e `fixture.test.run` tipado (P40 — `fixture_test_runner.py`, estritamente laboratório e fora do piloto supervisionado; `command.execute` bloqueado) e piloto supervisionado local por console interativo (`fixture-pilot --pilot-id fixture_01_controlled_replace`, P41-A + correção de pós-verificação negativa read-only P41.1 + consolidação formal P41-B). Todas as `8` suítes `unittest` (`154` casos distintos) e `3/3` validadores read-only permanecem aprovados, e os `3/3` pilotos read-only legados da v0.5.0 permanecem compatíveis. O aceite consolidado está registrado em [Release Acceptance 0.6.0](.harness/evaluations/results/v0.6.0/RELEASE-ACCEPTANCE.md) e [Supervised Controlled Execution Pilot](.harness/evaluations/results/v0.6.0/supervised-controlled-execution-pilot.md).

A versão 0.5.0 (Agent Runtime — `6` schemas, `4` ferramentas read-only em `ToolAdapter`, `3/3` pilotos read-only legados; [Release Acceptance 0.5.0](.harness/evaluations/results/v0.5.0/RELEASE-ACCEPTANCE.md)) e as entregas das versões **0.2.0** (Context Engineering — `Context Validator`: `9/9` perfis válidos), **0.3.0** (Skills Engineering — `Skill Validator`: `16/16` skills válidas, `6 active/approved` + `10 experimental/approved`, `skills.lock.yaml` vazio) e **0.4.0** (Dependency Intelligence — `Dependency Validator`: `9/9 PASS`, `0` erros, `0` `[STALE]`, `12` avisos `[QUALITY]`) permanecem integralmente preservadas.
