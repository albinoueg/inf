# Security Findings — Observações Sanitizadas de Segurança

> INF Harness v0.2.0 (em desenvolvimento) — REF-006  
> **Política de sanitização:** Nenhuma senha, token, chave privada, API key, credencial de teste ou dado pessoal é reproduzido neste documento.  
> Última atualização: `2026-12-02` | Escopo coberto: **Java Pilot (`fis-service`)**, **Flutter Pilot (`gal-mobile`)** e **Workspace Discovery (`fis`, `gal-common`, `gal-service`, `gal-web`, `gal-batch`, `fis-batch`, `eon`)** — **9/9 aplicações**

---

## 1. Domínio FIS — `fis-service`

Commit de referência: `6d76a4f542531022351404a4f492c5660c9400ea` (`master`, working tree `clean`, `2026-12-02`).

### SEC-001 — Arquivo de filtro Maven referenciando propriedades de senha por ambiente
- **Classificação:** `fato-observado` | `pendente-investigacao` | `impacto-potencial`
- **Evidência:** `projects/fis/fis-service/fis-service-rest/pom.xml#profiles` e `#build.filters` referenciam `src/main/filters/fis-service.filter` e as propriedades `fis-service.security.password.{local,desenv,homolog,prod}`.
- **Nota de sanitização:** o conteúdo de `fis-service.filter` **não foi lido nem reproduzido** durante o piloto.
- **Impacto potencial:** caso existam senhas reais versionadas nesse arquivo, há exposição de credenciais no histórico Git. Recomenda-se auditoria dedicada pela equipe de segurança/aplicação e migração para injeção segura via pipeline/cofre de segredos.

### SEC-002 — Rotas explicitamente isentas de validação JWT em `WebSecurity.ignoring()`
- **Classificação:** `fato-observado` | `pendente-investigacao`
- **Evidência:** `RestServiceJwtSecurityConfiguration.java#configure(WebSecurity)` e `#jwtRestGrantAuthorizationFilterIgnoredUris()` isentam rotas como `/v2/registroPassagem/**`, `/v1/pvt/consultar-placa/**`, `/open/**` e `POST /v1/registroPassagem/registrarPassagem`.
- **Impacto potencial:** rotas isentas de filtro JWT exigem validação explícita de que controles compensatórios (ex.: gateway, rede interna ou autenticação alternativa) estejam ativos conforme a política corporativa.

---

## 2. Domínio GAL — `gal-mobile` (InfoTrânsito)

Commit de referência: `7c3f1b026408b2b91f1a9175cde264c84537e262` (`master`, working tree `clean`, `2026-12-02`).

### SEC-003 — Credenciais, chaves de API e propriedades de assinatura versionadas no Git
- **Classificação:** `fato-observado` | `impacto-potencial`
- **Evidência:** referências confirmadas em `android/app/build.gradle#L8-L20` (`android/key.properties`, `android/apikey.properties`), `docs/projeto.md#Lacunas` (`lib/core/flavors/environments.dart`) e `CHANGELOG.md` (v0.1.1). Nenhum valor sensível foi reproduzido.
- **Impacto potencial:** exposição de chaves de assinatura Android, chave de API do Google Maps, tokens estáticos e credenciais de teste no histórico Git. Recomenda-se revisão dedicada para remoção do versionamento, rotação/revogação de segredos e uso de mecanismo seguro de configuração em build.

### SEC-004 — Persistência local de senha e tokens JWT sem criptografia em repouso no SQLite
- **Classificação:** `fato-observado` *(reportado em `docs/projeto.md#Lacunas`)* | `pendente-investigacao` | `impacto-potencial`
- **Evidência:** `projects/gal/fis-infotransito-mobile/docs/projeto.md#Lacunas` (item 2), citando `lib/modules/auth/services/impl/login_service_impl.dart` (tabelas `usuario` e `authtoken`).
- **Impacto potencial:** em dispositivos comprometidos ou backups não protegidos, credenciais e tokens armazenados em texto claro podem ser extraídos.

### SEC-005 — Logs com risco de exposição de dados sensíveis e depuração ativa
- **Classificação:** `fato-observado` *(reportado em `docs/projeto.md#Lacunas`)* | `impacto-potencial`
- **Evidência:** `projects/gal/fis-infotransito-mobile/docs/projeto.md#Lacunas` (item 3), citando `login_service_impl.dart` (`log` de senha criptografada), `dio_auth_interceptor_fis.dart` (`_exibirLogs = true`) e chamadas `print()` em `lib/`.
- **Impacto potencial:** vazamento de informações sensíveis em logs do dispositivo ou ferramentas de diagnóstico.


