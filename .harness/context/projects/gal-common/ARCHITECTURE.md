# FIS-INFOTRANSITO-COMMON (`gal-common`) — Arquitetura

> **Estado da descoberta:** `completed` | **Revisão humana:** `pending`  
> **Projeto ID (`workspace.yaml`):** `gal-common`  
> **Última inspeção:** `2026-12-02` | **Commit:** `c90bb7d5d40b918dcd2a5ca0094ea18472394bb3` (`master`, working tree `clean`)

## 1. Visão geral arquitetural

- **Estilo arquitetural (`confirmed`):** biblioteca corporativa de domínio multi-camadas baseada em Spring Java Config, sem camada web ou REST exposta diretamente.
- **Tipo de empacotamento / distribuição (`confirmed`):** POM pai (`packaging: pom`) com submódulo único `fis-infotransito-common-domain` empacotado em `jar` (`br.gov.go.sefaz:fis-infotransito-common-domain:1.9.1`), publicado no Nexus corporativo e consumido em compilação por `gal-service`, `gal-web` e `gal-batch`. *(Nota: `Readme.MD#L26` cita `EAR`, informação desatualizada frente a `pom.xml` e `.gitlab-ci.yml`.)*

## 2. Estrutura de módulos / diretórios

| Módulo / Diretório | Tipo / Empacotamento | Responsabilidade | Status | Evidência (`path#locator`) |
|---|---|---|---|---|
| `fis-infotransito-common` | `parent` (`pom`) | Define versão `1.9.1`, Java `1.8`, propriedades de versões corporativas, `dependencyManagement` (Log4j `2.24.3`), repositórios Nexus e lista de submódulos. | `confirmed` | `projects/gal/fis-infotransito-common/pom.xml#L4-L68` |
| `fis-infotransito-common-domain` | `library` (`jar`) | Implementação integral do domínio GAL (`894` arquivos `.java` em `src/main/java`, `22` em `src/test/java`, recursos `.properties`, `ehcache.xml` e 3 templates HTML de e-mail). | `confirmed` | `projects/gal/fis-infotransito-common/fis-infotransito-common-domain/pom.xml#L1-L488` |

## 3. Camadas e componentes principais

- **Bootstrap / Configuração (`br.gov.go.sefaz.config` e `config.init` — `9` arquivos):**
  - `FisInfotransitoCommonInitializer#getRootConfigClasses()` é o ponto de entrada consumido pelos `*DomainInitializer` de `gal-service`, `gal-web` e `gal-batch`.
  - Registra `RestClientServiceInitializer`, `FisInfotransitoCommonJpaConfiguration`, `FisInfotransitoCommonJdbcConfiguration`, `FisInfotransitoCommonServiceConfiguration`, `FisInfotransitoCommonPropertiesSupport`, `FisInfotransitoCommonFtpConfiguration`, `OracleWebcontentManagerConfiguration`, `MailSenderConfiguration`, `ThymeleafEmailConfig` e `CorporativoDomainInitializer`.
- **Modelo de Domínio (`br.gov.go.sefaz.model` — v1 e v2):**
  - **Entidades JPA (`62` `@Entity` em `58` tabelas únicas):** `14` entidades no modelo legado (`model/*`) e `48` em `model.v2.entities.{tae,gen,srh,cce,ccn}`. Quatro tabelas (`TAE_MINUTA_TERMO_APREENSAO`, `TAE_MOTIVO_LIBERACAO`, `TAE_UNIDADE_ADM_UTILIZADA`, `GEN_MUNICIPIO`) possuem mapeamento duplo (v1 e v2).
  - **DTOs, Beans, Enums, Converters e Mappers:** DTOs em `model.dto`, `model.v2.dtos.*`, `model.termo_credenciamento.dtos`, `model.cce`, `model.crede`, `model.dte`, `model.ucm_dto` e `model.wso2.{nfe,ctemodels,mdfmodels}`; mappers manuais em `model.mapper`, `model.v2.mappers.*`, `model.termo_credenciamento.mappers` e `service.impl.mapper`.
- **Persistência (`br.gov.go.sefaz.repository`):**
  - **JPA (`repository.jpa` — `67` arquivos + `7` em `helper`):** `62` interfaces `JpaRepository` e `3` `PagingAndSortingRepository`, escaneadas com `enableDefaultTransactions = false`, `JpaTransactionManager`, `HistoryJpaAspect` e EhCache L2 + query cache (`/ehcache.xml`) + caches Spring `produtosNcm` e `municipios` (TTL 7 dias).
  - **JDBC (`repository.jdbc` — `33` interfaces, `31` impls, `11` mappers, `23` models):** consultas e operações via `JdbcTemplate` (`34` arquivos) e `NamedParameterJdbcTemplate` (`3` arquivos) + `HistoryJdbcAspect`.
  - **DataSource:** JNDI `jdbc/tae` (Oracle, `Oracle12cDialect`, `WeblogicTransactionManagerLookup`), declarado tanto em `FisInfotransitoCommonJpaConfiguration#L41` quanto em `FisInfotransitoCommonJdbcConfiguration#L27`.
