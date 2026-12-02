# Cenários Práticos em Modo de Planejamento — INF Harness v0.2.0

> **Data:** `2026-12-02`  
> **Versão do INF Harness:** `0.2.0` *(em desenvolvimento — Etapa 5)*  
> **Modo de execução:** **Exclusivamente planejamento** *(nenhum cenário foi implementado; nenhum código-fonte das aplicações foi modificado)*.  
> **Status de aprovação humana:** `pending-human-review`

---

## Cenário A — Java: Novo Endpoint REST no `FIS-SERVICE`

### 1. Contexto selecionado
- **Domínio:** `fis` (principal); `gal` (consumidor potencial se o endpoint for exposto ao `gal-mobile`).
- **Projeto principal:** `fis-service` (`projects/fis/fis-service`).
- **Dependência direta:** `fis` (`br.gov.go.sefaz:fis-domain:2.4.12`, onde residem serviços de negócio, modelos/DTOs, Oracle JDBC e Apache Solr).
- **Consumidores potenciais:** `eon` (`INT-001`) e `gal-mobile` (`INT-003`).

### 2. Arquivos consultados
- **Camada mínima global:** `AGENTS.md`, `workspace.yaml`, `.harness/config.yaml`, `.harness/context/index.yaml`.
- **Domínio:** `projects/fis/AGENTS.md`.
- **Projeto principal (`fis-service`):** `.harness/context/projects/fis-service/{PROFILE.yaml,AGENTS.md,ARCHITECTURE.md,CONVENTIONS.md,INTEGRATIONS.md,BUILD-AND-TEST.md}`.
- **Dependência (`fis`, seletivo):** `.harness/context/projects/fis/{PROFILE.yaml,ARCHITECTURE.md}` (para confirmar serviços/persistência delegada em `fis-domain:2.4.12`).
- **Rules:** `.harness/rules/security.md`, `.harness/rules/git.md`, `.harness/rules/cross-project.md`.

### 3. Skills utilizadas
- `context-selection`
- `workspace-analysis`

### 4. Justificativa das informações carregadas
- Carregar o conjunto completo de `fis-service` garante aderência ao estilo Spring MVC Java Config (sem Spring Boot), separação `queries` vs `operations`, interfaces Swagger `*Documentable`, versionamento `/v1`/`/v2`/`/v3` em `RestControllerMapping`, segurança JWT stateless RSA (PortalSEFAZ) e tratamento global de erros (`ErrorHandlerRestController` → `MensagemRetorno`).
- Carregar seletivamente `fis/PROFILE.yaml` e `ARCHITECTURE.md` evita duplicar lógica de negócio/persistência no WAR `fis-service-rest`, esclarecendo que o acesso real a Oracle usa Spring `JdbcTemplate` (`jdbc/fis`, 0 `@Entity`) e Apache Solr (`SolrJ 8.11.1`).

### 5. Evidências
- `fis-service/PROFILE.yaml#EV-001..EV-014` (`commit: 6d76a4f`, `clean`): Java 8, EAR `/fis-service`, `fis-domain:2.4.12`, Jackson `2.7.5`, Springfox `2.7.0`, `RestServiceJwtSecurityConfiguration`, `ErrorHandlerRestController`, ausência de `src/test`.
- `fis/PROFILE.yaml#EV-006..EV-009` (`commit: eceec1be7`, `clean`): `DomainInitializer`, `FisDomainJdbcConfiguration`, `SolrKerberosConfiguration`.

### 6. Contextos desnecessários evitados
- Excluídos integralmente: `fis-batch`, `gal-common`, `gal-service`, `gal-web`, `gal-batch` e documentação detalhada de UI/SQLite de `eon` e `gal-mobile` (pois trata-se de endpoint aditivo, sem quebra de contrato existente).