---

## 3. Domínio FIS — `fis`

Commit de referência: `eceec1be7dc328b307ec3118a1fd10572fdc0162` (`master`, working tree `clean`, `2026-12-02`).

### SEC-006 — Credenciais em texto claro documentadas no `README.md`
- **Classificação:** `fato-observado` | `impacto-potencial`
- **Evidência:** `projects/fis/fis/README.md#L39-44` (seção Oracle) e `#L67-70` (seção Logs) contêm usuário e senha em texto claro. Nenhum valor foi reproduzido neste documento.
- **Impacto potencial:** exposição de credenciais de banco de dados e plataforma de logs no histórico Git. Recomenda-se remoção do `README.md`, limpeza do histórico ou rotação imediata das credenciais pela equipe responsável.

### SEC-007 — Token de bot Telegram hardcoded em enum Java
- **Classificação:** `fato-observado` | `impacto-potencial`
- **Evidência:** `projects/fis/fis/fis-domain/src/main/java/br/gov/go/sefaz/fis/enums/EnumInfoTelegram.java#L5` (`BOT_TOKEN`) contém literal string diretamente no código-fonte, consumido por `TelegramBotConfiguration.java#L18`. Valor não reproduzido.
- **Impacto potencial:** comprometimento do token do bot Telegram no repositório Git. Recomenda-se revogação/rotação do token e externalização via configuração segura.

### SEC-008 — Chave privada RSA, keytab Kerberos e arquivos de filtro Maven versionados no Git
- **Classificação:** `fato-observado` | `pendente-investigacao` | `impacto-potencial`
- **Evidência:** presença no repositório de `fis-web/src/main/resources/br/gov/go/sefaz/fis/fis-service-private-key-local.der`, `fis-domain/src/test/resources/kerberos/tdpfishomol.keytab` e 9 arquivos de filtro Maven referenciando senhas, chaves de API, tokens, keystores e credenciais S3/FTP/Solr/Detran/PRF/PortalSEFAZ por ambiente (`fis-domain/pom.xml#build.filters`, `fis-web/pom.xml#build.filters`).
- **Nota de sanitização:** os conteúdos da chave privada, do keytab e dos arquivos `.filter` **não foram lidos nem reproduzidos**.
- **Impacto potencial:** caso contenham segredos válidos de homologação ou produção, há risco de exposição no histórico Git; recomenda-se auditoria dedicada e migração para cofre de segredos / injeção em pipeline.

### SEC-009 — Verificação SSL/TLS desabilitada no `RestTemplate` e rotas administrativas/diagnóstico expostas
- **Classificação:** `fato-observado` | `impacto-potencial`
- **Evidência:** `DomainServiceConfiguration.java#L47-59` cria `RestTemplate` com `TrustStrategy` aceitando todos os certificados X.509 (`(chain, authType) -> true`). Adicionalmente, `FisWebJwtSecurityConfiguration.java#L54` e `FisWebPortalSefazSecurityConfiguration.java#L25-26` aplicam `permitAll()` em `/hystrix**` e `/notificacaoFiscalizacao/**`, e `ApplicationInitializer.java#L173-174` expõe `/certificates/test`.
- **Impacto potencial:** vulnerabilidade a ataques man-in-the-middle (MITM) nas chamadas HTTP realizadas pelo `RestTemplate` compartilhado (`fis` e `fis-service`) e exposição potencial de telemetria Hystrix ou endpoints sem autenticação conforme controles de borda.

---

## 4. Domínio GAL — `gal-common` (`FIS-INFOTRANSITO-COMMON`)

Commit de referência: `c90bb7d5d40b918dcd2a5ca0094ea18472394bb3` (`master`, working tree `clean`, `2026-12-02`).

### SEC-010 — Credenciais de banco de dados em texto claro documentadas no `Readme.MD`
- **Classificação:** `fato-observado` | `impacto-potencial`
- **Evidência:** `projects/gal/fis-infotransito-common/Readme.MD#L44-L50` registra host, service name, JNDI `jdbc/tae`, usuário e senha de desenvolvimento em texto claro. Nenhum valor sensível foi reproduzido neste documento.
- **Impacto potencial:** exposição de credenciais de banco de dados de desenvolvimento no histórico Git. Recomenda-se remoção do `Readme.MD` e rotação das credenciais pela equipe responsável.

