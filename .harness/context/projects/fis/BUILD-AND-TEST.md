# FIS — Build e Testes

> **Estado da descoberta:** `completed` | **Revisão humana:** `pending`  
> **Projeto ID (`workspace.yaml`):** `fis`  
> **Última inspeção:** `2026-12-02` | **Commit:** `eceec1be7dc328b307ec3118a1fd10572fdc0162` | **Working tree:** `clean`

> **Nota operacional:** Este documento descreve pré-requisitos e comandos observados estaticamente. Não executar builds ou testes automaticamente sem autorização explícita.

## 1. Pré-requisitos de ambiente

- **Linguagem / SDK:** JDK `1.8` (`confirmed`, `pom.xml#maven.compiler.source/target` e `Jenkinsfile#JAVA_INSTALLATION='JDK-8'`).
- **Build tool:** Apache Maven `3.2.3` (default) ou `3.5.3` (comentada) (`inferred`, `.gitlab-ci.yml#L2`). Plugins fixados: `maven-compiler-plugin:3.5.1` (com `-proc:none` em `fis-domain/pom.xml`) e `maven-ear-plugin:3.0.0`.
- **Dependências internas prévias:** acesso ao repositório corporativo Nexus (`https://nexus.sefaz.go.gov.br/content/repositories/deployments-{releases,snapshots}`) para resolver `sefazgo-javaee-*:1.17.1`, `portalsefaz-*:1.22.{0,1}`, `economia-s3-obs:1.0.0.RC01-SNAPSHOT` e `templates-thymeleaf:1.0.0.RC1-SNAPSHOT` (`confirmed`).

## 2. Comandos de build observados

| Finalidade | Comando observado | Perfil / Flavor | Status | Evidência (`path#locator`) |
|---|---|---|---|---|
| Empacotamento e instalação local | `mvn clean package install -P ${profile} -U -DskipTests` | `local` / `desenv` / `homolog` / `prod` | `confirmed` | `projects/fis/fis/Jenkinsfile#stage('Packaging')` |
| Publicação no Nexus | `mvn clean deploy -P ${profile} -U -DskipTests` | `local` / `desenv` / `homolog` / `prod` | `confirmed` | `projects/fis/fis/Jenkinsfile#stage('Deployment')` |

## 3. Testes automatizados

- **Frameworks de teste observados:** `JUnit 4.13.2` (`scope: test` em `fis-domain/pom.xml#L275-280`) (`confirmed`).
- **Estrutura de testes existente:**
  - `fis-domain/src/test/java/br/gov/go/sefaz/fis/`: `4` classes de teste (`AmazonS3Test.java`, `DateUtilTest.java`, `KerberosCloudSolrClientTest.java`, `KerberosSolrClientTest.java` — **não executadas**) e `2` classes auxiliares (`AmazonS3ServiceClient.java`, `AmazonS3TestConfiguration.java`).
  - `fis-web`, `fis-security` e `fis-ear`: nenhum diretório `src/test` encontrado (`confirmed`).
- **Comandos de teste observados:** `mvn clean test -P ${profile}` (`confirmed`, `Jenkinsfile#stage('Quality Assurance')`). No `.gitlab-ci.yml`, `#PROJECT_TESTS: "yes"` está comentado.

## 4. Profiles, flavors e ambientes

- **Profiles Maven** presentes em `fis-domain/pom.xml` e `fis-web/pom.xml`:
  - `local` (`activeByDefault: true`)
  - `desenv`
  - `homolog`
  - `prod`
- **Resource filtering:**
  - `fis-domain/pom.xml` filtra `**/*.properties` usando 8 arquivos em `src/main/filters/` (`filter.properties`, `one-socket-factory.filter`, `kafka-config.filter`, `detran-config.filter`, `clientkeyregistropassagem.filter`, `amazon-s3-config.filter`, `solr-config.filter`, `kerberos-config.filter`).
  - `fis-web/pom.xml` filtra `**/log4j2.xml` e `**/*.properties` usando `src/main/filters/fis.filter`.
  - *(Nota de segurança: nenhum arquivo `.filter` foi lido ou reproduzido; ver `SEC-008`.)*

## 5. CI/CD e empacotamento

- **Pipelines encontrados no repositório:**
  - `.gitlab-ci.yml`: inclui template externo `pipeline/project-java` (`ref: master`, `file: build-deploy.yml`) com `PACKAGING: "ear"`, `APPLICATION_SERVER: "weblogic"`, `FINAL_ARTIFACT_ID: "fis-ear"`, `PROJECT_PATH_DEPLOY: "fis-ear"`.
  - `Jenkinsfile`: stages `Preparation`, `Packaging`, `Quality Assurance` e `Deployment` (com aprovação manual para deploy no Nexus).
- **Artefatos gerados:** `fis-ear/target/fis-ear.ear` (deploy WebLogic) e artefatos Maven `fis` (`pom`), `fis-domain` (`jar`), `fis-security` (`jar`), `fis-web` (`war`).

## 6. Lacunas e itens pendentes

- Comandos de build e os 4 testes JUnit de `fis-domain/src/test` não foram executados (restrição da etapa de descoberta).
- Definição do template GitLab CI `pipeline/project-java/build-deploy.yml` reside fora do workspace INF (`unknown`).
- Os testes `AmazonS3Test`, `KerberosCloudSolrClientTest` e `KerberosSolrClientTest` aparentam depender de infraestrutura externa/Kerberos (`pending-verification`).
