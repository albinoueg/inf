# Padrões de Arquitetura, Widgets, Navegação e Formulários (Flutter)

> **Referência sob demanda de `flutter-feature`** (carregar nas Etapas 2 e 3 durante o planejamento e a implementação controlada de funcionalidades Flutter).

---

## 1. Arquitetura e organização de features

- Inspecionar a estrutura real de diretórios do projeto (ex.: organização por áreas funcionais ou módulos com `views`, `viewmodels`, `services`, `repositories`) antes de propor novos arquivos.
- Respeitar a separação vigente entre apresentação, estado, domínio e dados conforme já praticado no repositório.
- **Não impor** Clean Architecture, MVVM, BLoC ou camadas especulativas inexistentes no projeto.
- Evitar abstrações prematuras: introduzir apenas classes, widgets ou serviços diretamente necessários à funcionalidade.

---

## 2. Widgets e componentes compartilhados

- Localizar e reutilizar componentes compartilhados, temas, estilos, tipografia e utilitários já existentes no projeto antes de criar novos widgets.
- Evitar duplicação de widgets visuais, botões, diálogos, cartões, máscaras ou temas.
- **Preservar APIs de componentes reutilizáveis:** não quebrar assinaturas nem alterar comportamento global de um componente compartilhado para atender uma necessidade local sem autorização explícita (preferir composição ou extensão local quando seguro).
- Considerar acessibilidade (semântica, contraste, áreas de toque, rótulos) e responsividade (tamanhos de tela, rolagem, teclado virtual) proporcionalmente à funcionalidade.

---

## 3. Navegação e permissões de acesso

- Utilizar exclusivamente o mecanismo de navegação já adotado no projeto (ex.: rotas nomeadas em `MaterialApp`, módulos de rotas ou `NavigatorKey` existente).
- Preservar convenções de passagem de parâmetros, retorno de resultado entre telas e comportamento do botão voltar.
- Considerar restrições e permissões de acesso já existentes no projeto antes de expor novas rotas ou entradas de menu; nunca inventar perfis ou ignorar guardas de acesso. **Ocultar elementos de interface, menus ou rotas no Flutter não substitui controles de autorização efetivos no backend.**
- **Não introduzir** novos frameworks ou pacotes de navegação (ex.: GoRouter, AutoRoute, Modular) sem autorização e fluxo apropriados.

---

## 4. Formulários e validações

- Reutilizar campos de formulário, máscaras, validadores e convenções de feedback visual já existentes.
- Tratar explicitamente estados habilitado/desabilitado, preenchimento inicial (edição vs. criação) e limpeza controlada de campos.
- Preservar gerenciamento adequado de foco (`FocusNode`), controladores (`TextEditingController`) e ciclo de vida do formulário.
- Considerar campos obrigatórios, formatos esperados, mensagens de erro claras e prevenção contra submissões repetidas enquanto uma ação estiver em andamento.
- **Não inventar regras de negócio** para validações: confirmar regras em fontes autorizadas ou registrar lacunas como `unknown`/`pending-verification`.
