# <NOME_DA_APLICACAO> — Contexto e Instruções da Aplicação

> **Status do documento:** `pending-verification` (template)  
> **Projeto ID (`workspace.yaml`):** `<project-id>`  
> **Domínio:** `<fis|gal>`  
> **Repositório:** `projects/<domain>/<repo-dir>`  
> **Última inspeção:** `<YYYY-MM-DD ou unknown>` | **Commit:** `<hash ou unknown>`

## 1. Hierarquia de instruções

Este documento complementa — e não flexibiliza — as instruções superiores:

1. Global: `AGENTS.md` (raiz do workspace INF).
2. Domínio: `projects/<domain>/AGENTS.md`.
3. Aplicação (Context Repository): `.harness/context/projects/<project-id>/AGENTS.md`.
4. Local no repositório (quando existir): `projects/<domain>/<repo-dir>/AGENTS.md`.

Em caso de conflito, reportar ao desenvolvedor antes de prosseguir.

## 2. Escopo e responsabilidade da aplicação

- **Papel no ecossistema:** `<descrever com base em evidências ou marcar como unknown>`.
- **Perfil técnico estruturado:** consultar `PROFILE.yaml` nesta mesma pasta.

## 3. Dependências e consumidores críticos

- **Dependências diretas:** consultar `workspace.yaml` e `PROFILE.yaml`.
- **Consumidores diretos/indiretos a avaliar em alterações:** `<listar com base em evidências>`.

## 4. Regras e cuidados específicos da aplicação

- Preservar versões de linguagem, frameworks e dependências existentes.
- Não alterar contratos públicos (APIs REST, artefatos compartilhados, schemas) sem avaliação de impacto nos consumidores.
- `<adicionar regras específicas confirmadas durante a descoberta>`.

## 5. Segurança e informações sensíveis

- Não registrar nem expor credenciais, tokens, senhas ou chaves observadas em arquivos de configuração.
- Não executar comandos destrutivos, builds automáticos ou acessos a ambientes externos sem autorização.

## 6. Pendências e incertezas conhecidas

- `<listar lacunas com estado unknown ou pending-verification>`.
