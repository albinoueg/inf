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

Os detalhes completos e evidências por aplicação residem no Context Repository (`.harness/context/projects/{project_id}/`).

### Backend Java (confirmado na descoberta técnica das 7 aplicações Java)

- **Java 8 (`1.8`)** e **Maven** multi-módulo (6 aplicações empacotadas em **EAR** para **Oracle WebLogic** e 1 biblioteca **JAR**, `gal-common`).
- **Plataforma corporativa SEFAZ-GO JavaEE (`1.17.1`)** com **Spring Framework** via Java Config puro (Spring MVC, Spring JDBC, Spring Data JPA/Solr, Spring Security, Spring Scheduling) — nenhuma aplicação usa Spring Boot em produção.
- **Spring Batch:** ativo no `gal-batch` (2 jobs: credenciamento `chunk=500` e verificação de conexão) e carregado como infraestrutura inativa para negócio no `fis-batch` (`fis-batch.schedule.enabled=false`, com 19 rotinas reais em `@Scheduled` + `ExecutorService` controladas via Solr).
- **Persistência:** Oracle Database (`jdbc/fis`, `jdbc/fisbatch` e `jdbc/javaee_*` no domínio FIS; `jdbc/tae` e `jdbc/tae_bach` no domínio GAL) e Apache Solr (domínio FIS).
- **Segurança:** JWT stateless com chaves RSA/PortalSEFAZ nos serviços REST/batch e cookie pré-autenticado PortalSEFAZ/X.509 nas aplicações web (`fis` e `gal-web`).

### Mobile Flutter (confirmado em `eon` e `gal-mobile`)

- **Dart / Flutter:** `eon` (`>=2.12.0 <3.0.0`, online-only com `provider`, `http`/`dio` e `hive` para sessão/biometria) e `gal-mobile` (`>=3.7.0-0 <4.0.0`, offline-first com `provider`, `dio`, `sqflite` v15 com 33 DAOs/15 migrations e fila `SqliteSyncQueue`).

## 8. Informações pendentes

- Versões exatas do Flutter SDK utilizadas em build/CI (`eon` e `gal-mobile` não versionam `.fvm` ou `pubspec.lock`).
- Versões transitivas exatas de Spring Framework, Hibernate e Spring Security resolvidas via `sefazgo-javaee-*:1.17.1` no Nexus corporativo.
- Versão exata do Oracle WebLogic em execução nos ambientes corporativos.
- Definição do template corporativo de pipeline GitLab CI (`pipeline/project-java/build-deploy.yml`, externo ao workspace INF).