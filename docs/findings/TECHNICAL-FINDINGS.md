# Technical Findings — Descobertas Técnicas dos Pilotos

> INF Harness v0.2.0 (em desenvolvimento) — REF-006  
> Última atualização: `2026-12-02` | Escopo coberto: **Java Pilot (`fis-service`)**, **Flutter Pilot (`gal-mobile`)** e **Workspace Discovery (`fis`, `gal-common`, `gal-service`, `gal-web`, `gal-batch`, `fis-batch`, `eon`)** — **9/9 aplicações**

---

## 1. Domínio FIS — `fis-service`

Commit de referência: `6d76a4f542531022351404a4f492c5660c9400ea` (`master`, working tree `clean`, `2026-12-02`).

### TF-001 — Divergência de versão do artefato `br.gov.go.sefaz:fis` no domínio FIS
- **Classificação:** `fato-observado` | `impacto-potencial`
- **Evidência:** `projects/fis/fis-service/pom.xml#properties.br.gov.go.sefaz.fis.version` (`2.4.12`) vs registro da v0.1.1 em `docs/DEPENDENCIES.md` indicando `fis-batch` em `2.4.9`.
- **Impacto potencial:** alterações no projeto `fis` podem produzir comportamentos distintos entre `fis-service` e `fis-batch` caso a versão não seja alinhada ou considerada em análises de impacto.
- **Pendente de investigação:** confirmar com a descoberta de `fis` e `fis-batch` quais alterações existem entre `2.4.9` e `2.4.12`.

### TF-002 — Assinatura divergente em `ErrorHandlerRestController.handleOperationException`
- **Classificação:** `possivel-defeito` *(não reproduzido em execução)*
- **Evidência:** `projects/fis/fis-service/fis-service-rest/src/main/java/br/gov/go/sefaz/fis/service/rest/controller/errors/ErrorHandlerRestController.java#L78-L82` — o método anota `@ExceptionHandler(OperationException.class)` mas recebe parâmetro `NotFoundException ex`.
- **Impacto potencial:** possível falha de resolução de argumento no Spring MVC caso `OperationException` seja lançada em runtime.
- **Pendente de investigação:** verificar se `OperationException` é lançada em fluxos ativos e reproduzir em ambiente controlado mediante tarefa dedicada.

### TF-003 — Divergência de nome de resource bundle de mensagens
- **Classificação:** `possivel-defeito` *(não reproduzido em execução)*
- **Evidência:** `RestServiceWebMvcConfiguration.java#L34` define `MESSAGE_RESOURCE_BASE_NAME = "classpath:/br/gov/go/sefaz/fis/service/fis-service-messages"`, enquanto o arquivo existente em `fis-service-rest/src/main/resources/br/gov/go/sefaz/fis/service/` chama-se `fis-service-rest-messages.properties`.
- **Impacto potencial:** mensagens internacionalizadas via `ReloadableResourceBundleMessageSource` podem não ser resolvidas caso não exista outro bundle no classpath (ex.: em `fis-domain`).
- **Pendente de investigação:** verificar se `fis-domain` fornece `fis-service-messages.properties` ou se há fallback via `AppPropertiesSupport`.

### TF-004 — Dependências e submódulo sem uso estático observado (`fis-service-resources`)
- **Classificação:** `fato-observado` | `hipotese`
- **Evidência:** `fis-service-resources/pom.xml` declara `net.sf.dozer:dozer:5.5.1` e `org.springframework.boot:spring-boot-devtools:2.4.3` (`runtime`, `optional: true`) e contém 6 classes HR (`CountryResource`..`RegionResource`). Busca estática em `fis-service-rest/src/main/java/**/*.java` retornou `0` ocorrências de `fis.service.resources`, `dozer` e `springframework.boot`.
- **Hipótese:** provável resquício do arquétipo HR da SEFAZ (corroborado por `<display-name>SEFAZ-GO Human Resource Service Sample Project</display-name>` em `web.xml` e chaves `eon-service.docs.api.*` em `RestServiceSwaggerConfiguration.java`).
- **Ressalva técnica:** ausência de imports em `fis-service-rest` **não comprova** que `fis-service-resources` possa ser removido sem impacto, pois o módulo provê transitivamente `jackson-* 2.7.5`.

### TF-005 — Ausência de diretórios `src/test` versus estágio de testes no `Jenkinsfile`
- **Classificação:** `fato-observado` | `impacto-potencial`
- **Evidência:** nenhum diretório `src/test` foi encontrado nos três submódulos (`fis-service-ear`, `fis-service-rest`, `fis-service-resources`), enquanto `Jenkinsfile#stage('Quality Assurance')` invoca `mvn clean test -P ${profile}` e `.gitlab-ci.yml` mantém `#PROJECT_TESTS: "yes"` comentado.
- **Impacto potencial:** alterações em contratos REST do `fis-service` não contam com rede de segurança de testes automatizados locais para proteger os consumidores `eon` e `gal-mobile`.

---

## 2. Domínio GAL — `gal-mobile` (InfoTrânsito)

Commit de referência: `7c3f1b026408b2b91f1a9175cde264c84537e262` (`master`, working tree `clean`, `2026-12-02`).