### 7. Plano de implementação (somente planejamento)
1. **Definir contrato e versionamento:** declarar constante de rota em `RestControllerMapping` sob `/v1` ou `/v2` (ou `/v3` se evolução de notificação), escolhendo `controller/queries/{vX}` para leitura ou `controller/operations/{vX}` para escrita.
2. **Negócio e persistência (se exigir nova regra/consulta):** implementar serviço `@Service` e DAO Oracle `JdbcTemplate` ou serviço Solr em `fis-domain` (`projects/fis/fis`, observando impacto de versão `2.4.12` vs `fis-batch:2.4.9`); se reutilizar serviço existente, consumir diretamente em `fis-service-rest`.
3. **Documentação Swagger desacoplada:** criar/atualizar interface `*Documentable` em `controller/docs/{vX}` com anotações Springfox `2.7.0`.
4. **Controller e validação:** criar `@RestController` implementando `*Documentable`, aplicando validadores em `rest/validation` e delegando ao serviço de `fis-domain`; retornar `ResponseEntity` compatível com Jackson `2.7.5` (`IgnoreHibernatePropertiesInJackson`).
5. **Segurança e autorização:** manter o endpoint protegido por JWT stateless (não adicionar em `WebSecurity.ignoring()` sem justificativa formal de segurança) e aplicar `@PreAuthorize` com as roles PortalSEFAZ adequadas (`sigla=INF`, `modulo=Servicos`).
6. **Tratamento de erros:** lançar exceções de domínio tratadas por `ErrorHandlerRestController` para retornar `MensagemRetorno` padronizado (atentando ao achado `TF-002` em `handleOperationException` e `TF-003` em `fis-service-messages`).
7. **Validação:** `fis-service` não possui `src/test` nem dependências de teste declaradas — planejar testes manuais via Swagger/cliente autenticado em ambiente `local`/`desenv` ou propor adição autorizada de JUnit/MockMvc; compilar com `mvn clean package -P local`.

### 8. Riscos e pendências
- Ausência de suíte automatizada (`src/test`) em `fis-service` eleva risco de regressão silenciosa.
- Achados pré-existentes `TF-002` (`OperationException` com parâmetro `NotFoundException`) e `TF-003` (`fis-service-messages` vs `fis-service-rest-messages.properties`).
- Se o endpoint exigir nova versão de `fis-domain`, coordenar publicação no Nexus corporativo e avaliar compatibilidade com `fis-batch` (`2.4.9`).

---

## Cenário B — Flutter: Nova Funcionalidade Offline-First no `GAL-MOBILE`

### 1. Contexto selecionado
- **Domínio:** `gal`.
- **Projeto principal:** `gal-mobile` (`projects/gal/fis-infotransito-mobile`).
- **Backend relacionado:** `gal-service` (`INT-002`, `/infotransito-service`), para alinhar contrato de sincronização/payload.

### 2. Arquivos consultados
- **Camada mínima global:** `AGENTS.md`, `workspace.yaml`, `.harness/config.yaml`, `.harness/context/index.yaml`.
- **Domínio:** `projects/gal/AGENTS.md`.
- **Projeto principal (`gal-mobile`):** `.harness/context/projects/gal-mobile/{PROFILE.yaml,AGENTS.md,ARCHITECTURE.md,CONVENTIONS.md,INTEGRATIONS.md,BUILD-AND-TEST.md}` + referência ao harness local (`projects/gal/fis-infotransito-mobile/AGENTS.md` conforme `ADR-0003`).
- **Backend (`gal-service`, seletivo):** `.harness/context/projects/gal-service/{PROFILE.yaml,INTEGRATIONS.md}` (para confirmar estratégia de sync e autenticação).
- **Rules:** `.harness/rules/security.md`, `.harness/rules/git.md`, `.harness/rules/cross-project.md`.

### 3. Skills utilizadas
- `context-selection`
- `workspace-analysis`

