# EON (Economia Online) — Integrações

> **Estado da descoberta:** `completed` | **Revisão humana:** `pending`  
> **Projeto ID (`workspace.yaml`):** `eon`  
> **Última inspeção:** `2026-12-02` | **Commit:** `4ab4c87a806c215ed1575ec199da73d444dcf95f` | **Working tree:** `clean`

> **Aviso de segurança:** Não registrar credenciais, senhas, tokens, chaves de API, URLs internas com segredos ou dados sensíveis neste documento.

## 1. Dependências de compilação (principais pacotes Dart/Flutter)

| Artefato / Projeto | Tipo | Uso (`usage`) | Escopo de busca (`search_scope`) | Status | Evidência (`path#locator`) |
|---|---|---|---|---|---|
| `provider: ^6.1.2` | `library` | `consumed` | Imports `package:provider/` em `lib/**/*.dart` (`41` arquivos) | `confirmed` | `projects/fis/eon/pubspec.yaml#L33` |
| `http: ^0.13.6` | `library` | `consumed` | Imports `package:http/` em `lib/**/*.dart` (`27` arquivos) | `confirmed` | `projects/fis/eon/pubspec.yaml#L32` |
| `dio: ^5.4.2+1` | `library` | `consumed` | Imports `package:dio/` em `lib/**/*.dart` (`2` arquivos) | `confirmed` | `projects/fis/eon/pubspec.yaml#L50` |
| `hive: ^2.2.3` | `library` | `consumed` | Imports `package:hive/` em `lib/**/*.dart` (`2` arquivos) | `confirmed` | `projects/fis/eon/pubspec.yaml#L60` |
| `shared_preferences: ^2.2.2` | `library` | `consumed` | Imports `package:shared_preferences/` em `lib/**/*.dart` (`1` arquivo) | `confirmed` | `projects/fis/eon/pubspec.yaml#L36` |
| `get_it: ^7.6.0` | `library` | `consumed` | Imports `package:get_it/` em `lib/**/*.dart` (`1` arquivo) | `confirmed` | `projects/fis/eon/pubspec.yaml#L59` |
| `simple_rsa3` (`packages/simple_rsa3-2.0.2`) | `library` | `consumed` | Imports `package:simple_rsa3/` em `lib/**/*.dart` (`1` arquivo) | `confirmed` | `projects/fis/eon/pubspec.yaml#L37-L38` |
| `google_maps_flutter: ^2.3.0` | `library` | `consumed` | Imports `package:google_maps_flutter/` em `lib/**/*.dart` (`27` arquivos) | `confirmed` | `projects/fis/eon/pubspec.yaml#L43` |
| `back_button_interceptor: ^6.0.2` | `library` | `no-usage-observed` | Imports em `lib/**/*.dart` (`0` de `509` arquivos) | `pending-verification` | `projects/fis/eon/pubspec.yaml#L57` |
| `flutter_widget_from_html_core: ^0.14.11` | `library` | `no-usage-observed` | Imports em `lib/**/*.dart` (`0` de `509` arquivos) | `pending-verification` | `projects/fis/eon/pubspec.yaml#L69` |
| `fwfh_webview: ^0.14.8` | `library` | `no-usage-observed` | Imports em `lib/**/*.dart` (`0` de `509` arquivos) | `pending-verification` | `projects/fis/eon/pubspec.yaml#L70` |

## 2. Integrações diretas

### 2.1 APIs e serviços expostos diretamente

| Contexto / Base Path | Protocolo | Autenticação | Status | Evidência (`path#locator`) |
|---|---|---|---|---|
| N/A (aplicativo mobile cliente) | N/A | N/A | `confirmed` | `projects/fis/eon/pubspec.yaml` |

### 2.2 APIs, serviços e bancos consumidos diretamente

| Destino | Escopo | Protocolo / Client | Autenticação | Status | Evidência (`path#locator`) |
|---|---|---|---|---|---|
| `fis-service` (`/fis-service`, `36` endpoints) | Intra-domínio (`fis`) | HTTP/REST via `MyHttpClient` (`package:http`) | Token JWT/sessão obtido no login | `confirmed` | `lib/updated_app/infraestrutura/store/urls/url_store_producao.dart`, `workspace.yaml#L57-L59` |
| `eon-service` (`/eon-service`, `27` endpoints) | Externo ao workspace INF | HTTP/REST via `MyHttpClientLogin`, `MyHttpClient` e `DioClient` (`Dio`) | CPF + senha RSA (`simple_rsa3`) / JWT | `confirmed` | `lib/updated_app/infraestrutura/store/urls/url_store_producao.dart`, `DioClientAgendamento.dart` |
| NF-e Web (`nfeweb.sefaz.go.gov.br`, `1` endpoint) | Externo | HTTP/REST (`gerardanfeeon/{chaveNfe}`) | Não observada no store | `confirmed` | `lib/updated_app/infraestrutura/store/urls/url_store_producao.dart` |
| Google Maps / Google Services | Externo | `google_maps_flutter` + plugin `com.google.gms.google-services` | Chave/configuração nativa (`google-services.json`, não lido) | `confirmed` | `pubspec.yaml#L43`, `android/app/build.gradle#L5` |
| Hive (`box 'user'`) e `SharedPreferences` | Local | Armazenamento no dispositivo | Nenhuma criptografia em repouso observada (`SEC-026`) | `confirmed` | `usuario_autenticado_impl.dart#L11-L21` |

## 3. Integrações delegadas a bibliotecas internas

| Biblioteca interna | Recurso / Serviço delegado | Evidência indireta observada nesta aplicação | Status |
|---|---|---|---|
| N/A | Nenhuma biblioteca interna INF consumida em compilação | Integração com o ecossistema INF ocorre exclusivamente via REST (`fis-service`) | `confirmed` |

## 4. Consumidores conhecidos

| Consumidor (`project_id`) | Domínio | Protocolo / Contrato | Status | Evidência (`path#locator`) |
|---|---|---|---|---|
| N/A (aplicativo final em lojas) | N/A | Google Play / Apple App Store | `confirmed` | `projects/fis/eon/Readme.MD#L19-L22` |

## 5. Integrações externas ainda não verificadas e lacunas

- Contratos detalhados do `eon-service` (serviço externo ao workspace INF) não foram inspecionados (`unknown`).
- Referências legadas a `sfc-rs`, `WSO2` e `FirebaseMessaging` permanecem comentadas em `main_{development,homolog,production}.dart` (inativas; `0` URLs `sfc-rs` em `url_store_producao.dart`).
- Todos os clientes HTTP ativos desabilitam validação TLS (`badCertificateCallback => true` em `17` pontos — ver `SEC-025`).
