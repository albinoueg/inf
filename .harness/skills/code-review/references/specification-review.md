# Guia de Specification Review

> **Referência sob demanda de `code-review` (`v0.2.0`)** — carregar na Etapa 4 (*Specification Review*) somente quando houver fonte autorizada de requisitos.

---

## 1. Fontes aceitas e limites de acesso

Aceitar exclusivamente fontes disponibilizadas no workspace autorizado ou fornecidas diretamente pelo desenvolvedor:

- Descrição da atividade informada diretamente no prompt.
- Critérios de aceitação listados pelo desenvolvedor.
- Documento Markdown ou especificação local autorizada vinculada à tarefa.
- Conteúdo textual de atividade Redmine ou GitLab **colado ou fornecido explicitamente pelo usuário**.

**Restrições obrigatórias:**

- Referências a tickets ou MRs em mensagens de commit (ex.: `#123`, `!45`) servem apenas para rastreabilidade; **nunca** autorizam acesso à rede, APIs ou issue trackers externos.
- **Nunca** presumir que uma mensagem de commit representa a especificação completa da atividade.
- **Nunca** inventar requisitos não presentes nas fontes fornecidas.

---

## 2. Tratamento de especificação ausente ou parcial

- **Especificação ausente:** não interromper a revisão. Concluir normalmente *Technical Review* e *Standards Review* e registrar a seção *Specification Review* como **`not-evaluated`**, explicando que nenhuma fonte de requisitos foi fornecida ou disponibilizada localmente.
- **Especificação parcial:** avaliar **exclusivamente** os requisitos e critérios disponíveis, registrando explicitamente as lacunas de especificação na seção de limitações e marcando itens dependentes de informação ausente como `pending-verification`.

---

## 3. Dimensões de verificação

Confrontar cada requisito verificável com o código efetivamente inspecionado no escopo Git autorizado:

1. **Requisitos corretamente implementados:** confirmar atendimento com evidência localizada no código (`path#L..` ou `<commit>:<path>#L..`).
2. **Requisitos ausentes no diff vs. atendidos por código preexistente:** antes de classificar um requisito como ausente, verificar se ele já é atendido por código preexistente relacionado ao fluxo alterado; quando não houver evidência suficiente para confirmar ou descartar atendimento preexistente, classificar explicitamente como **`pending-verification`** (não presumir ausência nem atendimento).
3. **Requisitos parcialmente implementados:** atendimento incompleto de fluxos, validações, regras de negócio ou casos de borda previstos.
4. **Interpretações incorretas:** comportamento implementado que diverge do que foi solicitado na especificação.
5. **Alterações fora do escopo vs. mudanças tecnicamente necessárias:**
   - **Alteração fora do escopo (*scope creep*):** mudanças de comportamento, refatorações amplas ou novos recursos sem vínculo com a atividade e sem justificativa técnica.
   - **Mudança tecnicamente necessária:** ajustes de suporte indispensáveis para viabilizar o requisito com segurança (ex.: ajuste de mapeamento, tratamento de erro ou compatibilidade de tipo), que **não** devem ser confundidos com desvio de escopo.

---

## 4. Formato de rastreabilidade

Para cada divergência encontrada no eixo *Specification Review*:

- Associar explicitamente o **trecho/identificador do requisito** à **evidência localizada no código** (ou à declaração verificada de ausência no escopo inspecionado).
- Informar severidade, estado de certeza (`confirmed`, `inferred`, `pending-verification`), impacto funcional e recomendação objetiva.
- Não duplicar achados já registrados em *Technical Review* ou *Standards Review*; referenciar o ID original caso o mesmo problema viole também um requisito.