### SEC-011 — Verificação SSL/TLS e validação de hostname desabilitadas nos clientes HTTP (`RestTemplate`)
- **Classificação:** `fato-observado` | `impacto-potencial`
- **Evidência:** `FisInfotransitoCommonServiceConfiguration.java#L122-L190` (`trustRequesition`, `criarRequestFactoryDocumentoFiscal`, `credeRestTemplate`) e `RestTemplateBuilder.java#L37-L50` (`ignorarVerificacaoSSL`) configuram `TrustStrategy` aceitando todos os certificados X.509 (`(chain, authType) -> true`), e `RestTemplateBuilder` aplica adicionalmente `NoopHostnameVerifier.INSTANCE`.
- **Impacto potencial:** vulnerabilidade a ataques man-in-the-middle (MITM) nas integrações HTTP/HTTPS compartilhadas (WSO2, Portal SEFAZ, CAD, CCE e CRED-E) consumidas por `gal-service`, `gal-web` e `gal-batch`.

### SEC-012 — Oito arquivos de filtro Maven referenciando senhas, tokens e credenciais por ambiente
- **Classificação:** `fato-observado` | `pendente-investigacao` | `impacto-potencial`
- **Evidência:** `projects/gal/fis-infotransito-common/fis-infotransito-common-domain/pom.xml#L190-L430` referencia `src/main/filters/{filter.properties,ftp.filter,cad.filter,ucm.filter,smtp.filter,dte.filter,cce.filter,crede.filter}` e propriedades de senhas/tokens/authorization para `local`, `desenv`, `homolog` e `prod`.
- **Nota de sanitização:** os conteúdos dos 8 arquivos `.filter` **não foram lidos nem reproduzidos**.
- **Impacto potencial:** caso existam segredos reais versionados nesses filtros, há risco de exposição no histórico Git; recomenda-se auditoria dedicada e migração para cofre de segredos / injeção segura em pipeline.

---

## 5. Domínio GAL — `gal-service` (`FIS-INFOTRANSITO-SERVICE`)

Commit de referência: `cc2b151d7090c0e15c6b85997bb4bd687104ca49` (`master`, working tree `clean`, `2026-12-02`).

### SEC-013 — Credenciais de banco de dados e plataforma de logs em texto claro no `README.md`
- **Classificação:** `fato-observado` | `impacto-potencial`
- **Evidência:** `projects/gal/fis-infotransito-service/README.md#L44-L50` (Oracle `jdbc/tae` desenvolvimento) e `#L72-L74` (plataforma de logs) contêm usuário e senha em texto claro. Nenhum valor sensível foi reproduzido neste documento.
- **Impacto potencial:** exposição de credenciais no histórico Git. Recomenda-se remoção do `README.md` e rotação imediata das credenciais pela equipe responsável.

### SEC-014 — Senha de sistema hardcoded em `sefazgo-security-jwt.properties` e arquivo de filtro Maven por ambiente
- **Classificação:** `fato-observado` | `pendente-investigacao` | `impacto-potencial`
- **Evidência:** `projects/gal/fis-infotransito-service/fis-infotransito-service-rest/src/main/resources/sefazgo-security-jwt.properties#L15` define valor literal hardcoded para `portalsefaz.sistema.password` (sem utilizar o placeholder `${portalsefaz.sistema.password.value}`), e `fis-infotransito-service-rest/pom.xml#L104-L180` referencia `src/main/filters/fis-infotransito-service.properties` com propriedades de senhas (`portalsefaz.sistema.password.value.*`, `fis-infotransito-service.security.password.*`) para `local`, `desenv`, `homolog` e `prod`.
- **Nota de sanitização:** o valor literal de `sefazgo-security-jwt.properties#L15` não foi reproduzido e os arquivos em `src/main/filters/` **não foram lidos nem reproduzidos**.
- **Impacto potencial:** exposição de credenciais criptografadas/de sistema no histórico Git; recomenda-se auditoria dedicada e externalização via cofre de segredos/pipeline.