### 4. Justificativa das informações carregadas
- O pacote completo de `gal-mobile` detalha a arquitetura modular (`InfotransitoModule` / `InfotransitoPage`), estado via `Provider` + `ChangeNotifier` (sem `build_runner`), SQLite v15 (`SqliteConnectionFactory`, `PRAGMA foreign_keys = ON`, 33 DAOs, 15 migrations) e a fila persistida `SqliteSyncQueue` → `SyncScheduler` (lotes de 10) → `SyncManager` → `*SyncHandler`.
- Consultar `gal-service/PROFILE.yaml` confirma que o backend não implementa protocolo delta/ETag e recebe operações via endpoints REST padrão (`DioRestClient`, timeout 240s, JWT `Authorization`).

### 5. Evidências
- `gal-mobile/PROFILE.yaml#EV-001..EV-011` (`commit: 7c3f1b02`, `clean`): Dart `>=3.7.0-0 <4.0.0`, `provider ^6.1.2`, `sqflite ^2.3.3+2`, `SqliteConnectionFactory` (v15, `onDowngrade` vazio), `SyncScheduler`, `MinutaSyncHandler`, 53 `*_test.dart` (`flutter_test`, `mocktail`, `sqflite_common_ffi`).
- `gal-service/PROFILE.yaml#EV-011` (`commit: cc2b151d`, `clean`): contratos de sincronização de minutas e tabelas básicas.

### 6. Contextos desnecessários evitados
- Excluídos integralmente: `fis`, `fis-service`, `fis-batch`, `eon`, `gal-common`, `gal-web` e `gal-batch`.

### 7. Plano de implementação (somente planejamento)
1. **Modelagem e persistência SQLite:**
   - Criar entidade `*_sqlite_model.dart` (`fromMap`/`toMap`) separada do modelo JSON (`fromJson`/`toJson`), sem geração de código (`build_runner` ausente).
   - Criar nova **Migration v16** em `lib/core/database/migrations/impl/` (usando `MigrationDependenteDeEsquema` se precisar inspecionar esquema existente) e atualizar `_version = 16` em `SqliteConnectionFactory` (lembrando que `onDowngrade` é vazio e `PRAGMA foreign_keys = ON` está ativo).
   - Criar DAO dedicado em `lib/core/database/dao/` respeitando o lock `synchronized` da conexão.
2. **Fila e sincronização offline-first:**
   - Definir tipo(s) de operação idempotente na `SqliteSyncQueue`.
   - Implementar novo `*SyncHandler` registrado no `SyncManager`, consumindo o repositório HTTP (`DioRestClient` com `DioAuthInterceptor`) e tratando erros transitórios vs permanentes para não travar os lotes de 10 tarefas do `SyncScheduler`.
   - Acionar `SyncScheduler.triggerManual()` após gravação local quando online, mantendo operação transparente quando offline.
3. **Camadas de feature e gerenciamento de estado:**
   - Estruturar em `lib/modules/<feature>/{views,viewmodels,services,repositories}` com `InfotransitoModule` e `ChangeNotifier` registrado via `Provider` (`MultiProvider` / bindings do módulo) e rotas registradas em `AreaLogadaModule` (protegidas por `Authz` / `PermissionIndex`).
4. **Segurança local:**
   - Não gravar segredos/tokens extras em texto claro nem emitir logs sensíveis (`SEC-004`, `SEC-005`).
5. **Validação:**
   - Criar testes unitários de DAO/migration (`sqflite_common_ffi`), `SyncHandler` e `ViewModel` (`mocktail`) em `test/`.
   - Executar gate local (`.agents/projeto.json`): `flutter analyze --no-fatal-infos --no-fatal-warnings` e `flutter test`.

### 8. Riscos e pendências
- Versão exata do Flutter SDK não travada em `.fvm`/`pubspec.lock` (`3.29.3` apenas `inferred`).
- `onDowngrade` vazio no `SqliteConnectionFactory`: qualquer erro na Migration v16 exige cuidado redobrado em testes de upgrade v15 → v16.
- Achado pré-existente `TF-006` (`applicationIdSuffix '.infotransito.homolog'` no flavor `prod` em `android/app/build.gradle`) deve ser verificado antes de qualquer build de release.
- Falhas pré-existentes em testes de widget reportadas em `docs/projeto.md` local.

