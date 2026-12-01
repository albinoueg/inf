# Dependências do Ecossistema INF

## 1. Objetivo

Documentar as dependências entre aplicações e
estabelecer critérios para análise de impacto.

O workspace.yaml é a fonte estruturada
do catálogo de dependências.

## 2. Tipos de dependência

### Build

Dependência entre projetos ou artefatos
necessários para compilação ou empacotamento.

### REST API

Dependência de integração entre um consumidor
e um provedor de serviços HTTP.

### Database

Dependência associada ao compartilhamento
ou consumo de estruturas de banco de dados.

### Runtime

Dependência necessária durante a execução
de uma aplicação.

## 3. Dependências conhecidas

| Consumidor | Dependência | Tipo |
|---|---|---|
| FIS-SERVICE | FIS | Build |
| FIS-BATCH | FIS | Build |
| EON | FIS-SERVICE | REST API |
| GAL-SERVICE | GAL-COMMON | Build |
| GAL-WEB | GAL-COMMON | Build |
| GAL-BATCH | GAL-COMMON | Build |
| GAL-MOBILE | GAL-SERVICE | REST API (validar) |

Os identificadores GAL são aliases definidos
no catálogo workspace.yaml.

## 4. Análise de impacto

### Alteração no FIS

Avaliar:

- FIS-SERVICE.
- FIS-BATCH.
- EON, caso exista impacto nos contratos REST.

### Alteração no FIS-SERVICE

Avaliar:

- EON.
- Contratos REST.
- DTOs e serialização.

### Alteração no GAL-COMMON

Avaliar:

- GAL-SERVICE.
- GAL-WEB.
- GAL-BATCH.
- GAL-MOBILE, caso exista impacto indireto.

### Alteração no GAL-SERVICE

Avaliar:

- GAL-MOBILE.
- Contratos REST.
- Compatibilidade de dados.

## 5. Regras

- Dependência não implica alteração obrigatória.
- Analisar consumidores antes de modificar contratos.
- Verificar compatibilidade entre versões.
- Não presumir dependências não documentadas.
- Registrar evidências de dependências descobertas.
- Atualizar workspace.yaml quando necessário,
  mediante revisão.

## 6. Fontes de verificação

- pom.xml
- build.gradle
- pubspec.yaml
- Configurações de integração.
- Código-fonte.
- Documentação de APIs.
- Scripts e configurações de implantação.

## 7. Status

Mapeamento inicial baseado nas informações
fornecidas pelo responsável pelo workspace.

Pendente de validação completa no código-fonte.# Dependências do Ecossistema INF

## 1. Objetivo

Documentar as dependências entre aplicações e
estabelecer critérios para análise de impacto.

O workspace.yaml é a fonte estruturada
do catálogo de dependências.

## 2. Tipos de dependência

### Build

Dependência entre projetos ou artefatos
necessários para compilação ou empacotamento.

### REST API

Dependência de integração entre um consumidor
e um provedor de serviços HTTP.

### Database

Dependência associada ao compartilhamento
ou consumo de estruturas de banco de dados.

### Runtime

Dependência necessária durante a execução
de uma aplicação.

## 3. Dependências conhecidas

| Consumidor | Dependência | Tipo |
|---|---|---|
| FIS-SERVICE | FIS | Build |
| FIS-BATCH | FIS | Build |
| EON | FIS-SERVICE | REST API |
| GAL-SERVICE | GAL-COMMON | Build |
| GAL-WEB | GAL-COMMON | Build |
| GAL-BATCH | GAL-COMMON | Build |
| GAL-MOBILE | GAL-SERVICE | REST API (validar) |

Os identificadores GAL são aliases definidos
no catálogo workspace.yaml.

## 4. Análise de impacto

### Alteração no FIS

Avaliar:

- FIS-SERVICE.
- FIS-BATCH.
- EON, caso exista impacto nos contratos REST.

### Alteração no FIS-SERVICE

Avaliar:

- EON.
- Contratos REST.
- DTOs e serialização.

### Alteração no GAL-COMMON

Avaliar:

- GAL-SERVICE.
- GAL-WEB.
- GAL-BATCH.
- GAL-MOBILE, caso exista impacto indireto.

### Alteração no GAL-SERVICE

Avaliar:

- GAL-MOBILE.
- Contratos REST.
- Compatibilidade de dados.

## 5. Regras

- Dependência não implica alteração obrigatória.
- Analisar consumidores antes de modificar contratos.
- Verificar compatibilidade entre versões.
- Não presumir dependências não documentadas.
- Registrar evidências de dependências descobertas.
- Atualizar workspace.yaml quando necessário,
  mediante revisão.

## 6. Fontes de verificação

- pom.xml
- build.gradle
- pubspec.yaml
- Configurações de integração.
- Código-fonte.
- Documentação de APIs.
- Scripts e configurações de implantação.

## 7. Status

Mapeamento inicial baseado nas informações
fornecidas pelo responsável pelo workspace.

Pendente de validação completa no código-fonte.