# Protocolo de Deep Review

> **Referência sob demanda de `code-review` (`v0.2.0`)** — carregar **somente** quando o modo `Deep Review` for explicitamente solicitado ou autorizado pelo coordenador humano.

---

## 1. Quando utilizar `Deep Review` vs. `Standard Review`

- **`Standard Review` (padrão):** um único agente realiza preparação compartilhada do escopo Git/contexto e executa os eixos aplicáveis em etapas distintas. Adequado para revisões cotidianas e rápidas.
- **`Deep Review` (sob solicitação/autorização explícita):** utilizado em alterações complexas, críticas ou de alto impacto contratual, empregando subagentes especializados e independentes (um por eixo aplicável) quando o executor suportar subagentes.

---

## 2. Composição de subagentes especializados (`read-only`)

Quando o executor suportar subagentes independentes, o coordenador executa primeiro a **Etapa 1 (Preparação compartilhada)** uma única vez e delega em contexto separado:

1. **Revisor Técnico (*Technical Review*):** focado em bugs, regressões, segurança, compatibilidade, contratos, consumidores e lacunas de testes.
2. **Revisor de Padrões (*Standards Review*):** focado em convenções documentadas, arquitetura vigente e heurísticas de manutenibilidade ([code-smells.md](code-smells.md)).
3. **Revisor de Especificação (*Specification Review*):** acionado **somente** quando houver fonte autorizada de requisitos ([specification-review.md](specification-review.md)).

### Pacote mínimo entregue a cada subagente

Para evitar múltiplas leituras indiscriminadas do workspace e exposição desnecessária, cada subagente deve receber apenas:

- Projeto alvo (`project_id`), escopo Git exato e **revisões efetivamente inspecionadas** (mantendo separação clara entre commits e *working tree*).
- **Escopo de acesso permitido** (caminhos/repositórios autorizados para leitura, sem leitura indiscriminada).
- Lista enxuta dos caminhos de contexto já selecionados via `context-selection`.
- **Fontes autorizadas de especificação** necessárias ao subagente de *Specification Review* (quando aplicável).
- Políticas de segurança e Git aplicáveis (`.harness/rules/security.md`, `.harness/rules/git.md`, `.harness/rules/cross-project.md` se aplicável).
- Responsabilidade delimitada exclusivamente ao seu eixo e referência sob demanda correspondente.
- Restrições explícitas de modo estritamente `read-only` (sem escrita, sem rede, sem comandos destrutivos, sem credenciais).
- Formato esperado de achados (ID, eixo, categoria, severidade, estado de certeza, evidência localizada, regra/requisito, impacto e recomendação).

---

## 3. Consolidação obrigatória pelo coordenador

Após receber os retornos dos subagentes, o coordenador deve:

1. **Preservar a separação dos eixos** no relatório final (um eixo sem achados não oculta problemas encontrados em outro).
2. **Deduplicar achados repetidos:** se dois eixos apontarem o mesmo defeito, manter o achado completo no eixo principal e referenciar seu ID no eixo secundário.
3. **Resolver ou registrar contradições:** verificar diretamente as evidências citadas quando houver divergência entre revisores (se não puder resolver estaticamente, registrar como `pending-verification`).
4. **Verificar evidências críticas:** confirmar localização (`path#L..` ou `<commit>:<path>#L..`) e rigor inferencial antes de consolidar achados de severidade Alta ou Crítica.

---

## 4. Fallback sequencial e limites de segurança

- **Indisponibilidade de subagentes:** executar os três eixos sequencialmente no agente principal (mantendo etapas distintas e a mesma estrutura de relatório) e declarar explicitamente no *Resumo da revisão* a modalidade efetivamente executada (`Deep Review — fallback sequencial`). **Nunca** simular paralelismo nem declarar subagentes utilizados quando não foram executados.
- **Limites de segurança:**
  - A delegação a subagentes **não amplia permissões** do agente nem flexibiliza `AGENTS.md`, `security.md` ou `git.md`.
  - A separação de contexto entre subagentes **não constitui isolamento de sistema operacional** (não é sandbox computacional).
  - Não repassar credenciais, segredos ou dados sensíveis nos prompts dos subagentes.
