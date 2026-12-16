# Princípios de Qualidade e Antipadrões de Testes Unitários

> **Referência sob demanda de `unit-testing`** (carregar nas Etapas 2 e 3 durante `Test Planning`, `Test Authoring` e interpretação de resultados em `Test Execution`).

---

## 1. Princípios obrigatórios de qualidade

### 1.1 Comportamentos e contratos

- Priorizar comportamentos observáveis por meio das interfaces públicas da unidade sob teste.
- Evitar dependência desnecessária de métodos privados, estado interno ou sequência exata de chamadas entre métodos auxiliares.
- Verificar interações com colaboradores apenas quando a interação fizer parte do contrato observável ou representar efeito colateral relevante na fronteira (ex.: persistência esperada, envio de evento, registro obrigatório).
- Considerar que uma refatoração comportamentalmente equivalente não deve invalidar testes bem desenhados; quando testes quebram após refatoração equivalente, reavaliar se estavam acoplados a detalhes de implementação.

### 1.2 Independência dos resultados esperados

- Não utilizar o próprio código sob teste nem replicar o mesmo algoritmo de produção para calcular o valor esperado.
- Determinar resultados esperados a partir de regras de negócio confirmadas, especificações funcionais, valores calculados independentemente ou fontes de referência confiáveis.
- Em cálculos monetários e fiscais, verificar explicitamente precisão decimal, escala e estratégia de arredondamento aplicável.
- Nunca alterar expectativas ou fixtures de forma automática apenas para tornar um teste verde sem validar a justificativa funcional da mudança.

### 1.3 Clareza e organização

- Utilizar nomes descritivos que expressem cenário e comportamento esperado, respeitando as convenções de nomenclatura já adotadas no projeto.
- Priorizar um comportamento coerente por teste, sem impor arbitrariamente o limite de uma única asserção quando múltiplas asserções validam o mesmo resultado comportamental.
- Estruturar cada caso de teste seguindo **Arrange, Act, Assert** (ou padrão equivalente vigente no projeto).
- Evitar lógica condicional, laços complexos ou cálculos desnecessários dentro do corpo dos testes; extrair construção repetitiva de cenários para auxiliares claros quando justificado.
- Utilizar testes parametrizados ou testes baseados em propriedades apenas quando suportados pelas dependências já existentes no projeto e adequados ao cenário.
- Manter cada teste independente, autocontido e legível durante a análise de falhas.

### 1.4 Determinismo

- Controlar dependências de relógio/tempo, aleatoriedade e execução assíncrona sempre que influenciarem o resultado.
- Não depender de rede, serviços corporativos, bancos de dados externos, relógio de parede não controlado ou credenciais em testes unitários.
- Evitar esperas fixas (*sleeps*) como mecanismo de sincronização.
- Aguardar operações assíncronas ou condições observáveis com limites (*timeouts*) apropriados e determinísticos.
- Evitar estado mutável compartilhado entre casos de teste e qualquer dependência da ordem de execução.
- Não modificar código de produção para introduzir pontos de injeção sem autorização específica em fluxo separado.

### 1.5 *Test doubles* e fixtures

- Preferir colaboradores reais quando forem simples, determinísticos, locais e seguros.
- Escolher mocks, stubs, spies ou fakes conforme a necessidade concreta do cenário, simulando dependências externas nas fronteiras apropriadas.
- Verificar que o código sob teste efetivamente consome a dependência injetada, evitando doubles desconectados do fluxo real.
- Representar nos *test doubles* as restrições relevantes dos contratos reais (campos obrigatórios, formatos, limites, erros previstos), evitando fakes excessivamente permissivos que ocultem defeitos.
- Evitar testes cujo único resultado verificado seja o comportamento previamente configurado nos próprios mocks.
- Construir fixtures mínimas, independentes, sanitizadas e representativas do cenário; não utilizar dados fiscais reais, dados pessoais ou credenciais.
- Reconhecer explicitamente quando a validação real do contrato exige teste de integração em vez de teste unitário.

