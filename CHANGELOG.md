# Changelog — INF Harness

Todas as alterações relevantes na infraestrutura central do **INF Harness**
e na documentação compartilhada do ecossistema **INF** são registradas neste arquivo.

## [0.2.0] — Context Engineering

### Added

- Context Repository centralizado.
- Catálogo de contexto das nove aplicações.
- JSON Schema Draft 2020-12 para perfis técnicos.
- Templates padronizados de documentação.
- Skill project-discovery.
- Skill java-project-discovery.
- Skill flutter-project-discovery.
- Skill context-selection.
- Skill context-reconciliation.
- Regra context-quality.
- Context Validator em Python.
- Suíte automatizada de testes do validador.
- Estados independentes de descoberta, revisão, validação e atualidade.
- Rastreabilidade de evidências por arquivo, localizador e commit.
- Registro de descobertas técnicas e de segurança.
- ADR-0002 — Context Management.
- ADR-0003 — Local Harness Coexistence.
- Contexto técnico das nove aplicações do INF.

### Changed

- Carregamento progressivo de contexto.
- Hierarquia de instruções.
- Classificação de dependências.
- Estratégia de reconciliação de conhecimento.
- Avaliações de descoberta e qualidade.
- Documentação arquitetural compartilhada.

### Security

- Validação offline com abordagem fail-closed.
- Sanitização de mensagens de erro.
- Rejeição de propriedades YAML e JSON duplicadas.
- Validação segura de caminhos.
- Proteção contra path traversal.
- Preservação das restrições globais de segurança.

### Validation

- Nove aplicações documentadas.
- Perfis técnicos submetidos à validação formal.
- Avaliações de descoberta, seleção e reconciliação de contexto.
- Testes automatizados do Context Validator.
- Revisão humana do conhecimento produzido.

### Limitations

- Runtime próprio ainda não implementado.
- Seleção de contexto executada por procedimentos declarativos.
- Reconciliação supervisionada.
- Ausência de orquestração automática.
- Memória operacional e integrações externas ainda desabilitadas.

---

## [0.1.1] — 2026-12-01 — Context Reconciliation

Reconciliação do catálogo do workspace, das instruções de domínio e da
documentação arquitetural com evidências obtidas por inspeção estática
direta nos repositórios das aplicações.

### Adicionado

- Registro da integração REST **cross-domain** confirmada entre `GAL-MOBILE` (`fis-infotransito-mobile`) e `FIS-SERVICE` (`/fis-service`) em `workspace.yaml`, `docs/ARCHITECTURE.md`, `docs/DEPENDENCIES.md`, `docs/INTEGRATIONS.md` (`INT-003`), `projects/fis/AGENTS.md` e `projects/gal/AGENTS.md`.
- Inclusão de `GAL-MOBILE` nos critérios de análise de impacto de alterações em `FIS-SERVICE` e `FIS`.
- Registro preliminar de integrações externas observadas em configuração estática (`eon-service`, `sfc-rs`, `nfeweb`, WSO2, `token-service`, UCM, DTE, FTP e e-mail) em `docs/INTEGRATIONS.md`.
- Adição dos termos técnicos `Maven` e `EAR` e refinamento de `InfoTrânsito` em `docs/GLOSSARY.md`.
- Criação deste `CHANGELOG.md` e link correspondente no `README.md`.

### Alterado

- Versão do INF Harness atualizada de `0.1.0` para `0.1.1` em `workspace.yaml`, `.harness/config.yaml` (`stage: context-reconciliation`) e `README.md`.
- Caminhos dos nove repositórios padronizados em letras minúsculas no `workspace.yaml`, refletindo a estrutura física real em `projects/fis/` e `projects/gal/`.
- Status da integração REST `GAL-MOBILE → GAL-SERVICE` (`/infotransito-service`) atualizado de `pending-verification` para confirmada (`INT-002`).
- Diagrama Mermaid em `docs/ARCHITECTURE.md` atualizado com as integrações confirmadas e a aresta cross-domain `GAL-MOBILE → FIS-SERVICE`.
- Seção de tecnologias em `docs/ARCHITECTURE.md` atualizada com fatos confirmados nos `pom.xml` raiz e `pubspec.yaml` (Java 8, Maven, EAR, JavaEE SEFAZ `1.17.1`, Dart/Flutter).

### Corrigido

- Nomenclatura `FIS_INFOTRANSITO-SERVICE` corrigida para `FIS-INFOTRANSITO-SERVICE` em `README.md`, `docs/ARCHITECTURE.md` e `projects/gal/AGENTS.md`.
- Removida a duplicação integral de conteúdo existente em `docs/DEPENDENCIES.md`.

### Descobertas e Divergências Registradas (Sem Alteração nas Aplicações)

- **Divergência de versão Maven no domínio FIS:** O projeto `FIS` e o `FIS-SERVICE` utilizam a versão `2.4.12` do artefato `br.gov.go.sefaz:fis`, enquanto o `FIS-BATCH` referencia a versão `2.4.9`. Nenhuma dependência foi alterada nesta release.
- **Informações tecnológicas ainda pendentes de confirmação:**
  - Uso efetivo de Spring / Spring Batch nos `pom.xml` dos submódulos Java.
  - Versões exatas do Flutter SDK utilizadas em build/CI (`EON` e `GAL-MOBILE`).
  - Mapeamento de bancos de dados, schemas e tabelas compartilhadas por aplicação.
  - Contratos REST detalhados (endpoints, payloads, DTOs e autenticação/autorização).
  - Pipelines CI/CD, ambientes de implantação e levantamento detalhado de integrações externas.

### Riscos de Segurança Registrados (Sanitizado)

- **Credenciais e tokens em arquivos versionados (apps mobile):** Durante a inspeção estática de configurações de ambiente nos repositórios mobile (`EON` e `GAL-MOBILE`), foram observados valores sensíveis hardcoded (chaves/tokens de acesso e credenciais de teste) em arquivos de configuração de flavors/ambientes. Nenhum valor sensível é reproduzido aqui; recomenda-se revisão dedicada nos respectivos repositórios para migração a mecanismo seguro de gestão de segredos e revogação/rotação caso aplicável.

---

## [0.1.0] — Workspace Foundation

- Estrutura inicial do workspace multi-repository do ecossistema INF.
- Criação do catálogo `workspace.yaml`, configuração `.harness/config.yaml`, regras base (`.harness/rules/`), skill `workspace-analysis` e documentação inicial em `docs/`.
