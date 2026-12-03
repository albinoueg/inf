# Skills — Procedimentos especializados

> INF Harness v0.3.0 (in-development) — Hybrid Skills Engineering (`ADR-0004`, `ADR-0005`)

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
```

## 4. Diretrizes

Seguir [skill-quality.md](../rules/skill-quality.md) e [external-skills.md](../rules/external-skills.md):

- Carregar primeiro `registry.yaml` (ou frontmatter) e abrir o corpo do `SKILL.md` e `references/` sob demanda (*progressive disclosure*).
- Não duplicar `description` do frontmatter dentro de `registry.yaml`.
- Nenhuma skill pode conceder permissões adicionais nem flexibilizar `.harness/rules/security.md`.
- Não promover uma skill para `active` sem evidência de avaliação e aprovação humana explícita.

## 5. Status na v0.3.0 (in-development — Skills Engineering)

Nove skills catalogadas em [registry.yaml](registry.yaml) (oito `native` e uma `adapted`):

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
- [code-review](code-review/SKILL.md) — revisão técnica estática (`read-only`) para aplicações Java e Flutter do INF (`native`, `quality`, `status: experimental`, `security_review_state: approved` mediante autorização humana em 2026-12-03).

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
