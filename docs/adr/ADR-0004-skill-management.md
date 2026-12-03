# ADR-0004 — Gestão, Padronização e Validação de Skills no INF Harness

## Status

Proposto para adoção (INF Harness v0.3.0 — in-development, Etapa 1: Skill Foundation).

## Data

2026-12-02

## Contexto

Com a conclusão da v0.2.0 (Context Engineering), o INF Harness passou a contar com um Context Repository formal (`.harness/context/`), seis skills de contexto em `.harness/skills/` e um `Context Validator` offline em Python.

À medida que o harness avança para a v0.3.0 (Skills Engineering), cresce a necessidade de criar, catalogar, selecionar, validar, avaliar e manter skills reutilizáveis sem acoplamento a um único fornecedor de IA e sem degradação da qualidade ou da segurança. Sem uma fundação formal de gestão de skills:

- Skills podem divergir em formato, frontmatter e critérios de qualidade.
- Torna-se difícil saber quais skills existem, qual seu ciclo de vida, quais linguagens atendem, qual seu modo de execução e quais compõem outras skills.
- Referências quebradas, duplicidades ou desvios estruturais só seriam descobertos em tempo de uso.

## Decisão

Adotar uma arquitetura formal e portável de **Skills Engineering** no INF Harness baseada nos seguintes pilares:

### 1. Especificação adotada (padrão aberto vs convenções internas)

- **Padrão aberto de referência:** formato **Agent Skills** (`agentskills.io/specification`), compreendendo:
  - Diretório individual por skill em `kebab-case`.
  - Arquivo principal `SKILL.md` com frontmatter YAML contendo `name` (correspondente ao nome do diretório) e `description`, além de `metadata` opcional.
  - Diretórios auxiliares opcionais `references/`, `scripts/` e `assets/`, criados apenas quando necessários.
- **Convenções internas do INF Harness:**
  - Localização centralizada em `.harness/skills/` (para skills `native` e `adapted`) e `.harness/vendor/skills/` (para skills `community`, detalhada na [ADR-0005](ADR-0005-external-skill-governance.md)).
  - Diretórios de infraestrutura com prefixo `_` (`_schemas/`, `_templates/`).
  - Catálogo centralizado `.harness/skills/registry.yaml` validado por JSON Schema Draft 2020-12.
  - Template estruturado (`.harness/skills/_templates/SKILL.md`), regra de qualidade (`.harness/rules/skill-quality.md`), `Skill Validator` offline e avaliações formais em `.harness/evaluations/`.

> **Nota explícita de portabilidade:** a localização `.harness/skills/` é uma **convenção interna do INF Harness** e **não garante descoberta automática** por todas as ferramentas ou agentes de IA do mercado (alguns procuram `.agents/skills/`, `.claude/skills/`, etc.). A portabilidade é garantida pelo formato aberto `SKILL.md` de cada skill e pela orientação declarativa em `AGENTS.md` e `.harness/skills/registry.yaml`, permitindo futuramente exportar ou vincular skills sem reescrevê-las.

### 2. Organização dos diretórios

```text
.harness/
  skills/
    README.md
    registry.yaml
    _schemas/
      skill-registry.schema.json
      skills-lock.schema.json
    _templates/
      SKILL.md
    <skill-id>/
      SKILL.md
      # Opcionais (criar apenas quando necessários):
      # references/
      # scripts/
      # assets/
  vendor/
    README.md
    skills.lock.yaml
    skills/
      # Cópias controladas de skills externas aprovadas (ADR-0005)
```

Os caminhos das seis skills existentes (`workspace-analysis`, `project-discovery`, `java-project-discovery`, `flutter-project-discovery`, `context-selection`, `context-reconciliation`) são integralmente preservados.

### 3. Catálogo centralizado (`registry.yaml`)

`.harness/skills/registry.yaml` atua como índice declarativo de governança das skills, registrando `id`, `path` (relativo à raiz do workspace INF), `origin`, `category` (`context`, `meta`, `java`, `flutter`, `quality`, `architecture`), `status`, `execution_mode` (`read-only`, `planning`, `controlled-write`, `validation`), `languages`, `security_review_state`, `references_skills`, `provenance` (quando aplicável) e `evaluation_evidence`.

