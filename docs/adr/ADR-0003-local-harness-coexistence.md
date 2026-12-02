# ADR-0003 — Coexistência entre o INF Harness e Harnesses Locais de Aplicações

## Status

Proposto para adoção (INF Harness v0.2.0 — em desenvolvimento, REF-005).

## Data

2026-12-02

## Contexto

Durante o **Flutter Pilot (`gal-mobile`)**, constatou-se que o repositório corporativo `projects/gal/fis-infotransito-mobile` já possui um harness local próprio (`harness-manutencao`), composto por:

- `AGENTS.md` na raiz do repositório da aplicação.
- `.agents/` contendo regras locais (`00-core.md`, `flutter-infotransito.md`, `arquitetura.md`, `seguranca.md`, `testes.md`, `persistencia.md`, etc.), skills Flutter/Dart, hooks PowerShell, definições de agentes e `.agents/projeto.json` (comandos de verificação do time).
- `docs/projeto.md`, `docs/decisoes.md` e `docs/harness.md`.

O ecossistema INF adota uma estratégia multi-repository (ADR-0001) com Context Repository centralizado (ADR-0002), sob a premissa de **não modificar arquivos internos dos nove repositórios corporativos** para fins de infraestrutura global de IA. É necessário estabelecer um modelo claro de coexistência para evitar conflitos, duplicação de instruções ou enfraquecimento das restrições globais de segurança.

## Decisão

Adotar um modelo de **coexistência cooperativa em camadas** entre o INF Harness e qualquer harness ou instrução local existente nos repositórios das aplicações.

### 1. Responsabilidade do Harness Global (`AGENTS.md`, `.harness/config.yaml`, `.harness/rules/`)

- Definir **guardrails inegociáveis de segurança** (`security.md`), governança Git multi-repositório (`git.md`), análise de impacto cross-project e cross-domain (`cross-project.md`) e padrões de qualidade/rastreabilidade de contexto (`context-quality.md`).
- Manter o catálogo canônico de projetos e dependências (`workspace.yaml`) e a arquitetura macro do ecossistema (`docs/`).
- Prover ferramentas e procedimentos reutilizáveis entre todos os projetos (`project-discovery`, `context-selection`, `context-reconciliation`, `context-validator`).

### 2. Responsabilidade do Contexto Central (`.harness/context/projects/{project_id}/`)

- Armazenar o perfil técnico estruturado (`PROFILE.yaml`) validável contra o schema central, com evidências rastreáveis (`path`, `locator`, `commit`, `working_tree_state`) e separação de estados (`discovery_state`, `human_review_state`, `schema_validation_state`, `freshness_state`).
- Consolidar visão resumida de arquitetura, integrações cross-domain/intra-domain, convenções e build/testes para **carregamento progressivo** por agentes atuando a partir da raiz INF.
- **Referenciar** — e nunca duplicar integralmente — as instruções locais válidas quando existirem no repositório da aplicação.

### 3. Responsabilidade das Instruções Locais (`projects/{domain}/{repo}/AGENTS.md`, `.agents/`, `docs/`)

- Especializar convenções internas de código, padrões de testes, decisões do time (`docs/decisoes.md`) e gates locais (`.agents/projeto.json`) específicos daquela aplicação.
- Continuar sendo mantidas pela equipe da aplicação em seu próprio ciclo de vida e repositório Git.
- O INF Harness **não modifica** `AGENTS.md`, `.agents/` ou `docs/` internos das aplicações.

### 4. Carregamento progressivo na coexistência

Ao atuar em uma aplicação que possui harness local (como `gal-mobile`), o agente deve seguir a ordem de carregamento definida em `context-selection`:

1. Camada mínima global (`AGENTS.md`, `workspace.yaml`, `.harness/config.yaml`, `.harness/context/index.yaml`) + rules globais aplicáveis.
2. Instruções de domínio (`projects/{domain}/AGENTS.md`).
3. Contexto central da aplicação (`.harness/context/projects/{project_id}/PROFILE.yaml` e `AGENTS.md`).
4. Instruções locais (`projects/{domain}/{repo}/AGENTS.md`) e, sob demanda conforme a tarefa, `docs/decisoes.md` ou regras locais pertinentes — evitando carregar todas as skills/hooks de `.agents/` indiscriminadamente.

### 5. Tratamento de conflitos e preservação de segurança

- **Segurança global sempre prevalece:** nenhuma instrução local pode flexibilizar restrições globais de `.harness/rules/security.md` ou `.harness/rules/git.md` (ex.: proibição de commits/pushes sem autorização, proibição de expor segredos, proibição de executar comandos destrutivos ou acessar produção).
- **Fatos técnicos em divergência (`stale`/`conflicting`):** quando a documentação local (ex.: `docs/projeto.md` citando versão `1.4.10+162` e `49` testes) divergir do código-fonte atual (`pubspec.yaml` em `1.4.11+163` e `53` arquivos de teste), **o código-fonte atual prevalece como evidência primária**, registrando-se a divergência de forma explícita no Context Repository e em `docs/findings/TECHNICAL-FINDINGS.md`, sem alterar o documento local sem autorização.
- **Conflitos normativos relevantes:** em caso de conflito de regra operacional entre instrução local e global que não envolva flexibilização de segurança, informar o desenvolvedor antes de prosseguir.

### 6. Prevenção de duplicação de instruções

- O `AGENTS.md` da aplicação no Context Repository central deve atuar como **ponte estruturada**: sintetiza o papel da aplicação no ecossistema INF (dependências e impactos cross-domain), aponta para o `AGENTS.md` local e lista apenas cuidados críticos de integração/reconciliação, sem copiar integralmente arquivos de `.agents/rules/` ou `docs/projeto.md`.

## Alternativas consideradas

1. **Substituir ou remover o harness local das aplicações:** rejeitada por violar a independência dos repositórios corporativos (ADR-0001) e impactar o fluxo de trabalho já adotado pela equipe do `gal-mobile`.
2. **Ignorar o harness local e duplicar todas as regras no INF Harness:** rejeitada por gerar divergência contínua (*drift*) e retrabalho de manutenção.
3. **Delegar todo o contexto ao repositório local da aplicação:** rejeitada porque outras aplicações (como `fis-service`) não possuem harness local e porque a análise cross-domain exige schema uniforme e índice central.

## Consequências

- Preserva a autonomia dos times que já mantêm harnesses locais sem quebrar a governança central do INF Harness.
- Exige atenção redobrada durante descoberta e reconciliação para confrontar documentação local contra o código-fonte atual.
- Mantém clara a precedência das regras globais de segurança.

## Limitações

- A observância da hierarquia e da coexistência é declarativa na v0.2.0 (`runtime_enabled: false`), dependendo da leitura disciplinada de `AGENTS.md` e `context-selection`.
- Hooks locais em `.agents/hooks/` (como no `gal-mobile`) são específicos do ambiente/ferramenta configurada naquele repositório e não são executados automaticamente pelo INF Harness.