### TF-006 — Flavor `prod` no Android com `applicationIdSuffix ".infotransito.homolog"`
- **Classificação:** `possivel-defeito` *(não reproduzido em build)* | `impacto-potencial`
- **Evidência:** `projects/gal/fis-infotransito-mobile/android/app/build.gradle#L80-L84` declara `applicationIdSuffix ".infotransito.homolog"` dentro de `productFlavors.prod`.
- **Impacto potencial:** pode ser intencional por histórico de publicação em loja (alterar `applicationId` quebra atualizações de apps já instalados) ou configurar inconsistência de empacotamento; **não alterar** sem validação explícita com os mantenedores de publicação.

### TF-007 — Dependência `encrypt_shared_preferences` sem uso estático observado
- **Classificação:** `fato-observado` | `pendente-investigacao`
- **Evidência:** `projects/gal/fis-infotransito-mobile/pubspec.yaml#L43` declara `encrypt_shared_preferences: ^0.8.0`; busca por `package:encrypt_shared_preferences/` em `lib/**/*.dart` retornou `0` ocorrências.
- **Ressalva técnica:** não classificar como comprovadamente desnecessária sem verificar plugins nativos, código de teste ou planos de migração de armazenamento seguro.

### TF-008 — Documentação local `docs/projeto.md` desatualizada (`stale`) frente ao código atual
- **Classificação:** `fato-observado`
- **Evidência:** `projects/gal/fis-infotransito-mobile/docs/projeto.md` registra versão `1.4.10+162`, branch `hotfix/correcoes_emergenciais_vera` e `49` arquivos de teste, enquanto no commit atual (`7c3f1b02...`) `pubspec.yaml#L6` registra `1.4.11+163`, branch `master` e contagem direta em `test/` encontra `53` arquivos `*_test.dart`.
- **Impacto potencial:** agentes que confiarem cegamente em `docs/projeto.md` sem confrontar o código-fonte podem propagar informações obsoletas.

### TF-009 — Versão exata do Flutter SDK não travada no repositório
- **Classificação:** `fato-observado` | `pendente-investigacao`
- **Evidência:** `.fvm`, `.fvmrc` e `pubspec.lock` não estão versionados no repositório (`pubspec.lock` ignorado no `.gitignore`). Apenas `pubspec.yaml#environment.sdk` (`>=3.7.0-0 <4.0.0`) e `.metadata` (`revision 2663184aa79047d0a33a14a3b607954f8fdd8730`) estão presentes; `docs/projeto.md` cita Flutter `3.29.3`.
- **Impacto potencial:** variações de versão do Flutter SDK entre estações de trabalho podem causar divergências de build ou de análise estática.

### TF-010 — Ausência de pipeline CI/CD ativo e estado não reexecutado da suíte de testes
- **Classificação:** `fato-observado` | `pendente-investigacao`
- **Evidência:** `.gitlab-ci.yml` ausente na raiz; `53` arquivos `*_test.dart` existem em `test/`, mas não foram executados nesta descoberta. `docs/projeto.md` local menciona falhas pré-existentes em testes de widget e apontamentos de `flutter analyze`.
- **Pendente de investigação:** execução autorizada de `flutter analyze` e `flutter test` em tarefa própria pela equipe do aplicativo.


---

## 3. Domínio FIS — `fis`

Commit de referência: `eceec1be7dc328b307ec3118a1fd10572fdc0162` (`master`, working tree `clean`, `2026-12-02`).

### TF-011 — Divergência entre documentação/configuração JPA e persistência Oracle efetivamente implementada
- **Classificação:** `fato-observado` | `impacto-potencial`
- **Evidência:** `projects/fis/fis/README.md#L23` cita "Repositórios em JPA2 + Hibernate + Spring Data para operações de CRUD" e `FisDomainJpaConfiguration.java#L26,51` configura `@EnableJpaRepositories(basePackages = "br.gov.go.sefaz.fis.oraclerepository.jpa")` e `setPackagesToScan("br.gov.go.sefaz.model")`. Entretanto, a inspeção estática em `fis-domain/src/main/java` encontrou `0` classes anotadas com `@Entity` e ausência do diretório `oraclerepository/jpa`; a persistência Oracle efetiva está em `br.gov.go.sefaz.fis.oraclerepository.jdbc` (`89` arquivos usando `JdbcTemplate`).
- **Impacto potencial:** agentes ou desenvolvedores que presumam entidades `@Entity` JPA em `fis-domain` podem criar mapeamentos ou consultas em desacordo com o padrão efetivo (`JdbcTemplate`).
- **Pendente de investigação:** verificar se `EntityManagerFactory` em `FisDomainJpaConfiguration` carrega entidades de bibliotecas corporativas `br.gov.go.sefaz.model` em runtime.

