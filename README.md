# INF — Development Workspace

## Visão geral

O INF é um ecossistema de aplicações corporativas
composto por projetos Java e Flutter, organizados
em repositórios independentes e interdependentes.

Este workspace centraliza a documentação técnica,
o conhecimento arquitetural, as regras de desenvolvimento
e a infraestrutura de desenvolvimento assistido por IA.

## INF Harness

Versão: 0.1.1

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
- [Changelog](CHANGELOG.md)

## Segurança

O workspace não deve armazenar credenciais,
tokens de acesso, senhas ou dados sensíveis.

Operações destrutivas, commits, pushes e acessos
a ambientes externos exigem autorização explícita.

## Status

Versão 0.1.1 — Context Reconciliation.

Nesta versão, o conhecimento documentado e o catálogo do
workspace foram reconciliados com evidências verificadas
estaticamente nos repositórios das aplicações.

O runtime próprio de execução de agentes será
desenvolvido em versões posteriores.