# FIS-INFOTRANSITO-BATCH (`gal-batch`) — Build e Testes

> **Estado da descoberta:** `completed` | **Revisão humana:** `pending`  
> **Projeto ID (`workspace.yaml`):** `gal-batch`  
> **Última inspeção:** `2026-12-02` | **Commit:** `998eeafd036104da4e9a8cdab4946d9c86684534` (`master`, working tree `clean`)

> **Nota operacional:** Este documento descreve pré-requisitos e comandos observados estaticamente. Nenhum build ou teste foi executado durante a descoberta técnica.

## 1. Pré-requisitos de ambiente

- **Linguagem / SDK (`confirmed`):** JDK `8` (`maven.compiler.source=1.8`, `maven.compiler.target=1.8`, `JDK-8` no `Jenkinsfile`).
- **Build tool (`inferred`):** Apache Maven (`3.2.3` default comentado em `.gitlab-ci.yml`; alternativa `3.5.3` comentada; `Maven for jenkins` no `Jenkinsfile`).
- **Dependências internas prévias (`confirmed`):**
  - `br.gov.go.sefaz:fis-infotransito-common:1.9.1` (POM) e `fis-infotransito-common-domain:1.9.1` (JAR) no repositório Maven local ou Nexus corporativo (`nexus.sefaz.go.gov.br`).
  - Artefatos corporativos SEFAZ-GO `1.17.1` (`sefazgo-javaee-batch`, `sefazgo-javaee-security-jwt-rest`) e `com.oracle.weblogic:wls-api:12.2.1.1.0`.

## 2. Comandos de build observados

| Finalidade | Comando observado | Perfil / Flavor | Status | Evidência (`path#locator`) |
|---|---|---|---|---|
| Empacotamento sem testes | `mvn clean package -DskipTests -P ${profile}` | `local` / `desenv` / `homolog` / `prod` | `confirmed` | `projects/gal/fis-infotransito-batch/Jenkinsfile#L55` |
| Execução de testes | `mvn clean test -P ${profile}` | `local` / `desenv` / `homolog` / `prod` | `confirmed` | `projects/gal/fis-infotransito-batch/Jenkinsfile#L70` |
| Deploy no Nexus | `mvn clean deploy -P ${profile} -Dsettings.security=/dados/repositorioMaven/settings-security.xml -DskipTests` | `local` / `desenv` / `homolog` / `prod` | `confirmed` | `projects/gal/fis-infotransito-batch/Jenkinsfile#L88` |

## 3. Testes automatizados

- **Frameworks de teste observados (`confirmed`):** `JUnit 4.13.2` e `Mockito 4.11.0` declarados em `fis-infotransito-batch-domain/pom.xml#L31-L42`.
- **Estrutura de testes existente (`confirmed`):**
  - `fis-infotransito-batch-domain/src/test/java`: **2 arquivos** com **9 métodos `@Test`** (**não executados** nesta descoberta):
    - `ProcessarPessoasNaoEncontradasJobTest.java` (`4` `@Test`)
    - `AtualizarDocumentosImplTest.java` (`5` `@Test`)
  - `fis-infotransito-batch-domain/src/test/resources`: scripts SQL legados de arquétipo (`schema_hr/mysql-hr.sql`, `schema_sbt/mysql-sbt.sql`, `schema_sbt/mysql-sbt-drop.sql`).
  - `fis-infotransito-batch-rest`: nenhum diretório `src/test` encontrado.
  - Nenhum teste unitário encontrado para os Spring Batch jobs (`credenciamento` e `conexaobanco`).
- **Comandos de teste observados (`confirmed`):** `mvn clean test -P ${profile}` (`Jenkinsfile#L70`); no `.gitlab-ci.yml#L9`, `#PROJECT_TESTS: "yes"` encontra-se comentado.

## 4. Profiles, flavors e ambientes

Declarados em `fis-infotransito-batch-rest/pom.xml#L71-L103`, filtrando exclusivamente `log4j2.xml` via `src/main/filters/fis-infotransito-batch.filter` (propriedade `logs.facility`):
- `local` (`activeByDefault: true`, Kibana)
- `desenv` (Kibana)
- `homolog` (Kibana)
- `prod` (Graylog)

## 5. CI/CD e empacotamento

- **Pipelines encontrados no repositório (`confirmed`):**
  - `.gitlab-ci.yml`: inclui `pipeline/project-java` (`build-deploy.yml`, `ref: master`), `PACKAGING="ear"`, `APPLICATION_SERVER="weblogic"`, `FINAL_ARTIFACT_ID="fis-infotransito-batch-ear"`, `FINAL_NAME_ARTIFACT="fis-infotransito-batch-ear"`, `PROJECT_PATH_DEPLOY="fis-infotransito-batch-ear"`.
  - `Jenkinsfile`: stages `Preparation`, `Packaging`, `Quality Assurance` e `Deployment` (aprovação manual com timeout de 3 dias).
- **Artefatos gerados (`confirmed`):**
  - `fis-infotransito-batch-domain-1.3.1.jar`
  - `fis-infotransito-batch-rest-1.3.1.war` (embutido no EAR como `fis-infotransito-batch-rest.war`)
  - `fis-infotransito-batch-ear.ear` (context root `/fis-infotransito-batch`)

## 6. Lacunas e itens pendentes

- Versão exata do Maven usada pelos runners de CI/CD (`pending-verification`).
- Resultado real da execução dos `9` testes unitários existentes (`pending-verification` — não executados nesta descoberta).
- Definição interna do template remoto `pipeline/project-java/build-deploy.yml` não acessível offline (`unknown`).