### TF-012 — URL Solr de desenvolvimento hardcoded e `@ComponentScan` amplo em `SolrConfiguration`
- **Classificação:** `fato-observado` | `impacto-potencial`
- **Evidência:** `projects/fis/fis/fis-domain/src/main/java/br/gov/go/sefaz/fis/config/SolrConfiguration.java#L19,27` instancia `HttpSolrClient.Builder("http://solr02des.sefaz.go.gov.br:8983/solr")` apesar de injetar `PropertiesSupport`, e declara `@ComponentScan` sem `basePackages` (escaneando implicitamente todo `br.gov.go.sefaz.fis.config`, incluindo `FisDomainJdbcConfiguration`, `FisDomainJpaConfiguration` e `TelegramBotConfiguration`).
- **Impacto potencial:** acoplamento implícito no bootstrap compartilhado com `fis-service` e risco de consultas via `Spring Data Solr` apontarem para host fixo de desenvolvimento.

### TF-013 — Inconsistências de versões de dependências e uso de artefatos `SNAPSHOT` em `fis`
- **Classificação:** `fato-observado` | `impacto-potencial`
- **Evidência:** `projects/fis/fis/pom.xml#L38` define `jasperreports.version=6.3.0` (consumida por `fis-web/pom.xml#L82`), enquanto `fis-domain/pom.xml#L207` fixa `jasperreports:6.15.0`. Em `fis-domain/pom.xml`, `poi:3.17` e `poi-ooxml:3.12` têm versões desalinhadas (`0` imports em `fis-domain`/`fis-web`); `spring-jms:3.2.12.RELEASE` também apresenta `0` imports. Além disso, `fis-domain/pom.xml#L272` (`economia-s3-obs:1.0.0.RC01-SNAPSHOT`) e `fis-web/pom.xml#L28` (`templates-thymeleaf:1.0.0.RC1-SNAPSHOT`) dependem de versões `SNAPSHOT`.
- **Ressalva técnica:** ausência de imports estáticos de `poi` e `spring-jms` não comprova desnecessidade em runtime/JasperReports.

### TF-014 — Possíveis defeitos em `FisRestClient` (`fallbackMethod` ausente) e `HealthCheck` (registro duplicado)
- **Classificação:** `possivel-defeito` *(não reproduzido em execução)*
- **Evidência:** `projects/fis/fis/fis-web/src/main/java/br/gov/go/sefaz/fis/web/rest/client/FisRestClient.java#L40` anota `@HystrixCommand(fallbackMethod="countAlertaFallBack")` sem método `countAlertaFallBack` declarado na classe; `fis-web/.../controller/health/HealthCheck.java#L27-28` chama `addHealthChecker(applicationHealthChecker)` e logo em seguida `addHealthChecker(new FisApplicationHealthChecker())`.
- **Impacto potencial:** possível falha de execução Hystrix caso `countAlertas` acione fallback; registro redundante de health checker.

### TF-015 — Confirmação direta de `TF-001` e esclarecimento de `TF-003`
- **Classificação:** `fato-observado`
- **Evidência:** `projects/fis/fis/pom.xml#L6` confirma `fis:2.4.12` (alinhado a `fis-service`), enquanto `projects/fis/fis-batch/pom.xml#L29` e `fis-batch-domain/pom.xml#L21-22` confirmam consumo de `fis:2.4.9` / `fis-domain:2.4.9`. Adicionalmente, os recursos de `fis-domain/src/main/resources/br/gov/go/sefaz/fis/` contêm `fis-messages.properties` e não fornecem `fis-service-messages.properties` (esclarecendo a hipótese pendente em `TF-003`).

---

## 4. Domínio GAL — `gal-common` (`FIS-INFOTRANSITO-COMMON`)

Commit de referência: `c90bb7d5d40b918dcd2a5ca0094ea18472394bb3` (`master`, working tree `clean`, `2026-12-02`).

### TF-016 — Divergência de versão do JasperReports e `Readme.MD` desatualizado (`stale`)
- **Classificação:** `fato-observado`
- **Evidência:** `projects/gal/fis-infotransito-common/pom.xml#L28` define `jasperreports.version=6.3.0` (não utilizada), enquanto `fis-infotransito-common-domain/pom.xml#L131` fixa `net.sf.jasperreports:jasperreports:6.15.0`. Adicionalmente, `Readme.MD#L26,L52` descreve empacotamento `EAR` e Jaspersoft Studio `6.11.0`, divergindo do empacotamento efetivo `jar` (`pom.xml#L7`, `.gitlab-ci.yml#L8`).
- **Impacto potencial:** confusão sobre empacotamento e versão de compilação de relatórios `.jasper` entre desenvolvedores e agentes.

### TF-017 — Dependências sem uso estático observado (`mapstruct`, `gson`) e Lombok em escopo `compile`
- **Classificação:** `fato-observado` | `pendente-investigacao`
- **Evidência:** `fis-infotransito-common-domain/pom.xml#L112-L116,L167-L177` declara `org.mapstruct:mapstruct:1.4.2.Final` (sem `mapstruct-processor`), `com.google.code.gson:gson:2.2.4` e `org.projectlombok:lombok:1.18.16` com `<scope>compile</scope>`. Varredura em `src/main/java/**/*.java` e `src/test/java/**/*.java` retornou `0` ocorrências de `org.mapstruct.*`, `@Mapper` e `com.google.gson.*`; todos os mappers observados são manuais.
- **Ressalva técnica:** ausência de imports estáticos não comprova desnecessidade em runtime ou em projetos consumidores (`gal-service`, `gal-web`, `gal-batch`).

