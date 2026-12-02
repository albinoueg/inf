---
name: flutter-project-discovery
description: >
  Executa descoberta técnica estática de aplicações Flutter/Dart do ecossistema
  INF, analisando pubspec.yaml, pubspec.lock, FVM, restrições de SDK,
  arquitetura, estado, navegação, REST, persistência local, offline-first,
  sincronização e build/testes.
---

# Flutter Project Discovery

## Objetivo

Inspecionar estaticamente uma aplicação Flutter/Dart do ecossistema INF para coletar fatos técnicos verificáveis e evidências rastreáveis que alimentam o Context Repository (`.harness/context/projects/{project_id}/`).

## Entradas

- Identificador da aplicação (`project_id`) e caminho do repositório em `workspace.yaml`.
- Regras `.harness/rules/context-quality.md` e `.harness/rules/security.md`.
- Schema `.harness/context/schemas/project-profile.schema.json`.

## Procedimento

### 1. Manifesto, lockfile e versões de SDK

1. Inspecionar `pubspec.yaml`:
   - `name` e `version` (versão observada da aplicação — **não confundir** com a versão do Flutter SDK).
   - `environment.sdk` (restrição Dart SDK — não comprova versão exata do Flutter SDK) e `environment.flutter` (quando presente).
   - `dependencies` e `dev_dependencies` declaradas, confrontando-as com imports reais em `lib/` para classificar `usage` (`consumed` vs `no-usage-observed`, documentando `search_scope` sem afirmar que pacotes `no-usage-observed` são comprovadamente desnecessários).
2. Inspecionar `pubspec.lock` (quando versionado), `.metadata`, `android/app/build.gradle` (target Java/Kotlin, `minSdk`, NDK, `productFlavors` e eventuais divergências de `applicationIdSuffix`) e configuração de **FVM** (`.fvm/fvm_config.json`, `.fvmrc`). Se não houver trava de versão do Flutter SDK, registrar como `pending-verification` / `unknown`.
3. Verificar se existe `AGENTS.md` ou harness local (`.agents/`, `docs/projeto.md`) na aplicação; preservar suas instruções válidas conforme `ADR-0003` e confrontar fatos documentados localmente contra o código-fonte atual para detectar divergências `stale`.
4. Ao inspecionar `test/`, distinguir explicitamente **arquivos de teste encontrados** (ex.: contagem de `*_test.dart`) de **testes executados**.

### 2. Arquitetura, gerenciamento de estado e navegação

1. Mapear a organização de `lib/` (módulos, features, camadas como `data`, `domain`, `presentation`, `services`, `repositories`, `models`, `pages`/`screens`).
2. Identificar o(s) mecanismo(s) de gerenciamento de estado efetivamente utilizados (ex.: `Provider`, `ChangeNotifier`, `BLoC`, `MobX`, `GetX`, `Riverpod`, `setState`), com evidência em `pubspec.yaml` e imports/classes em `lib/`.
3. Identificar a estratégia de navegação e rotas (ex.: `Navigator`, rotas nomeadas, `go_router`, `flutter_modular`, `auto_route`).

### 3. Integrações REST e contratos

1. Identificar clientes HTTP utilizados (`dio`, `http`, interceptors, base URLs lógicas).
2. Mapear os backends consumidos — distinguindo integrações intra-domínio e cross-domain (ex.: `/infotransito-service`, `/fis-service`, serviços externos).
3. Identificar pontos de serialização/desserialização de DTOs/models e tratamento de erros HTTP.

### 4. Persistência local, offline-first e sincronização

1. Verificar pacotes e implementações de armazenamento local (`sqflite`, `hive`, `shared_preferences`, `flutter_secure_storage`, arquivos locais).
2. Identificar evidências de arquitetura **offline-first**: tabelas locais, filas de pendências, controle de conectividade, estados de rascunho/minuta.
3. Mapear fluxos de **sincronização** (upload/download, resolução de conflitos, retries, sincronização de anexos), citando arquivos e classes observadas.

### 5. Segurança, flavors, build e testes

1. Identificar mecanismos de autenticação/autorização (tokens, refresh, interceptors, armazenamento de sessão).
2. **Sanitização obrigatória:** caso sejam observados segredos, tokens ou credenciais hardcoded em arquivos de configuração/flavors, **nunca** reproduzir os valores; registrar apenas o fato sanitizado e o tipo de risco em `security.observations`.
3. Inspecionar flavors/ambientes (`android/app/build.gradle`, `ios/`, arquivos de ambiente/entrypoint `main_*.dart`), `analysis_options.yaml`, pipelines CI/CD e diretório `test/` para mapear frameworks e comandos de build/teste observados.

## Restrições

- Modo estritamente **somente leitura** no repositório da aplicação.
- Não modificar `pubspec.yaml`, `pubspec.lock`, código-fonte ou configurações nativas Android/iOS.
- Não executar `flutter pub get`, `flutter build`, `flutter test` ou comandos equivalentes.
- **Não confundir** a versão da aplicação (`pubspec.yaml#version`) com a versão do Flutter SDK ou do Dart SDK.
- Não reproduzir credenciais, tokens, chaves ou senhas eventualmente presentes em arquivos de flavor/ambiente.
- Registrar como `unknown` ou `pending-verification` qualquer informação não confirmada estaticamente.

## Saída esperada

Conjunto estruturado de achados e evidências (`claim`, `field`, `path`, `locator`) pronto para preenchimento de `PROFILE.yaml` e dos documentos Markdown pela skill `project-discovery`, cobrindo:
- Versão observada da aplicação distinta das restrições Dart/Flutter e FVM.
- Arquitetura, estado, navegação e convenções (`analysis_options.yaml`).
- Integrações REST internas (intra/cross-domain) e externas.
- Persistência local, estratégia offline-first e fluxos de sincronização.
- Segurança (sanitizada), flavors, build e testes observados.
- Lista de lacunas (`unknown` / `pending-verification`).

## Critérios de conclusão

- `pubspec.yaml`, `pubspec.lock` (quando existente), configuração FVM (se houver) e estrutura de `lib/` inspecionados.
- Separação explícita entre versão da aplicação, restrição Dart SDK e versão do Flutter SDK.
- Estratégia de estado, navegação, REST, persistência local e offline-first/sincronização documentadas com evidências ou marcadas como `unknown`.
- Zero dados sensíveis reproduzidos e nenhuma alteração no repositório da aplicação.
