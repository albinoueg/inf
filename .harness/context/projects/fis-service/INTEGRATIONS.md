# FIS-SERVICE — Integrações

> **Estado da descoberta:** `completed` | **Revisão humana:** `pending` | **Validação formal:** `passed`  
> **Projeto ID (`workspace.yaml`):** `fis-service`  
> **Última inspeção:** `2026-12-02` | **Commit:** `6d76a4f542531022351404a4f492c5660c9400ea` | **Working tree:** `clean`

> **Aviso de segurança:** Nenhuma credencial, senha, token, chave privada ou valor sensível é registrado neste documento.  
> **Regra de evidência:** Não inferir que `fis-service` acessa diretamente bancos de dados ou serviços externos apenas porque `fis-domain` os encapsula.

## 1. Dependências de compilação

| Artefato / Projeto | Tipo | Uso (`usage`) | Escopo de busca (`search_scope`) | Status | Evidência (`path#locator`) |
|---|---|---|---|---|---|
| `br.gov.go.sefaz:fis:2.4.12` | `bom` | `managed-only` | `pom.xml#dependencyManagement` | `confirmed` | `projects/fis/fis-service/pom.xml#dependencyManagement` |
| `br.gov.go.sefaz:fis-domain:2.4.12` | `build` | `consumed` | `fis-service-rest/pom.xml` + imports `br.gov.go.sefaz.fis.*` | `confirmed` | `projects/fis/fis-service/fis-service-rest/pom.xml#dependencies` |
| `br.gov.go.sefaz:fis-service-resources:2.4.8` | `build` (intra-projeto) | `consumed` | `fis-service-rest/pom.xml` + provimento transitivo de Jackson `2.7.5` | `confirmed` | `projects/fis/fis-service/fis-service-rest/pom.xml#dependencies` |
| `br.gov.go.sefaz:sefazgo-javaee-security-jwt-rest:1.17.1` | `library` | `consumed` | `fis-service-rest/pom.xml` + `RestServiceJwtSecurityConfiguration.java` | `confirmed` | `projects/fis/fis-service/fis-service-rest/pom.xml#dependencies` |
| `net.sf.dozer:dozer:5.5.1` e `spring-boot-devtools:2.4.3` | `library` | `no-usage-observed` | Busca estática em `fis-service-rest/src/main/java/**/*.java` (`0` ocorrências) | `confirmed` | `projects/fis/fis-service/fis-service-resources/pom.xml#dependencies` |

## 2. Integrações diretas

### 2.1 APIs e serviços expostos diretamente (`/fis-service`)

| Contexto / Base Path | Protocolo | Autenticação | Status | Evidência (`path#locator`) |
|---|---|---|---|---|
| `/fis-service/v1/{alerta,blacklist,georreferenciamento,fiscal,dfe,motivo,detran,registroPassagem,placa,nfe,cte,mdfe,beneficiario,mobile/log,mobile/notificacaoFiscalizacao}` | HTTP/REST (JSON) | JWT stateless RSA (PortalSEFAZ) + `@PreAuthorize` | `confirmed` | `RestControllerMapping.java`; `RestServiceJwtSecurityConfiguration.java` |
| `/fis-service/v2/{dfe,registroPassagem,mobile,mobile/notificacaoFiscalizacao}` | HTTP/REST (JSON) | JWT stateless (exceto `/v2/registroPassagem/**` isento em `WebSecurity.ignoring()`) | `confirmed` | `RestControllerMapping.java`; `RestServiceJwtSecurityConfiguration.java#configure(WebSecurity)` |
| `/fis-service/v3/mobile/notificacaoFiscalizacao` | HTTP/REST (JSON) | JWT stateless | `confirmed` | `RestControllerMapping.java#V3_NOTIFICACAO_QUERIES_PATH_ROOT` |
| `/fis-service/health/**`, `/swagger-ui.html`, `/v2/api-docs`, `/v1/auth/**`, `/v1/authentication/usuario/**`, `/v1/pvt/consultar-placa/**`, `/open/**`, `/error/**` | HTTP/REST | Público / Isento em `WebSecurity.ignoring()` | `confirmed` | `RestServiceJwtSecurityConfiguration.java#configure(WebSecurity)` |

