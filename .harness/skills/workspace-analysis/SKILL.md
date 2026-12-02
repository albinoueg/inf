---
name: workspace-analysis
description: >
  Analisa o ecossistema INF, identifica aplicações,
  dependências, arquitetura e possíveis impactos
  entre repositórios. Utilize para compreender
  o workspace ou planejar atividades que envolvam
  uma ou mais aplicações.
---

# Workspace Analysis

## Objetivo

Compreender a organização do ecossistema INF
e identificar as aplicações relevantes para
uma determinada atividade.

## Entradas

- Solicitação do desenvolvedor.
- workspace.yaml.
- Instruções globais.
- Documentação arquitetural.

## Procedimento

### 1. Carregar contexto global

Consultar:

- AGENTS.md
- workspace.yaml
- .harness/config.yaml
- .harness/context/index.yaml

### 2. Identificar o domínio

Determinar se a atividade está relacionada a:

- FIS.
- GAL.
- Ambos.

### 3. Identificar aplicações

Utilizar workspace.yaml para identificar:

- Projeto principal.
- Dependências diretas.
- Dependentes diretos.
- Dependentes indiretos.

### 4. Carregar contexto especializado

Aplicar carregamento progressivo (ver skill `context-selection`), consultando apenas o necessário:

- AGENTS.md do domínio.
- Perfil e documentos da aplicação em `.harness/context/projects/{project_id}/` (quando já descobertos).
- AGENTS.md interno da aplicação, quando existente.
- Documentação global relevante.

### 5. Validar informações

Examinar os arquivos pertinentes:

- pom.xml
- pubspec.yaml
- README.md
- Código-fonte.
- Configurações de integração.

Diferenciar fatos confirmados de hipóteses.

### 6. Analisar impactos

Identificar quais aplicações precisam ser
analisadas e quais podem exigir alterações.

Não confundir impacto potencial com alteração
obrigatória.

### 7. Gerar relatório

Apresentar:

- Objetivo da análise.
- Domínio identificado.
- Projeto principal.
- Projetos relacionados.
- Dependências identificadas.
- Evidências encontradas.
- Impactos potenciais.
- Dúvidas e pendências.
- Recomendações.

## Restrições

Esta skill é exclusivamente de análise.

Não modificar arquivos.

Não realizar commits.

Não executar operações destrutivas.

Não acessar serviços externos sem autorização.