---

## Cenário C — Cross-Domain: Alteração em Contrato REST do `FIS-SERVICE`

### 1. Contexto selecionado
- **Domínios:** `fis` (provedor `fis-service`, dependência `fis`, consumidor `eon`) e `gal` (consumidor cross-domain `gal-mobile` e emissor de token `gal-service`).
- **Projeto principal:** `fis-service`.
- **Consumidores diretos:** `eon` (`INT-001`, 36 URLs `/fis-service/`) e `gal-mobile` (`INT-003`, módulos `fis/*` e `gerenciamento_apreensoes`).
- **Projetos indiretos avaliados:** `fis` (se o DTO alterado residir em `fis-domain:2.4.12`) e `gal-service` (somente se a alteração impactar autenticação/header `Authorization-inf`).

### 2. Arquivos consultados
- **Camada mínima global:** `AGENTS.md`, `workspace.yaml`, `.harness/config.yaml`, `.harness/context/index.yaml`.
- **Documentação global sob demanda:** `docs/DEPENDENCIES.md`, `docs/INTEGRATIONS.md`.
- **Domínios:** `projects/fis/AGENTS.md` e `projects/gal/AGENTS.md`.
- **Provedor (`fis-service`):** `.harness/context/projects/fis-service/{PROFILE.yaml,INTEGRATIONS.md,ARCHITECTURE.md}`.
- **Consumidores (carregamento seletivo):** `.harness/context/projects/eon/{PROFILE.yaml,INTEGRATIONS.md}` e `.harness/context/projects/gal-mobile/{PROFILE.yaml,INTEGRATIONS.md}`.
- **Dependência/indireto (sob demanda):** `.harness/context/projects/fis/PROFILE.yaml` (caso o DTO seja compartilhado em `fis-domain`).
- **Rules:** `.harness/rules/security.md`, `.harness/rules/cross-project.md`, `.harness/rules/git.md`.

### 3. Skills utilizadas
- `context-selection`
- `workspace-analysis`

### 4. Justificativa das informações carregadas
- A regra `.harness/rules/cross-project.md` e `workspace.yaml` exigem avaliar ambos os consumidores REST (`eon` no domínio FIS e `gal-mobile` no domínio GAL) antes de modificar qualquer contrato de `fis-service`.
- Carregar apenas `PROFILE.yaml` e `INTEGRATIONS.md` dos consumidores (em vez de todos os 6 documentos de cada app) aplica carregamento progressivo para mapear rotas, clientes HTTP (`MyHttpClient` vs `DioRestClientFis`), headers de autenticação e parsers de erro (`MensagemRetornoParser`).

### 5. Evidências
- `workspace.yaml#domains.{fis,gal}`: arestas `eon -> fis-service` e `gal-mobile -> fis-service`.
- `fis-service/PROFILE.yaml#consumers`, `EV-010`, `EV-013` (`commit: 6d76a4f`, `clean`): `RestControllerMapping` (`/v1`, `/v2`, `/v3`), `MensagemRetorno`, `ErrorHandlerRestController`.
- `eon/PROFILE.yaml#EV-007` (`commit: 4ab4c87a`, `clean`): 36 URLs `/fis-service/` em `url_store_producao.dart`, `MyHttpClient`.
- `gal-mobile/PROFILE.yaml#EV-005` (`commit: 7c3f1b02`, `clean`): `DioRestClientFis`, `DioAuthInterceptorFis` (`Authorization-inf`), `MensagemRetornoParser`.

### 6. Contextos desnecessários evitados
- Excluídos integralmente: `fis-batch` (exceto se o DTO compartilhado em `fis-domain` sofrer alteração incompatível e `fis-batch` atualizar da `2.4.9`), `gal-common`, `gal-web`, `gal-batch`, além de `CONVENTIONS.md`/`BUILD-AND-TEST.md` dos projetos consumidores nesta fase de análise de impacto.

