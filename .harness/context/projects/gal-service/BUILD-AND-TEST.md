# FIS-INFOTRANSITO-SERVICE (`gal-service`) — Build e Testes

> **Estado da descoberta:** `completed` | **Revisão humana:** `pending` | **Validação formal:** `passed`  
> **Projeto ID (`workspace.yaml`):** `gal-service`  
> **Última inspeção:** `2026-12-02` | **Commit:** `cc2b151d7090c0e15c6b85997bb4bd687104ca49` | **Working tree:** `clean`

> **Nota operacional:** Este documento descreve pré-requisitos e comandos observados estaticamente. **Nenhum build ou teste foi executado durante a descoberta técnica.** Não executar builds ou testes automaticamente sem autorização explícita.

## 1. Pré-requisitos de ambiente

- **Linguagem / SDK (`confirmed`):** JDK 8 (`maven.compiler.source=1.8`, `maven.compiler.target=1.8` em `pom.xml#L17-L18`; `JDK-8` em `Jenkinsfile#L32`).
- **Build tool (`inferred`):** Apache Maven (`3.2.3` default ou `3.5.3` comentada em `.gitlab-ci.yml#L2`; alias `'Maven for jenkins'` em `Jenkinsfile#L31`; `maven-compiler-plugin:3.8.1`).
- **Dependências internas prévias (`confirmed`):**
  - `br.gov.go.sefaz:fis-infotransito-common:1.9.1` (POM/BOM) e `br.gov.go.sefaz:fis-infotransito-common-domain:1.9.1` (`gal-common`) disponíveis no repositório Maven local ou Nexus corporativo.
  - Artefatos corporativos SEFAZ-GO no Nexus (`sefazgo-javaee-security-jwt-rest:1.17.1` e transitivos de `gal-common`).

## 2. Comandos de build observados

| Finalidade | Comando observado | Perfil / Flavor | Status | Evidência (`path#locator`) |
|---|---|---|---|---|
| Empacotamento (sem testes) | `mvn clean package -DskipTests -P ${profile}` | `local` (default), `desenv`, `homolog`, `prod` | `confirmed` | `projects/gal/fis-infotransito-service/Jenkinsfile#L55` |
| Execução de testes | `mvn clean test -P ${profile}` | `local` (default), `desenv`, `homolog`, `prod` | `confirmed` | `projects/gal/fis-infotransito-service/Jenkinsfile#L70` |
| Deploy no Nexus | `mvn clean deploy -P ${profile} -Dsettings.security=/dados/repositorioMaven/settings-security.xml -DskipTests` | `local`, `desenv`, `homolog`, `prod` | `confirmed` | `projects/gal/fis-infotransito-service/Jenkinsfile#L88` |

## 3. Testes automatizados

- **Frameworks de teste observados (`confirmed`):**
  - `JUnit 4.13.2` (`domain/pom.xml#L25-L30`, `rest/pom.xml#L63-L68`).
  - `Mockito 4.11.0` (`domain/pom.xml#L31-L36`, `rest/pom.xml#L69-L74`).
  - `Spring Test 4.3.7.RELEASE` (`MockMvc`, `rest/pom.xml#L75-L90`).
- **Estrutura de testes existente (`confirmed` — `7` arquivos, `28 @Test`, NÃO executados):**
  - `fis-infotransito-service-domain/src/test/java` (`2` classes, `12 @Test`): `CienteTransportadorETestemunhasServiceImplTest` (`2`), `ConsultaContribuinteRestServiceImplTest` (`10`).
  - `fis-infotransito-service-rest/src/test/java` (`5` arquivos, `16 @Test`): `AutosInfracaoContribuinteControllerTest` (`5`), `ConsultaContribuinteCceControllerTest` (`7`), `ConsultaContribuinteControllerTest` (`2`), `ConsultaDocumentoFiscalControllerTest` (`2`), mais classe auxiliar `ContextoComSegurancaPorMetodo`.
  - Nenhum diretório `src/test` encontrado em `fis-infotransito-service-ear`.
- **Comandos de teste observados:** `mvn clean test -P ${profile}` (`Jenkinsfile#L70`).

## 4. Profiles, flavors e ambientes

- **Profiles Maven declarados em `fis-infotransito-service-rest/pom.xml#L92-L176` (`confirmed`):**
  - `local` (`activeByDefault: true`)
  - `desenv`
  - `homolog`
  - `prod`
- Resource filtering aplica `src/main/filters/fis-infotransito-service.properties` sobre `**/log4j2.xml` e `**/*.properties` (valores sensíveis não lidos nem reproduzidos).

## 5. CI/CD e empacotamento

- **Pipelines encontrados no repositório (`confirmed`):**
  - `.gitlab-ci.yml`: inclui `pipeline/project-java` (`build-deploy.yml`, `ref: master`), com `PACKAGING: "ear"`, `APPLICATION_SERVER: "weblogic"`, `FINAL_ARTIFACT_ID: "fis-infotransito-service-ear"`, `PROJECT_PATH_DEPLOY: "fis-infotransito-service-ear"` e `#PROJECT_TESTS: "yes"` comentado.
  - `Jenkinsfile`: stages `Preparation`, `Packaging`, `Quality Assurance` e `Deployment` (com aprovação manual no Nexus).
- **Artefatos gerados (`confirmed`):**
  - `fis-infotransito-service-domain` (`JAR`)
  - `fis-infotransito-service-rest` (`WAR`)
  - `fis-infotransito-service-ear` (`EAR`, `finalName: fis-infotransito-service-ear`, `contextRoot: /infotransito-service`)

## 6. Lacunas e itens pendentes

- Versão exata do Maven usada pelo Jenkins/GitLab CI (`pending-verification`).
- Resultado atual da execução dos `28 @Test` (`pending-verification` — não executados por restrição somente leitura).
- Verificação se `#PROJECT_TESTS: "yes"` comentado no `.gitlab-ci.yml` desabilita a execução de testes no pipeline GitLab CI (`pending-verification`).