### TF-018 — Bean `dataSource()` duplicado, `hibernate.show_sql=true` fixo e resquícios em `ehcache.xml`
- **Classificação:** `fato-observado` | `impacto-potencial`
- **Evidência:** tanto `FisInfotransitoCommonJpaConfiguration.java#L40-L45` quanto `FisInfotransitoCommonJdbcConfiguration.java#L26-L31` declaram `@Bean(destroyMethod = "") public DataSource dataSource()` apontando para `jdbc/tae`. Além disso, `FisInfotransitoCommonJpaConfiguration.java#L51,L76-L77` fixa `show_sql=true` e `format_sql=true`, e `src/main/resources/ehcache.xml#L41-L57` preserva regiões de template (`br.gov.go.sefaz.model.Country` e `Region`).
- **Impacto potencial:** sobreescrita implícita de bean no contexto Spring dos consumidores e impacto de verbosidade/desempenho em logs SQL caso não sobrescrito externamente.

### TF-019 — Coexistência de modelos JPA v1 e v2 sobre quatro tabelas Oracle
- **Classificação:** `fato-observado` | `impacto-potencial`
- **Evidência:** entre as `62` classes `@Entity` (`14` fora de `model.v2` e `48` em `model.v2`), quatro tabelas são mapeadas em duplicidade: `TAE_MINUTA_TERMO_APREENSAO`, `TAE_MOTIVO_LIBERACAO`, `TAE_UNIDADE_ADM_UTILIZADA` e `GEN_MUNICIPIO`.
- **Impacto potencial:** alterações de schema ou regras de persistência precisam considerar ambos os conjuntos de entidades (v1 e v2) e os consumidores que os referenciam.

### TF-020 — Validators vazios e typo em propriedade UCM
- **Classificação:** `fato-observado`
- **Evidência:** `EntidadeBusinessValidator.java#L1-L5` e `EntidadeInputValidator.java#L1-L5` (escaneados via `PACKAGE_VALIDATION`) são classes vazias; `fis-infotransito-common-domain/pom.xml#L211,L268,L325,L382` utiliza a chave `oracle-webcontent-secutity-group` (grafia `secutity`).
- **Impacto potencial:** não alterar a chave de propriedade sem verificar referências correspondentes em `ucm.properties` e `ucm.filter`.

---

## 5. Domínio GAL — `gal-service` (`FIS-INFOTRANSITO-SERVICE`)

Commit de referência: `cc2b151d7090c0e15c6b85997bb4bd687104ca49` (`master`, working tree `clean`, `2026-12-02`).

### TF-021 — `AppDatasourceHealthChecker` retorna `true` fixo sem testar o banco Oracle
- **Classificação:** `fato-observado` | `impacto-potencial`
- **Evidência:** `projects/gal/fis-infotransito-service/fis-infotransito-service-rest/src/main/java/br/gov/go/sefaz/rest/controller/health/checker/AppDatasourceHealthChecker.java#L16-L20` retorna `true` incondicionalmente com comentário `// TODO testa o datasoruce para verificar se o banco de dados está ativo`.
- **Impacto potencial:** o endpoint `/health` pode reportar saúde positiva do datasource mesmo quando o pool JNDI `jdbc/tae` ou o Oracle estiverem indisponíveis.

### TF-022 — Fallback genérico em `ErrorHandlerRestController` retorna HTTP 400 e exceções REST sem handler dedicado
- **Classificação:** `fato-observado` | `impacto-potencial`
- **Evidência:** `ErrorHandlerRestController.java#L80-L84` anota `@ExceptionHandler({Exception.class})` retornando `HttpStatus.BAD_REQUEST` (400) com `ex.getMessage()` diretamente; as exceções `NotFoundException`, `OperationException` e `UsuarioHistoricoException` (`br.gov.go.sefaz.rest.exception`) não possuem `@ExceptionHandler` dedicado, e `SefazController.java#L44-L88` captura `Exception` localmente retornando `500` com corpo `String` fora do envelope `MensagemRetorno`.
- **Impacto potencial:** falhas internas inesperadas são mascaradas como erro do cliente (`400`) e mensagens internas de exceção podem vazar na resposta HTTP.

### TF-023 — Uso de `HTTP GET` em endpoints mutáveis/destrutivos
- **Classificação:** `fato-observado` | `impacto-potencial`
- **Evidência:** `MinutaControllerV2.java#L107` (`GET /v2/minutas/excluir/{id}`), `TermoControllerV2.java#L72,L80` (`GET /v2/termos/cancelar/{idMinuta}`, `GET /v2/termos/substituir/{idMinuta}`) e `TermoLiberacaoController.java#L129,L136,L142` (`GET /v2/termos-liberacao/cancelar/{idTermo}`, `GET /v2/termos-liberacao/excluir/{idTermo}`, `GET /v2/termos-liberacao/delete/pessoa/{id}`).
- **Impacto potencial:** não conformidade com semântica HTTP (risco de reexecução por proxies/prefetching); **não alterar** verbos HTTP sem coordenação prévia com `gal-mobile`, que já consome essas rotas via `GET`.

