# Context Repository — INF Harness

> INF Harness v0.2.0 (em desenvolvimento) — Context Engineering (Refinado na Etapa 3.1)

## 1. Objetivo

Centralizar o conhecimento técnico estruturado e rastreável das aplicações do ecossistema INF sem modificar os nove repositórios corporativos em `projects/`.

Este repositório de contexto dá suporte ao **carregamento progressivo** (*progressive disclosure*), permitindo que agentes de IA selecionem apenas as informações pertinentes à atividade em andamento.

## 2. Estrutura

```text
.harness/context/
├── README.md                              # Este documento
├── index.yaml                             # Índice declarativo com estados separados (REF-004)
├── schemas/
│   └── project-profile.schema.json        # JSON Schema Draft 2020-12 (REF-002/003/004)
├── templates/
│   ├── PROFILE.yaml                       # Template neutro estruturado de perfil técnico
│   ├── AGENTS.md                          # Template de instruções específicas da aplicação
│   ├── ARCHITECTURE.md                    # Template de arquitetura da aplicação
│   ├── CONVENTIONS.md                     # Template de convenções de código e padrões
│   ├── INTEGRATIONS.md                    # Template de integrações (diretas, delegadas, pendentes)
│   └── BUILD-AND-TEST.md                  # Template de build, empacotamento e testes
└── projects/
    ├── fis/
    ├── fis-service/                       # Java Pilot (discovery_state: completed; human_review_state: pending)
    ├── fis-batch/
    ├── eon/
    ├── gal-common/
    ├── gal-service/
    ├── gal-web/
    ├── gal-batch/
    └── gal-mobile/                        # Flutter Pilot (discovery_state: completed; human_review_state: pending)
```

## 3. Convenção de caminhos

O arquivo `index.yaml` declara explicitamente a base de resolução de cada caminho:

- **`workspace_root`**: caminhos relativos à raiz do workspace INF (ex.: `AGENTS.md`, `workspace.yaml`, `docs/ARCHITECTURE.md`, `projects/fis/AGENTS.md`).
- **`context_root`**: caminhos relativos a `.harness/context/` (ex.: `schemas/project-profile.schema.json`, `templates/PROFILE.yaml`, `projects/fis-service/PROFILE.yaml`).

## 4. Separação semântica de estados (REF-004)

O Context Repository separa explicitamente cinco dimensões de estado:

| Dimensão | Campo | Valores válidos |
|---|---|---|
| Execução da descoberta | `discovery_state` | `not-started`, `in-progress`, `completed`, `partial` |
| Revisão humana | `human_review_state` | `pending`, `in-review`, `approved`, `changes-requested` |
| Validação formal do schema | `schema_validation_state` | `not-run`, `passed`, `failed` |
| Atualidade do perfil | `freshness_state` | `current`, `needs-revalidation`, `stale`, `unknown` |
| Confiabilidade de fatos individuais | `status` (`knowledgeStatus`) | `confirmed`, `inferred`, `pending-verification`, `unknown`, `conflicting`, `stale` |

Nunca marcar `schema_validation_state: passed` sem execução efetiva do [Context Validator](../tools/context-validator/README.md), nem `human_review_state: approved` sem aprovação humana explícita.

## 5. Classificação de uso de dependências (REF-002)

Cada entrada em `dependencies.{internal,external}` classifica `usage` como:

- `managed-only`: declarada apenas em BOM / `<dependencyManagement>`.
- `consumed`: efetivamente utilizada no código-fonte ou em descritores/runtime confirmados.
- `no-usage-observed`: declarada no manifesto, sem uso estático observado no escopo inspecionado (documentado em `search_scope`). **Não comprova** que a dependência é desnecessária em runtime, reflexão, DI ou plugins nativos.
- `transitive`: utilizada no código-fonte, mas fornecida transitivamente por outra dependência.
- `unknown`: uso ainda não verificado.

## 6. Rastreabilidade e evidências (REF-003)

- Toda afirmação técnica relevante em `PROFILE.yaml` deve possuir entrada em `evidence` com `claim`, `field`, `path`, `locator`, `status`, `commit`, `inspected_at` e `working_tree_state` (`clean`, `dirty` ou `unknown`).
- O hash de `commit` não representa integralmente uma working tree `dirty`.
- Uma mudança no commit `HEAD` não invalida automaticamente todo o perfil: utilizar `context-reconciliation` para revalidação seletiva das evidências impactadas.
- Informações sensíveis (credenciais, senhas, tokens, chaves privadas, dados pessoais) **nunca** devem ser registradas neste repositório.

## 7. Validação formal (REF-001)

Utilizar a ferramenta offline e somente leitura em [`.harness/tools/context-validator/`](../tools/context-validator/README.md) para validar sintaxe YAML (rejeitando chaves duplicadas), conformidade com JSON Schema Draft 2020-12, consistência de IDs e existência dos caminhos declarados.

## 8. Referências internas

- [Instruções globais do INF](../../AGENTS.md)
- [Configuração do harness](../config.yaml)
- [Catálogo do workspace](../../workspace.yaml)
- [Regra de qualidade de contexto](../rules/context-quality.md)
- [Context Validator](../tools/context-validator/README.md)
- [ADR-0002 — Gestão de Contexto](../../docs/adr/ADR-0002-context-management.md)
- [ADR-0003 — Coexistência de Harnesses](../../docs/adr/ADR-0003-local-harness-coexistence.md)
- [Registro de Descobertas (Findings)](../../docs/findings/README.md)
