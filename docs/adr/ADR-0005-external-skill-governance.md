# ADR-0005 — Governança de Skills Externas e Estratégia Híbrida (Hybrid Skills Engineering)

## Status

Proposto para adoção (INF Harness v0.3.0 — in-development, Etapa 1: Skill Foundation).

## Data

2026-12-02

## Contexto

O ecossistema aberto de Agent Skills (incluindo repositórios públicos como `skills.sh`, `vercel-labs/skills`, `anthropics/skills` e coleções especializadas da comunidade) já oferece skills maduras para disciplinas gerais de engenharia de software — como descoberta de skills, criação de skills, refinamento estruturado de requisitos, TDD e revisão de código.

Reimplementar integralmente todos esses procedimentos do zero no INF Harness geraria esforço redundante e menor evolução contínua. Por outro lado, instalar skills externas diretamente em um ambiente corporativo por meio de CLIs automatizados (`npx skills add`), sem controle de revisão, licença, integridade ou segurança, introduz riscos elevados:

- *Prompt injection* indireta ou instruções incompatíveis com políticas corporativas (ex.: commits automáticos, envio de dados a serviços externos).
- Execução de scripts de terceiros não auditados.
- Atualizações silenciosas (*supply chain drift*) alterando o comportamento dos agentes sem revisão humana.
- Riscos de licenciamento ou ausência de rastreabilidade de procedência.

## Decisão

Adotar uma **estratégia híbrida de Skills Engineering** no INF Harness, combinando três origens formalmente governadas:

1. **`native` (`.harness/skills/<id>/`):** skills desenvolvidas especificamente para o ecossistema INF (ex.: descoberta, seleção e reconciliação de contexto, fluxos específicos Java/Flutter do INF).
2. **`community` (`.harness/vendor/skills/<id>/`):** cópias **vendored** e controladas de skills externas aprovadas, usadas sem alteração funcional relevante, com rastreabilidade e integridade registradas em `.harness/vendor/skills.lock.yaml`.
3. **`adapted` (`.harness/skills/<id>/`):** skills derivadas de skills externas cuja base foi especializada para as regras, arquitetura e restrições do INF, preservando metadados de procedência e licença no `registry.yaml`.

### 1. Reutilização do ecossistema `skills.sh` sem reconstruir seu gerenciador

O INF Harness reutiliza o formato aberto Agent Skills e reconhece o ecossistema `skills.sh` como fonte de pesquisa e referência de skills maduras da comunidade. Contudo, **não pretendemos reconstruir o gerenciador de downloads do `skills.sh`** nem automatizar instalações de rede dentro do workspace corporativo.

### 2. Separação física, vendoring e manifesto interno (`skills.lock.yaml`)

- Skills próprias/adaptadas permanecem em `.harness/skills/`.
- Skills da comunidade aprovadas permanecem isoladas em `.harness/vendor/skills/`.
- O manifesto interno `.harness/vendor/skills.lock.yaml` registra para cada skill vendored: `id`, `source_repository`, `original_name`, `pinned_revision`, `source_path`, `local_path`, `integrity_hash` (SHA-256 canônico sobre os arquivos regulares sob `local_path`), `license`, `acquired_at` e `review_state`.
- **Diferenciação explícita:** `.harness/vendor/skills.lock.yaml` é um artefato interno de auditoria e integridade do INF Harness, distinto do `skills-lock.json` gerado pelo CLI da Vercel (`npx skills`).

### 3. Governança, segurança, licenciamento e aprovação humana

Formalizada em [external-skills.md](../../.harness/rules/external-skills.md):

