# FIS-BATCH (`fis-batch`) — Build e Testes

> **Estado da descoberta:** `completed` | **Revisão humana:** `pending`  
> **Projeto ID (`workspace.yaml`):** `fis-batch`  
> **Última inspeção:** `2026-12-02` | **Commit:** `9798afa0af329e3861b51cb2f91ed8b87b2fc666` (`master`, working tree `clean`)

> **Nota operacional:** Este documento descreve pré-requisitos e comandos observados estaticamente. Nenhum build ou teste foi executado durante a descoberta técnica.

## 1. Pré-requisitos de ambiente

- **Linguagem / SDK (`confirmed`):** JDK `8` (`maven.compiler.source=1.8`, `maven.compiler.target=1.8`, `JDK-8` no `Jenkinsfile`).
- **Build tool (`inferred`):** Apache Maven (`3.2.3` default comentado em `.gitlab-ci.yml`; alternativa `3.5.3` comentada; `Maven for jenkins` no `Jenkinsfile`).
- **Dependências internas prévias (`conflicting` / `confirmed`):**
  - `br.gov.go.sefaz:fis:2.4.9` (POM) e `br.gov.go.sefaz:fis-domain:2.4.9` (JAR) disponíveis no repositório Maven local ou Nexus corporativo — **atenção:** versão `2.4.9` diverge do repositório atual de `fis` (`2.4.12`).
  - Artefatos corporativos SEFAZ-GO `1.17.1` (`sefazgo-javaee-batch`, `sefazgo-javaee-service-rest-client`, `sefazgo-javaee-security-jwt-rest`) e `com.oracle.weblogic:wls-api:12.2.1.1.0`.

## 2. Comandos de build observados

| Finalidade | Comando observado | Perfil / Flavor | Status | Evidência (`path#locator`) |
|---|---|---|---|---|
| Empacotamento e instalação local | `mvn clean package install -P ${profile} -U -DskipTests` | `local` / `desenv` / `homolog` / `prod` | `confirmed` | `projects/fis/fis-batch/Jenkinsfile#L54` |
| Execução de testes | `mvn clean test -P ${profile}` | `local` / `desenv` / `homolog` / `prod` | `confirmed` | `projects/fis/fis-batch/Jenkinsfile#L69` |
| Deploy no Nexus | `mvn clean deploy -P ${profile} -U -DskipTests` | `local` / `desenv` / `homolog` / `prod` | `confirmed` | `projects/fis/fis-batch/Jenkinsfile#L87` |

## 3. Testes automatizados

- **Frameworks de teste observados (`confirmed`):** nenhum framework de teste (JUnit, Mockito, etc.) declarado nos `pom.xml`.
- **Estrutura de testes existente (`confirmed`):**
  - `0` arquivos `.java` encontrados em `src/test` nos três submódulos (`fis-batch-domain`, `fis-batch-rest`, `fis-batch-ear`).
  - `fis-batch-domain/src/test/resources/` contém apenas scripts SQL legados de arquétipo (`schema_hr/mysql-hr.sql`, `schema_sbt/mysql-sbt.sql`, `schema_sbt/mysql-sbt-drop.sql`).
- **Comandos de teste observados (`confirmed`):** `mvn clean test -P ${profile}` no `Jenkinsfile#L69`; no `.gitlab-ci.yml#L9`, `#PROJECT_TESTS: "yes"` encontra-se comentado.

## 4. Profiles, flavors e ambientes

Declarados em `fis-batch-rest/pom.xml#L68-L104`, filtrando `log4j2.xml` e `fis-batch.properties` via `src/main/filters/fis-batch.filter` (`logs.graylog.facility` e `logs.kibana.ambiente`):
- `local` (`activeByDefault: true`)
- `desenv`
- `homolog`
- `prod`

## 5. CI/CD e empacotamento

- **Pipelines encontrados no repositório (`confirmed`):**
  - `.gitlab-ci.yml`: inclui `pipeline/project-java` (`build-deploy.yml`, `ref: master`), `PACKAGING="ear"`, `APPLICATION_SERVER="weblogic"`, `FINAL_ARTIFACT_ID="fis-batch-ear"`, `FINAL_NAME_ARTIFACT="fis-batch-ear"`, `PROJECT_PATH_DEPLOY="fis-batch-ear"`.
  - `Jenkinsfile`: stages `Preparation`, `Packaging`, `Quality Assurance` e `Deployment` (aprovação manual com timeout de 3 dias).
- **Artefatos gerados (`confirmed`):**
  - `fis-batch-domain-2.4.6.jar`
  - `fis-batch-rest-2.4.6.war` (embutido no EAR como `fis-batch-rest.war`)
  - `fis-batch-ear.ear` (context root `/fis-batch`)

## 6. Lacunas e itens pendentes

- Versão exata do Maven usada nos runners de CI/CD (`pending-verification`).
- Definição interna do template remoto `pipeline/project-java/build-deploy.yml` (`unknown`).
- Ausência total de cobertura de testes automatizados Java (`TF-039`).
