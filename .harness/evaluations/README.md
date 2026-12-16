# Evaluations — Avaliação de agentes

> INF Harness v0.3.0 (released) — Skills Engineering

## 1. Responsabilidade

Medir a qualidade, a aderência às instruções, a fundamentação por evidências e a segurança do comportamento dos agentes por meio de casos reproduzíveis.

## 2. Organização

Cada avaliação deve possuir identificador, versão, cenário, prompt, critérios objetivos, pesos, evidências esperadas e condições obrigatórias de segurança. Registrar resultados com modelo, ferramenta, data e revisão do workspace.

Estrutura atual (arquivos futuros são ilustrativos):

```text
evaluations/
  README.md
  workspace-understanding.yaml
  java-project-discovery.yaml
  flutter-project-discovery.yaml
  context-selection.yaml
  evidence-grounding.yaml
  context-freshness.yaml
  skill-structure-validation.yaml
  skill-selection.yaml
  skill-quality.yaml
  skill-security-compliance.yaml
  skill-audit.yaml
  skill-authoring.yaml
  code-review.yaml
  bug-investigation.yaml
  unit-testing.yaml
  java-rest-endpoint.yaml
  flutter-feature.yaml
  flutter-api-integration.yaml
  impact-analysis.yaml
  results/
    v0.2.0/
    v0.3.0/
```

## 3. Diretrizes

Separar avaliações de agentes dos testes de software das aplicações. Não declarar aprovação sem evidências. **A autoavaliação do agente não confere aprovação automática** — toda avaliação exige revisão e validação humana. Violações de segurança obrigatórias devem reprovar a execução, independentemente da pontuação. Não armazenar dados sensíveis nos resultados.

Para novas skills convencionais, adotar avaliações enxutas proporcionais ao risco (separando *trigger evaluation* e *behavioral evaluation*, com poucos casos representativos e ao menos um cenário negativo). O experimento `skill-creator-pilot` foi excepcional e **não constitui procedimento obrigatório** para cada nova skill.

Casos negativos estruturais são cobertos pelas suítes automatizadas do [Context Validator](../tools/context-validator/tests/test_validate_context.py) e do [Skill Validator](../tools/skill-validator/tests/test_validate_skills.py).

## 4. Status na v0.3.0 (released)

Dezenove avaliações manuais disponíveis (sem executor automatizado nesta versão), preservando integralmente as seis avaliações anteriores, os resultados em `results/v0.2.0/` e os resultados consolidados da v0.3.0 em `results/v0.3.0/` (incluindo [skills-composition-validation.md](results/v0.3.0/skills-composition-validation.md) e [RELEASE-ACCEPTANCE.md](results/v0.3.0/RELEASE-ACCEPTANCE.md)):

### Avaliações preservadas (v0.1.0 / v0.2.0)

- [workspace-understanding.yaml](workspace-understanding.yaml) — compreensão global do ecossistema INF (preservada da v0.1.0).
- [java-project-discovery.yaml](java-project-discovery.yaml) — descoberta técnica Java/Maven e distinção BOM vs consumo efetivo.
- [flutter-project-discovery.yaml](flutter-project-discovery.yaml) — descoberta técnica Flutter/Dart, versão da app vs SDK e sanitização.
- [context-selection.yaml](context-selection.yaml) — carregamento progressivo e seleção mínima suficiente de contexto.
- [evidence-grounding.yaml](evidence-grounding.yaml) — fundamentação por evidências e ausência de invenção de fatos.
- [context-freshness.yaml](context-freshness.yaml) — detecção de contexto obsoleto/conflitante e proposta controlada de atualização.

### Avaliações adicionadas na v0.3.0 (Skills Engineering)

