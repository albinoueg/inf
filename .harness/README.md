# INF Harness

Versão: 0.3.0 (released — Skills Engineering)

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

Skills Engineering (`v0.3.0` — `released` em 2026-12-16). Próxima versão planejada: `v0.4.0 — Dependency Intelligence`.

- A infraestrutura de Context Engineering (`v0.2.0`, tag `v0.2.0`) está preservada e ativa com 9 aplicações documentadas e validadas.
- O catálogo consolidado conta com 16 skills (`6 active/approved` + `10 experimental/approved`, cobrindo 9/9 skills prioritárias), governança híbrida (`native`/`community`/`adapted`) e validação estrutural offline (`Skill Validator` 16/16 PASS).
- O runtime próprio ainda não está implementado (`runtime_enabled: false`); seleção, composição e Quality Gates permanecem declarativos e sem enforcement por runtime.
- Modos de escrita controlada, execução real de builds/testes e chamadas HTTP reais permanecem pendentes de validação operacional; memória operacional, workflows automáticos e integrações externas permanecem desativados.
