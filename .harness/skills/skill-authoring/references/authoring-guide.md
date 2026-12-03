# Guia de Autoria e Governança Proporcional ao Risco

> **Referência sob demanda de `skill-authoring`** (carregar nas Fases 1, 2 e 3).  
> **Aviso de derivação (Apache License 2.0, Seção 4(b)):** Adaptado e significativamente modificado para o INF Harness a partir dos princípios textuais de `anthropics/skills` (`skill-creator`, commit `6e83444ffacecd38b93d1be8381967de84a427f6`, `Copyright 2026 Anthropic, PBC.`). Ver [../PROVENANCE.md](../PROVENANCE.md).

---

## 1. Quando criar uma skill vs. alternativas mais simples

Antes de criar uma nova skill em `.harness/skills/`, verificar:

1. **Já existe skill equivalente em `.harness/skills/registry.yaml`?** Se sim, reutilizar ou propor aprimoramento incremental na skill existente em vez de duplicar.
2. **O procedimento é realmente recorrente?** Tarefas pontuais ou únicas não justificam uma skill permanente.
3. **Trata-se de conhecimento técnico de aplicação?** Versões, dependências e arquitetura das aplicações pertencem ao Context Repository (`.harness/context/`), não a skills.
4. **Existe alternativa madura na comunidade?** Avaliar conforme `.harness/rules/external-skills.md` e auditar com `skill-audit` antes de decidir entre `native`, `community` ou `adapted`.

---

## 2. Governança proporcional ao risco (3 níveis)

Classificar sempre pelo **comportamento efetivo** da skill (operações que ela orienta ou executa), nunca apenas pelo nome ou origem. **Nenhum nível concede permissões adicionais ao agente.**

| Nível | Escopo típico | Fluxo obrigatório | Evidências mínimas |
|---|---|---|---|
| **Nível 1 — Simplificado** | Skills internas (`native`) de baixo risco, sem integrações externas, scripts executáveis ou operações sensíveis. | `criar → validar → revisar → aprovar` | `Skill Validator` (`exit 0`), revisão semântica e poucos casos representativos (positivo + negativo). |
| **Nível 2 — Controlado** | Adaptações externas (`adapted`), skills comunitárias textuais (`community`) ou procedimentos de impacto moderado (ex.: escrita controlada em documentação/contexto). | `verificar origem → auditar → adaptar ou importar → validar → testar → aprovar` | Procedência verificada, licença preservada, auditoria (`skill-audit`), `Skill Validator`, avaliação proporcional e revisão humana. |
| **Nível 3 — Rigoroso** | Skills que envolvam scripts executáveis, rede/integrações externas, credenciais, operações Git sensíveis, migrações de alto impacto, deploy ou acesso a ambientes corporativos sensíveis. | Revisão aprofundada + autorização específica + isolamento computacional adequado + validação controlada + aprovação humana formal. | Inspeção linha a linha de scripts, plano de isolamento computacional real, registro de riscos, validação controlada e aprovação explícita. |

> **Regra de escalonamento:** se uma skill originalmente classificada como Nível 1 passar a exigir escrita sensível, scripts ou rede, reclassificá-la imediatamente para Nível 2 ou Nível 3 antes de prosseguir.

---

## 3. Boas práticas de redação e *Progressive Disclosure*

1. **Frontmatter preciso (`name` e `description`):**
   - `name`: `kebab-case`, 1–64 caracteres, idêntico ao nome do diretório e ao `id` no `registry.yaml`.
   - `description`: explicar **o que** a skill faz e **quando** acioná-la (até ~100 palavras), evitando descrições genéricas demais (*overtriggering*) ou restritas demais (*undertriggering*).
2. **Corpo de `SKILL.md` enxuto:**
   - Seguir `.harness/skills/_templates/SKILL.md`.
   - Preferir frases imperativas, diretas e acionáveis, explicando o motivo técnico das regras críticas.
   - Evitar copiar conteúdo que já existe em `AGENTS.md`, `.harness/rules/` ou `.harness/context/`.
3. **Referências sob demanda (`references/` e `assets/`):**
   - Criar subdiretórios somente quando houver conteúdo detalhado que sobrecarregaria `SKILL.md`.
   - Referenciar cada arquivo no `SKILL.md` indicando **em qual fase/condição** deve ser carregado.
   - Não criar scripts executáveis sem necessidade comprovada e sem aplicar o Nível 3.
4. ***Principle of Lack of Surprise*:**
   - A skill deve fazer exatamente o que declara no objetivo e frontmatter, sem instruções ocultas, efeitos colaterais não anunciados ou atalhos que contornem revisão humana.
5. **Estados de certeza e evidências:**
   - Quando a skill produzir análises ou recomendações técnicas, exigir evidências (`path#locator`) e uso explícito de `confirmed`, `inferred`, `pending-verification`, `unknown`, `conflicting` ou `stale`.

---

## 4. Aprimoramento incremental de skills existentes

Ao evoluir uma skill a partir de problemas observados no uso real:

1. **Registrar o sintoma concreto:** qual erro, ambiguidade, falso positivo de seleção ou omissão ocorreu.
2. **Corrigir a causa estrutural:** ajustar a instrução, restrição ou critério de seleção para generalizar a correção, evitando remendos restritos a um único exemplo.
3. **Manter o texto enxuto:** remover instruções redundantes ou improdutivas.
4. **Revalidar:** rodar `Skill Validator`, atualizar casos de avaliação se necessário e submeter o diff à revisão humana.