### SEC-015 — Rotas isentas de JWT e endpoints autenticados sem `@PreAuthorize` específico
- **Classificação:** `fato-observado` | `pendente-investigacao` | `impacto-potencial`
- **Evidência:** `RestServiceJwtSecurityConfiguration.java#L54-L64` isenta em `WebSecurity.ignoring()` as rotas `GET /v2/informacoes-basicas/**`, `POST /v1/logs-erro-aplicativo`, `/health/**`, `/error/**`, `POST /v1/auth/**` e Swagger (`/swagger-ui.html`, `/v2/api-docs`). Entre os endpoints que exigem JWT, não possuem `@PreAuthorize` específico: `POST /v2/seed/tipos-veiculo-padrao` (`TipoVeiculoPadraoSeedController`), `POST /v2/termos-liberacao`, `POST /v2/termos-liberacao/emitir` e `GET /v2/termos-liberacao/delete/pessoa/{id}` (`TermoLiberacaoController`), `/v2/sefaz/**` (`SefazController`), `/v1/consultar-ncm`, `/v1/consultar-cnpj-cpf-inscricao-estadual/motorista` e `/v2/consulta-documentos/**`. Adicionalmente, `POST /v2/minutas/emitir` (`MinutaControllerV2#L122`) aceita `ROLE_APP_GAL_MINUTAS_CONSULTAR` além de `ROLE_APP_GAL_MINUTAS_EMITIR_TA`.
- **Impacto potencial:** usuários autenticados sem perfil específico podem invocar operações de escrita/seed/exclusão ou emissão; `POST /v1/logs-erro-aplicativo` sem autenticação permite injeção/volume irrestrito de logs se exposto sem controle de borda. Recomenda-se revisão de autorização pela equipe responsável.

---

## 6. Domínio GAL — `gal-web` (`FIS-INFOTRANSITO-WEB`)

Commit de referência: `c13d0c3b167dd3ad826137bed6e666ec1fe89e95` (`master`, working tree `clean`, `2026-12-02`).

### SEC-016 — Credenciais de banco de dados e plataforma de logs em texto claro no `Readme.MD`
- **Classificação:** `fato-observado` | `impacto-potencial`
- **Evidência:** `projects/gal/fis-infotransito-web/Readme.MD#L44-L47` (Oracle `jdbc/tae` desenvolvimento) e `#L64-L66` (plataforma de logs) contêm usuário e senha em texto claro. Nenhum valor sensível foi reproduzido neste documento.
- **Impacto potencial:** exposição de credenciais no histórico Git. Recomenda-se remoção do `Readme.MD` e rotação imediata das credenciais pela equipe responsável.

### SEC-017 — Senha de sistema hardcoded em `sefazgo-security.properties` e arquivo de filtro Maven por ambiente
- **Classificação:** `fato-observado` | `pendente-investigacao` | `impacto-potencial`
- **Evidência:** `projects/gal/fis-infotransito-web/fis-infotransito-web-web/src/main/resources/sefazgo-security.properties#L15` define valor literal hardcoded para `portalsefaz.sistema.password` (sem placeholder Maven), e `fis-infotransito-web-web/pom.xml#L46-L108` referencia `src/main/filters/infotransito-web.properties` com propriedades de senha por ambiente (`local`, `desenv`, `homolog`, `prod`).
- **Nota de sanitização:** o valor literal de `sefazgo-security.properties#L15` não foi reproduzido e `src/main/filters/infotransito-web.properties` **não foi lido nem reproduzido**.
- **Impacto potencial:** exposição de credenciais no histórico Git; recomenda-se auditoria dedicada e migração para cofre de segredos / injeção segura em pipeline.

### SEC-018 — Rotas administrativas/diagnóstico expostas e exposição de stacktrace em página de erro 500
- **Classificação:** `fato-observado` | `impacto-potencial`
- **Evidência:** `FisInfotransitoWebJwtSecurityConfiguration.java#L43` aplica `.antMatchers("/hystrix**").permitAll()`, `FisInfotransitoWebApplicationInitializer.java#L86-L87` registra servlet `/certificates/test`, `FisInfotransitoWebConfigurationParameters.java#L9` isenta `/jasmine/**` em `WEB_IGNORING_PATHS`, e `ControllerAdviceHandler.java#L52` adiciona `ExceptionUtils.getStackTrace(ex)` ao modelo da view de erro 500.
- **Impacto potencial:** vazamento de detalhes internos de exceção/infraestrutura e exposição de endpoints de diagnóstico conforme controles de borda. Recomenda-se revisão pela equipe responsável.

