# FIS-SERVICE — Build e Testes

> **Status do documento:** `confirmed` (descoberta estática concluída; pendente revisão humana — `human_reviewed: false`)  
> **Projeto ID (`workspace.yaml`):** `fis-service`  
> **Última inspeção:** `2026-12-02` | **Commit:** `6d76a4f542531022351404a4f492c5660c9400ea`

> **Nota operacional:** Este documento descreve pré-requisitos e comandos observados estaticamente nos arquivos do repositório. **Nenhum build ou teste foi executado** durante a descoberta, e não devem ser executados automaticamente sem autorização explícita.

## 1. Pré-requisitos de ambiente

- **Linguagem / SDK:** JDK 8 (`1.8`) (`pom.xml#maven.compiler.source`, `Jenkinsfile#JDK-8`) (`confirmed`).
- **Build tool:** Apache Maven — versão default `3.2.3` (ou `3.5.3` comentada) observada em `.gitlab-ci.yml`; `maven-compiler-plugin:3.5.1` (`inferred`).
- **Dependências internas prévias:**
  - `br.gov.go.sefaz:fis:2.4.12` (POM/BOM) e `br.gov.go.sefaz:fis-domain:2.4.12` disponíveis no repositório Maven local ou Nexus corporativo (`https://nexus.sefaz.go.gov.br/content/repositories/deployments-releases` / `deployments-snapshots`).
  - `br.gov.go.sefaz:sefazgo-javaee-security-jwt-rest:1.17.1` no Nexus corporativo.

## 2. Comandos de build observados

| Finalidade | Comando observado | Perfil / Flavor | Status | Evidência (`path#locator`) |
|---|---|---|---|---|
| Empacotamento e instalação local | `mvn clean package install -P ${profile} -U -DskipTests` | `local` (default), `desenv`, `homolog`, `prod` | `confirmed` (observado no Jenkinsfile; não executado) | `projects/fis/fis-service/Jenkinsfile#stage('Packaging')` |
| Execução de testes | `mvn clean test -P ${profile}` | `local`, `desenv`, `homolog`, `prod` | `confirmed` (observado no Jenkinsfile; sem `src/test` existente) | `projects/fis/fis-service/Jenkinsfile#stage('Quality Assurance')` |
| Publicação no Nexus | `mvn clean deploy -P ${profile} -U -DskipTests` | `local`, `desenv`, `homolog`, `prod` | `confirmed` (observado no Jenkinsfile; exige aprovação) | `projects/fis/fis-service/Jenkinsfile#stage('Deployment')` |

## 3. Testes automatizados

- **Frameworks de teste observados:** nenhum declarado nos `pom.xml` do `fis-service` (`confirmed`).
- **Estrutura de testes observada:** nenhum diretório `src/test/` foi encontrado em `fis-service-ear`, `fis-service-rest` ou `fis-service-resources` (`confirmed`).
- **Observação de divergência (`docs/findings/TECHNICAL-FINDINGS.md#TF-005`):** o `Jenkinsfile` mantém o estágio `Quality Assurance` chamando `mvn clean test -P ${profile}` e o `.gitlab-ci.yml` mantém `#PROJECT_TESTS: "yes"` comentado, embora nenhum diretório `src/test/` tenha sido encontrado no repositório. Nenhum comando Maven foi executado.

## 4. Profiles, flavors e ambientes

Declarados em `projects/fis/fis-service/fis-service-rest/pom.xml#profiles` com filtering em `src/main/filters/fis-service.filter` (aplicado sobre `log4j2.xml` e `**/*.properties`):

- `local` (`activeByDefault: true`)
- `desenv`
- `homolog`
- `prod`

*(Propriedades sensíveis como `fis-service.security.password.*` não são reproduzidas aqui.)*

## 5. CI/CD e empacotamento

- **GitLab CI (`.gitlab-ci.yml`):** inclui o template corporativo `pipeline/project-java` (`ref: master`, `file: build-deploy.yml`) com `PACKAGING: "ear"`, `APPLICATION_SERVER: "weblogic"`, `FINAL_ARTIFACT_ID: "fis-service-ear"`, `FINAL_NAME_ARTIFACT: "fis-service-ear"`, `PROJECT_PATH_DEPLOY: "fis-service-ear"`.
- **Jenkins (`Jenkinsfile`):** pipeline com etapas `Preparation` (`JDK-8`), `Packaging`, `Quality Assurance` e `Deployment` (com aprovação manual para publicação no Nexus).
- **Análise estática:** SonarQube 7.8 Community (`README.md`).
- **Artefatos gerados:** `fis-service-resources-2.4.8.jar`, `fis-service-rest-2.4.8.war` e `fis-service-ear.ear` (`finalName: fis-service-ear`).

## 6. Lacunas e itens pendentes

- Conteúdo do template remoto `pipeline/project-java/build-deploy.yml` (`unknown` — fora do workspace INF).
- Parâmetros exatos de deploy no servidor Oracle WebLogic por ambiente (`unknown`).
