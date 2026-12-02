# GAL-MOBILE (InfoTrânsito) — Convenções de Código

> **Status do documento:** `confirmed` (descoberta estática concluída; pendente revisão humana — `human_reviewed: false`)  
> **Projeto ID (`workspace.yaml`):** `gal-mobile`  
> **Última inspeção:** `2026-12-02` | **Commit:** `7c3f1b026408b2b91f1a9175cde264c84537e262`

## 1. Estrutura de pacotes / pastas

- **Pacote Dart:** `package:infotransito/...` (`pubspec.yaml#name`).
- **Organização observada:**
  - `lib/core/` para infraestrutura técnica transversal.
  - `lib/modules/{feature}/` dividido em `views/`, `viewmodels/`, `services/` (`impl/`), `repositories/` (`impl/`), `models/` e `widgets/`.
  - `lib/widgets/` e `lib/utils/widgets/` para UI compartilhada; `lib/utils/formatadores/` para máscaras e formatadores brasileiros.
  - `test/` espelhando `lib/` (`core/`, `modules/`, `utils/`) + `test/apoio/` para helpers de SQLite FFI e esquemas publicados.

## 2. Nomenclatura

- **Arquivos Dart:** `snake_case.dart` (ex.: `sqlite_connection_factory.dart`, `minuta_sync_handler.dart`, `dio_rest_client_fis.dart`).
- **Módulos:** `*_module.dart` estendendo `InfotransitoModule`.
- **Implementações de serviços/repositórios:** sufixo `Impl` em subpastas `impl/` (ex.: `LoginServiceImpl`, `BiometricAuthServiceImpl`).
- **Entidades SQLite vs DTOs JSON:** `*_sqlite_model.dart` com `fromMap`/`toMap` separados dos modelos de transporte com `fromJson`/`toJson`.
- **DAOs e Migrations:** `*_sqlite_dao.dart` e `MigrationV1`–`MigrationV15`.
- **Testes:** `*_test.dart` com descrições dos casos em português.

## 3. Padrões de implementação

- **Estado e DI:** `ChangeNotifier` nos viewmodels, `MultiProvider` na raiz (`common_module.dart`) e `InfotransitoModule` nos módulos; dependências injetadas via construtor e resolvidas com `context.read()`.
- **Tratamento de exceções e erros:** erros HTTP convertidos em `RestClientException` (incluindo `MensagemRetornoParser` para respostas do `FIS-SERVICE`); camada de serviço/repositório lança `CustomException` (`lib/core/exceptions/exeption_custom.dart`) e a UI apresenta diálogos de erro.
- **Logging:** `dart:developer` (`log(...)`) e `PerformanceLogger`. Existem chamadas legadas a `print()` em `lib/`, porém a convenção local do projeto (`.agents/rules/` e `docs/projeto.md`) **proíbe adicionar novos `print()`**.
- **Serialização:** manual (`fromJson`/`toJson`, `fromMap`/`toMap`) — não utiliza geração de código (`build_runner`).
- **SQLite:** queries parametrizadas com `whereArgs` e controle de concorrência com `Lock` (`synchronized`).

## 4. Estilo e formatação

- **Lint configurado:** `analysis_options.yaml` inclui `package:flutter_lints/flutter.yaml` (`flutter_lints: ^4.0.0`), sem customizações adicionais ativas.
- **Regras locais complementares:** `.agents/rules/flutter-infotransito.md` (no repositório da aplicação).
- **Codificação:** UTF-8 sem BOM, fim de linha `CRLF` (conforme `docs/projeto.md` local).

## 5. Evidências e pendências

- Evidências principais: `pubspec.yaml`, `analysis_options.yaml`, `infotransito_module.dart`, `common_widget.dart`, `sqlite_connection_factory.dart`, `dio_rest_client.dart`, `dio_rest_client_fis.dart`, `sync_scheduler.dart`, `docs/projeto.md`.
- Respeitar as convenções existentes sem introduzir refatorações estruturais fora de escopo.
