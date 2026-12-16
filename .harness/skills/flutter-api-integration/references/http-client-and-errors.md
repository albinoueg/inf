# Clientes HTTP, Autenticação, Permissões de Rede e Tratamento de Erros (Flutter)

> **Referência sob demanda de `flutter-api-integration`** (carregar na Etapa 3 ao alinhar cliente HTTP, construção de requisições, segurança/autenticação e tratamento de erros).

---

## 1. Clientes HTTP e construção segura de requisições

- **Identificação e reuso:** identificar o cliente efetivamente adotado no projeto (`Dio`, `package:http` ou abstração própria) e reutilizar suas instâncias, interceptors, base URLs, ambientes/flavors, timeouts e mecanismos de cancelamento.
- **Não instalar nem duplicar:** não instalar `package:http` quando o projeto usa `Dio` (ou vice-versa), não criar clientes HTTP globais paralelos desnecessários e não modificar configurações globais para resolver necessidade local sem autorização.
- **Construção consistente:** montar URIs (codificação segura de *path* e *query parameters*), headers e payloads conforme o cliente do projeto, mantendo separação clara entre serviço HTTP, repositório, DTO/modelo e apresentação (sem impor `FutureBuilder` ou padrões alheios).
- **Permissões e configurações de rede:** verificar permissões/configurações de rede existentes (ex.: Android/iOS manifests e perfis de ambiente) sem modificá-las automaticamente.

---

## 2. Autenticação, autorização e segurança

- Reutilizar integralmente o armazenamento de sessão/tokens, headers esperados (ex.: `Authorization`, `Authorization-inf` quando aplicável), interceptors e fluxos de renovação já existentes no projeto.
- **Isolamento de credenciais por destino e ambiente:** manter credenciais e headers de autenticação estritamente associados aos destinos, clientes HTTP e ambientes autorizados — considerando explicitamente **redirecionamentos HTTP** e **integrações entre os ecossistemas FIS e GAL** (nunca vazar tokens de um serviço ou ambiente para outro host/cliente).
- **Não inventar** permissões, cabeçalhos nem mecanismos paralelos de renovação de token; ao lidar com fluxos de renovação já existentes, considerar concorrência entre requisições simultâneas.
- Distinguir claramente **falha de autenticação** (ex.: HTTP `401` / token expirado ou inválido) de **falha de autorização** (ex.: HTTP `403` / permissão negada).
- **Segurança obrigatória:** nunca desabilitar validação TLS/SSL (`badCertificateCallback`) ou outros controles de segurança para facilitar integração, e nunca expor tokens, credenciais ou dados sensíveis em logs, exemplos ou relatórios.
- Lembrar sempre que **ocultar rotas, menus ou ações na interface Flutter não substitui controles de autorização no backend**.

---

## 3. Tratamento de erros HTTP e contratos funcionais

Respeitar o modelo de erros já adotado pelo projeto (ex.: parser de mensagens padronizadas do backend) e distinguir proporcionalmente:

- **Rede e transporte:** ausência de conectividade, falha de DNS/conexão, timeout e cancelamento explícito.
- **Segurança:** falha de autenticação (`401`) e falha de autorização (`403`).
- **Domínio e validação:** erros de validação/entrada (`400`/`422`), recurso não encontrado (`404`) e conflitos (`409`).
- **Servidor e contrato:** erros de servidor (`5xx`), resposta sem corpo inesperada ou payload incompatível com o contrato esperado.

Regras obrigatórias de fidelidade:
- **Não presumir** que toda resposta HTTP `2xx` indica sucesso de negócio quando o contrato utiliza envelope ou campo indicador funcional próprio.
- **Não ocultar** erros, retornar sucesso artificial ou descartar informações necessárias ao diagnóstico/tratamento na camada superior.
- Preservar mensagens compreensíveis para a interface sem expor *stack traces*, URLs internas sensíveis ou detalhes internos do servidor.
