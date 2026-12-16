# Preparação de fechamento — INF Harness 0.3.0

Data: 2026-12-16. Estado: **em desenvolvimento; revisão humana e testes pendentes**.

## Escopo e evidências

| Item | Estado | Evidência |
|---|---|---|
| Fundação de skills, schemas, governança e vendoring | Implementados | `.harness/skills/registry.yaml`, `.harness/vendor/skills.lock.yaml`, `docs/adr/ADR-0004-skill-management.md`, `docs/adr/ADR-0005-external-skill-governance.md` |
| Validação estrutural das skills | Aprovada nesta análise: 11 skills, zero erros e avisos | `.venv/Scripts/python.exe -B .harness/tools/skill-validator/validate_skills.py`, saída 0 em 2026-12-16 |
| Validação estrutural do contexto | Aprovada nesta análise: 9 perfis, zero erros e avisos | `.venv/Scripts/python.exe -B .harness/tools/context-validator/validate_context.py`, saída 0 em 2026-12-16 |
| Testes dos validadores | Bloqueados no ambiente desta análise | `unittest discover` com `.venv` falhou por `PermissionError` ao criar fixtures em diretórios temporários, inclusive com `TEMP` e `TMP` apontando para o workspace; não se pode inferir falha funcional das ferramentas |
| Skills | 6 ativas; 5 experimentais supervisionadas | `.harness/skills/registry.yaml`; `bug-investigation` aprovada para uso experimental supervisionado pelo coordenador humano em 2026-12-16; aprovação estrutural não equivale a aprovação comportamental ou de segurança |
| Avaliações | Evidências históricas disponíveis; revisão independente e humana ainda necessária conforme os próprios registros | `skill-foundation.md`, `external-skill-governance.md`, `.harness/evaluations/skill-selection.yaml`, `.harness/evaluations/bug-investigation.yaml` |
| Runtime, automação e integrações | Desabilitados; fora do funcionamento declarado atual | `.harness/config.yaml` |

## Pendências para decisão e revisão

1. Executar as duas suítes automatizadas em ambiente que permita criar e remover fixtures temporárias e registrar os resultados. Os comandos estão nos READMEs dos validadores.
2. Revisar o escopo proposto da release e os resultados comportamentais e de segurança, incluindo as limitações e a independência das avaliações. A autoavaliação de um agente não constitui aprovação humana.
3. `bug-investigation` foi aprovada para uso experimental supervisionado em 2026-12-16; qualquer promoção futura a `active` exige critérios e aprovação próprios.
4. Decidir sobre as pendências de avaliação das skills experimentais e registrar quaisquer limitações aceitas na release. Promoção a `active` exige os critérios e aprovações específicos de cada skill.
5. Após revisão dos resultados e aprovação humana do escopo e limitações, atualizar os estados de release coerentemente. Commit, tag e push exigem autorização específica.

Os estados de atualidade dos perfis são os registrados no índice; esta análise não reconciliou os commits e working trees das nove aplicações. As alterações locais preexistentes no repositório central integram o estado analisado e devem ser revisadas pelo responsável.
