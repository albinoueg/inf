# EON (Economia Online) — Arquitetura

> **Estado da descoberta:** `completed` | **Revisão humana:** `pending`  
> **Projeto ID (`workspace.yaml`):** `eon`  
> **Última inspeção:** `2026-12-02` | **Commit:** `4ab4c87a806c215ed1575ec199da73d444dcf95f` (`master`, working tree `clean`)

## 1. Visão geral arquitetural

- **Estilo arquitetural (`confirmed`):** aplicativo Flutter/Dart organizado por áreas funcionais (`area_publica` / `area_restrita`) e camada de `infraestrutura` sob `lib/updated_app/` (`471` arquivos `.dart`), coexistindo com uma estrutura anterior/parcial em `lib/app/core/` (`34` arquivos `.dart`). Operação **online-only** (`offline_first: false`).
- **Empacotamento / distribuição (`confirmed`):** APK/AAB (Android, `applicationId br.gov.goias.eon`, `compileSdk/targetSdk 36`, `minSdk 29`, Java/Kotlin 17, sem `productFlavors`) e IPA (iOS).

## 2. Estrutura de módulos / diretórios

| Módulo / Diretório | Tipo / Empacotamento | Responsabilidade | Status | Evidência (`path#locator`) |
|---|---|---|---|---|
| `lib/main.dart` | Entrypoint ativo | Bootstrap (`setupLocator()`, `MultiProvider`, `MaterialApp` com 10 rotas) | `confirmed` | `projects/fis/eon/lib/main.dart#L22-L53` |
| `lib/updated_app/funcionalidade/area_publica/` | Feature group | 7 módulos públicos (`agendamento_servicos`, `boletins_informativos`, `inicio_area_publica`, `login`, `melhor_compra`, `pagamento_de_tributos`, `tutoriais`) | `confirmed` | Listagem `lib/updated_app/funcionalidade/area_publica/` |
| `lib/updated_app/funcionalidade/area_restrita/` | Feature group | Área autenticada (`fis` integrado ao `fis-service` e `inicio_area_restrita`) | `confirmed` | Listagem `lib/updated_app/funcionalidade/area_restrita/` |
| `lib/updated_app/infraestrutura/` | Core layer | Biometria/Hive, `MyHttpClient`, `MyHttpClientLogin`, `DioClientAgendamento`, singletons, `AmbienteAplicacao`/`UrlStore`, erros, enums, utils, validators | `confirmed` | Listagem `lib/updated_app/infraestrutura/` |
| `lib/app/core/` | Legacy layer | 34 arquivos legados/parciais (`exceptions`, `flavors`, `http`, `platform`, `usecases`, `wso2`) | `confirmed` | Listagem `lib/app/core/` |
| `packages/simple_rsa3-2.0.2/` | Plugin local | Criptografia RSA vendorizada para autenticação | `confirmed` | `projects/fis/eon/pubspec.yaml#L37-L38` |

## 3. Camadas e componentes principais

- **Entrada e navegação (`confirmed`):** `lib/main.dart` define `MaterialApp` com `home: SplashScreen()`, `navigatorKey: GlobalVariable.navState` e mapa estático de `10` rotas nomeadas (`RotasNomeadas` / `DescricaoRotas`). `main_development.dart`, `main_homolog.dart` e `main_production.dart` estão totalmente comentados.
- **Gerenciamento de estado e DI (`confirmed`):**
  - `MultiProvider` raiz (`Providers.resources()`) registrando `BlocConsultaPlaca` e `BlocLogin` (`ChangeNotifier`, via `provider: ^6.1.2`, `41` arquivos).
  - `get_it: ^7.6.0` (`service_locator.dart`) registrando `LocalAuthenticationService`.
  - Singletons manuais (`SingletonAutenticacao`, `SingletonDadosBiometria`, `SingletonInicializacao`).
- **Camada de rede (`confirmed`):** coexistem `MyHttpClient` e `MyHttpClientLogin` (`package:http` + `IOClient`, `27` arquivos) e `DioClient` (`DioClientAgendamento.dart` via `dio: ^5.4.2+1`, `2` arquivos).
- **Persistência local (`confirmed`):** `Hive` (`^2.2.3`) apenas para box `'user'` (`UsuarioAutenticadoBean` com CPF, senha e flags de biometria, sem `HiveAesCipher`) e `SharedPreferences` (`1` arquivo). Sem `sqflite` e sem fila offline.

## 4. Fluxos principais observados

1. **Inicialização e ambiente:** `main()` -> `setupLocator()` -> `MultiProvider` -> `SplashScreen`, com URLs resolvidas em tempo de execução por `AmbienteAplicacao.selecionado()` (`TipoAmbiente.PRODUCAO` hardcoded em `ambiente_aplicacao.dart#L4`).
2. **Autenticação e biometria:** `LoginPage` criptografa senha com RSA (`simple_rsa3`), autentica contra `eon-service` (`MyHttpClientLogin`), armazena sessão em `SingletonAutenticacao` e (quando habilitada biometria via `local_auth`) persiste `UsuarioAutenticadoBean` no Hive box `'user'`, redirecionando para `MenuGeralPage`.
3. **Área restrita FIS:** módulos em `area_restrita/fis/` consomem `36` endpoints do `fis-service` (`/fis-service/v1/*` e `/v2/*`) para alertas/notificações, registro de abordagem, consulta de placas/Detran/DF-e, blacklist, antenas e mapas (`google_maps_flutter`).

## 5. Diferenças arquiteturais relevantes frente ao `gal-mobile`

- **Persistência/Offline:** `eon` é online-only (`Hive` apenas para login/biometria), enquanto `gal-mobile` é offline-first com `sqflite` (`33` DAOs, `15` migrations) e fila de sincronização (`SqliteSyncQueue`/`SyncManager`).
- **Flavors:** `eon` troca ambiente em código (`AmbienteAplicacao.dart`) sem `productFlavors` Gradle; `gal-mobile` possui `3` entrypoints ativos e `productFlavors` Gradle.
- **Modularização e HTTP:** `eon` mistura `package:http` e `dio` sob `lib/updated_app/` + legado `lib/app/core/`; `gal-mobile` centraliza em `InfotransitoModule` e `RestClient` (`DioRestClient` + `DioRestClientFis`).
- **SDK e testes:** `eon` tem constraint `>=2.12.0 <3.0.0`, sem `analysis_options.yaml` e `1` arquivo de teste; `gal-mobile` tem `>=3.7.0-0 <4.0.0`, `analysis_options.yaml` e `53` arquivos `*_test.dart`.

## 6. Lacunas e itens pendentes

- Versão exata do Flutter SDK usada em build/publicação (`conflicting`/`unknown`).
- Papel remanescente dos `34` arquivos em `lib/app/core/` (`pending-verification`).
- Pipeline de build/publicação iOS e Android (`unknown`).
