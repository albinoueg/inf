# GAL-MOBILE (InfoTrânsito) — Arquitetura

> **Estado da descoberta:** `completed` | **Revisão humana:** `pending` | **Validação formal:** `passed`  
> **Projeto ID (`workspace.yaml`):** `gal-mobile`  
> **Última inspeção:** `2026-12-02` | **Commit:** `7c3f1b026408b2b91f1a9175cde264c84537e262` | **Working tree:** `clean`

## 1. Visão geral arquitetural

- **Estilo arquitetural:** Aplicativo mobile Flutter modularizado por funcionalidade (`InfotransitoModule`) em camadas (`views` → `viewmodels` `ChangeNotifier` → `services` → `repositories` HTTP / `DAOs` SQLite), com suporte **offline-first** e sincronização baseada em fila persistida (`confirmed`).
- **Plataformas alvo:** Android (`minSdk 29`, Java/Kotlin 17, NDK `27.0.12077973`) e iOS, utilizando Material 3 e localização `pt_BR` (`confirmed`).

## 2. Estrutura de módulos / diretórios

| Módulo / Diretório | Tipo | Responsabilidade | Status | Evidência (`path#locator`) |
|---|---|---|---|---|
| `lib/main*.dart` | Entrypoints | Pontos de entrada por flavor (`main.dart` prod, `main_dev.dart` dev, `main_homolog.dart` homolog). | `confirmed` | `lib/main.dart`, `lib/main_dev.dart`, `lib/main_homolog.dart` |
| `lib/core/` | Infraestrutura | `connectivity`, `database` (33 DAOs, 15 migrations), `exceptions`, `flavors`, `mappers`, `models`, `module_core`, `navigation`, `notifications`, `offline`, `rest_client`, `singleton` (`Authz`), `ui`, `utils`. | `confirmed` | `lib/core/*` |
| `lib/modules/initial_app_module/` | Bootstrap | `main_common.dart`, `common_module.dart` (`MultiProvider` raiz) e `common_widget.dart` (`MaterialApp` + registro de rotas). | `confirmed` | `lib/modules/initial_app_module/common_widget.dart` |
| `lib/modules/splash/` | Feature | Tela de splash e rota inicial `/`. | `confirmed` | `lib/modules/splash/splash_module.dart` |
| `lib/modules/auth/` | Feature | Login online/offline, biometria (`local_auth`), sessão e gestão/renovação de JWT (`token_management`). | `confirmed` | `lib/modules/auth/auth_module.dart` |
| `lib/modules/area_logada/` | Feature | Área autenticada principal e navegação interna. | `confirmed` | `lib/modules/area_logada/area_logada_module.dart` |
| `lib/modules/fis/` | Feature (Cross-Domain) | Submódulos fiscais (`alerta`, `consulta_contribuinte`, `consulta_documento_fiscal`, `consulta_placa`, `documentos_fiscais`, `equipamento`, `mapa_passagens`, `registro_passagem`) integrados ao `FIS-SERVICE`. | `confirmed` | `lib/modules/fis/fis_module.dart` |
| `lib/modules/gerenciamento_apreensoes/` | Feature (GAL) | `minuta`, `termo_apreensao`, `termo_liberacao`, `tabelas_basicas` e `sync` (`MinutaSyncHandler`). | `confirmed` | `lib/modules/gerenciamento_apreensoes/gerenciamento_apreensoes_module.dart` |
| `lib/widgets/` e `lib/utils/` | Compartilhados | Widgets reutilizáveis (app bars, loading, PDF widgets, cards, status), formatadores BR (CPF/CNPJ, placa, CEP, moeda) e utilitários. | `confirmed` | `lib/widgets/*`, `lib/utils/*` |

## 3. Camadas e componentes principais

- **Gerenciamento de estado e DI:** `provider: ^6.1.2` (`MultiProvider` na raiz + bindings por módulo via `InfotransitoModule` / `InfotransitoPage` injetando `Provider` e `ChangeNotifierProvider`).
- **Navegação:** `MaterialApp` com mapa de rotas nomeadas (`SplashModule().routers`, `AuthModule().routers`, `AreaLogadaModule().routers`, `initialRoute: '/'`) e `AppNavigator` (`GlobalKey<NavigatorState>`).
- **Clientes HTTP:** abstração `RestClient` com `DioRestClient` (`GAL-SERVICE`), `DioRestClientFis` (`FIS-SERVICE`) e `HttpRestClient`.
- **Persistência SQLite (`SqliteConnectionFactory`):** banco `INFOTRANSITO` versão `15`, `PRAGMA foreign_keys = ON`, sincronizado via `Lock` (`synchronized`), 33 DAOs manuais e 15 migrations (`MigrationV1`–`MigrationV15`, suportando `MigrationDependenteDeEsquema` para bancos legados).
- **Autorização na UI:** singleton `Authz` + `PermissionIndex` preenchidos a partir dos grants do JWT.

## 4. Fluxos principais offline-first e sincronização

1. **Monitoramento de conectividade:** `ConnectivityService` (`connectivity_plus`) publica transições de `ConnectivityStatus`.
2. **Persistência local:** operações de minuta/apreensão/liberação gravam dados em SQLite via DAOs dedicados e enfileiram tarefas (`SyncTask`) em `SqliteSyncQueue`.
3. **Agendamento e execução:** `SyncScheduler` escuta `ConnectivityService.onStatusChange`; ao entrar em estado `online` (ou por `triggerManual()`), busca lotes de até 10 tarefas pendentes (`listPending(limit: 10)`), marca como `running`, delega ao `SyncManager` e atualiza status para `success` ou `failure` (com contagem de tentativas e telemetria `PerformanceLogger`).
4. **Roteamento de handlers:** `SyncManager` despacha `SyncTask` por `task.type` para handlers específicos (ex.: `MinutaSyncHandler`).

## 5. Achados e divergências arquiteturais observadas

- `encrypt_shared_preferences: ^0.8.0` está declarada no `pubspec.yaml` sem nenhum import em `lib/` (`confirmed`).
- `android/app/build.gradle` (linha 82) define `applicationIdSuffix ".infotransito.homolog"` dentro do flavor `prod` (`conflicting`).
- `docs/projeto.md` local apresenta dados desatualizados (`stale`) em relação ao commit atual (versão `1.4.10+162` vs `1.4.11+163`, `49` vs `53` testes).

## 6. Lacunas e itens pendentes

- Versão exata do Flutter SDK não travada em `.fvm`/`pubspec.lock` (`pending-verification`).
- Configuração iOS (schemes/flavors Xcode) não inspecionada em profundidade (`pending-verification`).
