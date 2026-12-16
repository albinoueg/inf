# Standards Review e Heurísticas de Manutenibilidade

> **Referência sob demanda de `code-review` (`v0.2.0`)** — carregar na Etapa 3 (*Standards Review*).

---

## 1. Hierarquia de fontes de padrões

Aplicar carregamento progressivo sem varredura indiscriminada de todo o repositório:

1. **Políticas globais e de domínio do INF** (`AGENTS.md`, `.harness/rules/`, `projects/{domain}/AGENTS.md`).
2. **Context Repository do projeto** (`.harness/context/projects/{project_id}/CONVENTIONS.md`, `ARCHITECTURE.md`, `AGENTS.md`, `PROFILE.yaml`).
3. **Documentos vigentes do próprio repositório** (apenas quando pertinentes ao escopo da alteração, como `CONTRIBUTING.md` ou guias arquiteturais locais referenciados).
4. **Heurísticas gerais de manutenibilidade** (Seção 3 abaixo), aplicadas **somente quando não conflitarem** com regras ou decisões arquiteturais válidas do projeto.

> **Regra de precedência:** uma convenção ou decisão arquitetural documentada e válida do projeto **sempre prevalece** sobre heurísticas genéricas (respeitando a hierarquia de políticas do Harness).

---

## 2. Classificação obrigatória em três categorias

Todo item observado no eixo *Standards Review* deve ser enquadrado explicitamente em uma das três categorias:

| Categoria | Estado de certeza típico | Deve reportar? | Exemplo |
|---|---|---|---|
| **1. Violação comprovada de regra documentada** | `confirmed` | **Sim** (citar arquivo + regra exata) | Desvio de arquitetura em camadas ou convenção obrigatória documentada em `CONVENTIONS.md` / `ARCHITECTURE.md`. |
| **2. Possível problema de manutenibilidade (heurística)** | `inferred` *(nunca `confirmed` apenas por heurística)* | **Sim, quando houver impacto real** | Complexidade ou duplicação relevante introduzida no diff que dificulta evolução ou eleva risco de regressão. |
| **3. Preferência estilística sem impacto técnico relevante** | — | **Não reportar** | Formatação cosmética, preferência pessoal de sintaxe ou itens já verificados por linters/compiladores sem impacto demonstrável. |

---

## 3. Heurísticas de manutenibilidade (sinais para avaliação crítica)

Avaliar apenas no escopo alterado, sempre como **sinal heurístico** (`inferred`) e nunca como defeito confirmado isolado:

- **Nomenclatura opaca:** identificadores de classes, métodos ou variáveis que ocultam intenção ou contradizem o vocabulário do domínio.
- **Duplicação estrutural relevante:** repetição não trivial de regras de negócio ou validações em múltiplos pontos do diff que deveria convergir para um ponto único de manutenção.
- **Complexidade acidental e ramificações repetidas:** fluxos excessivamente aninhados ou cadeias repetidas de condicionais sobre o mesmo critério quando polimorfismo ou tabela de mapeamento simplificaria a evolução.
- **Acoplamento excessivo e responsabilidade dispersa:** classe/módulo assumindo responsabilidades desconexas, manipulando excessivamente dados internos de outros componentes ou exigindo alterações espalhadas para uma única regra.
- **Abstrações especulativas ou camadas redundantes:** interfaces, parâmetros, flags ou delegadores sem uso concreto na tarefa atual que aumentam indireção sem ganho real.
- **Modelagem inadequada de conceitos de domínio:** uso recorrente de tipos primitivos ou grupos repetidos de parâmetros soltos para representar conceitos críticos do domínio (ex.: identificadores, filtros compostos ou estados).
- **Navegação encadeada profunda e herança inadequada:** cadeias longas de chamadas atravessando múltiplos objetos internos ou uso de herança quando composição preservaria melhor o encapsulamento.

---

## 4. Limites do eixo

- Não duplicar achados já registrados no *Technical Review* (se um problema arquitetural causar bug ou falha de segurança, registrar o defeito no eixo técnico e apenas referenciar seu identificador no *Standards Review*).
- Não sugerir modernizações ou padrões incompatíveis com as versões reais da aplicação registradas no `PROFILE.yaml` (ex.: recursos de Java superior a 8 ou APIs indisponíveis na versão de Flutter/Dart do projeto).
