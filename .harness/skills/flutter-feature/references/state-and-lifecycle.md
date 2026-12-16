# Gerenciamento de Estado, Ciclo de Vida Assíncrono e Contexto Offline-First (Flutter)

> **Referência sob demanda de `flutter-feature`** (carregar na Etapa 3 ao definir estado, fluxos assíncronos, ciclo de vida e comportamento *offline-first*).

---

## 1. Gerenciamento de estado

- Identificar a abordagem efetivamente usada no projeto (ex.: `Provider`/`ChangeNotifier`, `GetIt` pontual, singletons existentes ou bindings por módulo) e segui-la integralmente.
- Respeitar escopos e ciclos de vida dos provedores/controllers, distinguindo:
  - **Estado efêmero:** local ao widget (ex.: abas, foco, controle de texto).
  - **Estado de feature:** restrito ao fluxo ou módulo da funcionalidade.
  - **Estado compartilhado:** consumido por múltiplas telas/módulos (alterar com cautela avaliando impactos laterais).
- Evitar misturar lógica de negócio diretamente na camada de apresentação quando o padrão do projeto mantém essa separação.
- **Não migrar** `Provider`, `Riverpod`, `GetIt`, `BLoC` ou outras soluções de gerenciamento de estado automaticamente.

---

## 2. Estados da interface e operações assíncronas

Considerar proporcionalmente à funcionalidade os estados relevantes da interface:

- **Loading:** indicador claro durante operações assíncronas, evitando travamento ou ações duplicadas.
- **Success:** apresentação consistente dos dados retornados ou confirmação da ação.
- **Empty:** retorno explícito e orientativo quando não houver registros.
- **Error:** tratamento seguro de falhas sem expor detalhes sensíveis ou *stack traces*, com orientação de recuperação quando aplicável.
- **Disabled:** controle de ações indisponíveis por pré-condição, permissão ou execução em andamento.
- **Offline:** indicação e comportamento adequados quando a operação depender de conectividade ou operar em modo desconectado.

### Checklist de ciclo de vida e concorrência

- **Descarte de recursos (propriedade estrita):** descartar em `dispose()` (ou no ciclo equivalente do controller/viewmodel) **somente os recursos de propriedade do próprio widget ou controller** (`TextEditingController`, `FocusNode`, `ScrollController`, `StreamSubscription`, `Timer` e listeners locais), preservando recursos compartilhados/injetados e respeitando seus respectivos ciclos de vida.
- **`BuildContext` após operações assíncronas:** verificar `mounted` (ou `context.mounted` quando compatível com a versão real de Flutter/Dart do projeto) antes de usar `BuildContext` após `await` (navegação, `ScaffoldMessenger`, diálogos).
- **Submissões e requisições duplicadas:** bloquear ou desabilitar gatilhos concorrentes durante operações críticas de escrita/envio.
- **Concorrência e inconsistência de estado:** evitar que respostas assíncronas fora de ordem sobrescrevam estado mais recente ou notifiquem listeners após descarte do controller.

---

## 3. Contexto *offline-first* (quando confirmado no projeto)

Aplicar somente quando o perfil técnico e o código do projeto confirmarem operação *offline-first* (não presumir que todo projeto Flutter do INF possui SQLite ou sincronização):

- **Persistência local:** preservar os mecanismos, DAOs e modelos locais existentes, mantendo separação entre modelos locais e payloads de rede quando adotada no projeto.
- **Disponibilidade offline:** verificar quais dados precisam estar disponíveis sem conectividade e como a interface sinaliza pendência ou ausência de dados locais.
- **Filas e estados de sincronização:** respeitar filas existentes, estados de envio/pendência e gatilhos de sincronização sem criar mecanismos paralelos conflitantes.
- **Falhas parciais:** identificar efeitos de falha intermediária entre gravação local, enfileiramento e sincronização remota, preservando consistência e idempotência.
- **Fronteiras proibidas no escopo de `flutter-feature`:** não alterar silenciosamente protocolos de sincronização, schemas SQLite/migrations ou contratos de backend — registrar tais necessidades e encaminhá-las para fluxo separado autorizado.
