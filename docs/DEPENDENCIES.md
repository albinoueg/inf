# Dependências do Ecossistema INF

## 1. Objetivo

Documentar as dependências entre aplicações e
estabelecer critérios para análise de impacto.

O `workspace.yaml` é a fonte estruturada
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

| Consumidor | Dependência | Tipo | Escopo | Status |
|---|---|---|---|---|
| FIS-SERVICE | FIS | Build (Maven) | Intra-domínio (FIS) | Confirmada (`fis:2.4.12`) |
| FIS-BATCH | FIS | Build (Maven) | Intra-domínio (FIS) | Confirmada (`fis:2.4.9` — divergente da `2.4.12`) |
| EON | FIS-SERVICE | REST API | Intra-domínio (FIS) | Confirmada (`/fis-service`) |
| GAL-SERVICE | GAL-COMMON | Build (Maven) | Intra-domínio (GAL) | Confirmada (`fis-infotransito-common:1.9.1`) |
| GAL-WEB | GAL-COMMON | Build (Maven) | Intra-domínio (GAL) | Confirmada (`fis-infotransito-common:1.9.1`) |
| GAL-BATCH | GAL-COMMON | Build (Maven) | Intra-domínio (GAL) | Confirmada (`fis-infotransito-common:1.9.1`) |
| GAL-MOBILE | GAL-SERVICE | REST API | Intra-domínio (GAL) | Confirmada (`/infotransito-service`) |
| GAL-MOBILE | FIS-SERVICE | REST API | Cross-domain (GAL → FIS) | Confirmada (`/fis-service`) |

Os identificadores `GAL-*` são aliases definidos
no catálogo `workspace.yaml`.

> **Observação de versionamento Maven:** Em inspeção estática na v0.1.1, constatou-se que `FIS` e `FIS-SERVICE` referenciam `fis:2.4.12`, enquanto `FIS-BATCH` referencia `fis:2.4.9`. Essa divergência deve ser considerada em análises de impacto e compatibilidade.

## 4. Análise de impacto

### Alteração no FIS

Avaliar:

- `FIS-SERVICE`.
- `FIS-BATCH` (considerando a divergência de versão do artefato `fis`).
- `EON`, caso exista impacto nos contratos REST do `FIS-SERVICE`.
- `GAL-MOBILE` (domínio GAL), caso exista impacto indireto nos contratos REST do `FIS-SERVICE`.

### Alteração no FIS-SERVICE

Avaliar:

- `EON`.
- `GAL-MOBILE` (integração REST cross-domain confirmada).
- Contratos REST.
- DTOs, serialização e compatibilidade de versões.

### Alteração no GAL-COMMON

Avaliar:

- `GAL-SERVICE`.
- `GAL-WEB`.
- `GAL-BATCH`.
- `GAL-MOBILE`, caso exista impacto indireto nos contratos REST ou sincronização.

### Alteração no GAL-SERVICE

Avaliar:

- `GAL-MOBILE`.
- Contratos REST.
- Compatibilidade de dados e fluxo offline-first.

## 5. Regras

- Dependência não implica alteração obrigatória.
- Analisar consumidores diretos e indiretos antes de modificar contratos.
- Verificar compatibilidade entre versões.
- Não presumir dependências não documentadas.
- Registrar evidências de dependências descobertas.
- Atualizar `workspace.yaml` quando necessário,
  mediante revisão.

## 6. Fontes de verificação

- `pom.xml` (raiz e submódulos)
- `build.gradle` (quando aplicável)
- `pubspec.yaml`
- Configurações de integração
- Código-fonte
- Documentação de APIs
- Scripts e configurações de implantação

## 7. Status

Dependências de compilação Maven, integrações REST internas e dependências de persistência reconciliadas na versão **0.2.0** do INF Harness (9 de 9 aplicações descobertas e validadas no Context Repository em `.harness/context/projects/`).

Pendente de verificação contínua ou externa:

- Decisão humana sobre o pinning de versão `fis:2.4.9` no `fis-batch` frente a `fis:2.4.12` (`TF-001` / `TF-015`).
- Validação campo a campo de payloads DTO em runtime por endpoint quando houver alterações de contrato.
- Contratos detalhados de serviços externos fora do workspace INF (ex.: `eon-service`, Portal SEFAZ, WSO2, ONE).
