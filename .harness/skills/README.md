# Skills — Procedimentos especializados

> INF Harness v0.3.0 (released) — Hybrid Skills Engineering (`ADR-0004`, `ADR-0005`)

## 1. Responsabilidade

Organizar, catalogar, padronizar e validar procedimentos reutilizáveis e independentes de fornecedor de IA que orientam agentes na execução de atividades no ecossistema INF.

## 2. Padrão aberto vs convenções internas

- **Padrão aberto (`agentskills.io/specification`):** diretório individual por skill em `kebab-case`, `SKILL.md` com frontmatter YAML (`name` igual ao diretório, `description`, `metadata` opcional) e diretórios auxiliares opcionais `references/`, `scripts/` e `assets/` (criados apenas quando necessários).
- **Convenções internas do INF Harness:**
  - Estratégia híbrida: `native` e `adapted` em `.harness/skills/<id>/`; `community` (vendored e aprovadas) em `.harness/vendor/skills/<id>/` com lock em `.harness/vendor/skills.lock.yaml`.
  - Catálogo centralizado [registry.yaml](registry.yaml) validado por JSON Schema Draft 2020-12 ([skill-registry.schema.json](_schemas/skill-registry.schema.json)).
  - Template padrão em [_templates/SKILL.md](_templates/SKILL.md).
  - Nota: `.harness/skills/` é uma convenção interna e não garante descoberta automática por todas as ferramentas de IA (`ADR-0004`).

## 3. Organização atual

```text
.harness/skills/
  README.md
  registry.yaml
  _schemas/
    skill-registry.schema.json
    skills-lock.schema.json
  _templates/
    SKILL.md
  workspace-analysis/
    SKILL.md
  project-discovery/
    SKILL.md
  java-project-discovery/
    SKILL.md
  flutter-project-discovery/
    SKILL.md
  context-selection/
    SKILL.md
  context-reconciliation/
    SKILL.md
  skill-audit/
    SKILL.md
    references/
      audit-criteria.md
    assets/
      audit-report-template.md
  skill-authoring/
    SKILL.md
    LICENSE.txt
    PROVENANCE.md
    references/
      authoring-guide.md
      evaluation-guide.md
      trigger-evaluation.md
    assets/
      evaluation-template.yaml
  code-review/
    SKILL.md
    references/
      code-smells.md
      specification-review.md
      deep-review.md
  skill-selection/
    SKILL.md
  bug-investigation/
    SKILL.md
  unit-testing/
    SKILL.md
    references/
      test-quality.md
      java-testing.md
      dart-testing.md
  java-rest-endpoint/
    SKILL.md
    references/
      rest-contract-and-security.md
  flutter-feature/
    SKILL.md
    references/
      feature-patterns.md
      state-and-lifecycle.md
  flutter-api-integration/
    SKILL.md
    references/
      api-contract-and-serialization.md
      http-client-and-errors.md
      offline-and-retry.md
  impact-analysis/
    SKILL.md
    references/
      cross-project-analysis.md
      impact-classification.md
```

## 4. Diretrizes

Seguir [skill-quality.md](../rules/skill-quality.md) e [external-skills.md](../rules/external-skills.md):

- Carregar primeiro `registry.yaml` (ou frontmatter) e abrir o corpo do `SKILL.md` e `references/` sob demanda (*progressive disclosure*).
- Não duplicar `description` do frontmatter dentro de `registry.yaml`.
- Nenhuma skill pode conceder permissões adicionais nem flexibilizar `.harness/rules/security.md`.
- Não promover uma skill para `active` sem evidência de avaliação e aprovação humana explícita.

## 5. Status na v0.3.0 (released — Skills Engineering)

Dezesseis skills catalogadas em [registry.yaml](registry.yaml) (quinze `native` e uma `adapted`):

### Skills preservadas da v0.2.0 (`active`)

- [workspace-analysis](workspace-analysis/SKILL.md) — análise do ecossistema, dependências e impactos (`context`, `read-only`).
- [project-discovery](project-discovery/SKILL.md) — coordenação da descoberta técnica no Context Repository (`context`, `controlled-write`).
- [java-project-discovery](java-project-discovery/SKILL.md) — descoberta técnica estática Java/Maven (`context`, `read-only`).
- [flutter-project-discovery](flutter-project-discovery/SKILL.md) — descoberta técnica estática Flutter/Dart (`context`, `read-only`).
- [context-selection](context-selection/SKILL.md) — seleção progressiva de contexto (`context`, `read-only`).
- [context-reconciliation](context-reconciliation/SKILL.md) — verificação de atualidade, divergências e reconciliação (`context`, `controlled-write`).