### 1.6 Falhas e instabilidade

- Tratar caminhos de falha relevantes (erros de validação, exceções de domínio, respostas incompletas, indisponibilidade de colaborador) como comportamentos de primeira classe.
- Verificar resultados significativos: tipo/mensagem ou código de erro esperado, invariantes preservadas e efeitos colaterais aplicáveis.
- Não restringir a asserção à mera ausência de exceção quando existir um resultado observável mais específico.
- Não ocultar exceções ou pulos de asserção por meio de blocos `try/catch` silenciosos ou verificações condicionais que falham em sinalizar pré-condições ausentes.
- Registrar testes ignorados explicitamente com justificativa rastreável.
- Não repetir execuções indefinidamente até obter aprovação; identificar testes instáveis (*flaky*) e recomendar investigação da causa.
- Preservar falhas anteriormente observadas e nunca desativar ou remover testes sem autorização explícita e justificativa técnica.

---

## 2. Catálogo enxuto de antipadrões

Os critérios abaixo representam riscos técnicos contextualizados — não preferências cosméticas — e orientam tanto a criação quanto a revisão futura de testes:

| Antipadrão | Sintoma técnico | Risco principal | Direção corretiva |
|---|---|---|---|
| **Expectativa espelhada** | O teste reproduz a fórmula ou chama a lógica de produção para calcular o resultado esperado. | Defeitos na lógica passam despercebidos porque teste e produção erram juntos. | Derivar valores esperados de regras de negócio ou cálculos independentes. |
| **Eco de mocks** | O teste configura respostas de mocks e valida apenas essas mesmas respostas ou chamadas triviais. | Falsa sensação de segurança sem validar comportamento real da unidade. | Exercitar lógica real com colaboradores reais simples ou mover o cenário para teste de integração. |
| **Teste monolítico** | Um único caso verifica múltiplos comportamentos não relacionados em cadeia. | Diagnóstico difícil quando falha e mascaramento de verificações posteriores. | Separar em casos focados em um comportamento coerente por teste. |
| **Estado mutável compartilhado** | Fixtures ou campos estáticos/compartilhados são alterados entre testes. | Falhas intermitentes e dependência oculta da ordem de execução. | Criar estado isolado por teste usando inicialização e limpeza adequadas. |
| **Espera fixa arbitrária** | Uso de `Thread.sleep`, `Future.delayed` ou atrasos fixos para sincronização. | Lentidão desnecessária e falhas intermitentes sob carga variável. | Sincronizar por conclusão assíncrona explícita ou condição observável com limite. |
| **Retentativa para ocultar instabilidade** | Reexecutar testes falhos até ficarem verdes sem investigar a causa. | Mascaramento de condições de corrida, vazamento de estado ou defeitos reais. | Registrar a instabilidade (*flaky*), preservar a falha e investigar a causa raiz. |
| **Asserção superficial ou ausente** | Teste apenas invoca o método ou verifica somente que nenhuma exceção ocorreu. | Regressões funcionais permanecem invisíveis mesmo com a suíte verde. | Afirmar valores de retorno, transições de estado, erros esperados ou contratos de saída. |
| **Atualização cega de expectativas** | Alterar valores esperados ou snapshots para coincidir com a saída atual sem validar a regra. | Consolidação de regressões como comportamento esperado. | Confirmar a especificação/regra de negócio antes de revisar qualquer expectativa. |
| **Double não consumido** | Mock ou fake injetado não é efetivamente lido pelo caminho executado em produção. | Verificações desconectadas do código real, gerando testes vazios. | Confirmar no fluxo de produção o ponto de consumo da dependência injetada. |
| **Falha ou skip silencioso** | Exceções capturadas sem falha explícita ou asserções puladas silenciosamente por `if`. | Falsos positivos que ocultam quebra de pré-condição ou regressão. | Falhar explicitamente quando pré-condições não forem atendidas ou registrar skip com justificativa. |
