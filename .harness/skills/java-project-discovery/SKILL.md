---
name: java-project-discovery
description: >
  Executa descoberta técnica estática de aplicações Java/Maven do ecossistema
  INF, identificando módulos, versões, BOMs, dependências efetivas, JavaEE,
  Spring, Spring Batch, JPA, arquitetura, segurança, integrações e build/testes.
---

# Java Project Discovery

## Objetivo

Inspecionar estaticamente uma aplicação Java do ecossistema INF para coletar fatos técnicos verificáveis e evidências rastreáveis que alimentam o Context Repository (`.harness/context/projects/{project_id}/`).

## Entradas

- Identificador da aplicação (`project_id`) e caminho do repositório em `workspace.yaml`.
- Regras `.harness/rules/context-quality.md` e `.harness/rules/security.md`.
- Schema `.harness/context/schemas/project-profile.schema.json`.

## Procedimento

### 1. Estrutura Maven e submódulos

1. Inspecionar o `pom.xml` raiz:
   - `groupId`, `artifactId`, `version` (versão observada da aplicação), `packaging`.
   - `parent` (ex.: POM corporativo/BOM SEFAZ) e `properties` (versão Java `maven.compiler.source`/`target`, propriedades de versões).
   - Lista de `<modules>` para identificar arquitetura multi-módulo (ex.: `*-core`, `*-ejb`, `*-web`, `*-ear`, `*-batch`).
2. Inspecionar o `pom.xml` de cada submódulo relevante para confirmar `packaging` (`jar`, `war`, `ear`, `ejb`), dependências reais e plugins.

### 2. BOMs, dependências efetivas e dependências sem uso observado

1. Diferenciar rigorosamente o campo `usage` e documentar sempre `search_scope`:
   - **`managed-only`**: declaradas apenas em `<dependencyManagement>` ou herdadas de um BOM/parent POM.
   - **`consumed`**: declaradas em `<dependencies>` nos módulos e com uso confirmado no código-fonte ou descritores.
   - **`no-usage-observed`**: declaradas em `<dependencies>`, mas sem uso estático observado no escopo inspecionado (ex.: `0` imports em `src/main/java/**/*.java`). **Não classificar** como comprovadamente desnecessária apenas pela ausência de imports (pode haver uso em runtime, reflexão, DI ou provimento transitivo).
   - **`transitive`**: importadas no código-fonte mas fornecidas transitivamente por outra dependência (ex.: via módulo de domínio interno como `fis-domain`).
   - **`unknown`**: uso ainda não verificado.
2. Registrar explicitamente dependências internas do ecossistema INF (ex.: `fis`, `fis-infotransito-common`) com sua versão exata e sinalizar conflitos (`conflicting`) caso divirjam do catálogo `workspace.yaml` ou de outros projetos.

### 3. Frameworks e plataforma

1. Verificar evidências concretas (POMs, descritores e imports/anotações no código-fonte) de:
   - **JavaEE / Jakarta EE**: EJB, CDI, JAX-RS, JSF, Servlets, `web.xml`, `application.xml`, `beans.xml`, `ejb-jar.xml`.
   - **Spring / Spring Boot / Spring MVC**: dependências (inclusive transitivas via módulo interno) e anotações/bootstrap efetivamente presentes.
   - **Spring Batch / JBatch**: jobs, steps, readers/processors/writers, schedulers.
   - **JPA / Hibernate / JDBC**: `persistence.xml`, datasources lógicos (sem credenciais), entidades (`@Entity`), DAOs/Repositories, ou delegação explícita a biblioteca interna.
2. Não presumir presença de frameworks nem emitir negativas absolutas sem qualificar o escopo (ex.: usar "nenhuma evidência de bootstrap Spring Boot observada no escopo analisado").
3. Diferenciar menções a bancos de dados em blocos de ferramentas no `README.md` (ex.: SonarQube) da persistência real da aplicação; inspecionar referências a `src/main/filters/` apenas pelo `pom.xml` sem ler/reproduzir valores sensíveis.

### 4. Arquitetura, convenções e runtime

1. Mapear camadas e pacotes principais (`controller`/`resource`, `service`/`facade`, `ejb`, `dao`/`repository`, `model`/`entity`, `dto`, `batch`).
2. Identificar servidor de aplicação / runtime alvo em descritores (ex.: `weblogic.xml`, `weblogic-application.xml`, `jboss-web.xml`, `context-root`).
3. Observar convenções de nomenclatura, tratamento de exceções, logging e serialização.

### 5. Segurança e integrações

1. Identificar mecanismos de autenticação e autorização observados (filtros, interceptors, anotações de segurança, `web.xml`, integração com WSO2/token-service/JAAS).
2. Mapear endpoints REST expostos (base path / `@ApplicationPath`, `@Path`, `@RequestMapping`) e clientes HTTP/SOAP/FTP/e-mail/arquivos consumidos.
3. Registrar observações de segurança de forma **sanitizada**, sem reproduzir senhas, chaves, tokens ou credenciais.

### 6. Build e testes

1. Inspecionar plugins Maven, profiles (`<profiles>`), arquivos de CI/CD (ex.: `.gitlab-ci.yml`, `Jenkinsfile`) e estrutura de `src/test/`.
2. Identificar frameworks de teste efetivamente declarados e utilizados (ex.: JUnit, Mockito, Arquillian) e comandos de build/teste documentados ou inferidos de CI (marcando o estado `confirmed` ou `inferred`).

## Restrições

- Modo estritamente **somente leitura** no repositório da aplicação.
- Não modificar `pom.xml`, código-fonte ou configurações da aplicação.
- Não executar `mvn` ou qualquer build/teste.
- Não confundir dependências gerenciadas (BOM/`dependencyManagement`) com dependências efetivamente consumidas.
- Não registrar credenciais, senhas, tokens ou strings de conexão sensíveis.
- Registrar explicitamente como `unknown` ou `pending-verification` qualquer item não comprovável estaticamente.

## Saída esperada

Conjunto estruturado de achados e evidências (`claim`, `field`, `path`, `locator`) pronto para preenchimento de `PROFILE.yaml` e dos documentos Markdown pela skill `project-discovery`, contendo:
- Identificação, módulos e versão observada da aplicação.
- Linguagem, build tool, frameworks confirmados e runtime alvo.
- Dependências internas e externas classificadas por `usage` (`consumed` vs `managed-only`).
- Arquitetura, persistência, segurança (sanitizada), integrações e build/testes.
- Lista de divergências (`conflicting`) e lacunas (`unknown` / `pending-verification`).

## Critérios de conclusão

- Todos os `pom.xml` relevantes (raiz e submódulos) inspecionados.
- Distinção clara entre dependências gerenciadas e efetivamente consumidas.
- Uso de JavaEE, Spring, Spring Batch e JPA classificado com evidências concretas ou marcado explicitamente como não observado / `unknown`.
- Nenhuma credencial ou segredo reproduzido e nenhuma alteração efetuada no repositório da aplicação.