### Skills adicionadas na v0.3.0

- [skill-audit](skill-audit/SKILL.md) — auditoria estática de skills externas e adaptadas (`native`, `meta`, `read-only`, `status: experimental`, `security_review_state: approved` mediante revisão humana na Etapa 2.1).
- [skill-authoring](skill-authoring/SKILL.md) — autoria e manutenção incremental de skills com governança proporcional ao risco (`adapted` a partir de `anthropics/skills` `skill-creator`, `meta`, `controlled-write`, `status: experimental`, `security_review_state: approved` mediante autorização humana em 2026-12-03).
- [code-review](code-review/SKILL.md) — revisão estática em três eixos (`Technical`, `Standards`, `Specification`) e modos `Standard`/`Deep Review` (`native`, `quality`, `read-only`, `v0.2.0`, `status: experimental`, `security_review_state: approved` após refinamentos e revalidação em 2026-12-04).
- [skill-selection](skill-selection/SKILL.md) — seleção declarativa e composição de skills elegíveis a partir do `registry.yaml` (`native`, `meta`, `read-only`, `status: experimental`, `security_review_state: approved` mediante autorização humana em 2026-12-04).
- [bug-investigation](bug-investigation/SKILL.md) — investigação técnica estática (`read-only`) de bugs, regressões e causa raiz em aplicações Java e Flutter do INF (`native`, `quality`, `status: experimental`, `security_review_state: approved` para uso supervisionado autorizado pelo coordenador humano em 2026-12-16).
- [unit-testing](unit-testing/SKILL.md) — planejamento (`Test Planning`), autoria controlada (`Test Authoring`) e execução autorizada (`Test Execution`) de testes unitários em aplicações Java e Flutter/Dart do INF (`native`, `quality`, `controlled-write`, `status: experimental`, `security_review_state: approved` para uso experimental supervisionado condicionado em 2026-12-16, com `Test Execution` bloqueado enquanto os requisitos de Nível 3 não forem satisfeitos).
- [java-rest-endpoint](java-rest-endpoint/SKILL.md) — planejamento (`Endpoint Planning`) e implementação controlada (`Endpoint Implementation`) de endpoints REST em aplicações Java do INF (`native`, `java`, `controlled-write`, `status: experimental`, `security_review_state: approved` para uso supervisionado condicionado em 2026-12-16).
- [flutter-feature](flutter-feature/SKILL.md) — planejamento (`Feature Planning`) e implementação controlada (`Feature Implementation`) de funcionalidades em aplicações Flutter do INF (`native`, `flutter`, `controlled-write`, `status: experimental`, `security_review_state: approved` para uso supervisionado condicionado em 2026-12-16).
- [flutter-api-integration](flutter-api-integration/SKILL.md) — planejamento (`Integration Planning`) e implementação controlada (`Integration Implementation`) de integrações HTTP/REST entre aplicações Flutter do INF e APIs corporativas (`native`, `flutter`, `controlled-write`, `status: experimental`, `security_review_state: approved` para uso supervisionado condicionado em 2026-12-16).
- [impact-analysis](impact-analysis/SKILL.md) — análise estritamente somente leitura (`read-only`, Nível 1) de impactos diretos e indiretos em aplicações Java e Flutter do INF (`native`, `quality`, `status: experimental`, `security_review_state: approved` para uso supervisionado estritamente `read-only` em 2026-12-16).

Nenhuma skill externa (`community`) foi instalada em `.harness/vendor/skills/` nesta etapa.

## 6. Referências internas

- [Instruções globais do INF](../../AGENTS.md)
- [Configuração do harness](../config.yaml)
- [Skill Registry](registry.yaml)
- [Template de Skill](_templates/SKILL.md)
- [Vendor de Skills Externas](../vendor/README.md)
- [Skill Validator](../tools/skill-validator/README.md)
- [Regra de qualidade de skills](../rules/skill-quality.md)
- [Regra de governança de skills externas](../rules/external-skills.md)
- [ADR-0004 — Gestão de skills](../../docs/adr/ADR-0004-skill-management.md)
- [ADR-0005 — Governança de skills externas](../../docs/adr/ADR-0005-external-skill-governance.md)
