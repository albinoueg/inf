# Registro de Descobertas (Findings) — INF Harness

> INF Harness v0.2.0 (em desenvolvimento) — REF-006

## 1. Objetivo

Centralizar, de forma rastreável e sanitizada, descobertas técnicas e observações de segurança coletadas durante as etapas de descoberta e reconciliação do INF Harness, sem modificar os repositórios das aplicações.

## 2. Documentos

- [TECHNICAL-FINDINGS.md](TECHNICAL-FINDINGS.md) — divergências, dependências sem uso estático observado, possíveis defeitos não reproduzidos, lacunas e riscos técnicos.
- [SECURITY.md](SECURITY.md) — observações sanitizadas de segurança (sem qualquer valor sensível).

## 3. Taxonomia obrigatória

Todo registro neste diretório deve classificar explicitamente sua natureza:

| Classificação | Significado |
|---|---|
| `fato-observado` | Evidência verificada diretamente em arquivo-fonte ou configuração no commit inspecionado. |
| `possivel-defeito` | Comportamento ou configuração aparentemente incorreta observada estaticamente, **ainda não reproduzida** em execução/build. |
| `hipotese` | Interpretação plausível a partir de indícios parciais; requer confirmação direta antes de ação corretiva. |
| `impacto-potencial` | Consequência possível em consumidores, builds, runtime ou manutenção caso o achado se confirme ou evolua. |
| `pendente-investigacao` | Item identificado cuja confirmação depende de outro repositório, execução autorizada ou esclarecimento humano. |

## 4. Regras de segurança e manutenção

- **Sanitização absoluta:** nunca registrar senhas, tokens, chaves privadas, API keys, credenciais de teste ou dados pessoais.
- **Somente registro:** achados documentados aqui **não autorizam** correções automáticas nos repositórios das aplicações; qualquer correção requer tarefa dedicada e aprovação explícita.
- Sempre registrar `project_id`, `commit`, `working_tree_state`, `inspected_at` e `path#locator`.