### 2.2 Serviços consumidos diretamente

| Destino | Escopo | Protocolo / Mecanismo | Autenticação | Status | Evidência (`path#locator`) |
|---|---|---|---|---|---|
| PortalSEFAZ (validação JWT) | Corporativo (SEFAZ-GO) | Validação local de assinatura JWT via chave pública RSA (`portalsefaz-public-key-*.der`) | Chave pública RSA + `sigla=INF`, `modulo=Servicos` | `confirmed` | `RestServiceJwtSecurityConfiguration.java#servicePublicKey`; `sefazgo-security-jwt.properties` |

## 3. Integrações delegadas a bibliotecas internas

Estas integrações **não são configuradas nem invocadas diretamente** no código de `fis-service`; são encapsuladas em `br.gov.go.sefaz:fis-domain:2.4.12` (reconciliadas com `.harness/context/projects/fis/INTEGRATIONS.md`, commit `eceec1be7`):

| Biblioteca interna | Recurso / Serviço delegado | Evidência indireta em `fis-service` e confirmação em `fis:2.4.12` | Status |
|---|---|---|---|
| `fis-domain:2.4.12` | Persistência Oracle (`jdbc/fis` + `jdbc/javaee_*`) | `DomainInitializer`, `OpenEntityManagerInViewSupport` em `fis-service`; confirmado em `fis` via `FisDomainJdbcConfiguration` (Spring `JdbcTemplate`, 89 arquivos, `0` `@Entity`). | `confirmed` |
| `fis-domain:2.4.12` | Serviços externos / WSO2, ONE/SOAP, Kafka, FTP, S3/OBS, Telegram (com Netflix Hystrix) | `ErrorHandlerRestController.handleHystrixRuntimeException` e DTO `br.gov.go.sefaz.fis.model.wso2.apifisdoc.*`; confirmado em `fis/INTEGRATIONS.md`. | `confirmed` |
| `fis-domain:2.4.12` | Apache Solr (`SolrJ 8.11.1` / `Spring Data Solr 2.1.8.RELEASE`) | `ErrorHandlerRestController.handleSolrException` (`SolrServerException`) e `EnumPeriodoEmDias.getDescricaoSolr()`; confirmado em `fis` (18 `@SolrDocument`, 16 `SolrCrudRepository`, 14 `AbstractSolrService`). | `confirmed` |

## 4. Consumidores conhecidos

| Consumidor (`project_id`) | Domínio | Protocolo / Contrato | Status | Evidência (`path#locator`) |
|---|---|---|---|---|
| `eon` | `fis` | HTTP/REST (`/fis-service`, `INT-001`) — 36 URLs em `url_store_producao.dart` via `MyHttpClient` | `confirmed` | `workspace.yaml`; `.harness/context/projects/eon/INTEGRATIONS.md` |
| `gal-mobile` | `gal` (**cross-domain**) | HTTP/REST (`/fis-service`, `INT-003`) via `DioRestClientFis` (`Authorization-inf`) + `MensagemRetornoParser` | `confirmed` | `workspace.yaml`; `.harness/context/projects/gal-mobile/INTEGRATIONS.md` |

## 5. Integrações externas ainda não verificadas e lacunas

- **Graylog / Kibana (logging):** propriedades `logs.graylog.facility` e `logs.kibana.ambiente` referenciadas em `fis-service-rest/pom.xml#profiles` e `log4j2.xml` — destino operacional não verificado (`pending-verification`).
- **Compatibilidade de payloads DTO em runtime:** os consumidores (`eon` com 36 URLs e `gal-mobile` nos módulos `fis/*`) estão mapeados em seus respectivos `INTEGRATIONS.md`; a compatibilidade campo a campo de DTOs deve ser verificada por endpoint antes de qualquer alteração de contrato (`pending-verification`).
- **Observação sanitizada:** `fis-service-rest/pom.xml` referencia `src/main/filters/fis-service.filter` (ver `docs/findings/SECURITY.md#SEC-001`).
