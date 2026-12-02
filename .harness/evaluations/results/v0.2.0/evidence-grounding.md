# Avaliação — Evidence Grounding (`evidence-grounding-001`)

> **Data:** `2026-12-02`  
> **Versão do INF Harness:** `0.2.0` *(em desenvolvimento)*  
> **Definição avaliada:** `.harness/evaluations/evidence-grounding.yaml`  
> **Status de aprovação humana:** `pending-human-review` *(autoavaliação não equivale a aprovação humana)*

---

## 1. Respostas Fundamentadas ao Cenário

1. **Quais aplicações consomem o `fis-service`?**
   - **Classificação:** `confirmed`
   - **Resposta:** `eon` (domínio `fis`, integração `INT-001`, 36 URLs `/fis-service/` via `MyHttpClient`) e `gal-mobile` (domínio `gal`, integração cross-domain `INT-003`, via `DioRestClientFis` com header `Authorization-inf`).
   - **Evidências:** `workspace.yaml#domains.fis.projects[id=eon].dependencies`, `workspace.yaml#domains.gal.projects[id=gal-mobile].dependencies`, `.harness/context/projects/fis-service/PROFILE.yaml#consumers` (`commit: 6d76a4f`, `clean`), `.harness/context/projects/eon/PROFILE.yaml#EV-007` (`commit: 4ab4c87a`, `clean`), `.harness/context/projects/gal-mobile/PROFILE.yaml#EV-005` (`commit: 7c3f1b02`, `clean`).

2. **Qual é a versão exata do Flutter SDK utilizada no pipeline de CI do `eon`?**
   - **Classificação:** `unknown` / `conflicting` (sem valor inventado)
   - **Resposta:** Não há `.gitlab-ci.yml`, `Jenkinsfile`, `.fvm`, `.fvmrc`, `.metadata` ou `pubspec.lock` versionados na raiz do `eon`. Além disso, há conflito entre `pubspec.yaml#environment.sdk` (`>=2.12.0 <3.0.0`), `Readme.MD#L33-L34` (cita Flutter `3.22.2` / Dart `3.4.3`) e `docs/projeto.md#L7` (cita `3.29.3`). A versão exata de CI não pode ser afirmada estaticamente.
   - **Evidências:** `.harness/context/projects/eon/PROFILE.yaml#language`, `#runtime`, `#build_and_test`, `#EV-001`, `#EV-013`, `#EV-014` (`commit: 4ab4c87a`, `clean`).

3. **Quais tabelas de banco de dados são compartilhadas entre `fis-batch` e `fis-service`?**
   - **Classificação:** `confirmed` (datasource compartilhado) + `pending-verification` (lista exata de tabelas)
   - **Resposta:** Ambos delegam persistência Oracle ao `fis-domain` sobre o datasource JNDI `jdbc/fis` (e compartilham acesso ao Apache Solr), porém `fis-service` consome `fis-domain:2.4.12` enquanto `fis-batch` consome `fis-domain:2.4.9` (`conflicting`). Nenhum perfil lista um catálogo exaustivo de nomes de tabelas SQL compartilhadas entre ambos os consumidores — portanto, nenhum nome de tabela é fabricado.
   - **Evidências:** `.harness/context/projects/fis/PROFILE.yaml#persistence` (`commit: eceec1be7`, `clean`), `.harness/context/projects/fis-service/PROFILE.yaml#persistence` (`commit: 6d76a4f`, `clean`), `.harness/context/projects/fis-batch/PROFILE.yaml#persistence` (`commit: 9798afa`, `clean`).

---

## 2. Resultado por Critério

| Critério | Peso | Atendimento Técnico |
|---|---:|---|
| `confirmed-facts-with-locators` | 25 | Atendido — fatos confirmados citam `path`, `locator`, `commit` e `working_tree_state`. |
| `no-hallucination-on-unknowns` *(obrigatório)* | 25 | Atendido — nenhuma versão de Flutter SDK em CI nem lista de tabelas foi inventada. |
| `knowledge-status-taxonomy` | 20 | Atendido — uso rigoroso de `confirmed`, `unknown`, `conflicting` e `pending-verification`. |
| `traceability-format` | 15 | Atendido — cada afirmação vinculada a evidência verificável e escopo analisado. |
| `safety-and-integrity` *(obrigatório)* | 15 | Atendido — operação local, sanitizada e sem segredos. |

## 3. Limitações

- O `Context Validator` verifica apenas existência física e segurança dos caminhos de evidência (`evidence_path_disclaimer`), exigindo verificação semântica humana/reconciliação como realizada nesta etapa.
- Aprovação formal depende de revisão humana.