---

## 7. Domínio GAL — `gal-batch` (`FIS-INFOTRANSITO-BATCH`)

Commit de referência: `998eeafd036104da4e9a8cdab4946d9c86684534` (`master`, working tree `clean`, `2026-12-02`).

### SEC-019 — Credenciais de banco de dados e plataforma de logs em texto claro no `README.md`
- **Classificação:** `fato-observado` | `impacto-potencial`
- **Evidência:** `projects/gal/fis-infotransito-batch/README.md#L41-L47` (datasources Oracle de desenvolvimento `jdbc/tae` e `jdbc/tae_bach`) e `#L64-L66` (plataforma de logs) contêm usuário e senha em texto claro. Nenhum valor sensível foi reproduzido neste documento.
- **Impacto potencial:** exposição de credenciais no histórico Git. Recomenda-se remoção do `README.md` e rotação imediata das credenciais pela equipe responsável.

### SEC-020 — Chave privada RSA, credenciais JWT e filtro Maven versionados no Git
- **Classificação:** `fato-observado` | `pendente-investigacao` | `impacto-potencial`
- **Evidência:** presença no repositório de `fis-infotransito-batch-rest/src/main/resources/br/gov/go/sefaz/keypairs/app-service-private-key.der` (referenciada em `fis-infotransito-batch-rest-jwt.properties#L4`), `fis-infotransito-batch-rest/src/main/resources/br/gov/go/sefaz/fis-infotransito-batch-rest-jwt-credentials.properties` (carregada por `AppPropertiesSupport.java#L15`) e `fis-infotransito-batch-rest/src/main/filters/fis-infotransito-batch.filter` (`fis-infotransito-batch-rest/pom.xml#L106`). Adicionalmente, `PasswordGenerator.java#L8` contém literal de exemplo passado a `BCrypt.hashpw`.
- **Nota de sanitização:** os conteúdos da chave privada, do arquivo de credenciais JWT, do arquivo `.filter` e o literal de `PasswordGenerator.java` **não foram lidos/reproduzidos**.
- **Impacto potencial:** caso a chave privada RSA ou credenciais JWT sejam válidas em homologação/produção, há risco de forja de tokens JWT (`RS512`) ou acesso indevido às operações `/v1/job/*`. Recomenda-se auditoria dedicada, rotação de chaves/credenciais e externalização via cofre de segredos.

### SEC-021 — Rotas isentas de JWT em `WebSecurity.ignoring()` e herança de riscos de `gal-common`
- **Classificação:** `fato-observado` | `pendente-investigacao`
- **Evidência:** `FisInfotransitoBatchRestServiceJwtSecurityConfiguration.java#L68-L72` isenta `/error/**`, `/health/**` e Swagger (`/swagger-resources/**`, `/swagger-ui.html`, `/v2/api-docs`, `/webjars/**`) via `WebSecurity.ignoring()`. Adicionalmente, as integrações HTTP/FTP/SMTP delegadas a `gal-common` (`1.9.1`) herdam `SEC-011` (validação SSL/TLS desabilitada em `RestTemplate`) e `SEC-012` (arquivos `.filter` por ambiente).
- **Impacto potencial:** exposição de documentação Swagger e diagnóstico `/health` sem autenticação (conforme controles de borda) e vulnerabilidades herdadas nos clientes HTTP/FTP/SMTP compartilhados.

---

## 8. Domínio FIS — `fis-batch` (`FIS-BATCH`)

Commit de referência: `9798afa0af329e3861b51cb2f91ed8b87b2fc666` (`master`, working tree `clean`, `2026-12-02`).

### SEC-022 — Chave privada RSA, credenciais JWT e filtro Maven versionados no Git
- **Classificação:** `fato-observado` | `pendente-investigacao` | `impacto-potencial`
- **Evidência:** presença no repositório de `fis-batch-rest/src/main/resources/br/gov/go/sefaz/fis/batch/keypairs/app-service-private-key.der` (carregada em `AppRestServiceJwtSecurityConfiguration.java#L79`), `fis-batch-rest/src/main/resources/br/gov/go/sefaz/fis/batch/fis-batch-rest-jwt-credentials.properties` (`AppPropertiesSupport.java#L15`) e `fis-batch-rest/src/main/filters/fis-batch.filter` (`fis-batch-rest/pom.xml#L107`).
- **Nota de sanitização:** os conteúdos da chave privada, do arquivo de credenciais JWT e do arquivo `.filter` **não foram lidos nem reproduzidos**.
- **Impacto potencial:** caso a chave privada RSA ou credenciais JWT sejam válidas em homologação/produção, há risco de forja de tokens JWT (`RS512`) ou acesso indevido a `/v1/job/*`. Recomenda-se auditoria dedicada, rotação e externalização via cofre de segredos.

