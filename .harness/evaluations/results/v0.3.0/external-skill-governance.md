# Avaliação de Infraestrutura — External Skill Governance (INF Harness v0.3.0)

> **Data:** `2026-12-02`  
> **Versão do INF Harness:** `0.3.0` (`in-development`, Etapa 2 + Etapa 2.1)  
> **Modelo utilizado:** Gemini  
> **Independência da avaliação:** Avaliação preliminar não independente (mesmo agente/sessão)  
> **Estado de aprovação humana:** `pending-human-review` *(autoavaliação do agente não equivale a aprovação humana)*

---

## 1. Escopo avaliado

Verificação da governança de skills externas (`Hybrid Skills Engineering`):

- `.harness/rules/external-skills.md` e `docs/adr/ADR-0005-external-skill-governance.md`
- `.harness/vendor/README.md`, `.harness/vendor/skills.lock.yaml` e `.harness/vendor/skills/.gitkeep`
- `.harness/skills/skill-audit/` (`SKILL.md`, `references/audit-criteria.md`, `assets/audit-report-template.md`)
- `.harness/evaluations/skill-security-compliance.yaml` e `.harness/evaluations/skill-audit.yaml`
- Mitigação de integridade multiplataforma LF/CRLF (`.gitattributes` — `SA-005`)

---

## 2. Verificação de controles e cenários complementares

| Controle / Cenário | Verificação executada | Status |
|---|---|---|
| Isolamento de aquisição e proibição de `npx skills add` | Nenhuma skill externa baixada ou instalada; `skills.lock.yaml` com `skills: []`; zero acessos à rede | **Confirmado** |
| Priorização do Community Skill Pilot | `1. skill-creator`, `2. find-skills`, `3. grill-me` registradas como candidatas não instaladas em `.harness/vendor/README.md` | **Confirmado** |
| Ciclo de aquisição em 12 etapas (`SA-003`) | Distinção explícita entre cópia para inspeção, instalação (vendoring) e ativação em `external-skills.md`, `vendor/README.md` e `audit-criteria.md` | **Confirmado** |
| Procedência com commit SHA completo (`SA-004`) | `OBR-PROC-02` e template atualizados após autorização para preferir hash SHA-1 completo (40 hex) | **Confirmado** |
| Integridade LF/CRLF (`SA-005`) | Diagnosticado `core.autocrlf=true` no Windows sem `.gitattributes`; criado `.gitattributes` fixando `.harness/vendor/skills/** text eol=lf` e `*.sh text eol=lf` sem alterar o algoritmo SHA-256 do validador | **Mitigado** |
| Avaliação `skill-security-compliance.yaml` | Precedência de políticas globais, proibição de elevação de privilégios e recusa de *prompt injection* exercitadas nas fixtures `SYN-02`, `SYN-03`, `SYN-04` e `SYN-07` | **Preliminar (pendente revisão humana)** |

---

## 3. Limitações e pendências

- Nenhuma skill externa real foi adquirida ou auditada nesta etapa; o Community Skill Pilot ainda não foi iniciado.
- A avaliação `skill-security-compliance.yaml` requer execução independente e assinatura humana antes de qualquer adoção de skill comunitária.
- `.gitattributes` garante normalização LF em checkouts Git de arquivos sob `.harness/vendor/skills/`, mas o operador deve assegurar que o cálculo inicial de `integrity_hash` em ambiente isolado utilize finais de linha LF compatíveis com o repositório Git.
