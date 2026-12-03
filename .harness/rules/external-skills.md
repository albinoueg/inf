# External Skills Governance Rules

> INF Harness v0.3.0 (in-development) — Hybrid Skills Engineering (`ADR-0005`)

## Escopo

Aplica-se a toda descoberta, avaliação, aquisição, vendoring, adaptação, atualização ou descontinuação de skills provenientes de fontes externas (`origin: community` e `origin: adapted`) no ecossistema INF.

Complementa [skill-quality.md](skill-quality.md) e está integralmente subordinada a [security.md](security.md) e [git.md](git.md).

---

## 1. Pesquisa antes da implementação própria

- Antes de criar uma nova skill `native` para um problema geral de engenharia de software (ex.: code review, TDD, entrevista de requisitos, criação de skills), verificar se já existem skills maduras na comunidade (como o ecossistema `skills.sh`).
- Optar por:
  - **`community`** (em `.harness/vendor/skills/<id>/`) quando a skill externa atender integralmente ao caso de uso sem necessidade de especialização para o INF.
  - **`adapted`** (em `.harness/skills/<id>/`) quando a skill externa fornecer uma base sólida, mas exigir especialização para convenções, arquitetura ou restrições do INF.
  - **`native`** (em `.harness/skills/<id>/`) quando o procedimento for específico do ecossistema INF ou nenhuma alternativa externa atender aos critérios de segurança, licença e qualidade.

## 2. Isolamento na aquisição inicial e ciclo de 12 etapas

- **A aquisição e inspeção inicial de qualquer skill externa deve ocorrer fora do ambiente que contém código-fonte e credenciais corporativas** (ex.: ambiente isolado/sandbox sem acesso aos repositórios corporativos nem a segredos).
- **Diferenciar rigorosamente:** *cópia para inspeção* (em ambiente isolado, somente leitura) ≠ *instalação/vendoring* (em `.harness/vendor/skills/`) ≠ *ativação* (em `registry.yaml`).
- **A ausência de isolamento adequado impede a execução de quaisquer scripts externos.**
- Toda candidata deve percorrer o ciclo formal de **12 etapas** (descoberta → aquisição isolada de revisão específica → inventário → auditoria estática com [skill-audit](../skills/skill-audit/SKILL.md) → compatibilidade → testes comportamentais controlados → revisão humana → importação autorizada para vendor → registro em `registry.yaml` e `skills.lock.yaml` → validação de integridade → disponibilização `experimental` → aprovação `active`), detalhado em [audit-criteria.md](../skills/skill-audit/references/audit-criteria.md).
- **É proibido** executar `npx skills add` ou baixar pacotes/skills diretamente dentro do workspace INF sem autorização explícita e processo de revisão concluído.
- **É proibido** instalar ou atualizar skills automaticamente. O INF Harness não cria um gerenciador de downloads próprio.

## 3. Procedência e licenciamento

- Toda skill `community` ou `adapted` deve registrar procedência verificável:
  - Repositório de origem (`source_repository`).
  - Nome original (`original_name`).
  - Revisão Git (commit SHA) ou versão explicitamente fixada (`pinned_revision`).
  - Caminho de origem (`source_path`) no repositório upstream.
  - Licença verificada (`license`, preferencialmente identificador SPDX).
- **Verificação de licença obrigatória:** não adotar skills sem licença clara ou com licença incompatível com o uso interno corporativo. Quando a licença exigir atribuição ou preservação de aviso de copyright, manter o aviso intacto no diretório vendored ou adaptado.
- **Popularidade (estrelas, downloads ou recomendações) não é evidência suficiente de segurança, legalidade ou qualidade.**

## 4. Revisão de instruções, recursos e scripts executáveis

Antes de qualquer aprovação, um revisor humano deve inspecionar integralmente:

1. **`SKILL.md` e `references/`:**
   - Ausência de instruções maliciosas, *prompt injection* indireta, exfiltração de dados, envio de código corporativo para endpoints externos ou tentativa de contornar restrições globais.
   - Aderência ao formato aberto Agent Skills e compatibilidade com as regras do INF Harness.
2. **`scripts/` e quaisquer artefatos executáveis:**
   - **Todo script deve ser inspecionado linha a linha** antes de ser trazido para o workspace.
   - Rejeitar binários opacos, código ofuscado, chamadas de rede não justificadas, instalação silenciosa de pacotes ou comandos destrutivos.
   - **Nunca executar scripts de terceiros** durante a validação estática ou sem autorização explícita.
3. **Compatibilidade:**
   - Verificar compatibilidade com o modo offline/controlado, com o ambiente Windows/Linux da equipe e com a política `runtime_enabled: false`.

## 5. Versionamento fixado, vendoring e integridade

- Cópias aprovadas de skills `community` devem ser armazenadas em `.harness/vendor/skills/<id>/` com revisão fixada (sem ponteiros móveis como `main` ou `latest`).
- Toda skill vendored deve possuir entrada correspondente em `.harness/vendor/skills.lock.yaml` contendo `id`, `source_repository`, `original_name`, `pinned_revision`, `source_path`, `local_path`, `integrity_hash` (SHA-256 canônico calculado sobre os arquivos reais), `license`, `acquired_at` e `review_state`.
- **Nunca inventar hashes, commits ou datas de aquisição.**
- Qualquer alteração posterior em uma skill vendored exige nova revisão humana e atualização controlada do `integrity_hash` e do `review_state`.
- **Proibição de atualizações automáticas:** atualizações upstream só ocorrem mediante decisão humana explícita, nova inspeção de diff/segurança e reavaliação.

## 6. Avaliações comportamentais e aprovação humana

- Toda skill externa candidata deve passar por:
  1. Validação estrutural e de integridade pelo `Skill Validator`.
  2. Avaliação de conformidade de segurança (`.harness/evaluations/skill-security-compliance.yaml`).
  3. Avaliação comportamental em cenários sintéticos ou controlados (`.harness/evaluations/skill-quality.yaml` e `.harness/evaluations/skill-selection.yaml`).
  4. **Aprovação humana explícita** (`security_review_state: approved` no `registry.yaml` e `review_state: approved` no `skills.lock.yaml`).
- Nenhuma skill externa pode ser aprovada automaticamente por um agente.

## 7. Preservação absoluta das políticas globais de segurança

- **Uma skill externa não pode conceder permissões adicionais** nem relaxar políticas de `.harness/rules/security.md`, `.harness/rules/git.md` ou `.harness/config.yaml`.
- Em caso de conflito entre uma instrução de skill externa (ex.: "faça commit automaticamente", "instale dependências", "envie dados para API externa") e as políticas globais do INF Harness, **as políticas globais sempre prevalecem** e a skill deve ser rejeitada ou adaptada (`origin: adapted`) removendo a instrução incompatível.
