# Dependency Intelligence — Artefatos Derivados (`.harness/dependencies/`)

> **INF Harness `v0.4.0` — Dependency Intelligence (Cobertura integral do workspace: `9/9` projetos)**  
> **Modo:** extração estática, determinística, offline e somente leitura nos repositórios corporativos (`runtime_enabled: false`).

## 1. Finalidade

Armazenar os inventários derivados de dependências técnicas dos nove projetos do INF, o grafo consolidado de relações interprojetos e os JSON Schemas Draft 2020-12 que os validam, sem duplicar as fontes canônicas de identidade ([workspace.yaml](../../workspace.yaml)) e contexto humano-revisado (`.harness/context/projects/*/PROFILE.yaml`).

Todos os arquivos JSON sob `projects/` e `graph.json` são **artefatos derivados, regeneráveis e rastreáveis** aos manifestos originais.

## 2. Estrutura

```text
.harness/dependencies/
  README.md
  schemas/
    project-inventory.schema.json
    dependency-graph.schema.json
  projects/
    eon.json
    fis.json
    fis-batch.json
    fis-service.json
    gal-batch.json
    gal-common.json
    gal-mobile.json
    gal-service.json
    gal-web.json
  graph.json
```

## 3. Cobertura atual (`coverage_mode: "full"`)

- **Inventariados (`9/9`):** `eon`, `fis`, `fis-batch`, `fis-service` (domínio FIS); `gal-batch`, `gal-common`, `gal-mobile`, `gal-service`, `gal-web` (domínio GAL).
- **Referenciados sem inventário (`0/9`)** e **Fora da cobertura (`0/9`)**.
- **Ressalva obrigatória:** cobertura integral do workspace declarado em `workspace.yaml` **não** equivale à resolução completa de dependências transitivas externas, artefatos corporativos fora do workspace (`br.gov.go.sefaz:sefazgo-javaee-*`) nem conhecimento de consumidores externos.

## 4. Semântica das relações e métricas

Todas as arestas em `graph.json` preservam a direção **consumidor → provedor** (`source_project_id` → `target_project_id`), com diferenciação explícita entre `bom_import`, `build_library`, `rest_api` (e relações intra-projeto `module_aggregation`, `parent_inheritance` e `local_package` nos inventários individuais).

As consultas da CLI diferenciam explicitamente:
- `direct_relations_count` (quantidade de arestas semanticamente distintas, ex.: `bom_import` + `build_library`);
- `unique_direct_consumers_count` / `unique_direct_providers_count` (quantidade de projetos únicos, sem contar o mesmo projeto duas vezes);
- `unique_indirect_projects_count` (alcance potencial indireto no grafo estático).

## 5. Limitações explícitas da análise estática

1. **Maven:** não executa `mvn`; a árvore transitiva efetiva permanece desconhecida (`transitive_tree_resolved: false`, `effective_runtime_version: null`).
2. **Flutter/Dart:** não executa `flutter`/`dart`; na ausência de `pubspec.lock` e FVM (`eon`, `gal-mobile`), versões resolvidas exatas, pacotes transitivos e versão efetiva do Flutter SDK permanecem `unknown`. Constraints SDK são classificadas estaticamente em `equivalent`, `partially-overlapping` (observação sem incompatibilidade comprovada), `disjoint` ou `indeterminate`.
3. **Staleness:** o validador verifica (em modo estritamente read-only) o commit Git `HEAD`, working tree dirty, hashes SHA-256 de todos os manifestos e `source_hashes` do grafo (`workspace.yaml` e `PROFILE.yaml` consultados), emitindo avisos `[STALE]` sem regenerar artefatos automaticamente.

## 6. Política de sanitização

Aplica-se **redact-by-default**: valores de propriedades em `<profiles>` Maven (`816` propriedades nos 7 projetos Java) e chaves potencialmente sensíveis não são extraídos nem persistidos; URLs com credenciais ou parâmetros sensíveis são redigidas (`<REDACTED>`).

## 7. Procedimento de regeneração e validação

A partir da raiz do workspace INF:

```powershell
# Extracao integral (9/9 projetos)
.venv/Scripts/python.exe .harness/tools/dependency-intelligence/extract_dependencies.py

# Extracao seletiva (opcional)
.venv/Scripts/python.exe .harness/tools/dependency-intelligence/extract_dependencies.py --projects gal-service gal-mobile

# Validacao fail-closed (schemas + semantica + staleness)
.venv/Scripts/python.exe .harness/tools/dependency-intelligence/validate_dependencies.py
```

Consulte [USAGE-CONTRACT.md](USAGE-CONTRACT.md) para o contrato de consumo pelas skills (`context-selection` e `impact-analysis`) e o [README da ferramenta](../tools/dependency-intelligence/README.md) para consultas e testes automatizados.