O catálogo **não duplica** a `description` nem metadados mantidos no frontmatter YAML de cada `SKILL.md`, evitando divergência entre fontes.

### 4. Ciclo de vida e aprovação

Estados formais: `draft` → `experimental` → `active` → `deprecated`.

- Nenhuma skill pode ser declarada `active` sem evidência de avaliação registrada e revisão humana explícita.
- Autoavaliação de agente nunca equivale a aprovação humana.
- As seis skills existentes da v0.2.0 são cadastradas com referência explícita às evidências de avaliação e aceitação da v0.2.0 (`.harness/evaluations/results/v0.2.0/`).

### 5. Skill Validator determinístico e offline

Criar `.harness/tools/skill-validator/validate_skills.py` reutilizando as práticas de endurecimento do `Context Validator`:

- Parsing seguro de YAML (`UniqueKeySafeLoader`, rejeitando chaves duplicadas e não textuais).
- Validação JSON Schema Draft 2020-12 em modo **offline fail-closed** (`referencing.Registry` bloqueando `$ref` remoto).
- Sanitização *redact-by-default* de mensagens de erro.
- Validação segura de caminhos com bloqueio de caminhos absolutos e *path traversal*.
- Relatórios textual e JSON, códigos de saída `0`, `1` e `2`, continuidade da validação após uma skill inválida e sem modificação automática de arquivos.
- Separação explícita entre **validação estrutural** (automatizada pelo validador) e **qualidade semântica** (aferida por avaliações e revisão humana).

### 6. Composição de skills

Skills podem referenciar outras skills catalogadas via `references_skills`, sem ciclos nem auto-referências, preservando responsabilidade única e herdando sempre as restrições de segurança mais restritivas.

## Alternativas consideradas

1. **Adotar formato proprietário de um único fornecedor de IA:** rejeitada por criar *vendor lock-in* e comprometer o uso do INF Harness em diferentes IDEs, CLIs e modelos.
2. **Manter skills sem catálogo central (`registry.yaml`), apenas por varredura de pastas:** rejeitada por dificultar *progressive disclosure*, controle de ciclo de vida, rastreabilidade de origem/segurança e composição auditável.
3. **Duplicar `description` e instruções resumidas no `registry.yaml`:** rejeitada por gerar *drift* contínuo entre o frontmatter do `SKILL.md` e o catálogo.
4. **Mover as 6 skills existentes para um novo caminho padrão de ferramenta (ex.: `.agents/skills/`):** rejeitada nesta etapa para preservar estabilidade de referências da v0.2.0 e manter a centralização em `.harness/` (ADR-0001).

## Consequências

### Positivas

- Infraestrutura uniforme, validável e portável para criação e manutenção de skills.
- *Progressive disclosure* estruturado, reduzindo consumo desnecessário de contexto.
- Detecção precoce de falhas estruturais, caminhos inseguros, skills não catalogadas e referências quebradas.
- Base pronta para a estratégia híbrida com skills da comunidade (`ADR-0005`).

### Trade-offs e custos

- Introduz manutenção coordenada entre `SKILL.md` e `registry.yaml` (mitigada pelo `Skill Validator`).
- Exige atenção explícita em `AGENTS.md` para descoberta em ferramentas que não varrem `.harness/skills/` automaticamente.

## Limitações

- Com `runtime_enabled: false`, a seleção e composição de skills permanecem declarativas e procedurais.
- O `Skill Validator` não avalia a qualidade pedagógica ou comportamental das instruções nem substitui revisão humana ou avaliações manuais em `.harness/evaluations/`.
- Referências locais em `SKILL.md` são verificadas apenas quando explicitamente documentadas fora de blocos de código cercados, para evitar falsos positivos com exemplos ilustrativos.

## Revisão

Reavaliar após a Etapa 2 (Skill Authoring) e quando um runtime próprio ou adaptadores de descoberta para múltiplas ferramentas forem considerados em versões futuras.