### 7. Diferenciação entre Impacto Potencial e Alteração Obrigatória

| Projeto | Relação | Impacto Potencial | Quando vira Alteração Obrigatória |
|---|---|---|---|
| `fis-service` | Provedor REST | Sempre impactado (origem da mudança). | Sempre (controller, `*Documentable`, DTO/validador). |
| `fis` (`fis-domain`) | Dependência de compilação | Se o DTO/serviço residir em `br.gov.go.sefaz.fis.model.*`. | Obrigatória se o campo/contrato for definido em `fis-domain` (exige nova versão/build antes do `fis-service`). |
| `eon` (FIS) | Consumidor REST direto (`INT-001`) | Potencial para qualquer rota entre as 36 URLs de `url_store_producao.dart`. | **Apenas se** a rota alterada for consumida pelo `eon` **e** a mudança for incompatível (*breaking*: remoção/renomeação de campo, troca de tipo, mudança de HTTP status ou path sem versionamento `/v2`/`/v3`). Mudança estritamente aditiva (campo opcional) não exige alteração imediata. |
| `gal-mobile` (GAL) | Consumidor REST cross-domain (`INT-003`) | Potencial para rotas usadas em `lib/modules/fis/*` e `gerenciamento_apreensoes` e para o formato `MensagemRetorno`. | **Apenas se** a rota alterada for consumida pelo `gal-mobile` **e** houver quebra de desserialização (`fromJson`), alteração do formato `MensagemRetorno` (`MensagemRetornoParser`) ou mudança de autenticação (`Authorization-inf`). |
| `gal-service` (GAL) | Emissor indireto de `Authorization-inf` | Baixo — apenas se mudar o mecanismo de emissão/validação do JWT INF. | Somente se a política de autenticação JWT de sistema INF mudar. |

### 8. Plano de implementação (somente planejamento)
1. **Mapear uso exato da rota alvo:** verificar em `eon` (`url_store_producao.dart` + repositórios `area_restrita/fis`) e em `gal-mobile` (`lib/modules/fis/*` e `gerenciamento_apreensoes`) quais consumidores chamam o endpoint específico.
2. **Preferir compatibilidade retroativa:** priorizar evolução aditiva (novos campos opcionais) ou novo versionamento de URI (`/v2`/`/v3` em `RestControllerMapping`), mantendo a versão anterior ativa até migração dos apps mobile nas lojas (Play Store / App Store).
3. **Sequenciar entregas por repositório independente:**
   - (a) Se necessário, atualizar `fis-domain` em `fis` mantendo compatibilidade binária/JSON;
   - (b) Implementar alteração no `fis-service` (controller + `*Documentable` + validação + `MensagemRetorno`);
   - (c) Apenas para consumidores efetivamente afetados (`eon` e/ou `gal-mobile`), planejar PRs separados nos respectivos repositórios atualizando DTOs `fromJson`/`toJson` e testes (`consulta_placa_repository_test.dart` no `eon`; testes em `test/` no `gal-mobile`).
4. **Preservar segurança:** não expor nova rota em `WebSecurity.ignoring()` sem revisão e manter validação RSA PortalSEFAZ.

### 9. Riscos e pendências
- Apps mobile (`eon` e `gal-mobile`) possuem ciclo de atualização assíncrono em lojas: alterações *breaking* sem versionamento `/v2`/`/v3` quebram versões instaladas em campo.
- `eon` possui 17 pontos com `badCertificateCallback => true` (`SEC-025`) e apenas 1 arquivo de teste unitário; regressões de desserialização no `eon` têm baixa cobertura automatizada.
- `fis-service` não possui testes automatizados (`src/test` ausente), exigindo verificação manual cuidadosa dos payloads serializados pelo Jackson `2.7.5`.
