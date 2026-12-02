# EON (Economia Online) — Convenções de Código

> **Estado da descoberta:** `completed` | **Revisão humana:** `pending`  
> **Projeto ID (`workspace.yaml`):** `eon`  
> **Última inspeção:** `2026-12-02` | **Commit:** `4ab4c87a806c215ed1575ec199da73d444dcf95f` (`master`, working tree `clean`)

## 1. Estrutura de pacotes / pastas

- **Pacote Dart (`confirmed`):** `eon` (`package:eon/...`).
- **Organização observada (`confirmed`):** `lib/updated_app/` dividido em `funcionalidade/{area_publica,area_restrita}` e `infraestrutura/`, coexistindo com `lib/app/core/` legado. Codificação UTF-8, `CRLF`.

## 2. Nomenclatura

- **Arquivos (`confirmed`):** predominantemente `snake_case` em português (`inicio_page.dart`, `usuario_autenticado_impl.dart`), com exceções legadas em `PascalCase` (`DioClientAgendamento.dart`, `EonHttpException.dart`, `EonExceptionAgendamento.dart`) e typo de extensão dupla (`pagina_em_construcao_page.dart.dart`).
- **Estado / Controllers (`confirmed`):** classes `ChangeNotifier` usam o prefixo `Bloc*` (`BlocLogin`, `BlocConsultaPlaca`), embora usem `provider` e não `flutter_bloc`.
- **Singletons (`confirmed`):** prefixo `Singleton*` (`SingletonAutenticacao`, `SingletonDadosBiometria`, `SingletonInicializacao`).
- **Repositórios e Serviços (ex.: `fis/consulta_placa`):** interfaces + implementações `*_impl.dart` (`ConsultaPlacaRepositoryImpl`, `ConsultaPlacaServiceImpl`).

## 3. Padrões de implementação

- **Tratamento de exceções e erros (`confirmed`):** exceções customizadas (`EonHttpException`, `EonExceptionAgendamento`, `NotFoundException`, `ConsultaPlacaException`, `CadastroPlacasValidationException`) e diálogos via `AlertaGeral`; há blocos `catch` vazios em `http_client_login.dart#L74-L97` (`TF-044`).
- **Logging (`confirmed`):** `270` chamadas `print(...)` em `lib/` (incluindo URLs e corpos HTTP em `http_client.dart#L99-L103`). Regras locais (`.agents/rules/` e `docs/projeto.md#L33`) orientam uso de log estruturado em código novo.
- **Validação e serialização (`confirmed`):** validações manuais em `infraestrutura/validator/`, `cpf_cnpj_validator`, `brasil_fields`, `form_field_validator`; serialização JSON manual (`dart:convert`), além de adapter gerado `usuario_autenticado_bean.g.dart` para Hive.
- **Injeção de dependências (`confirmed`):** `MultiProvider` raiz (`Providers.resources()`), `GetIt` para `LocalAuthenticationService`, singletons manuais e injeção por construtor em repositórios mais recentes (ex.: `ConsultaPlacaRepositoryImpl(client: client)` para testabilidade).

## 4. Estilo e formatação

- **Ferramentas de lint configuradas (`confirmed`):** `flutter_lints: ^2.0.3` declarado em `pubspec.yaml#L86`, porém **`analysis_options.yaml` não existe na raiz** (apenas dentro de `packages/simple_rsa3-2.0.2/`).

## 5. Evidências e pendências

- Evidências: `lib/main.dart`, `providers.dart`, `http_client.dart`, `http_client_login.dart`, `DioClientAgendamento.dart`, `consulta_placa_repository_test.dart`, `pubspec.yaml` e varredura em `509` arquivos Dart (commit `4ab4c87a806c215ed1575ec199da73d444dcf95f`).
- Respeitar as regras locais válidas em `.agents/rules/` (conforme `ADR-0003`) sem introduzir refatorações fora de escopo.
