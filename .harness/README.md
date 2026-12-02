# INF Harness

Versão: 0.2.0 (em desenvolvimento — Context Engineering)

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
| rules | Restrições, convenções e regras de qualidade de contexto. |
| sessions | Estado das sessões (desativado nesta versão). |
| skills | Procedimentos especializados (descoberta, seleção, reconciliação e análise). |
| tools | Operações disponíveis aos agentes. |
| workflows | Orquestração de atividades (desativado nesta versão). |

## Configuração

O arquivo [config.yaml](config.yaml) estabelece as configurações
de referência do harness.

## Versão atual

Context Engineering (v0.2.0 — em desenvolvimento, Etapa 1: Infrastructure Setup).

- O carregamento progressivo, a descoberta técnica, a seleção de contexto e a
  reconciliação são definidos de forma declarativa e procedural, com revisão
  humana obrigatória.
- O runtime próprio ainda não está implementado (`runtime_enabled: false`).
- Memória operacional, workflows automáticos e integrações externas permanecem
  desativados.
- As configurações de segurança não representam controles programáticos ativos
  nesta versão.
