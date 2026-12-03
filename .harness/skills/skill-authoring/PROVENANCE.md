# Procedência e Licenciamento — `skill-authoring`

> **Aviso de derivação e modificação (Apache License 2.0, Seção 4(b)):**  
> A meta-skill `skill-authoring` (`.harness/skills/skill-authoring/`) é uma **adaptação textual controlada (`origin: adapted`)** e significativamente modificada para o INF Harness a partir dos princípios metodológicos textuais da skill `skill-creator` (`anthropics/skills`), sob licença **Apache-2.0**.

---

## 1. Identificação da obra original de referência

- **Repositório oficial:** `https://github.com/anthropics/skills`
- **Organização / Autor:** Anthropic, PBC (`Copyright 2026 Anthropic, PBC.`)
- **Skill original:** `skill-creator`
- **Caminho upstream:** `skills/skill-creator`
- **Revisão Git fixada (commit SHA-1):** `6e83444ffacecd38b93d1be8381967de84a427f6` (commit datado de `2026-12-01`)
- **Hash canônico da cópia isolada inspecionada no Skills Lab:** `sha256:e2ced2d685f49dac6e9a901a60e169179d64b53a172143cb5a583fe67af2e2b5`
- **Licença original:** `Apache-2.0` — cópia integral preservada em [LICENSE.txt](LICENSE.txt) (extraída de `skills/skill-creator/LICENSE.txt`, SHA-256 `bc6b3af2f331cbc7fb0da1344efb2cbe5877a31498b4d70dbc7000f3405a1362`).
- **Observação de avisos:** `THIRD_PARTY_NOTICES.md` na raiz do repositório upstream foi inspecionado e não continha menções aplicáveis à `skill-creator`; nenhum arquivo `NOTICE` específico existe em `skills/skill-creator/`.
- **Importação em vendor:** **Não realizada.** A candidata original não foi importada em `.harness/vendor/skills/` nem registrada em `.harness/vendor/skills.lock.yaml`, pois a decisão humana aprovou exclusivamente adaptação textual controlada (`origin: adapted`).

---

## 2. Conformidade com a Apache License 2.0

- **Seção 4(a):** cópia integral da Apache License 2.0 preservada em [LICENSE.txt](LICENSE.txt).
- **Seção 4(b):** avisos proeminentes de modificação incluídos neste documento, em [SKILL.md](SKILL.md) e nos arquivos derivados em `references/`.
- **Seção 4(c):** preservação integral da atribuição original (`Copyright 2026 Anthropic, PBC.`).
- **Seção 6 (Marcas):** nenhuma utilização indevida de marcas da Anthropic; referências limitam-se à descrição factual da procedência.

---

## 3. Princípios metodológicos aproveitados

Da metodologia textual da `anthropics/skill-creator` (combinada às convenções de governança do INF Harness após o experimento `skill-creator-pilot`, concluído com status `completed-with-limitations`), foram aproveitados e adaptados:

1. Captura de intenção e definição explícita de escopo antes da redação.
2. Definição clara de entradas, saídas, pré-condições e casos de borda.
3. *Progressive disclosure* em três níveis (`registry`/frontmatter → `SKILL.md` enxuto → `references/` sob demanda).
4. Responsabilidade única com distinção explícita entre "quando utilizar" e "quando não utilizar".
5. Estilo imperativo, explicação do "porquê" técnico e *Principle of Lack of Surprise*.
6. Separação entre avaliação de seleção (*trigger evaluation*, incluindo *near-misses*) e avaliação comportamental (*behavioral evaluation*).
7. Formulação de asserções atômicas e verificáveis (`PASS`/`FAIL`/`UNKNOWN`) focadas em substância e poder discriminante.
8. Refinamento iterativo baseado em falhas concretas observadas durante o uso.

---

## 4. Principais modificações realizadas para o INF Harness

- Reorganização em **cinco fases pragmáticas** (`Discovery`, `Design`, `Authoring`, `Validation`, `Delivery`) integradas a `.harness/skills/_templates/SKILL.md`, `.harness/skills/registry.yaml`, `context-selection`, `skill-audit` e `Skill Validator`.
- Adoção de **governança proporcional ao risco em 3 níveis** (Simplificado, Controlado e Rigoroso), evitando burocracia excessiva para skills internas de baixo risco e reforçando controles para skills de maior risco.
- Simplificação da metodologia de avaliação padrão para poucos casos representativos com cenário negativo, sem exigir experimentos multi-grupo, avaliações cegas ou benchmarks estatísticos por padrão.
- Incorporação explícita de *evidence grounding*, estados de certeza (`confirmed`, `inferred`, `pending-verification`, `unknown`, `conflicting`, `stale`), *Quality Gates* declarativos (*fail-closed*), restrições de menor privilégio e exigência de revisão humana obrigatória.
- Remoção total de qualquer acoplamento a fornecedor único de IA ou runtime automático (`runtime_enabled: false`).

---

## 5. Componentes explicitamente excluídos (não incorporados)

Nenhum dos componentes abaixo da candidata original foi copiado, adaptado ou incorporado:

- Scripts Python originais (`scripts/*.py` e `eval-viewer/generate_review.py`).
- Integração ou chamadas à Claude CLI (`claude -p`, `.claude/commands/`, `CLAUDECODE`, `stream-json`).
- Visualizadores e editores HTML (`eval-viewer/viewer.html`, `assets/eval_review.html`).
- Servidores HTTP locais (`127.0.0.1:3117`) e gestão de processos (`lsof`, `nohup`, `kill`).
- CDNs e ativos externos (`SheetJS`, `Google Fonts`).
- Dependências externas não homologadas e empacotamento proprietário `.skill` (ZIP).
- Automações e instruções específicas de plataforma/fornecedor (Claude Code, Claude.ai, Cowork, `present_files`, consultas a MCPs).
