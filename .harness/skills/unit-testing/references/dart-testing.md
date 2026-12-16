# Orientações Específicas de Testes Unitários — Flutter e Dart

> **Referência sob demanda de `unit-testing`** (carregar na Etapa 2 somente quando o projeto alvo for Flutter/Dart).

---

## 1. Inspeção obrigatória antes de planejar ou escrever

1. Consultar `PROFILE.yaml`, `BUILD-AND-TEST.md` e `CONVENTIONS.md` do projeto alvo no Context Repository (via `context-selection`).
2. Conferir `pubspec.yaml`, restrições de Dart/Flutter SDK, eventual configuração de versionamento (ex.: FVM, `.fvmrc` ou SDK local documentado) e testes já existentes no diretório `test/`.
3. Distinguir projetos **Dart puros** (`package:test/test.dart`) de projetos **Flutter** (`package:flutter_test/flutter_test.dart`).
4. Verificar exatamente quais dependências de teste existem em `dev_dependencies` (ex.: `flutter_test`, `package:http/testing.dart`):
   - **Não presumir** disponibilidade de `mockito`, `mocktail`, `fake_async` ou `build_runner`.
   - **Não gerar mocks automaticamente** nem instruir/executar `build_runner` sem autorização explícita.
   - Preferir *fakes* simples, implementações de teste locais ou utilitários já presentes no projeto quando compatíveis com a arquitetura.

---

## 2. Alvos prioritários de testes unitários em Flutter/Dart

- **Regras de negócio e validações:** regras locais de formulário, domínio e restrições offline.
- **Services e repositories:** tratamento de respostas HTTP (sucesso, 4xx, 5xx, payload malformado ou incompleto), timeouts e mapeamento de falhas.
- **Controllers e gerenciamento de estado:** transições de estado observáveis diante de eventos de sucesso, erro e cancelamento.
- **Conversão e serialização de DTOs:** `fromJson`/`toJson`, campos nulos/ausentes, formatos de data/hora e valores numéricos.
- **Fluxos assíncronos e sincronização offline:** filas de sincronização, reconciliação entre estado local e remoto, idempotência, comportamento diante de retentativas e falhas parciais.

---

## 3. Organização, estrutura e separação de camadas

- Preservar a estrutura existente do diretório `test/` e o sufixo `_test.dart` quando aplicáveis.
- Recomendar espelhamento da estrutura de `lib/` dentro de `test/` **somente** quando compatível com as convenções já adotadas no projeto.
- Utilizar `group()`, `test()`, `setUp()`, `tearDown()`, `expect()`, matchers (`equals`, `isA`, `throwsA`, etc.) e `async`/`await` compatíveis com a versão do SDK do projeto (respeitando *null safety* ou restrições específicas de versão).
- Separar explicitamente:
  - **Testes unitários:** lógica pura, DTOs, services, repositories e controllers isolados sem árvore de widgets nem dispositivo.
  - **Widget tests:** renderização e interação com componentes Flutter via `testWidgets`.
  - **Testes de integração:** fluxos ponta a ponta ou integração real em `integration_test/` ou com persistência/rede real.
- Em cenários assíncronos, aguardar `Future`s, `Stream`s ou condições observáveis de forma determinística; evitar `Future.delayed` arbitrário como mecanismo de sincronização.

---

## 4. Pré-condições para `Test Execution` (quando autorizado)

- Selecionar o comando compatível com o tipo de projeto e versionamento vigente (`flutter test`, `fvm flutter test` ou `dart test`, com caminho específico quando aplicável).
- **Não executar** resolução de dependências (`flutter pub get`), geração de código (`build_runner`) ou execução de testes sem autorização específica para cada operação necessária.
- Verificar se há divergência ou indefinição conhecida na versão do SDK (ex.: restrição de `pubspec.yaml` conflitante com documentação local); em caso de incerteza não resolvida, registrar o bloqueio (`fail-closed`) antes de executar.
- Garantir que testes unitários executados não dependam de endpoints reais (`fis-service`, `gal-service`, `eon-service`), banco local compartilhado ou credenciais.
