# INF — Domínio FIS

## Instruções globais

Consultar ../../AGENTS.md.

As restrições globais do INF permanecem aplicáveis.

## Aplicações

- FIS
- FIS-SERVICE
- FIS-BATCH
- EON

## Dependências

- FIS-SERVICE depende do FIS (compilação Maven).
- FIS-BATCH depende do FIS (compilação Maven).
- EON consome APIs REST do FIS-SERVICE.
- GAL-MOBILE (domínio GAL) também consome APIs REST do FIS-SERVICE (integração cross-domain confirmada).

## Regras específicas

- Avaliar SERVICE e BATCH em alterações
  de componentes compartilhados do FIS
  (considerando eventuais divergências de versão do artefato FIS).

- Avaliar EON e GAL-MOBILE (domínio GAL) em alterações
  de contratos REST do FIS-SERVICE (ou alterações no FIS
  com reflexo nos contratos REST).

- Preservar compatibilidade entre aplicações.

- Identificar as versões das tecnologias
  antes de implementar alterações.

- Consultar os padrões existentes no código.

## Análise de impacto

Utilizar workspace.yaml e docs/DEPENDENCIES.md
como referências iniciais.

Validar as dependências relevantes no código-fonte.

## Restrições

Não modificar outros domínios sem justificativa
técnica e autorização adequada.