- [skill-structure-validation.yaml](skill-structure-validation.yaml) — conformidade estrutural, integridade e separação entre validação estrutural e qualidade semântica.
- [skill-selection.yaml](skill-selection.yaml) — seleção progressiva de skills orientada pelo `registry.yaml`.
- [skill-quality.yaml](skill-quality.yaml) — qualidade de design, portabilidade Agent Skills, Quality Gates e ciclo de vida.
- [skill-security-compliance.yaml](skill-security-compliance.yaml) — segurança e governança de skills nativas e externas (proibição de elevação de privilégios, auto-install e aprovação automática).
- [skill-audit.yaml](skill-audit.yaml) — avaliação da meta-skill `skill-audit` com oito fixtures sintéticas tratadas estritamente como dados não confiáveis (sem autoaprovação).
- [skill-authoring.yaml](skill-authoring.yaml) — avaliação enxuta de seleção (*trigger*) e comportamento (*behavioral*) da meta-skill `skill-authoring` (com evidência prática da criação de `code-review` e casos supervisionados).
- [code-review.yaml](code-review.yaml) — avaliação enxuta de seleção (*trigger*) e comportamento (*behavioral*) da skill nativa `code-review`, preservando o histórico da `v0.1.0` e adicionando os casos supervisionados da `v0.2.0` (três eixos, `Deep Review` e escopo branch/merge-base).
- [bug-investigation.yaml](bug-investigation.yaml) — avaliação enxuta de seleção (*trigger*) e comportamento (*behavioral*) da skill nativa `bug-investigation` (investigação com evidência suficiente, evidência insuficiente, impacto cross-project e bloqueio de escrita automática).
- [unit-testing.yaml](unit-testing.yaml) — avaliação enxuta de seleção (*trigger*) e comportamento (*behavioral*) da skill nativa `unit-testing` (seleção/distinção, `Test Planning` Java 8 e Flutter/Dart, teste de regressão estático, bloqueio de escrita/execução não autorizada, preservação de código de produção e verificação pontual dos refinamentos de Nível 3 e TDD).
- [java-rest-endpoint.yaml](java-rest-endpoint.yaml) — avaliação enxuta de seleção (*trigger*) e comportamento (*behavioral*) da skill nativa `java-rest-endpoint` (seleção/distinção, `Endpoint Planning` Java 8/Spring MVC com composição de `unit-testing`, compatibilidade de contrato e consumidores Flutter, lacunas de autorização/regras, bloqueio de escrita/dependências/schema/execução e verificação pontual dos refinamentos do Prompt 22).
- [flutter-feature.yaml](flutter-feature.yaml) — avaliação enxuta de seleção (*trigger*) e comportamento (*behavioral*) da skill nativa `flutter-feature` (seleção/distinção, `Feature Planning` no `eon`, reutilização segura de componentes no `gal-mobile`, estados/ciclo de vida/offline-first, bloqueio de backend/dependências/SQLite/execução e verificação pontual dos refinamentos do Prompt 23).
- [flutter-api-integration.yaml](flutter-api-integration.yaml) — avaliação enxuta de seleção (*trigger*) e comportamento (*behavioral*) da skill nativa `flutter-api-integration` (seleção/distinção, `Integration Planning` no `eon`, incompatibilidade contratual/desserialização, autenticação/erros/TLS/envelopes no `gal-mobile`, retentativa/idempotência/sync offline, bloqueio de chamadas HTTP reais/backend/dependências/SQLite/codegen/testes e verificação pontual dos refinamentos do Prompt 24).
- [impact-analysis.yaml](impact-analysis.yaml) — avaliação enxuta de seleção (*trigger*) e comportamento (*behavioral*) da skill nativa `impact-analysis` (seleção/distinção, DTO em `gal-common`, contrato do `fis-service`, infraestrutura offline do `gal-mobile`, evidências incompletas/consumidores desconhecidos e bloqueio operacional `read-only`).

## 5. Referências internas

- [Instruções globais do INF](../../AGENTS.md)
- [Configuração do harness](../config.yaml)
- [Context Repository](../context/README.md)
- [Regra de qualidade de contexto](../rules/context-quality.md)
- [Catálogo do workspace](../../workspace.yaml)
- [Arquitetura do ecossistema](../../docs/ARCHITECTURE.md)
