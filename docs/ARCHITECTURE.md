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
de serviços REST utilizados pelo EON.

Possui dependência do projeto FIS.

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

### FIS_INFOTRANSITO-SERVICE

Backend REST do domínio GAL.

Depende do projeto COMMON.

### FIS-INFOTRANSITO-WEB

Aplicação web do domínio GAL.

Depende do projeto COMMON.

### FIS-INFOTRANSITO-BATCH

Aplicação responsável por processamentos em lote.

Depende do projeto COMMON.

### FIS-INFOTRANSITO-MOBILE

Aplicação mobile desenvolvida em Flutter.

A integração com o SERVICE deve ser validada
nos arquivos de configuração e no código-fonte.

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
            FS -->|Dependência Java| FIS
            FB -->|Dependência Java| FIS
        end

        subgraph GAL_DOMAIN["Domínio GAL"]
            GM["GAL-MOBILE"]
            GS["GAL-SERVICE"]
            GW["GAL-WEB"]
            GB["GAL-BATCH"]
            GC["GAL-COMMON"]

            GM -.->|REST - validar| GS
            GS -->|Dependência Java| GC
            GW -->|Dependência Java| GC
            GB -->|Dependência Java| GC
        end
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

### Backend

- Java
- Spring
- Spring Batch

### Mobile

- Dart
- Flutter

As versões e tecnologias específicas devem ser
confirmadas nos arquivos de cada aplicação.

## 8. Informações pendentes

- Versões exatas do Java.
- Versões exatas do Flutter.
- Dependências Maven ou Gradle.
- Bancos de dados por aplicação.
- Estratégias de autenticação.
- Ambientes de implantação.
- Integrações externas.
- Dependências adicionais entre domínios.