# GAL-MOBILE (InfoTrânsito) — Build e Testes

> **Status do documento:** `confirmed` (descoberta estática concluída; pendente revisão humana — `human_reviewed: false`)  
> **Projeto ID (`workspace.yaml`):** `gal-mobile`  
> **Última inspeção:** `2026-12-02` | **Commit:** `7c3f1b026408b2b91f1a9175cde264c84537e262`

> **Nota operacional:** Este documento descreve pré-requisitos e comandos observados estaticamente nos arquivos do repositório. **Nenhum build, `flutter pub get` ou teste foi executado** durante a descoberta, e não devem ser executados automaticamente sem autorização explícita.

## 1. Pré-requisitos de ambiente

- **Dart SDK:** `>=3.7.0-0 <4.0.0` (`pubspec.yaml#environment.sdk`) (`confirmed`).
- **Flutter SDK / FVM:** `.fvm`, `.fvmrc` e `pubspec.lock` não estão versionados (`confirmed`). `.metadata` registra `revision 2663184aa79047d0a33a14a3b607954f8fdd8730` (`channel: stable`); `docs/projeto.md` local cita Flutter `3.29.3` (`inferred` / `pending-verification`).
- **Android / Gradle (`android/app/build.gradle`):** JDK 17 / Kotlin target 17, `minSdk 29`, `ndkVersion "27.0.12077973"`, `coreLibraryDesugaring "com.android.tools:desugar_jdk_libs:2.0.4"` (`confirmed`).
- **Geração de código:** nenhuma ferramenta (`build_runner`, `freezed`, etc.) configurada (`confirmed`).

## 2. Comandos de build e verificação observados

| Finalidade | Comando observado | Flavor / Entrypoint | Status | Evidência (`path#locator`) |
|---|---|---|---|---|
| Análise estática | `flutter analyze --no-fatal-infos --no-fatal-warnings` | — | `confirmed` (observado; não executado) | `projects/gal/fis-infotransito-mobile/.agents/projeto.json` |
| Gate completo local | `flutter analyze --no-fatal-infos --no-fatal-warnings && flutter test --coverage` | — | `confirmed` (observado; não executado) | `projects/gal/fis-infotransito-mobile/.agents/projeto.json#verificar` |
| Gate rápido local | `flutter analyze --no-fatal-infos --no-fatal-warnings && flutter test` | — | `confirmed` (observado; não executado) | `projects/gal/fis-infotransito-mobile/.agents/projeto.json#verificarRapido` |
| Build APK Android | `flutter build apk --flavor dev -t lib/main_dev.dart` | `dev` / `homolog` / `prod` | `confirmed` (observado; não executado) | `projects/gal/fis-infotransito-mobile/docs/projeto.md#Comandos` |
| Execução local | `flutter run --flavor dev -t lib/main_dev.dart` | `dev` / `homolog` / `prod` | `confirmed` (observado; não executado) | `projects/gal/fis-infotransito-mobile/docs/projeto.md#Comandos` |

## 3. Testes automatizados

- **Frameworks de teste observados (`pubspec.yaml#dev_dependencies`):** `flutter_test`, `mocktail: ^1.0.5`, `sqflite_common_ffi: ^2.3.6` (`confirmed`).
- **Arquivos de teste encontrados (não executados):** **53 arquivos `*_test.dart`** distribuídos em `test/core/`, `test/modules/` e `test/utils/`, com utilitários em `test/apoio/banco_sqlite_teste.dart` (SQLite FFI isolado) e `test/apoio/esquemas_publicados.dart` (testes de migration) (`confirmed`).
- **Observação de estado (via `docs/projeto.md` local, não reexecutado):** nenhum teste foi executado nesta descoberta; a documentação local registra apontamentos pré-existentes de `flutter analyze` e falhas pré-existentes em testes de widget (principalmente `ProviderNotFoundException`).

## 4. Profiles, flavors e ambientes

Declarados em `android/app/build.gradle#productFlavors` (`flavorDimensions "environment"`):

- **`dev`**: entrypoint `lib/main_dev.dart`, `versionNameSuffix "-dev"`, `applicationIdSuffix ".gal.dev"`, `app_name: "Infotrânsito Dev"`.
- **`homolog`**: entrypoint `lib/main_homolog.dart`, `versionNameSuffix "-homolog"`, `applicationIdSuffix ".gal"`, `app_name: "Infotrânsito Homolog"`.
- **`prod`**: entrypoint `lib/main.dart`, `app_name: "Infotrânsito"` — **possível defeito / configuração divergente (não reproduzido em build):** declara `applicationIdSuffix ".infotransito.homolog"` na linha 82 de `android/app/build.gradle` (ver `docs/findings/TECHNICAL-FINDINGS.md#TF-006`).

*(Propriedades sensíveis em `android/key.properties`, `android/apikey.properties` e `lib/core/flavors/environments.dart` não são reproduzidas aqui.)*

## 5. CI/CD e empacotamento

- **Pipeline CI/CD:** não existe `.gitlab-ci.yml` ativo na raiz do repositório (`confirmed`). Existe template de MR em `.gitlab/` e configurações de gate local em `.agents/projeto.json`.
- **Artefatos gerados:** APK/AAB (Android) e IPA (iOS).

## 6. Lacunas e itens pendentes

- Confirmação da versão exata do Flutter SDK usada para releases oficiais (`pending-verification`).
- Inspeção detalhada de schemes/assinatura iOS no Xcode (`pending-verification`).
- Resultado atualizado de `flutter analyze` e `flutter test` no commit `7c3f1b02...` (não executados por restrição somente leitura).
