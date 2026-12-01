# Arquitetura do Ecossistema INF

## 1. Visão geral

O ecossistema INF é composto por aplicações
corporativas Java e Flutter.

As aplicações são organizadas em dois domínios:

- FIS - Fiscalização Inteligente Seletiva
- GAL — Gestão de Apreensões e Liberações

Cada aplicação possui seu próprio repositório,
ciclo de desenvolvimento e processo de implantação.

## 2. Arquitetura do workspace

O INF utiliza uma organização multi-repository.

A infraestrutura de desenvolvimento assistido por IA
é centralizada no diretório .harness.

O código-fonte das aplicações está em projects.

## 3. Domínio FIS

### FIS

Aplicação Java Web que também fornece componentes
utilizados por outras aplicações do domínio.

### FIS-SERVICE

Aplicação responsável pela disponibilização
de serviços REST (`/fis-service`) utilizados
pelo EON (domínio FIS) e pelo GAL-MOBILE (domínio GAL).

Possui dependência de compilação Maven do projeto FIS.

### FIS-BATCH

Aplicação responsável pela execução
de processamentos em lote.

Possui dependência do projeto FIS.

### EON

Aplicativo mobile desenvolvido em Flutter.

Consome serviços REST disponibilizados
pelo FIS-SERVICE.

## 4. Domínio GAL

### FIS-INFOTRANSITO-COMMON

Projeto Java responsável pelo compartilhamento
de componentes entre as aplicações do GAL.

### FIS-INFOTRANSITO-SERVICE

Backend REST (`/infotransito-service`) do domínio GAL.

Depende do projeto COMMON.

### FIS-INFOTRANSITO-WEB

Aplicação web (`/infotransito`) do domínio GAL.

Depende do projeto COMMON.

### FIS-INFOTRANSITO-BATCH

Aplicação responsável por processamentos em lote (`/fis-infotransito-batch`).

Depende do projeto COMMON.

### FIS-INFOTRANSITO-MOBILE

Aplicação mobile desenvolvida em Flutter (`infotransito`),
com suporte a operação offline-first (`sqflite`) e sincronização.

Integrações REST confirmadas no código-fonte:

- Consome serviços REST do `FIS-INFOTRANSITO-SERVICE` (`/infotransito-service`).
- Consome serviços REST do `FIS-SERVICE` (`/fis-service`), caracterizando
  uma integração entre os domínios GAL e FIS.

## 5. Diagrama arquitetural

```mermaid
flowchart TB

    subgraph INF["Ecossistema INF"]

        subgraph FIS_DOMAIN["Domínio FIS"]
            EON["EON - Flutter"]
            FS["FIS-SERVICE"]
            FB["FIS-BATCH"]
            FIS["FIS"]

            EON -->|REST| FS
            FS -->|Dependência Maven| FIS
            FB -->|Dependência Maven| FIS
        end

        subgraph GAL_DOMAIN["Domínio GAL"]
            GM["GAL-MOBILE - Flutter"]
            GS["GAL-SERVICE"]
            GW["GAL-WEB"]
            GB["GAL-BATCH"]
            GC["GAL-COMMON"]

            GM -->|REST| GS
            GS -->|Dependência Maven| GC
            GW -->|Dependência Maven| GC
            GB -->|Dependência Maven| GC
        end

        GM -->|REST cross-domain| FS
    end
```

## 6. Princípios arquiteturais

- Independência dos repositórios.
- Compartilhamento controlado de componentes.
- Preservação de contratos entre aplicações.
- Compatibilidade entre versões.
- Análise de impacto antes de alterações.
- Separação entre interface, negócio e persistência,
  conforme a arquitetura existente.

## 7. Tecnologias

### Backend (confirmado nos POMs raiz)

- Java 8 (`1.8`)
- Maven (projetos multi-módulo com empacotamento EAR)
- Plataforma corporativa JavaEE SEFAZ-GO (`1.17.1`)
- Indícios de Oracle WebLogic (`12.2.1.1.0`) nos projetos batch
- Uso efetivo de Spring / Spring Batch: pendente de confirmação nos POMs dos submódulos

### Mobile (confirmado nos `pubspec.yaml`)

- Dart (`>=2.12.0 <3.0.0` no EON; `>=3.7.0-0 <4.0.0` no GAL-MOBILE)
- Flutter (`dio`, `http`, `provider`; `sqflite` no GAL-MOBILE; `hive` no EON)

As versões exatas do Flutter SDK e demais detalhes de frameworks
devem ser confirmadas nos arquivos de build e CI de cada aplicação.

## 8. Informações pendentes

- Versões exatas do Flutter SDK utilizadas em build/CI.
- Confirmação do uso de Spring / Spring Batch nos POMs dos submódulos.
- Bancos de dados, schemas e estratégias de persistência por aplicação.
- Contratos REST detalhados e estratégias de autenticação/autorização.
- Ambientes de implantação e pipelines CI/CD.
- Levantamento completo de integrações externas fora do workspace INF.
- Eventuais dependências adicionais ainda não mapeadas.