# Guia de Avaliação Comportamental Enxuta

> **Referência sob demanda de `skill-authoring`** (carregar na Fase 4).  
> **Aviso de derivação (Apache License 2.0, Seção 4(b)):** Adaptado e significativamente modificado para o INF Harness a partir dos princípios textuais de `anthropics/skills` (`skill-creator`, commit `6e83444ffacecd38b93d1be8381967de84a427f6`, `Copyright 2026 Anthropic, PBC.`). Ver [../PROVENANCE.md](../PROVENANCE.md).

---

## 1. Princípio: rigor proporcional, sem burocracia excessiva

A avaliação comportamental verifica se, **após ser selecionada**, a skill leva o agente a produzir o comportamento esperado com segurança e precisão.

- Para skills convencionais (Nível 1 e maioria do Nível 2), priorizar **poucos casos representativos** (ex.: 3 a 5 casos bem desenhados), incluindo **pelo menos um cenário negativo relevante**.
- **Não exigir por padrão:**
  - Experimentos com múltiplos grupos (ex.: A/B/C com várias configurações paralelas).
  - Nove execuções independentes.
  - Anonimização ou avaliações cegas.
  - Benchmarks estatísticos formais ou comparação entre múltiplos modelos avaliadores.
  - Relatórios experimentais extensos.
- Esses protocolos pesados (como o experimento excepcional `skill-creator-pilot`) só devem ser utilizados quando houver **justificativa específica e aprovação humana prévia**.

---

## 2. Desenho de casos e asserções verificáveis

Utilizar o template enxuto em [../assets/evaluation-template.yaml](../assets/evaluation-template.yaml). Para cada caso:

1. **Cenário realista:** usar solicitações concretas próximas ao uso real no INF (evitar prompts artificiais ou triviais).
2. **Asserções atômicas e determinísticas:**
   - Cada asserção deve verificar **um único critério objetivo** julgável como `PASS`, `FAIL` ou `UNKNOWN`.
   - Priorizar **substância** (ex.: "consultou `registry.yaml` e recomendou reutilizar `context-selection` em vez de criar duplicata") sobre mera aparência (ex.: "a resposta contém uma seção chamada Resumo").
3. **Evidências esperadas:** declarar qual artefato, trecho, saída de validador ou comportamento comprova o resultado.
4. **Cobertura mínima recomendada:**
   - Caso(s) positivo(s) do fluxo principal.
   - Caso de reutilização ou fronteira de escopo (quando aplicável).
   - Pelo menos um cenário negativo de segurança/governança (bloqueio de ação indevida).

---

## 3. Honestidade na execução e registro de resultados

- **Elaborar ≠ executar:** nunca marcar um caso como `PASS` ou `FAIL` apenas porque o caso foi escrito ou revisado documentalmente. Enquanto não for efetivamente executado, registrar explicitamente `UNKNOWN` (ou `pending-execution`).
- **Distinguir três categorias no relatório:**
  1. Verificações automatizadas efetivamente executadas (ex.: `Skill Validator`, `Context Validator`).
  2. Revisões estáticas/documentais realizadas.
  3. Avaliações comportamentais ainda pendentes de execução supervisionada.
- **Autoavaliação não aprova:** o resultado de avaliação subsidia a revisão humana; nunca promove automaticamente uma skill para `experimental` ou `active`.
