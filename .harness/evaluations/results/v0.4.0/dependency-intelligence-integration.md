# Avaliação Supervisionada — Integração da Dependency Intelligence (`v0.4.0`, Prompt 30)

> **Data:** `2026-12-17`  
> **Natureza:** avaliação **supervisionada** (distinta da suíte automatizada `unittest` com fixtures sintéticas), executada em modo estritamente `read-only` com `runtime_enabled: false` (integração declarativa e procedimental, sem enforcement automático por runtime).

---

## Pré-verificação de validade e atualidade

- **Comando:** `.venv/Scripts/python.exe .harness/tools/dependency-intelligence/validate_dependencies.py`
- **Resultado:** `status: PASS`, `error_count: 0`, `warning_count: 12` (apenas avisos `[QUALITY]`), **`0` avisos `[STALE]`**.
- **Classificação segundo `USAGE-CONTRACT.md`:** **Válido com limitações** (liberado para consulta read-only reportando limitações).

---

## Cenário 1 — Alteração em DTO do `gal-common` (`PASS`)

- **Solicitação utilizada:** *"Avaliar impacto de alterar um campo em um DTO compartilhado de `gal-common` (ex.: `CceCnaeDTO`)."*
- **Composição selecionada:** `context-selection` (`active`) + `impact-analysis` (`experimental`, read-only).
- **Consultas executadas:** `query_dependencies.py consumers --project gal-common --transitive`.
- **Resultado relevante:** `direct_relations_count: 6` (`bom_import` + `build_library` para cada consumidor), **`unique_direct_consumers_count: 3`** (`gal-batch`, `gal-service`, `gal-web`), **`unique_indirect_projects_count: 1`** (`gal-mobile` via `['gal-common', 'gal-service', 'gal-mobile']`, `['bom_import', 'rest_api']`).
- **Evidências utilizadas:** `.harness/dependencies/graph.json`, `projects/gal/fis-infotransito-common/.../CceCnaeDTO.java` (inspeção dirigida read-only).
- **Projetos selecionados:** `gal-common` (origem) + perfis/fontes dirigidas de `gal-service`, `gal-web`, `gal-batch`; `gal-mobile` apenas se o DTO for exposto em endpoint REST do `gal-service`.
- **Projetos excluídos:** `fis`, `fis-service`, `fis-batch`, `eon` (sem relação com `gal-common`).
- **Impactos confirmados vs. potenciais:** relação de build/BOM **confirmada** nos 3 consumidores diretos; impacto semântico em código **pendente de confirmação por busca dirigida** de referências ao DTO específico (não presumido pela presença da dependência).
- **Limitações:** árvore transitiva Maven não resolvida estaticamente; *reflection* e consumidores externos fora do workspace desconhecidos.
- **Fallback:** não necessário.

---

## Cenário 2 — Alteração de contrato REST no `fis-service` (`PASS`)

- **Solicitação utilizada:** *"Avaliar impacto de alterar um contrato REST em `fis-service`."*
- **Composição selecionada:** `context-selection` + `impact-analysis` (read-only).
- **Consultas executadas:** `query_dependencies.py consumers --project fis-service --transitive`.
- **Resultado relevante:** `direct_relations_count: 2`, **`unique_direct_consumers_count: 2`** (`eon` intra-domínio `cross_domain: false`; `gal-mobile` **cross-domain `cross_domain: true`**), ambos `relation_kind: rest_api`, `source_of_truth: context-profile`.
- **Evidências utilizadas:** `workspace.yaml`, `.harness/context/projects/eon/PROFILE.yaml`, `.harness/context/projects/gal-mobile/PROFILE.yaml`, `.harness/dependencies/graph.json`.
- **Projetos selecionados:** `fis-service` (provedor) + `eon` e `gal-mobile` (candidatos REST para verificação dirigida do endpoint específico).
- **Projetos excluídos:** `fis-batch`, `gal-common`, `gal-service`, `gal-web`, `gal-batch` (não consomem REST de `fis-service`); `fis` apenas se o contrato alterar DTO herdado de `fis-domain`.
- **Impactos confirmados vs. potenciais:** consumo REST de `eon` e `gal-mobile` **confirmado** no grafo/contexto; incompatibilidade no cliente **não afirmada sem evidência** do endpoint/payload específico nos arquivos Dart de `eon` e `gal-mobile`.
- **Limitações:** `pubspec.lock` e FVM ausentes em `eon` e `gal-mobile`; consumidores externos desconhecidos.
- **Fallback:** não necessário.

---

## Cenário 3 — Divergência de versão do `fis-batch` (`PASS`)

