# GAL-MOBILE (InfoTrânsito) — Integrações

> **Estado da descoberta:** `completed` | **Revisão humana:** `pending` | **Validação formal:** `passed`  
> **Projeto ID (`workspace.yaml`):** `gal-mobile`  
> **Última inspeção:** `2026-12-02` | **Commit:** `7c3f1b026408b2b91f1a9175cde264c84537e262` | **Working tree:** `clean`

> **Aviso de segurança:** Nenhuma credencial, token, senha, chave de API ou valor sensível é registrado neste documento.

## 1. Dependências de compilação (pacotes relevantes de integração e persistência)

| Pacote / Artefato | Tipo | Uso (`usage`) | Escopo de busca (`search_scope`) | Status | Evidência (`path#locator`) |
|---|---|---|---|---|---|
| `dio: ^5.7.0` / `http: ^1.2.2` | `library` | `consumed` | `lib/**/*.dart` (`dio`: 6 imports; `http`: 4 imports) | `confirmed` | `pubspec.yaml#dependencies`; `lib/core/rest_client/` |
| `sqflite: ^2.3.3+2` / `connectivity_plus: ^6.1.0` | `library` | `consumed` | `lib/**/*.dart` (`sqflite`: 21 imports; `connectivity_plus`: 1) | `confirmed` | `pubspec.yaml#dependencies`; `sqlite_connection_factory.dart` |
| `encrypt_shared_preferences: ^0.8.0` | `library` | `no-usage-observed` | `lib/**/*.dart` (`0` imports) | `confirmed` | `pubspec.yaml#L43` (ver `docs/findings/TECHNICAL-FINDINGS.md#TF-007`) |

## 2. Integrações diretas

### 2.1 APIs e serviços expostos diretamente

- N/A (aplicativo cliente mobile).

### 2.2 APIs, serviços e bancos consumidos diretamente

| Destino | Escopo | Protocolo / Client | Autenticação | Status | Evidência (`path#locator`) |
|---|---|---|---|---|---|
| `gal-service` (`/infotransito-service`, `INT-002`) | Intra-domínio (GAL) | HTTP/REST via `DioRestClient` (240s/240s) + `DioPerformanceInterceptor` | JWT header `Authorization` (`DioAuthInterceptor` + `TokenManager`, renovação em 401/403) | `confirmed` | `lib/core/rest_client/dio/dio_rest_client.dart`; `workspace.yaml` |
| `fis-service` (`/fis-service`, `INT-003`) | **Cross-domain (GAL → FIS)** | HTTP/REST via `DioRestClientFis` (120s/120s) + `MensagemRetornoParser` | JWT header `Authorization-inf` (`DioAuthInterceptorFis`) | `confirmed` | `lib/core/rest_client/dio/fis_client/dio_rest_client_fis.dart`; `.harness/context/projects/fis-service/INTEGRATIONS.md` |
| Autenticação PortalSEFAZ (via `/v1/auth/usuario`) | Corporativo | HTTP/REST (`POST {baseUrlInfoTransito}/v1/auth/usuario`) | Senha criptografada com chave pública RSA (`assets/keypairs/portalsefaz-public-key-*.der`); retorna JWTs `Authorization` e `Authorization-inf` | `confirmed` | `pubspec.yaml#assets/keypairs`; `docs/projeto.md#Segurança` |
| SQLite local (`INFOTRANSITO`, v15) | Local (offline-first) | `sqflite` (`PRAGMA foreign_keys = ON`, 33 DAOs, 15 migrations, `SqliteSyncQueue`) | N/A (ver observação sanitizada `docs/findings/SECURITY.md#SEC-004`) | `confirmed` | `sqlite_connection_factory.dart`; `sync_scheduler.dart` |
| Ipify (`api.ipify.org`) | Externo | HTTP (`PublicIpUtil`) | Sem autenticação | `confirmed` | `lib/core/utils/public_ip_util.dart` |
| Google Maps | Externo | SDK nativo `google_maps_flutter` | Chave lida de `android/apikey.properties` (valor não reproduzido) | `confirmed` | `android/app/build.gradle#googleMapsApiKey` |

## 3. Integrações delegadas a bibliotecas internas

- N/A — `gal-mobile` não consome bibliotecas internas do workspace INF em tempo de compilação; todas as integrações com `gal-service` e `fis-service` ocorrem diretamente via HTTP/REST.

## 4. Consumidores conhecidos

- N/A (aplicativo final de usuários auditores fiscais).

## 5. Integrações externas ainda não verificadas e lacunas

- **Reconciliado com `gal-service` (commit `cc2b151d`):** confirmados login dual-token em `POST /v1/auth/usuario` (`Authorization` + `Authorization-inf`), carga integral de 11/12 endpoints em `GET /v2/informacoes-basicas/*` (isentos de JWT em `WebSecurity.ignoring()`) e envio da fila `MinutaSyncHandler` para `POST /v2/minutas/cadastrar` (`minuta.salvar`) e `POST /v2/minutas/emitir` (`minuta.emitir_pdf`), sem protocolo delta/ETag no backend (ver `.harness/context/projects/gal-service/INTEGRATIONS.md`).
- **NFeWeb SEFAZ-GO:** referenciado em `docs/projeto.md#Integrações` (consulta DF-e e geração de DANFE PDF via `url_launcher`/HTTP); contratos exatos ainda não inspecionados (`pending-verification`).
- **Validação de payloads DTO em runtime:** a compatibilidade campo a campo de DTOs consumidos em `gal-service` e `fis-service` deve ser verificada por endpoint no momento de alterações de contrato (`pending-verification`).
- **Observações sanitizadas de segurança:** ver `docs/findings/SECURITY.md` (`SEC-003`, `SEC-004`, `SEC-005`).
