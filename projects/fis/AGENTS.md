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

- FIS-SERVICE depende do FIS.
- FIS-BATCH depende do FIS.
- EON consome APIs do FIS-SERVICE.

## Regras específicas

- Avaliar SERVICE e BATCH em alterações
  de componentes compartilhados do FIS.

- Avaliar EON em alterações de contratos REST
  do FIS-SERVICE.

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