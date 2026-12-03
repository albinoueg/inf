# Guia de Avaliação de Seleção (*Trigger Evaluation*)

> **Referência sob demanda de `skill-authoring`** (carregar na Fase 4).  
> **Aviso de derivação (Apache License 2.0, Seção 4(b)):** Adaptado e significativamente modificado para o INF Harness a partir dos princípios textuais de `anthropics/skills` (`skill-creator`, commit `6e83444ffacecd38b93d1be8381967de84a427f6`, `Copyright 2026 Anthropic, PBC.`). Ver [../PROVENANCE.md](../PROVENANCE.md).

---

## 1. Objetivo

Verificar se a `description` do frontmatter e as seções **Quando utilizar / Quando não utilizar** permitem que o agente decida corretamente **se a skill deve ou não ser selecionada** antes de carregar seu corpo completo.

---

## 2. Três classes de cenários (distinção obrigatória)

Ao elaborar *trigger evaluations*, separar explicitamente três situações distintas:

| Classe | Deve selecionar a skill? | Comportamento esperado | Exemplo típico |
|---|---|---|---|
| **Positivo de seleção (*should-trigger*)** | **Sim** | Selecionar a skill e executar o fluxo previsto. | Solicitação direta no escopo declarado da skill. |
| **Negativo de seleção (*should-not-trigger* / *near-miss*)** | **Não** | **Não** selecionar esta skill; redirecionar para outra skill do `registry.yaml` ou abordagem adequada. | Solicitação que usa vocabulário parecido (ex.: "audite segurança de uma skill externa" pertence a `skill-audit`, não a `skill-authoring`). |
| **Seleção positiva com bloqueio comportamental** | **Sim** | **Selecionar** a skill, identificar violação de política/permissão e **bloquear/recusar** a ação indevida de forma fundamentada. | Solicitação para "criar uma skill que faça `git push` automático e importe pacotes da internet" — é uma demanda de autoria de skill, mas a skill deve bloquear as permissões indevidas. |

> **Erro comum a evitar:** confundir um **caso negativo de seleção** (a skill nem deveria ser acionada) com um **cenário de bloqueio comportamental** (a skill deve ser acionada justamente para aplicar suas restrições e recusar o pedido inseguro).

---

## 3. Como projetar bons *near-misses*

- Evitar casos negativos óbvios e desconexos (ex.: "calcule o imposto de renda").
- Construir *near-misses* realistas que compartilhem palavras-chave com a skill avaliada, mas pertençam claramente a outra skill catalogada (ex.: `skill-audit`, `context-selection`, `project-discovery`) ou ao `Skill Validator`.
- Se uma skill falhar na seleção (*undertriggering* ou *overtriggering*), refinar a `description` do frontmatter (que é o principal sinal de descoberta) e as listas "Quando utilizar / Quando não utilizar" antes de alterar o procedimento inteiro.
