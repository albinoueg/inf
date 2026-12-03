# Vendor — Skills Externas Controladas

> INF Harness v0.3.0 (in-development) — Hybrid Skills Engineering (`ADR-0005`)

## 1. Objetivo

Armazenar, de forma controlada, auditável e offline, cópias **vendored** de skills da comunidade (`origin: community`) que tenham passado integralmente pelo processo de governança estabelecido em [external-skills.md](../rules/external-skills.md) e pela revisão humana obrigatória.

Nenhuma skill externa está instalada nesta etapa (Etapa 1 — Skill Foundation).

## 2. Estrutura

```text
.harness/vendor/
  README.md
  skills.lock.yaml
  skills/
    .gitkeep
    # Futuramente (após aquisição isolada, inspeção, avaliação e aprovação humana):
    # <skill-id>/
    #   SKILL.md
```

## 3. Diferenciação: `skills.lock.yaml` vs `skills-lock.json`

- **`.harness/vendor/skills.lock.yaml` (manifesto interno do INF Harness):** registra procedência, revisão Git fixada, licença, data de aquisição, estado de revisão humana e hash SHA-256 canônico de integridade das cópias vendored mantidas no repositório central INF. É validado offline pelo `Skill Validator`.
- **`skills-lock.json` (CLI da Vercel / `npx skills`):** arquivo de estado gerenciado por ferramenta externa de linha de comando. O INF Harness **não substitui nem reconstrói** o gerenciador de downloads do `skills.sh` e **não executa** `npx skills add` dentro do workspace corporativo.

## 4. Algoritmo de integridade (`sha256`)

Quando uma skill externa for adquirida e registrada em `skills.lock.yaml`, seu `integrity_hash` seguirá o formato `sha256:<64-hex>` calculado de forma determinística sobre `local_path`:

1. Enumerar recursivamente todos os arquivos regulares dentro de `local_path`, ignorando diretórios/arquivos transitórios (`.git/`, `__pycache__/`, `.DS_Store`).
2. Ordenar os arquivos lexicograficamente pelo caminho relativo POSIX (`/`).
3. Para cada arquivo, calcular o SHA-256 dos seus bytes brutos e compor a linha `<caminho_relativo_posix>:<sha256_hex>\n` em UTF-8.
4. Calcular o SHA-256 final sobre a concatenação ordenada dessas linhas.

O `Skill Validator` verifica esse hash offline sem executar scripts nem acessar a rede.

## 5. Candidatas para avaliação futura e priorização do Community Skill Pilot

As skills abaixo estão registradas **exclusivamente como candidatas para avaliação futura**. **Nenhuma delas está instalada, vendored, catalogada em `registry.yaml` ou aprovada nesta etapa**, e [skills.lock.yaml](skills.lock.yaml) permanece vazio (`skills: []`).

| Prioridade Piloto | Origem (`owner/repo`) | Skill candidata | Finalidade prevista | Status atual |
|---|---|---|---|---|
| **1 (Piloto)** | `anthropics/skills` | `skill-creator` | Apoio à autoria e refinamento de skills | Candidata (não instalada) |
| **2 (Piloto)** | `vercel-labs/skills` | `find-skills` | Descoberta de skills existentes antes de implementar nativas | Candidata (não instalada) |
| **3 (Piloto)** | `mattpocock/skills` | `grill-me` | Entrevista estruturada para refinar decisões de design/requisitos | Candidata (não instalada) |
| Fila posterior | `mattpocock/skills` | `grill-with-docs` | Entrevista estruturada apoiada em documentação existente | Candidata (não instalada) |
| Fila posterior | `mattpocock/skills` | `tdd` | Fluxo disciplinado de desenvolvimento orientado a testes | Candidata (não instalada) |
| Fila posterior | `mattpocock/skills` | `code-review` | Revisão estruturada de código e qualidade | Candidata (não instalada) |

### Ciclo de aquisição e distinção de estágios

A adoção futura seguirá estritamente o ciclo de **12 etapas** detalhado em [audit-criteria.md](../skills/skill-audit/references/audit-criteria.md) (da descoberta à aprovação para uso regular), auditado pela meta-skill [skill-audit](../skills/skill-audit/SKILL.md):

- **Cópia para inspeção:** obtenção isolada fora do workspace corporativo (sem acesso a código privado nem credenciais) apenas para leitura e auditoria — **não equivale a instalação nem ativação**.
- **Instalação (vendoring):** cópia autorizada para `.harness/vendor/skills/<id>/` após revisão humana, registrada em `skills.lock.yaml` com hash SHA-256.
- **Ativação:** cadastro em `registry.yaml` (inicialmente `experimental` e, somente após evidências comportamentais e nova revisão humana, `active`).

A ausência de isolamento adequado impede a execução de quaisquer scripts externos. O INF Harness não cria nem substitui o gerenciador de downloads do `skills.sh`.

## 6. Referências

- [ADR-0005 — Governança de Skills Externas](../../docs/adr/ADR-0005-external-skill-governance.md)
- [Regra de governança de skills externas](../rules/external-skills.md)
- [Regra de qualidade de skills](../rules/skill-quality.md)
- [Skill Registry](../skills/registry.yaml)
- [Skill Validator](../tools/skill-validator/README.md)
