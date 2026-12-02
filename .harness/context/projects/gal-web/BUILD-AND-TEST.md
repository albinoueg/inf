# FIS-INFOTRANSITO-WEB (`gal-web`) — Build e Testes

> **Estado da descoberta:** `completed` | **Revisão humana:** `pending` | **Validação formal:** `passed`  
> **Projeto ID (`workspace.yaml`):** `gal-web`  
> **Última inspeção:** `2026-12-02` | **Commit:** `c13d0c3b167dd3ad826137bed6e666ec1fe89e95` | **Working tree:** `clean`

> **Nota operacional:** Este documento descreve pré-requisitos e comandos observados estaticamente. **Nenhum build ou teste foi executado durante a descoberta técnica.** Não executar builds ou testes automaticamente sem autorização explícita.

## 1. Pré-requisitos de ambiente

- **Linguagem / SDK (`confirmed`):** JDK 8 (`maven.compiler.source=1.8`, `maven.compiler.target=1.8` em `pom.xml#L18-L19`; `JDK-8` em `Jenkinsfile#L32`).
- **Build tool (`inferred`):** Apache Maven (`3.2.3` default ou `3.5.3` comentada em `.gitlab-ci.yml#L2`; alias `'Maven for jenkins'` em `Jenkinsfile#L31`; `maven-compiler-plugin:3.8.1`).
- **Dependências internas prévias (`confirmed`):**
  - `br.gov.go.sefaz:fis-infotransito-common:1.9.1` (POM/BOM) e `br.gov.go.sefaz:fis-infotransito-common-domain:1.9.1` (`gal-common`) disponíveis no repositório Maven local ou Nexus corporativo.
  - Artefatos corporativos SEFAZ-GO no Nexus (`sefazgo-javaee-security-x509-portalsefaz:1.17.1` e transitivos de `gal-common`).

## 2. Comandos de build observados

| Finalidade | Comando observado | Perfil / Flavor | Status | Evidência (`path#locator`) |
|---|---|---|---|---|
| Empacotamento (sem testes) | `mvn clean package -DskipTests -P ${profile}` | `local` (default), `desenv`, `homolog`, `prod` | `confirmed` | `projects/gal/fis-infotransito-web/Jenkinsfile#L55` |
| Execução de testes | `mvn clean test -P ${profile}` | `local` (default), `desenv`, `homolog`, `prod` | `confirmed` | `projects/gal/fis-infotransito-web/Jenkinsfile#L70` |
| Deploy no Nexus | `mvn clean deploy -P ${profile} -Dsettings.security=/dados/repositorioMaven/settings-security.xml -DskipTests` | `local`, `desenv`, `homolog`, `prod` | `confirmed` | `projects/gal/fis-infotransito-web/Jenkinsfile#L88` |

## 3. Testes automatizados

- **Frameworks de teste Java observados (`confirmed`):** nenhum declarado nos `pom.xml` (`0` dependências de JUnit/Mockito).
- **Estrutura de testes existente (`confirmed`):** **`0` arquivos Java de teste** em `src/test/java` nos três submódulos (apenas `.gitkeep`, resquício `schema_hr/mysql-hr.sql` em `domain/src/test/resources/` e biblioteca estática `jasmine-3.3.0` em `webapp/resources/vendors/jasmine`).
- **Comandos de teste observados:** `Jenkinsfile#L70` executa `mvn clean test -P ${profile}` (sem testes Java presentes para executar); `.gitlab-ci.yml#L9` mantém `#PROJECT_TESTS: "yes"` comentado.

## 4. Profiles, flavors e ambientes

- **Profiles Maven declarados em `fis-infotransito-web-web/pom.xml#L32-L104` (`confirmed`):**
  - `local` (`activeByDefault: true`)
  - `desenv`
  - `homolog`
  - `prod`
- Resource filtering aplica `src/main/filters/infotransito-web.properties` sobre `**/log4j2.xml` e `**/*.properties` (valores sensíveis não lidos nem reproduzidos).

## 5. CI/CD e empacotamento

- **Pipelines encontrados no repositório (`confirmed`):**
  - `.gitlab-ci.yml`: inclui `pipeline/project-java` (`build-deploy.yml`, `ref: master`), com `PACKAGING: "ear"`, `APPLICATION_SERVER: "weblogic"`, `FINAL_ARTIFACT_ID: "fis-infotransito-web-ear"`, `PROJECT_PATH_DEPLOY: "fis-infotransito-web-ear"`.
  - `Jenkinsfile`: stages `Preparation`, `Packaging`, `Quality Assurance` e `Deployment` (com aprovação manual no Nexus).
- **Artefatos gerados (`confirmed`):**
  - `fis-infotransito-web-domain` (`JAR`)
  - `fis-infotransito-web-web` (`WAR`)
  - `fis-infotransito-web-ear` (`EAR`, `finalName: fis-infotransito-web-ear`, `contextRoot: /infotransito`)

## 6. Lacunas e itens pendentes

- Versão exata do Maven usada pelo Jenkins/GitLab CI (`pending-verification`).
- Existência de testes frontend Jasmine executados fora do Maven (`pending-verification` — apenas a biblioteca `jasmine-3.3.0` em `vendors` e o resource handler `/jasmine/**` foram observados).