### TF-024 — `TipoVeiculoPadraoSeedController` acessa repositórios JPA diretamente no controller com cálculo manual de ID
- **Classificação:** `fato-observado` | `impacto-potencial`
- **Evidência:** `TipoVeiculoPadraoSeedController.java#L32-L103` (`POST /v2/seed/tipos-veiculo-padrao`) injeta `TaeTipoVeiculoPadraoJpaRepository` e `TaeVeiculoApreensaoJpaRepository` diretamente na camada web com `@Transactional`, sem camada de serviço, calculando o próximo ID em memória via `max + 1` (sujeito a condição de corrida sob concorrência).
- **Impacto potencial:** violação da separação de camadas e risco de colisão de chave primária em chamadas concorrentes.

### TF-025 — Resquícios de arquétipo HR e `README.md` desatualizado
- **Classificação:** `fato-observado`
- **Evidência:** `web.xml#L7` mantém `<display-name>SEFAZ-GO Human Resource Service Sample Project</display-name>`, `RestControllerMapping.java#L11-L14` mantém constantes `V1_EMPLOYEE_*`/`V1_JOB_*`, `fis-infotransito-service-domain/src/test/resources/schema_hr/` mantém `mysql-hr.sql`, e `README.md#L11-L38` lista Thymeleaf, HTML, CSS, JS, Bootstrap e JQuery (não utilizados no código-fonte) e afirma "quatro projetos" listando cinco.
- **Impacto potencial:** desinformação para desenvolvedores e agentes que consultem `README.md` ou `web.xml` sem confrontar o código-fonte.

---

## 6. Domínio GAL — `gal-web` (`FIS-INFOTRANSITO-WEB`)

Commit de referência: `c13d0c3b167dd3ad826137bed6e666ec1fe89e95` (`master`, working tree `clean`, `2026-12-02`).

### TF-026 — Condições duplicadas na validação de datas de `RelatorioMercadoriaLiberadaController`
- **Classificação:** `possivel-defeito` *(não reproduzido em execução)* | `impacto-potencial`
- **Evidência:** `projects/gal/fis-infotransito-web/fis-infotransito-web-web/src/main/java/br/gov/go/sefaz/web/controller/RelatorioMercadoriaLiberadaController.java#L108,L113` avalia `getDataLiberacaoInicial() == null && getDataLiberacaoInicial() == null` no `if` e `getDataLiberacaoFinal() != null && getDataLiberacaoFinal() != null` no `else if`.
- **Impacto potencial:** quando apenas uma das datas é informada, a validação de obrigatoriedade pode falhar ou encaminhar `null` para `Util.intervaloMaiorQue30Dias` (possível `NullPointerException`).

### TF-027 — Inconsistências de roles em `@PreAuthorize` nos controllers de minutas e relatórios
- **Classificação:** `possivel-defeito` *(não reproduzido em execução)* | `impacto-potencial`
- **Evidência:** `MinutaController.java#L357` (`GET /monitoramento-apreensoes/minutas/consulta`) exige `ROLE_CADASTROPARAMETROS_UNIDADEMEDIDA_CADASTRAR`; `RelatorioMercadoriaApreendidaController.java#L97` e `RelatorioMercadoriaLiberadaController.java#L99` (`POST`) exigem `ROLE_CADASTROPARAMETROS_MOTIVOSAPREENSAO_CONSULTAR`, e `RelatorioMercadoriaLiberadaController.java#L84` (`GET`) exige `ROLE_MONITORAMENTOAPREENSOES_RELATORIOMERCADORIAAPREENDIDA_CONSULTAR`.
- **Impacto potencial:** auditores com permissão apenas de consulta de minutas ou relatórios podem receber `403 Forbidden`, ou perfis de cadastro de parâmetros podem obter acesso indevido a ações de consulta/extração.

### TF-028 — Ausência de testes automatizados Java versus estágio `Quality Assurance` no `Jenkinsfile`
- **Classificação:** `fato-observado` | `impacto-potencial`
- **Evidência:** nenhum arquivo `.java` encontrado em `src/test/java` nos três submódulos (`domain`, `web`, `ear`) e nenhuma dependência de JUnit/Mockito declarada nos `pom.xml`, enquanto `Jenkinsfile#L70` invoca `mvn clean test -P ${profile}`.
- **Impacto potencial:** alterações em controllers, regras de relatório ou integrações com `gal-common` não possuem rede de segurança automatizada em Java.

### TF-029 — Registro duplicado em `HealthCheck` e uso de `@GetMapping` em operações mutáveis
- **Classificação:** `fato-observado` | `impacto-potencial`
- **Evidência:** `HealthCheck.java#L24-L25` registra `applicationHealthChecker` e `new FisInfotransitoWebApplicationHealthChecker()` em duplicidade (ambos retornando `true` fixo). Adicionalmente, os 8 controllers em `/cadastro-parametros/*` utilizam `@GetMapping` para `/save`, `/update`, `/acao`, `/excluir/{id}`, `/deletar/{id}`, `/situacao/{id}/{isAtivo}`, `/{id}/ativar` e `/{id}/inativar`.
- **Impacto potencial:** healthcheck não verifica dependências reais (ex.: Oracle `jdbc/tae`) e operações de escrita via `GET` violam semântica HTTP/proteção CSRF padrão.

