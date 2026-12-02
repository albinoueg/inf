# FIS-INFOTRANSITO-COMMON (`gal-common`) — Build e Testes

> **Estado da descoberta:** `completed` | **Revisão humana:** `pending`  
> **Projeto ID (`workspace.yaml`):** `gal-common`  
> **Última inspeção:** `2026-12-02` | **Commit:** `c90bb7d5d40b918dcd2a5ca0094ea18472394bb3` (`master`, working tree `clean`)

> **Nota operacional:** Este documento descreve pré-requisitos e comandos observados estaticamente. Não executar builds ou testes automaticamente sem autorização explícita.

## 1. Pré-requisitos de ambiente

- **Linguagem / SDK (`confirmed`):** JDK 8 (`maven.compiler.source=1.8`, `maven.compiler.target=1.8` em `pom.xml#L18-L19`; `tool name: 'JDK-8'` em `Jenkinsfile#L32`).
- **Build tool (`inferred`):** Apache Maven (`3.2.3` default ou `3.5.3` comentada em `.gitlab-ci.yml#L2`; alias `'Maven for jenkins'` em `Jenkinsfile#L31`; `maven-compiler-plugin:3.8.1` em `fis-infotransito-common-domain/pom.xml#L450`).
- **Dependências internas prévias (`confirmed`):** acesso ao Nexus corporativo SEFAZ-GO (`nexus.sefaz.go.gov.br`, conforme `pom.xml#L56-L65`) para resolução de artefatos `br.gov.go.sefaz:*` (`sefazgo-javaee-*`, `portalsefaz-apps-web-client`, `sefazgo-ucm-*`, `crede-core-lib-model`). Nenhuma dependência de build sobre outros projetos do workspace INF.

## 2. Comandos de build observados

| Finalidade | Comando observado | Perfil / Flavor | Status | Evidência (`path#locator`) |
|---|---|---|---|---|
| Empacotamento sem testes | `mvn clean package -DskipTests -P ${profile}` | `${profile}` (`local`, `desenv`, `homolog`, `prod`) | `confirmed` | `projects/gal/fis-infotransito-common/Jenkinsfile#L55` |
| Execução de testes | `mvn clean test -P ${profile}` | `${profile}` | `confirmed` | `projects/gal/fis-infotransito-common/Jenkinsfile#L70` |
| Deploy no Nexus corporativo | `mvn clean deploy -P ${profile} -Dsettings.security=/dados/repositorioMaven/settings-security.xml -DskipTests` | `${profile}` | `confirmed` | `projects/gal/fis-infotransito-common/Jenkinsfile#L88` |

## 3. Testes automatizados

- **Frameworks de teste observados (`confirmed`):** JUnit `4.13.2` e Mockito `4.11.0` (`fis-infotransito-common-domain/pom.xml#L76-L87`).
- **Estrutura de testes existente (`confirmed`):** `22` arquivos `.java` em `fis-infotransito-common-domain/src/test/java/` (`21` arquivos com `145` métodos `@Test` JUnit, `4` utilizando Mockito e `1` classe auxiliar `OracleUcmTestConfiguration.java`), cobrindo `config`, `model/cce`, `model/mapper`, `model/v2/enums`, `service/{cad,cce,crede,impl}`, `support`, `util` e `IntegracaoUcmTest`.
- **Estado de execução:** **não executados** durante esta descoberta técnica (`pending-verification`).
- **Comandos de teste observados (`confirmed`):** `mvn clean test -P ${profile}` (`Jenkinsfile#L70`).

## 4. Profiles, flavors e ambientes

Declarados em `fis-infotransito-common-domain/pom.xml#L190-L430`, com resource filtering sobre `src/main/resources/**/*.properties` utilizando 8 arquivos em `src/main/filters/` *(conteúdo não lido nem reproduzido por política de segurança)*:

- `local` (`activeByDefault: true`)
- `desenv` (`activeByDefault: false`)
- `homolog` (`activeByDefault: false`)
- `prod` (`activeByDefault: false`)

## 5. CI/CD e empacotamento

- **Pipelines encontrados no repositório (`confirmed`):**
  - `.gitlab-ci.yml`: inclui template corporativo `pipeline/project-java` (`ref: master`, `file: build-deploy.yml`) com `GRUPO_ID="br.gov.go.sefaz"`, `ARTIFACT_ID="fis-infotransito-common"`, `PACKAGING="jar"`.
  - `Jenkinsfile`: pipeline Groovy com 4 estágios (`Preparation`, `Packaging`, `Quality Assurance`, `Deployment`) e aprovação manual antes da publicação no Nexus.
- **Artefatos gerados (`confirmed`):** `br.gov.go.sefaz:fis-infotransito-common:1.9.1` (`pom`) e `br.gov.go.sefaz:fis-infotransito-common-domain:1.9.1` (`jar`).

## 6. Lacunas e itens pendentes

- Versão exata do Maven executada em CI (`pending-verification`).
- Resultado real de `mvn clean test` para os `145` métodos `@Test` (incluindo se `IntegracaoUcmTest` exige conectividade externa ou é ignorado) (`pending-verification`).
- Conteúdo do template remoto `.gitlab-ci.yml` (`pipeline/project-java/build-deploy.yml`) (`unknown`).
