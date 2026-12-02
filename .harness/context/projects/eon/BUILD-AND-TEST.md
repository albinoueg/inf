# EON (Economia Online) — Build e Testes

> **Estado da descoberta:** `completed` | **Revisão humana:** `pending`  
> **Projeto ID (`workspace.yaml`):** `eon`  
> **Última inspeção:** `2026-12-02` | **Commit:** `4ab4c87a806c215ed1575ec199da73d444dcf95f` (`master`, working tree `clean`)

> **Nota operacional:** Este documento descreve pré-requisitos e comandos observados estaticamente. Nenhum comando Flutter, build ou teste foi executado durante a descoberta técnica.

## 1. Pré-requisitos de ambiente

- **Linguagem / SDK (`conflicting` / `unknown`):**
  - `pubspec.yaml#L20` declara restrição Dart SDK `>=2.12.0 <3.0.0`.
  - `Readme.MD#L32-L35` cita Flutter `3.22.2` / Dart `3.4.3`; `docs/projeto.md#L7` menciona `D:\flutter_sdk_3.29.3`.
  - Não há `.fvm`, `.fvmrc`, `.metadata` ou `pubspec.lock` versionados (versão exata do Flutter SDK pendente de confirmação).
- **Android toolchain (`confirmed`):** `compileSdk 36`, `targetSdkVersion 36`, `minSdkVersion 29`, Java/Kotlin `17` (`android/app/build.gradle#L32-L59`).
- **Build tool (`confirmed`):** Flutter CLI + Gradle (Android) / Xcode + CocoaPods (iOS).
- **Dependências internas prévias:** nenhuma em compilação (integração em runtime com `fis-service` e `eon-service`). Plugin local `packages/simple_rsa3-2.0.2` está vendorizado no repositório.

## 2. Comandos de build e verificação observados

| Finalidade | Comando observado | Perfil / Flavor | Status | Evidência (`path#locator`) |
|---|---|---|---|---|
| Instalar dependências | `flutter pub get` | N/A | `confirmed` | `projects/fis/eon/docs/projeto.md#L24` |
| Análise estática | `flutter analyze` | N/A | `confirmed` | `projects/fis/eon/.agents/projeto.json#L3` |
| Testes automatizados | `flutter test` | N/A | `confirmed` | `projects/fis/eon/.agents/projeto.json#L3` |

## 3. Testes automatizados

- **Frameworks de teste observados (`confirmed`):** `flutter_test` (SDK) e `package:http/testing.dart` (`MockClient`).
- **Estrutura de testes existente (`confirmed`, NÃO executada nesta descoberta):**
  - `test/updated_app/funcionalidade/area_restrita/fis/consulta_placa_repository_test.dart`: **1 arquivo** com **12 casos `test()`** cobrindo `ConsultaPlacaRepositoryImpl` e `ConsultaPlacaServiceImpl`.
  - `packages/simple_rsa3-2.0.2/test/`: `2` arquivos de teste do plugin local vendorizado (`simple_rsa3_test.dart`, `simple_rsa3_method_channel_test.dart`).
- **Comandos de teste observados (`confirmed`):** `flutter test` (gate local `.agents/projeto.json#L3`: `flutter analyze && flutter test`).

## 4. Profiles, flavors e ambientes

- **Android Gradle:** **não** possui `productFlavors` configurados (`android/app/build.gradle`).
- **Ambientes em código (`confirmed`):** selecionados manualmente em `lib/updated_app/infraestrutura/store/ambiente_aplicacao.dart#L4` (`TipoAmbiente.PRODUCAO`, `TipoAmbiente.HOMOLOGACAO`, `TipoAmbiente.DESENVOLVIMENTO`).
- **Entrypoints legados:** `main_development.dart`, `main_homolog.dart` e `main_production.dart` encontram-se 100% comentados; apenas `lib/main.dart` está ativo.

## 5. CI/CD e empacotamento

- **Pipelines encontrados no repositório (`confirmed`):** nenhum `.gitlab-ci.yml` ou `Jenkinsfile` encontrado na raiz.
- **Artefatos gerados (`confirmed`):** APK/AAB Android (`br.gov.goias.eon`, assinado via `android/key.properties`) e IPA iOS (publicação em Play Store e Apple App Store).

## 6. Lacunas e itens pendentes

- Versão exata do Flutter SDK usada nos builds oficiais (`conflicting`/`unknown`).
- Resultado da execução de `flutter analyze` e `flutter test` (`pending-verification` — não executados).
- Ausência de `analysis_options.yaml` na raiz (apesar de `flutter_lints: ^2.0.3` declarado) e ausência de pipeline CI/CD versionado.
