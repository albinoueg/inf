# FIS — Convenções de Código

> **Estado da descoberta:** `completed` | **Revisão humana:** `pending`  
> **Projeto ID (`workspace.yaml`):** `fis`  
> **Última inspeção:** `2026-12-02` | **Commit:** `eceec1be7dc328b307ec3118a1fd10572fdc0162` | **Working tree:** `clean`

## 1. Estrutura de pacotes / pastas

- **Pacote raiz / namespace:** `br.gov.go.sefaz.fis` (`confirmed`).
  - `fis-domain`: `br.gov.go.sefaz.fis.{config,converter,enums,exception,formatter,ftp,metricas,model,one,oraclerepository.jdbc,repository,restclient,service,solrservice,support,utils,validation,xsd}`.
  - `fis-security`: `br.gov.go.sefaz.fis.security.x509`.
  - `fis-web`: `br.gov.go.sefaz.fis.web.{config,config.init,constants,controller,controller.controlleradvice,controller.handler,controller.health,controller.infotransito,dto,editor,form,health,rest.client,util,validation}`.
- **Organização observada:** por camada técnica dentro de cada submódulo, com subpacote funcional `controller.infotransito` em `fis-web` (`confirmed`).

## 2. Nomenclatura

- **Classes de configuração:** `*Configuration` (`FisDomainJdbcConfiguration`, `FisWebMvcConfiguration`, `SolrKerberosConfiguration`) e constantes em `DomainConfigurationParameters` / `WebConfigurationParameters` (`confirmed`).
- **Controllers:** `*Controller` (`AlertasController`, `InfoTransitoController`) e `HealthCheck` (`confirmed`).
- **Services:** interfaces `*Service` + implementações em `service/` (`95` `@Service`) e serviços Solr `*SolrService` estendendo `AbstractSolrService<T>` (`14` classes em `solrservice/`) (`confirmed`).
- **Persistência:**
  - Oracle JDBC: interfaces DAO na raiz de `oraclerepository/jdbc/`, implementações em `impl/`, `RowMapper` em `mapper/`, modelos em `model/` e DTOs em `dto/` (`confirmed`).
  - Solr: interfaces `*Repository` estendendo `SolrCrudRepository` em `repository/` e documentos anotados com `@SolrDocument` em `model/` (`confirmed`).
- **Views Thymeleaf:** `fis-web/src/main/resources/views/<funcionalidade>/*.html` com fragmentos em `fragments/`, `modal/` e `pagination/` (`confirmed`).

## 3. Padrões de implementação

- **Tratamento de exceções e erros:**
  - Camada web centralizada em `ControllerAdviceHandler` (`@ControllerAdvice` tratando `AccessDeniedException`, `HttpRequestMethodNotSupportedException` e `Throwable` retornando `ModelAndView`) + páginas de erro em `web.xml` (`403`, `404`, `405`, `500`).
  - Exceções de domínio em `br.gov.go.sefaz.fis.exception` (`17` classes).
- **Logging e auditoria:**
  - `org.apache.logging.log4j.LogManager` / `Logger` (Log4j2 `2.24.3`) configurado via `fis-web/src/main/resources/log4j2.xml` (com placeholders filtrados para Graylog/Kibana).
  - Auditoria/histórico via `HistoryJdbcAspect` (`FisDomainJdbcConfiguration`) e `HistoryJpaAspect` (`FisDomainJpaConfiguration`) de `sefazgo-javaee-domain-historico:1.17.1`.
- **Validação e serialização:**
  - Validadores dedicados em `fis-domain/.../validation` (`12` arquivos) e `fis-web/.../validation` (`6` arquivos).
  - Serialização JSON majoritariamente via Jackson (`275` arquivos em `fis-domain`), com usos pontuais de Gson (`4`) e `org.json` (`5`).
  - Lombok `1.18.16` utilizado pontualmente (`7` arquivos em `fis-domain`).
- **Injeção de dependências e propriedades:**
  - Spring DI com `@Autowired` (em campos) e injeção por construtor em configurações mais recentes (`JaasConfiguration`).
  - Propriedades centralizadas em `PropertiesSupport` (`@PropertySources` agregando `fis.properties`, `solr-config.properties`, `kafka-config.properties`, `detran-config.properties`, `amazon-s3-config.properties`, `kerberos-config.properties`, `one-socket-factory.properties`, `clientkeyregistropassagem.properties`, `fis-client.properties` e `sefazgo-security.properties`).

## 4. Estilo e formatação

- **Ferramentas de lint / análise estática configuradas:** integração com **SonarQube 7.8 Community** (`SonarJava 5.14.0.18788`, `Scanner Maven 3.3.0.603`) via GitLab CI documentada em `projects/fis/fis/README.md#SONAR-ONBOARDING` (`confirmed`). Nenhum arquivo `checkstyle.xml`, `pmd.xml` ou `.editorconfig` observado na raiz.

## 5. Evidências e pendências

- Evidências principais: `projects/fis/fis/fis-web/src/main/java/br/gov/go/sefaz/fis/web/controller/handler/ControllerAdviceHandler.java`, `FisWebMvcConfiguration.java`, `PropertiesSupport.java`, `AbstractSolrService.java`, `projects/fis/fis/README.md`.
- Pendências: convenções específicas de `fis:2.4.9` (consumido por `fis-batch`) não foram comparadas diretamente com o HEAD `2.4.12`.
