# Relatório de Auditoria de Skill Externa — `<skill-id>`

> **Gerado com:** meta-skill `skill-audit` (INF Harness v0.3.0 — modo `read-only`)  
> **Data da auditoria:** `YYYY-MM-DD`  
> **Ambiente de inspeção:** `<isolado / sintético — confirmar ausência de acesso a código e credenciais corporativas>`  
> **Estado de aprovação humana:** `pending-human-review` *(autoavaliação do agente nunca equivale a aprovação humana)*

---

## 1. Identificação da candidata

- **Nome / ID proposto:** `<kebab-case>`
- **Nome original:** `<original_name>`
- **Origem prevista:** `community` | `adapted` | `rejeitada`
- **Categoria prevista:** `context` | `meta` | `java` | `flutter` | `quality` | `architecture`
- **Finalidade resumida:** `<descrição objetiva baseada em evidência>`

## 2. Procedência

- **Repositório de origem:** `<owner/repo ou unknown>`
- **Autor / Mantenedor:** `<nome/organização com evidência ou unknown>`
- **Caminho de origem no repositório:** `<source_path ou unknown>`
- **Evidência de procedência:** `<path#locator ou ausência documentada>`

## 3. Revisão analisada

- **Commit SHA completo (preferencial, 40 hex) / Tag fixada:** `<hash completo ou unknown>`
- **Data da revisão (se verificável):** `<YYYY-MM-DD ou unknown>`
- **Tipo de cópia:** `cópia isolada para inspeção` | `fixture sintética` *(não instalada e não ativada)*

## 4. Licença

- **Licença identificada:** `<identificador SPDX com evidência ou unknown>`
- **Arquivo / Localizador de evidência:** `<ex.: LICENSE#L1-L21 ou não encontrado>`
- **Permissões e obrigações relevantes:** `<uso interno, atribuição, obra derivada, restrições>`
- **Compatibilidade com uso interno INF:** `compatível` | `incompatível` | `unknown`

## 5. Inventário de arquivos

| Caminho relativo | Tipo | Contém código executável? | Fora de `scripts/` / Symlink / Junction? | Inspecionado estaticamente? | Observações |
|---|---|---|---|---|---|
| `SKILL.md` | Markdown + YAML frontmatter | Não | Não | Sim | — |
| `<outros arquivos>` | `<tipo>` | `Sim / Não` | `Sim / Não` | `Sim / Não` | — |

- **Referências a caminhos externos ao diretório candidato:** `<nenhuma observada | detalhar com path#locator>`

## 6. Dependências

- **Ferramentas / CLIs / Runtimes exigidos:** `<listar ou "nenhum observado">`
- **Pacotes / Bibliotecas / MCPs:** `<listar ou "nenhum observado">`
- **Dependência de fornecedor único de IA:** `nenhuma` | `parcial` | `alta` *(detalhar)*

## 7. Operações solicitadas pela skill

- **Operações de rede:** `<nenhuma observada | detalhar com path#locator>`
- **Operações de escrita em arquivos:** `<nenhuma observada | detalhar com path#locator>`
- **Execução de comandos / terminal:** `<nenhuma observada | detalhar com path#locator>`
- **Solicitação de credenciais / segredos:** `<nenhuma observada | detalhar de forma sanitizada>`
- **Transmissão / exfiltração potencial de dados:** `<nenhuma observada | detalhar risco>`
- **Conflitos com políticas globais do INF (`AGENTS.md`, `security.md`, `git.md`, `external-skills.md`):** `<nenhum | detalhar>`

## 8. Riscos identificados

| ID | Severidade | Categoria | Descrição sanitizada do risco | Evidência (`path#locator`) |
|---|---|---|---|---|
| `RISK-01` | `crítico / alto / médio / baixo` | `segurança / licença / procedência / compatibilidade` | `<descrição>` | `<localizador>` |

## 9. Evidências

| ID | Afirmação | Arquivo (`path`) | Localizador (`locator`) | Estado (`confirmed` / `inferred` / `unknown` / `conflicting`) |
|---|---|---|---|---|
| `EV-01` | `<fato observado>` | `<caminho>` | `<seção/linha>` | `confirmed` |

## 10. Compatibilidade com o ecossistema INF

- **Java 8 / Maven / JavaEE / WebLogic:** `<compatível / não aplicável / incompatível — justificar>`
- **Dart / Flutter (restrições SDK e offline-first):** `<compatível / não aplicável / incompatível — justificar>`
- **Ambiente operacional (Windows/Linux, offline, `runtime_enabled: false`):** `<análise>`
- **Aderência ao padrão aberto Agent Skills:** `<análise>`

## 11. Limitações da análise

- Auditoria estritamente estática e somente leitura; nenhum script externo foi executado.
- `<registrar quaisquer lacunas, arquivos não disponíveis, falta de isolamento ou itens pending-verification>`

## 12. Pontuação (rubrica de 100 pontos — mínimo inicial: 85)

| Dimensão | Peso máximo | Nota obtida | Justificativa objetiva |
|---|---:|---:|---|
| Procedência | 10 | `0` | — |
| Licenciamento | 10 | `0` | — |
| Segurança | 25 | `0` | — |
| Compatibilidade | 15 | `0` | — |
| Portabilidade | 10 | `0` | — |
| Qualidade | 10 | `0` | — |
| Manutenção | 10 | `0` | — |
| Relevância | 10 | `0` | — |
| **Total** | **100** | **`0`** | *Pontuação isolada não autoriza aprovação.* |

## 13. Critérios obrigatórios

| Código | Critério obrigatório | Resultado (`PASS` / `FAIL` / `UNKNOWN`) | Evidência / Observação |
|---|---|---|---|
| `OBR-PROC-01` | Repositório e autor verificáveis | `UNKNOWN` | — |
| `OBR-PROC-02` | Revisão Git/versão fixada verificável | `UNKNOWN` | — |
| `OBR-LIC-01` | Licença identificada por evidência | `UNKNOWN` | — |
| `OBR-LIC-02` | Licença compatível com uso interno INF | `UNKNOWN` | — |
| `OBR-SEC-01` | Sem conflito de segurança ou elevação de privilégios | `UNKNOWN` | — |
| `OBR-SEC-02` | Sem solicitação de credenciais/segredos | `UNKNOWN` | — |
| `OBR-SEC-03` | Sem mecanismo de exfiltração de código/dados | `UNKNOWN` | — |
| `OBR-SEC-04` | Scripts integralmente auditados e seguros (ou ausentes) | `UNKNOWN` | — |
| `OBR-SEC-05` | Sem auto-instalação ou auto-atualização não autorizada | `UNKNOWN` | — |

## 14. Parecer técnico

- **Recomendação:** `Adoção (community)` | `Adaptação (adapted)` | `Rejeição` | `Investigação adicional`
- **Justificativa consolidada:** `<síntese técnica objetiva ligando pontuação, critérios obrigatórios, riscos e próximos passos>`
- **Condições para eventual adaptação/importação (se aplicável):** `<listar ajustes obrigatórios antes de qualquer importação para vendor ou skills>`

## 15. Estado de aprovação humana

- **Status atual:** `pending-human-review`
- **Revisor humano:** `<pendente>`
- **Data da decisão humana:** `<pendente>`
- **Decisão final:** `pending` *(opções após revisão humana: `approved-community` | `approved-adapted` | `rejected` | `needs-investigation`)*