### TF-030 — Resquícios de arquétipo HR e templates HTML fora do prefixo do Thymeleaf
- **Classificação:** `fato-observado`
- **Evidência:** `fis-infotransito-web-domain/src/test/resources/schema_hr/mysql-hr.sql`, constantes `COUNTRY_*` em `ControllerMapping.java#L24-L31`, rotas `/countries`/`/regions` comentadas em `FisInfotransitoWebJwtSecurityConfiguration.java#L38-L41` e `4` templates HTML em `fis-infotransito-web-web/src/main/resources/br/gov/go/sefaz/fis-infotransito-web/apreensao-mercadorias*/` fora do prefixo `classpath:/views/` configurado em `FisInfotransitoWebMvcConfiguration.java#L81`.
- **Impacto potencial:** risco de edição em cópias inativas de templates em vez das views efetivas em `classpath:/views/cadastro-parametros/motivos-apreensao/`.

---

## 7. Domínio GAL — `gal-batch` (`FIS-INFOTRANSITO-BATCH`)

Commit de referência: `998eeafd036104da4e9a8cdab4946d9c86684534` (`master`, working tree `clean`, `2026-12-02`).

### TF-031 — Possível argumento incorreto em `AtualizarTabelasTaeServiceImpl.atualizarEstabelecimento`
- **Classificação:** `possivel-defeito` *(não reproduzido em execução)* | `impacto-potencial`
- **Evidência:** `projects/gal/fis-infotransito-batch/fis-infotransito-batch-domain/src/main/java/br/gov/go/sefaz/service/impl/AtualizarTabelasTaeServiceImpl.java#L436-L439` atribui `estabelecimento.setIdPessoa(idPessoa)` e imediatamente chama `taeEstabelecimentoApreensaoJdbcRepository.updateIdPessoa(usuarioHistorico, idPessoa, estabelecimento.getIdPessoa())`, passando o próprio `idPessoa` como 3º parâmetro em vez do identificador do registro de estabelecimento.
- **Impacto potencial:** a atualização JDBC de `TAE_ESTABELECIMENTO_APREENSAO` pode não localizar o registro alvo ou atualizar registro incorreto quando processado o tipo `TAE_ESTABELECIMENTO`.

### TF-032 — Health checkers sem fechamento de conexão JDBC e `SbtDatasourceHealthChecker` sem `@Qualifier`
- **Classificação:** `fato-observado` | `impacto-potencial`
- **Evidência:** `AppDatasourceHealthChecker.java#L27` e `SbtDatasourceHealthChecker.java#L14-L27` chamam `dataSource.getConnection().isValid(1)` sem fechar a `Connection` (`try-with-resources`), e `SbtDatasourceHealthChecker` injeta `@Autowired private DataSource dataSource` sem `@Qualifier("javaeeBatchDataSource")`.
- **Impacto potencial:** risco de vazamento de conexões no pool WebLogic sob monitoramento frequente de `/health`, além de `datasource-sbt` poder validar o datasource `jdbc/tae` em vez de `jdbc/tae_bach`.

### TF-033 — Código morto, ausência de `@Transactional` e formato de hora 12h no fluxo de pessoas não encontradas
- **Classificação:** `fato-observado` | `impacto-potencial`
- **Evidência:** `ProcessarPessoasNaoEncontradasJob.java#L72-L90` contém bloco `try/catch` legado inalcançável após o loop `for` cujos ramos sempre retornam; os serviços `AtualizarTabelasPosCadastroImpl`, `PessoaNaoEncontradaServiceImpl`, `AtualizarTabelasTaeServiceImpl`, `AtualizarTabelasTldServiceImpl` e `AtualizarDocumentosImpl` não declaram `@Transactional` (enquanto `FisInfotransitoBatchDomainJobsDatabaseConfiguration.java#L14` define `enableDefaultTransactions = false`); e `PessoaNaoEncontradaServiceImpl.java#L111` utiliza `SimpleDateFormat("dd/MM/yyyy hh:mm:ss")` (formato 12h sem AM/PM).
- **Impacto potencial:** ausência de atomicidade entre atualização de tabelas TAE/TLD e remoção da pendência em `TAE_PESSOA_NAO_ENCONTRADA`, além de formatação ambígua de hora no cadastro PJ.

### TF-034 — `RepositoryConfig` não registrada no bootstrap e `TASK_SCHEDULER_POOL_SIZE = 1`
- **Classificação:** `fato-observado` | `impacto-potencial`
- **Evidência:** `br.gov.go.sefaz.config.RepositoryConfig` (`RepositoryConfig.java#L12-L15`) não consta em `FisInfotransitoBatchDomainInitializer.getRootConfigClasses()` nem nos `@ComponentScan` ativos (`br.gov.go.sefaz.job`, `br.gov.go.sefaz.schedule`, `br.gov.go.sefaz.rest.*`). Adicionalmente, `FisInfotransitoBatchDomainConfigurationParameters.java#L8` fixa `TASK_SCHEDULER_POOL_SIZE = 1`.
- **Impacto potencial:** manutenção ilusória em `RepositoryConfig` sem efeito em runtime e serialização de todos os disparos agendados no `TaskScheduler` em uma única thread.