- **Negócio e Integrações (`br.gov.go.sefaz.service`, `dte`, `ftp`):**
  - `60` classes `@Service` (`53` interfaces em `service/`, `54` impls em `service/impl/` e subpacotes especializados `cad`, `cce`, `crede`, `dte`, `email`).
  - `16` classes anotadas com `@Transactional`; `5` classes anotadas com `@HystrixCommand` (`HystrixCommandAspect` habilitado via `@EnableAspectJAutoProxy(proxyTargetClass = true)`).
  - Relatórios em `JasperService` e `RelatorioMinutasService`; envio de e-mails HTML via `MailServiceImpl` + `ThymeleafEmailTemplateRenderer` (`classpath:/email-templates/`); estratégia DTE via `ComunicadoDteStrategy` / `ComunicadoDteStrategyResolver` e processadores em `br.gov.go.sefaz.dte`.
- **Validação, Suporte e Exceções (`validation`, `support`, `util`, `exception`):**
  - `EntidadeBusinessValidator` e `EntidadeInputValidator` são classes vazias (`0` imports `javax.validation.*` observados).
  - `FisInfotransitoCommonPropertiesSupport` carrega 8 arquivos `.properties` do classpath (`@PropertySources`).
  - `15` classes de exceção customizadas em `br.gov.go.sefaz.exception`.
- **Gerenciamento de estado / navegação (mobile):** N/A.

## 4. Fluxos principais observados

1. **Bootstrap pelos consumidores (`confirmed`):** `FisInfotransito{Service,Web,Batch}DomainInitializer` invoca `FisInfotransitoCommonInitializer.getRootConfigClasses()`, registrando todo o contexto compartilhado de JPA, JDBC, serviços, cache, e-mail, UCM, FTP e clientes REST.
2. **Persistência e histórico (`confirmed`):** serviços anotados com `@Transactional` acessam repositórios JPA/JDBC sobre `jdbc/tae`, com interceptação de histórico pelos aspectos `HistoryJpaAspect` e `HistoryJdbcAspect`.
3. **Integrações externas síncronas (`confirmed`):** serviços de domínio invocam clientes HTTP (`RestTemplate` configurados em `FisInfotransitoCommonServiceConfiguration` e `RestTemplateBuilder`) para Portal SEFAZ, WSO2 (NFe/CTe/MDFe/DANFE), CAD, CCE e CRED-E, com fallback Hystrix nos clientes CCE, WSO2 (CTe/MDFe/DANFE) e CRED-E.
4. **Gestão de arquivos e notificações (`confirmed`):** `PersistenciaDeArquivosServiceImpl` integra Oracle UCM (`UcmDocumentRepository`) e FTP (`FtpClient`); `IntegracaoDteServiceImpl` + estratégias DTE geram comunicados/anexos persistidos em tabelas `DTE_*`/`TAE_COMUNICADO_ELETRONICO_DTE`; `EnvioTermoApreeensaoEmailService` renderiza templates Thymeleaf e envia via `JavaMailSender`.

## 5. Decisões e padrões técnicos observados

- **Transações explícitas em serviços:** `enableDefaultTransactions = false` em `@EnableJpaRepositories`, delegando demarcação transacional para `@Transactional` na camada de serviço.
- **Múltiplos `RestTemplate` especializados:** beans dedicados (`restTemplate`, `cceRestTemplate`, `documentoFiscalRestTemplate`, `credeRestTemplate`) com timeouts, pools e `ObjectMapper` específicos (ex.: `UPPER_CAMEL_CASE` no CRED-E e Portal SEFAZ; `LOWER_CAMEL_CASE` no default).
- **Observações técnicas registradas:** `hibernate.show_sql=true` e `hibernate.format_sql=true` fixados em `FisInfotransitoCommonJpaConfiguration`; `ehcache.xml` contém regiões de template (`Country`, `Region`); `DataSource` `jdbc/tae` declarado em duas classes `@Configuration`.

## 6. Lacunas e itens pendentes

- Versões transitivas exatas de Spring, Hibernate, Spring Data JPA e EhCache (`unknown` — dependem do POM de `sefazgo-javaee-domain:1.17.1` no Nexus).
- Comportamento em runtime dos beans duplicados `dataSource()` e das 4 tabelas mapeadas por duas entidades `@Entity` (`pending-verification`).
- Regras de negócio completas de cada serviço e fluxo de tabelas `TAE_*` / `DTE_*` (`pending-verification` — fora do escopo da descoberta estrutural inicial).