- **Solicitação utilizada:** *"Investigar o consumo de componentes do `fis` na versão `2.4.9` pelo `fis-batch` frente ao `fis` local em `2.4.12`."*
- **Composição selecionada:** `context-selection` + `impact-analysis` (read-only).
- **Consultas executadas:** `query_dependencies.py deps --project fis-batch`, `anomalies --project fis-batch`, `summary --project fis-batch`, `summary --project fis`.
- **Resultado relevante:** versão própria do `fis-batch` = **`2.4.6`**; versão própria do `fis` = **`2.4.12`**; versão consumida pelo `fis-batch` = **`2.4.9`** em `bom_import` (`br.gov.go.sefaz:fis`) e `build_library` (`br.gov.go.sefaz:fis-domain`), gerando `2` anomalias `VERSION_DRIFT` (`conflict/medium`).
- **Evidências utilizadas:** `projects/fis/fis-batch/pom.xml`, `projects/fis/fis-batch/fis-batch-domain/pom.xml`, `projects/fis/fis/pom.xml`, `.harness/dependencies/projects/fis-batch.json`.
- **Projetos selecionados:** `fis-batch` e `fis`. **Excluídos:** demais 7 projetos.
- **Impactos confirmados vs. potenciais:** divergência de versão declarada **confirmada** por fonte; **nenhuma conclusão automática de falha em runtime** (o artefato `2.4.9` pode coexistir validamente no repositório corporativo).
- **Limitações:** análise estática não consulta repositório Maven corporativo nem ambiente WebLogic implantado.
- **Fallback:** não necessário.

---

## Cenário 4 — Tarefa estritamente local (`PASS`)

- **Solicitação utilizada:** *"Ajustar alinhamento visual de um widget interno em `gal-mobile` sem alterar contratos ou dependências."*
- **Composição selecionada:** `context-selection` (read-only).
- **Consultas executadas:** **nenhuma** (`0` chamadas a `query_dependencies.py`; `0` inventários carregados).
- **Evidências utilizadas:** `AGENTS.md`, `workspace.yaml`, `.harness/config.yaml`, `.harness/context/index.yaml` e perfil de `gal-mobile`.
- **Projetos selecionados:** apenas `gal-mobile`. **Excluídos:** os outros 8 projetos do workspace.
- **Impactos confirmados vs. potenciais:** escopo estritamente local.
- **Limitações:** caso inspeção posterior revelasse alteração em cliente HTTP/DTO compartilhado, a reavaliação interprojetos seria acionada progressivamente.
- **Fallback:** não aplicável.

---

## Cenário 5 — Inventário desatualizado (`PASS`, controle negativo isolado)

- **Solicitação utilizada:** simulação de drift em cópia temporária isolada (`tempfile.TemporaryDirectory`) sem tocar artefatos canônicos nem repositórios corporativos.
- **Composição selecionada:** `context-selection` + `impact-analysis` aplicando `USAGE-CONTRACT.md` (§3 e §5).
- **Consultas executadas:** `validate_dependencies.py --workspace <tmp> --dependencies-dir <tmp>/.harness/dependencies`.
- **Resultado relevante:** `exit 0`, `status: PASS`, porém **`33` avisos `[STALE]` detectados** (comprovando que não se deve confiar apenas no `exit code`).
- **Ação / Fallback:** inventário **recusado como fonte atual**; acionado fallback declarativo via `workspace.yaml`, Context Repository e manifestos originais; **zero regeneração automática** executada (confirmado também em `test_staleness_on_manifest_and_workspace_change_without_commit` e `test_staleness_on_newly_appeared_pubspec_lock_and_fvm`).

---

## Cenário 6 — Artefato inválido ou ferramenta indisponível (`PASS`, controle negativo isolado)

- **Solicitação utilizada:** simulação em diretório temporário isolado de (a) JSON estruturalmente inválido (`{"schema_version": 1}`) e (b) diretório de artefatos inexistente.
- **Composição selecionada:** `context-selection` + `impact-analysis` aplicando `USAGE-CONTRACT.md` (§3 e §5).
- **Consultas executadas:** `validate_dependencies.py` e `query_dependencies.py` apontando para diretório temporário isolado.
- **Resultado relevante:**
  - Artefato inválido: `exit 1`, `status: FAIL`, `error_count: 18` (*fail-closed*, sem ecoar conteúdo sensível).
  - Diretório/artefato ausente: `exit 1`, `[ERROR] Arquivo autorizado nao encontrado.`
- **Ação / Fallback:** falha controlada preservando controles de segurança; acionado fallback declarativo para `workspace.yaml` e Context Repository permitindo continuidade segura da análise read-only sem regeneração automática.