- **Pesquisa antes da implementação própria:** evitar reinventar skills genéricas maduras.
- **Aquisição inicial isolada:** baixar e inspecionar candidatas fora do ambiente que contém código-fonte e credenciais corporativas.
- **Procedência e licença obrigatórias:** revisão Git/versão fixada e licença compatível verificada.
- **Inspeção integral:** revisar `SKILL.md`, `references/` e linha a linha qualquer arquivo em `scripts/`.
- **Popularidade ≠ segurança/qualidade:** métricas externas não dispensam revisão técnica nem avaliação comportamental.
- **Sem elevação de privilégios:** nenhuma skill externa pode conceder permissões adicionais ou flexibilizar `.harness/rules/security.md`.
- **Sem atualizações automáticas:** toda atualização exige decisão humana, inspeção de diff e novo cálculo/validação de hash.
- **Aprovação humana obrigatória:** nenhuma skill externa é promovida automaticamente.

### 4. Validação offline pelo `Skill Validator`

O `Skill Validator` (`.harness/tools/skill-validator/validate_skills.py`) valida de forma determinística, somente leitura e offline:

- Correspondência estrita entre `origin` e localização (`.harness/skills/` vs `.harness/vendor/skills/`).
- Presença de metadados obrigatórios de `provenance` para `community` e `adapted`.
- Consistência bidirecional entre `.harness/skills/registry.yaml` e `.harness/vendor/skills.lock.yaml`.
- Integridade SHA-256 de conteúdo quando `integrity_hash` estiver registrado no lockfile.
- Nunca efetua downloads nem executa scripts das skills.

### 5. Candidatas registradas para avaliação futura (não instaladas)

As seguintes skills da comunidade ficam registradas apenas como **candidatas para avaliação em etapa posterior** (nenhuma instalada, vendored, catalogada ou aprovada na Etapa 1):

- `vercel-labs/skills` — `find-skills`
- `anthropics/skills` — `skill-creator`
- `mattpocock/skills` — `grill-me`
- `mattpocock/skills` — `grill-with-docs`
- `mattpocock/skills` — `tdd`
- `mattpocock/skills` — `code-review`

## Alternativas consideradas

1. **Desenvolver 100% das skills internamente (*Not Invented Here*):** rejeitada pelo alto custo de autoria e manutenção de procedimentos gerais já consolidados na comunidade.
2. **Instalar skills dinamicamente via `npx skills add` diretamente no workspace corporativo:** rejeitada por introduzir dependência de rede, risco de *supply chain*, execução de ferramentas de terceiros em ambiente corporativo e acoplamento ao CLI da Vercel.
3. **Misturar skills externas e internas na mesma pasta sem manifesto de lock/integridade:** rejeitada por dificultar auditoria de licença, verificação de adulteração e distinção de procedência.

## Consequências

### Positivas

- Permite aproveitar o melhor do ecossistema aberto de Agent Skills com governança corporativa rigorosa.
- Operação 100% offline e reproduzível após aprovação humana via vendoring e hash SHA-256.
- Separação clara entre o que é mantido pelo time INF (`native`/`adapted`) e o que vem de terceiros (`community`).
- Preserva integralmente a portabilidade do padrão Agent Skills e a política `runtime_enabled: false`.

### Trade-offs e custos

- Introduz um processo manual de aquisição isolada, inspeção, cálculo de hash e revisão humana antes de adotar uma skill externa.
- Atualizações de skills vendored não são automáticas, exigindo reavaliação periódica sob demanda.

## Limitações

- Na Etapa 1 (Skill Foundation), a infraestrutura de vendoring e validação está pronta, mas `.harness/vendor/skills.lock.yaml` permanece vazio (`skills: []`) e nenhuma skill externa foi adquirida ou aprovada.
- O hash SHA-256 detecta adulteração de conteúdo após o registro no lockfile, mas **não substitui** a revisão humana de segurança nem avaliações comportamentais prévias.
- A verificação de licenças e a inspeção de scripts permanecem atividades supervisionadas por humanos.

## Revisão

Reavaliar após a aquisição isolada, inspeção e avaliação piloto das candidatas listadas na Seção 5 em etapa posterior da v0.3.0.
