# ADR-0002 — Gestão de Contexto Técnico no INF Harness

## Status

Proposto para adoção (INF Harness v0.2.0 — em desenvolvimento).

## Data

2026-12-02

## Contexto

O ecossistema INF é composto por nove aplicações independentes (Java e Flutter) distribuídas nos domínios FIS e GAL, organizadas em um workspace multi-repository conforme estabelecido na [ADR-0001](ADR-0001-centralized-harness.md).

Na v0.1.0 (Workspace Foundation) e na v0.1.1 (Context Reconciliation), o workspace passou a contar com um catálogo estruturado (`workspace.yaml`), instruções globais e de domínio, e documentação arquitetural reconciliada estaticamente. Contudo, o detalhamento técnico de cada aplicação (módulos, versões efetivas, frameworks, contratos, persistência, convenções e build/testes) permanecia disperso nos nove repositórios.

Sem uma camada estruturada de gestão de contexto:

- Agentes precisam reler repetidamente grandes volumes de arquivos a cada tarefa, elevando custo de contexto e risco de ruído.
- Informações inferidas ou desatualizadas podem ser confundidas com fatos confirmados.
- Alterar arquivos internos dos repositórios corporativos apenas para acomodar documentação de IA gera atrito nos fluxos Git, pipelines e revisões das equipes das aplicações.

## Decisão

Adotar uma infraestrutura formal de **Context Engineering** centralizada no INF Harness (`.harness/context/`), baseada nos seguintes pilares:

### 1. Centralização do conhecimento técnico

Todo o conhecimento técnico derivado para apoio a agentes de IA será mantido no repositório central do INF Harness em `.harness/context/`, preservando integralmente os nove repositórios corporativos em `projects/`.

### 2. Organização por aplicação

Cada aplicação catalogada em `workspace.yaml` possui um diretório dedicado em `.harness/context/projects/{project_id}/` contendo:

- `PROFILE.yaml`: perfil técnico estruturado e validável contra `.harness/context/schemas/project-profile.schema.json`.
- Documentos especializados e padronizados por templates: `AGENTS.md`, `ARCHITECTURE.md`, `CONVENTIONS.md`, `INTEGRATIONS.md` e `BUILD-AND-TEST.md`.

Um índice central (`.harness/context/index.yaml`) referencia os contextos global, de domínio e por aplicação, declarando explicitamente a convenção de caminhos (`workspace_root` vs `context_root`) e sem duplicar o grafo de dependências de `workspace.yaml`.

### 3. Carregamento progressivo (*Progressive Disclosure*)

O contexto deve ser carregado em camadas sob demanda, orientado pela skill `context-selection`:

1. Camada mínima global (`AGENTS.md`, `workspace.yaml`, `.harness/config.yaml`, `.harness/context/index.yaml`).
2. Domínio envolvido (`projects/{domain}/AGENTS.md`).
3. Perfil e documentos estritamente necessários do projeto principal e, seletivamente, de dependências ou consumidores afetados.
4. Rules obrigatórias e skills pertinentes à tarefa.

### 4. Separação explícita entre contexto técnico e memória operacional

- **Contexto técnico (`.harness/context/`):** conhecimento estruturado, declarativo, versionável em Git, fundamentado em evidências e revisado por humanos sobre as aplicações.
- **Memória operacional (`.harness/memory/`):** estado persistente entre sessões ou aprendizado dinâmico de agentes — permanece **desativada** (`memory.enabled: false`, `features.persistent_memory: false`) nesta fase.

Essa separação impede que observações transitórias de sessão contaminem a base técnica canônica do ecossistema.

### 5. Rastreabilidade, incerteza explícita e revisão humana

- Toda afirmação relevante deve ser sustentada por evidência (`claim`, `field`, `path`, `locator`) e vinculada a metadados de inspeção (`commit`, `inspected_at`).
- A confiabilidade é expressa por seis estados padronizados: `confirmed`, `inferred`, `pending-verification`, `unknown`, `conflicting` e `stale`.
- Valores desconhecidos devem ser declarados explicitamente como `unknown` ou `null`, nunca inventados.
- Todo artefato gerado ou atualizado por agentes exige revisão humana (`human_reviewed`) e é verificado periodicamente pela skill `context-reconciliation`.

## Alternativas consideradas

### 1. Distribuir arquivos de contexto dentro de cada repositório de aplicação

- **Vantagens:** proximidade física com o código-fonte e evolução no mesmo commit da aplicação.
- **Desvantagens:** exige permissões de escrita e pull requests nos nove repositórios corporativos; fragmenta governança, schemas e validações; dificulta visão consolidada cross-domain.

### 2. Carregamento completo (*full context loading*) em toda tarefa

- **Vantagens:** simplicidade operacional inicial, sem necessidade de índice ou seleção.
- **Desvantagens:** consumo excessivo de janela de contexto, diluição de atenção do modelo, maior risco de misturar padrões entre aplicações e baixa escalabilidade à medida que o detalhamento cresce.

### 3. Armazenar conhecimento técnico em memória operacional persistente

- **Vantagens:** atualização contínua automática durante sessões.
- **Desvantagens:** baixa auditabilidade, risco de propagação de alucinações ou dados obsoletos sem revisão humana e acoplamento a um runtime específico (ainda não implementado).

## Consequências

### Positivas

- Redução de ruído e leitura redundante por meio de carregamento progressivo.
- Auditabilidade clara de cada fato técnico até o arquivo e localizador de origem.
- Independência de ferramenta de IA ou runtime proprietário (`runtime_enabled: false`).
- Zero impacto invasivo nos repositórios corporativos das aplicações.
- Base padronizada para avaliações manuais de qualidade (descoberta, seleção, fundamentação e atualidade).

### Trade-offs e custos

- Exige disciplina operacional (ou automação futura) para reconciliar o Context Repository quando as aplicações evoluem.
- Introduz uma camada adicional de metadados (`index.yaml`, `PROFILE.yaml`, schema e evidências) que precisa ser mantida consistente com `workspace.yaml`.

## Limitações

- Na v0.2.0, o carregamento progressivo e a validação de atualidade são **declarativos e procedurais** (orientados por `AGENTS.md`, rules e skills), pois não há runtime programático ativo (`runtime_enabled: false`).
- A inspeção estática não substitui validação dinâmica de runtime, bancos de dados em ambiente real ou testes automatizados executados sob autorização.
- A qualidade do Context Repository depende de revisão humana contínua e de reconciliação periódica frente a novos commits nas aplicações.

## Revisão

Reavaliar ao final das etapas de descoberta (Java Pilot, descoberta completa das nove aplicações) e quando o runtime próprio do INF Harness passar a ser projetado em versões futuras.