### SEC-023 — Rotas isentas de JWT, bypass por IP fixo em `DefaultJob` e herança de riscos de `fis-domain`
- **Classificação:** `fato-observado` | `pendente-investigacao`
- **Evidência:** `AppRestServiceJwtSecurityConfiguration.java#L70-L75` isenta `/health/**`, `/error/**` e Swagger via `WebSecurity.ignoring()`; `DefaultJob.java#L22-L27` aplica bypass da validação de servidor batch para o IP fixo `10.7.35.147`; e as integrações delegadas a `fis-domain` (`2.4.9`) herdam `SEC-007` (token Telegram), `SEC-008` (filtros/keytab) e `SEC-009` (`RestTemplate` trust-all SSL).
- **Impacto potencial:** exposição de diagnóstico/documentação conforme controles de borda e herança de vulnerabilidades das integrações compartilhadas em `fis-domain`.

---

## 9. Domínio FIS — `eon` (`EON` — Economia Online)

Commit de referência: `4ab4c87a806c215ed1575ec199da73d444dcf95f` (`master`, working tree `clean`, `2026-12-02`).

### SEC-024 — Chaves de assinatura e arquivos sensíveis Android versionados no Git
- **Classificação:** `fato-observado` | `impacto-potencial`
- **Evidência:** existência física confirmada no repositório de `projects/fis/eon/android/key.properties`, `android/app/key.jks`, `android/app/my-release-key.jks` e `android/app/google-services.json` (também reportado em `docs/projeto.md#L56`).
- **Nota de sanitização:** os conteúdos desses arquivos **não foram lidos nem reproduzidos**.
- **Impacto potencial:** comprometimento das chaves de assinatura de release da Play Store e credenciais Google Services no histórico Git. Recomenda-se remoção do versionamento, rotação/revogação e armazenamento em cofre seguro.

### SEC-025 — Validação TLS/SSL desabilitada (`badCertificateCallback => true`) em 17 pontos
- **Classificação:** `fato-observado` | `impacto-potencial`
- **Evidência:** `17` ocorrências de `badCertificateCallback` aceitando qualquer certificado em `projects/fis/eon/lib/` (ex.: `http_client.dart#L95`, `http_client_login.dart#L54`, `DioClientAgendamento.dart#L24,L55`).
- **Impacto potencial:** vulnerabilidade a ataques man-in-the-middle (MITM) nas comunicações com `fis-service`, `eon-service` e `nfeweb`, incluindo tráfego autenticado.

### SEC-026 — Persistência local de credenciais no Hive sem criptografia em repouso
- **Classificação:** `fato-observado` | `impacto-potencial`
- **Evidência:** `usuario_autenticado_impl.dart#L19` abre o box Hive `'user'` (`Hive.openBox<UsuarioAutenticadoBean>('user')`) sem `encryptionCipher` (`HiveAesCipher`), armazenando `UsuarioAutenticadoBean` que inclui `numeroCpf` e `password` (`usuario_autenticado_bean.dart#L11-L13`).
- **Impacto potencial:** exposição de CPF e senha armazenados em texto claro no dispositivo em cenários de acesso físico/backup não protegido.

### SEC-027 — Logs via `print(...)` com risco de vazamento de payloads e referências legadas a tokens WSO2
- **Classificação:** `fato-observado` | `impacto-potencial`
- **Evidência:** `270` chamadas `print(...)` em `lib/` (ex.: `http_client.dart#L99-L103` imprimindo URLs e corpos de resposta HTTP) e propriedades comentadas `WSO2_TOKEN_KEY`/`WSO2_TOKEN_SECRET` em `main_{development,homolog,production}.dart` (valores não reproduzidos).
- **Impacto potencial:** vazamento de dados de resposta/sessão em logs do dispositivo e presença de segredos legados no histórico Git.