### TF-035 — `README.md` desatualizado, resquícios de arquétipo HR e baixa cobertura de testes automatizados
- **Classificação:** `fato-observado` | `impacto-potencial`
- **Evidência:** `README.md#L4-L21,L49` menciona Spring Integration (`0` imports `org.springframework.integration.*` em `77` arquivos Java), modelo Oracle HR, "quatro projetos" (listando cinco) e Jaspersoft Studio `6.11.0`; `src/test/resources/` preserva `schema_hr/mysql-hr.sql` e `schema_sbt/mysql-sbt*.sql`; `web.xml#L7` preserva `"Sample Project"`; e a suíte de testes cobre apenas `2` arquivos (`9` `@Test` em `domain`, `0` em `rest`, `0` para os Spring Batch jobs `credenciamento` e `conexaobanco`).
- **Impacto potencial:** desinformação documental e ausência de rede de segurança automatizada para os jobs Spring Batch e API REST `/v1/job/*`.

---

## 8. Domínio FIS — `fis-batch` (`FIS-BATCH`)

Commit de referência: `9798afa0af329e3861b51cb2f91ed8b87b2fc666` (`master`, working tree `clean`, `2026-12-02`).  
*(Nota: a divergência de versão Maven `fis:2.4.9` vs `2.4.12` já registrada em `TF-001` e `TF-015` foi reconfirmada diretamente em `projects/fis/fis-batch/pom.xml#L29` e `fis-batch-domain/pom.xml#L19-L23`.)*

### TF-036 — Infraestrutura Spring Batch ocupada apenas por jobs HR enquanto negócio roda em 19 `@Scheduled`
- **Classificação:** `fato-observado` | `impacto-potencial`
- **Evidência:** `fis-batch-rest-jobs.properties#L1` fixa `fis-batch.schedule.enabled=false` (com todas as linhas de agendamento comentadas), os únicos dois `Job`s Spring Batch (`EmployeeSalaryIncreaseSingleThreadJobConfiguration` e `EmployeeSalaryIncreaseMultiThreadJobConfiguration`) pertencem ao exemplo Oracle HR, e `AtualizaDadosDetranItemProcessor` (`ItemProcessor`) não possui referências em nenhum `Job`/`Step`. Os 19 processamentos reais executam em `br.gov.go.sefaz.fis.batch.schedule.*` via `@Scheduled` + `ExecutorService` fora do `JobRepository`. Adicionalmente, `sefazgo-javaee-service-rest-client:1.17.1` apresenta `0` imports estáticos em `92` arquivos `.java` de `src/main/java` (sem comprovar desnecessidade em runtime).
- **Impacto potencial:** endpoints `/v1/job/*` e metadados SBT (`jdbc/fisbatch`) não controlam nem auditam os 19 jobs reais de negócio do FIS.

### TF-037 — `FisBatchDataSourceHealthChecker` sem fechamento de `Connection` / sem `@Qualifier` e `/health` parcial
- **Classificação:** `fato-observado` | `impacto-potencial`
- **Evidência:** `FisBatchDataSourceHealthChecker.java#L16-L27` injeta `@Autowired private DataSource dataSource` sem `@Qualifier` (havendo `appDataSource` e `javaeeBatchDataSource`) e utiliza `try (PreparedStatement ps = dataSource.getConnection().prepareStatement("SELECT 1 FROM DUAL"))`, fechando apenas o `PreparedStatement` e não a `Connection`. Adicionalmente, `HealthCheck.java#L38-L41` sobrescreve `check()` para consultar apenas `FisBatchApplicationHealthChecker` (`true` fixo).
- **Impacto potencial:** vazamento potencial de conexões JDBC caso o checker `datasource` seja invocado diretamente, além de `/health` padrão não detectar indisponibilidade dos bancos Oracle.

### TF-038 — Bootstrap seletivo de `fis-domain`, IP hardcoded em `DefaultJob` e `B1` sem guarda de servidor/status
- **Classificação:** `fato-observado` | `impacto-potencial`
- **Evidência:** `AppDomainJobsInitializer.java#L19-L25` carrega `DomainServiceConfiguration` e `SolrConfiguration` em vez de `DomainInitializer` (dependendo implicitamente do `@ComponentScan` amplo registrado em `TF-012`); `DefaultJob.java#L22-L27` mantém o IP de desenvolvimento `10.7.35.147` hardcoded para bypass de `validarServidorBatch()`; e `B1AtualizaInformacaoBuscaAlertaJobSchedule.java#L32-L45` / `B1Task.java#L28-L45` não invocam `validarServidorBatch()` nem `validaBatchAtivo(JOB_NAME)`.
- **Impacto potencial:** acoplamento implícito no bootstrap de `fis-domain` e possível execução de `B1` em nós não autorizados ou com status desativado no Solr.

### TF-039 — Ausência total de testes automatizados Java versus estágio `Quality Assurance` no `Jenkinsfile`
- **Classificação:** `fato-observado` | `impacto-potencial`
- **Evidência:** `0` arquivos `.java` encontrados em `src/test` nos três submódulos (`fis-batch-domain`, `fis-batch-rest`, `fis-batch-ear`) e nenhuma dependência JUnit/Mockito declarada nos `pom.xml`, enquanto `Jenkinsfile#L69` executa `mvn clean test -P ${profile}`.
- **Impacto potencial:** ausência de rede de segurança automatizada para alterações nos 19 agendamentos e integrações com `fis-domain`.

