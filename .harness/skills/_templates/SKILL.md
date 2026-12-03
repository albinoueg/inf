---
name: nome-da-skill-em-kebab-case
description: >
  Descrição concisa e objetiva do que esta skill faz e em quais situações deve
  ser acionada. Compatível com o padrão aberto Agent Skills
  (agentskills.io/specification).
metadata:
  owner: inf-harness
  version: "0.1.0"
---

# Nome Legível da Skill

> Template padrão do INF Harness (v0.3.0 — Skills Engineering).
> Requisitos do padrão aberto Agent Skills: diretório individual em kebab-case,
> `SKILL.md` com frontmatter YAML (`name` igual ao diretório e `description`) e
> subdiretórios opcionais `references/`, `scripts/` e `assets/` (criar apenas
> quando realmente necessários). As seções abaixo seguem as convenções internas
> do INF Harness (`.harness/rules/skill-quality.md`).

## Objetivo

Descrever em um parágrafo claro e objetivo a responsabilidade única desta skill
e o resultado técnico que ela produz.

## Quando utilizar

- Listar cenários concretos em que esta skill é a escolha adequada.
- Indicar gatilhos ou tipos de solicitação que justificam seu carregamento.

## Quando não utilizar

- Listar cenários fora de escopo em que outra skill ou abordagem deve ser usada.
- Indicar limites explícitos para evitar acionamento indevido.

## Entradas

- Solicitação ou escopo fornecido pelo desenvolvedor.
- Identificadores, caminhos ou artefatos obrigatórios (ex.: `project_id` conforme `workspace.yaml`).
- Entradas opcionais, quando aplicável.

## Contexto necessário

Aplicar carregamento progressivo (*progressive disclosure*):

- **Camada mínima global:** `AGENTS.md`, `workspace.yaml`, `.harness/config.yaml`, `.harness/context/index.yaml`.
- **Rules aplicáveis:** `.harness/rules/security.md` (sempre obrigatória) e demais regras pertinentes (ex.: `git.md`, `cross-project.md`, `context-quality.md`, `skill-quality.md`).
- **Contexto sob demanda:** listar apenas os documentos ou perfis do projeto necessários à execução.
- **Referências auxiliares (sob demanda):** carregar arquivos em `references/` apenas quando a etapa específica do procedimento exigir, evitando pré-carregamento desnecessário.

## Pré-condições

- Condições que devem ser verificadas antes de iniciar o procedimento (ex.: estado da working tree, aprovação explícita para escrita, existência de perfil no Context Repository).
- Caso alguma pré-condição não seja atendida, interromper e informar o desenvolvedor.

## Procedimento

### 1. Primeira etapa

Descrever passos objetivos, verificáveis e determinísticos.

### 2. Segunda etapa

Indicar quando consultar uma referência auxiliar (`references/...`) ou compor
com outra skill catalogada em `.harness/skills/registry.yaml`.

### 3. Consolidação

Organizar os achados, evidências ou alterações propostas de forma rastreável.

## Restrições

- Esta skill **não concede** permissões adicionais além das políticas globais (`AGENTS.md`, `.harness/config.yaml`, `.harness/rules/security.md`).
- **Não flexibilizar** restrições de segurança, controle Git ou revisão humana.
- Especificar o modo de execução (ex.: somente leitura, planejamento, escrita controlada ou validação).
- Não modificar repositórios corporativos em `projects/` sem autorização explícita.
- Não expor credenciais, tokens, senhas ou dados sensíveis.

## Quality Gates

- **Evidências:** toda afirmação técnica relevante sustentada por caminho e localizador verificáveis.
- **Escopo:** nenhuma alteração ou leitura desnecessária fora do escopo solicitado.
- **Segurança:** conformidade integral com `.harness/rules/security.md`.
- **Validação:** declarar explicitamente quais validações foram executadas e quais não foram executadas.

## Tratamento de falhas

- **Informação ausente ou não verificável:** classificar explicitamente como `unknown` ou `pending-verification`, sem inventar dados.
- **Conflito entre fontes:** registrar como `conflicting` com ambas as evidências e solicitar decisão humana.
- **Bloqueio de permissão ou pré-condição:** interromper de forma segura (fail-closed) e reportar o bloqueio ao desenvolvedor.

## Saída esperada

Descrever o formato objetivo da entrega (relatório, proposta estruturada, plano ou conjunto de alterações autorizadas) e os campos obrigatórios que deve conter.

## Critérios de conclusão

- Todos os passos aplicáveis do procedimento concluídos sem violar as restrições.
- Quality Gates atendidos e verificáveis.
- Pendências, riscos e limitações explicitamente reportados.
- Revisão humana solicitada sempre que houver alteração ou conhecimento técnico novo.

## Referências

- [Instruções globais do INF](../../../AGENTS.md)
- [Skill Registry](../registry.yaml)
- [Regra de qualidade de skills](../../rules/skill-quality.md)
- [Regra de segurança](../../rules/security.md)
- *(Opcional: listar referências locais em `references/` apenas se o diretório existir para esta skill; não criar diretórios vazios ou desnecessários.)*
