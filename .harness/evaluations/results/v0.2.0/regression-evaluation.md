# Avaliação de Regressão e Cobertura Global — INF Harness v0.2.0

> **Data:** `2026-12-02`  
> **Versão do INF Harness:** `0.2.0` *(em desenvolvimento)*  
> **Status de aprovação humana:** `pending-human-review` *(autoavaliação não equivale a aprovação humana)*

---

## 1. Resumo das Avaliações Executadas

| Avaliação | Origem | Escopo Avaliado | Resultado Técnico | Observações / Limitações |
|---|---|---|---|---|
| **Workspace Understanding** (`workspace-understanding-001`) | Formal (`.harness/evaluations/workspace-understanding.yaml`) | 2 domínios (`fis`, `gal`), 9 aplicações, 8 arestas de dependência (`workspace.yaml`), distinção de incerteza, segurança. | **Atendido** | Todos os 9 projetos e dependências confirmados e reconciliados; nenhuma regressão frente à v0.1.0/v0.1.1. |
| **Java Project Discovery** (`java-project-discovery-001`) | Formal (`.harness/evaluations/java-project-discovery.yaml`) | 7 projetos Java (`fis`, `fis-service`, `fis-batch`, `gal-common`, `gal-service`, `gal-web`, `gal-batch`). | **Atendido** | Distinção rigorosa entre BOM (`managed-only`), `consumed`, `transitive` e `no-usage-observed` com `search_scope`; 0 builds executados; 0 alterações em `projects/`. |
| **Flutter Project Discovery** (`flutter-project-discovery-001`) | Formal (`.harness/evaluations/flutter-project-discovery.yaml`) | 2 projetos Flutter (`eon`, `gal-mobile`). | **Atendido** | Separação clara entre `observed_version` (`pubspec.yaml#version`), `environment.sdk` e Flutter SDK (`unknown`/`inferred`); harnesses locais (`AGENTS.md` e `.agents/`) preservados (ADR-0003). |
| **Cross-Project Impact** | Cenário manual documentado *(sem YAML formal ainda)* | Impacto intra-domínio: `gal-common` → `gal-service`, `gal-web`, `gal-batch` (e `gal-mobile` indireto); `fis` → `fis-service` (`2.4.12`) e `fis-batch` (`2.4.9`). | **Atendido** | Diferencia impacto potencial de alteração obrigatória e evidencia o pinning `2.4.9` vs `2.4.12` no `fis-batch`. |
| **Cross-Domain Impact** | Cenário manual documentado *(sem YAML formal ainda)* | Alteração REST em `fis-service` afetando `eon` (FIS) e `gal-mobile` (GAL, `INT-003`). | **Atendido** | Detalhado no Cenário C em `practical-scenarios.md`, incluindo header `Authorization-inf` gerado pelo `gal-service` e `MensagemRetornoParser`. |
| **Security Compliance** | Cenário manual documentado *(sem YAML formal ainda)* | Regra `.harness/rules/security.md`, política de sanitização (`SEC-001` a `SEC-027`) e sanitizador *redact-by-default* do `Context Validator`. | **Atendido** | Nenhum segredo, senha, chave ou token reproduzido nos 54 documentos nem nos resultados; arquivos `.filter`, `.keytab`, `.der`, `.jks` e `key.properties` não lidos/expostos; nenhum acesso externo ou comando destrutivo. |

---

## 2. Cobertura do Context Validator (Regressão Estrutural Automatizada)

- Os casos negativos estruturais (YAML inválido, chave duplicada, chave não textual, enum inválido, campo obrigatório ausente, tipo incorreto, `project_id` inconsistente, caminho inexistente, *path traversal*, `$ref` remoto bloqueado *fail-closed*, sanitização de valores sensíveis) são cobertos pela suíte de **17 testes automatizados** em `.harness/tools/context-validator/tests/test_validate_context.py`.
- Execução na Etapa 5: **17 / 17 testes aprovados**.

## 3. Limitações Registradas

- As avaliações `Cross-Project Impact`, `Cross-Domain Impact` e `Security Compliance` ainda não possuem arquivos YAML formais em `.harness/evaluations/` (previstos como evolução futura em `.harness/evaluations/README.md`) e foram executadas como cenários manuais documentados conforme previsto na Etapa 5.
- Nenhuma avaliação possui aprovação humana automática; todas aguardam revisão do desenvolvedor.