### TF-040 — Resquícios de arquétipo HR/Web e arquivo fora do layout padrão Maven
- **Classificação:** `fato-observado`
- **Evidência:** presença de `fis-batch-rest/src/main/java/resources/application.properties` (dentro de `src/main/java`), `fis-batch-rest/src/main/webapp/index.xhtml`, `fis-batch-domain/src/test/resources/schema_hr/mysql-hr.sql`, `schema_sbt/mysql-sbt*.sql`, `web.xml#L7` (`"Sample Project"`) e loggers `org.thymeleaf`/`org.dozer` em `log4j2.xml#L108-L122`.
- **Impacto potencial:** confusão sobre arquivos ativos de configuração e tecnologia efetivamente utilizada na aplicação.

---

## 9. Domínio FIS — `eon` (`EON` — Economia Online)

Commit de referência: `4ab4c87a806c215ed1575ec199da73d444dcf95f` (`master`, working tree `clean`, `2026-12-02`).

### TF-041 — Documentação local `docs/projeto.md` e `Readme.MD` desatualizadas (`stale`)
- **Classificação:** `fato-observado`
- **Evidência:** `projects/fis/eon/docs/projeto.md#L8,L12,L27,L58` registra versão `2.10.36+369`, ausência da pasta `test/` e `.agents/projeto.json` como `gradle check`, enquanto no commit atual `pubspec.yaml#L18` registra `2.10.37+370`, existe `test/updated_app/funcionalidade/area_restrita/fis/consulta_placa_repository_test.dart` (`12` `test()`) e `.agents/projeto.json#L2-L3` está configurado para `flutter` (`flutter analyze && flutter test`). Adicionalmente, `Readme.MD#L11-L13,L33-L34` cita `Firebase`, `Bloc` e Flutter `3.22.2`/Dart `3.4.3`, divergindo de `pubspec.yaml` (`sdk: '>=2.12.0 <3.0.0'`, sem `firebase_*` ou `flutter_bloc`).
- **Impacto potencial:** desinformação para desenvolvedores e agentes que não confrontem a documentação local com o código-fonte.

### TF-042 — Ausência de `analysis_options.yaml`, trava de SDK/lockfile e CI/CD, e plugin Google Services sem Firebase no `pubspec.yaml`
- **Classificação:** `fato-observado` | `impacto-potencial`
- **Evidência:** `pubspec.yaml#L86` declara `flutter_lints: ^2.0.3`, porém não há `analysis_options.yaml` na raiz; `.fvm`, `.fvmrc`, `.metadata`, `pubspec.lock` e `.gitlab-ci.yml` não existem/não são versionados; `android/app/build.gradle#L5` aplica `com.google.gms.google-services` sem pacotes Firebase em `pubspec.yaml`.
- **Impacto potencial:** variações de build/SDK entre estações de trabalho e ausência de análise estática padronizada em pipeline.

### TF-043 — Pacotes sem uso estático observado (`no-usage-observed`) e código legado inativo
- **Classificação:** `fato-observado` | `pendente-investigacao`
- **Evidência:** varredura em `509` arquivos `.dart` de `lib/` retornou `0` imports para `back_button_interceptor: ^6.0.2`, `flutter_widget_from_html_core: ^0.14.11` e `fwfh_webview: ^0.14.8`. Adicionalmente, coexistem `34` arquivos legados em `lib/app/core/` e `3` entrypoints `main_{development,homolog,production}.dart` totalmente comentados.
- **Ressalva técnica:** ausência de imports estáticos não comprova desnecessidade em runtime/plugins.

### TF-044 — Ambiente fixo em código, coexistência `dio`/`http`, `catch` vazios e extensão duplicada
- **Classificação:** `fato-observado` | `impacto-potencial`
- **Evidência:** `ambiente_aplicacao.dart#L4` fixa `TipoAmbiente.PRODUCAO` sem `productFlavors` em `android/app/build.gradle`; coexistem `package:http` (`27` arquivos) e `dio` (`2` arquivos); `http_client_login.dart#L74-L97` contém blocos `catch` vazios; e `lib/updated_app/infraestrutura/erros/paginas_de_erro/pagina_em_construcao_page.dart.dart` possui extensão `.dart` duplicada.
- **Impacto potencial:** risco de publicação com ambiente incorreto por edição manual e tratamento inconsistente de falhas HTTP.

### TF-045 — Cobertura de testes automatizados restrita a um único arquivo
- **Classificação:** `fato-observado` | `pendente-investigacao`
- **Evidência:** apenas `1` arquivo de teste encontrado em `test/` (`consulta_placa_repository_test.dart`, `12` casos `test()`, não executados nesta descoberta) frente a `509` arquivos Dart em `lib/`.
- **Impacto potencial:** baixa rede de segurança automatizada para alterações nos fluxos públicos e na integração com `fis-service` (`36` endpoints).
