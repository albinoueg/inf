# INF Harness

Versão: 0.3.0 (in-development — Skills Engineering)

## Objetivo

Centralizar a infraestrutura de desenvolvimento
assistido por agentes de inteligência artificial
do ecossistema INF.

## Componentes

| Componente | Responsabilidade |
|---|---|
| agents | Definições de agentes especializados. |
| context | Context Repository central (índice, schema, templates e perfis por aplicação). |
| evaluations | Avaliação de qualidade e segurança dos agentes. |
| hooks | Eventos de execução. |
| memory | Conhecimento e estado persistente (desativado nesta versão). |
| policies | Controle de permissões. |
| rules | Restrições, convenções, qualidade de contexto, qualidade de skills e governança externa. |
| sessions | Estado das sessões (desativado nesta versão). |
| skills | Catálogo (`registry.yaml`), schemas, template e skills `native`/`adapted`. |
| tools | Ferramentas offline de validação (`context-validator`, `skill-validator`). |
| vendor | Infraestrutura de vendoring controlado e manifesto `skills.lock.yaml` para skills `community`. |
| workflows | Orquestração de atividades (desativado nesta versão). |

## Configuração

O arquivo [config.yaml](config.yaml) estabelece as configurações
de referência do harness.

## Versão atual

Skills Engineering (v0.3.0 — `in-development`, Etapa 1: Skill Foundation + Hybrid Skills Engineering).

- A infraestrutura de Context Engineering (`v0.2.0`, tag `v0.2.0`) está preservada e ativa com 9 aplicações documentadas e validadas.
- O carregamento progressivo, o catálogo de skills (`registry.yaml`), a governança híbrida (`native`/`community`/`adapted`) e a validação estrutural operam de forma declarativa e offline, com revisão humana obrigatória.
- O runtime próprio ainda não está implementado (`runtime_enabled: false`).
- Memória operacional, workflows automáticos e integrações externas permanecem desativados.
- As configurações de segurança não representam controles programáticos ativos nesta versão.
