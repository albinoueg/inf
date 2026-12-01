# INF — Domínio GAL

## Instruções globais

Consultar ../../AGENTS.md.

As restrições globais do INF permanecem aplicáveis.

## Contexto funcional

GAL significa Gestão de Apreensões e Liberações.

## Aplicações

- FIS-INFOTRANSITO-COMMON
- FIS-INFOTRANSITO-SERVICE
- FIS-INFOTRANSITO-WEB
- FIS-INFOTRANSITO-BATCH
- FIS-INFOTRANSITO-MOBILE

## Dependências

- SERVICE, WEB e BATCH dependem do COMMON (compilação Maven).
- MOBILE consome APIs REST do SERVICE (`/infotransito-service`), confirmado no código-fonte.
- MOBILE também consome APIs REST do FIS-SERVICE (`/fis-service`, domínio FIS), confirmado no código-fonte.

## Regras específicas

- Avaliar consumidores em alterações no COMMON.
- Preservar contratos REST.
- Considerar os fluxos offline-first existentes.
- Avaliar possíveis impactos na sincronização.
- Preservar a integridade das informações.
- Considerar compatibilidade de dados
  entre backend e aplicativo mobile.

## Contexto de negócio

Consultar docs/BUSINESS-DOMAIN.md
a partir da raiz do workspace INF.

Não presumir regras de negócio não documentadas.

## Restrições

Não modificar outros domínios sem justificativa
técnica e autorização adequada.