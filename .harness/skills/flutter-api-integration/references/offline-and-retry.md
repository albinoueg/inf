# Retentativas, Idempotência e Contexto Offline-First (Flutter)

> **Referência sob demanda de `flutter-api-integration`** (carregar na Etapa 3 quando a integração envolver escrita, falhas de comunicação, retentativas ou projeto *offline-first* confirmado).

---

## 1. Retentativas e idempotência

- **Diferenciar tipos de falha:** separar falhas transitórias (ex.: indisponibilidade momentânea, queda breve de rede) de falhas definitivas (ex.: erro de validação `400`/`422`, autorização `403`, payload incompatível) — nunca repetir automaticamente qualquer requisição que falhou.
- **Cuidados em operações de escrita:** considerar efeitos colaterais de `POST`/`PUT`/`PATCH`/`DELETE` e respostas perdidas em trânsito. **Nunca presumir ausência de persistência no servidor apenas porque ocorreu timeout ou queda de conexão no cliente.**
- **Garantia de idempotência:** verificar se o contrato do backend oferece idempotência real; **não introduzir unilateralmente** chaves de idempotência ou novos headers não suportados pelo servidor.
- **Políticas existentes:** reutilizar mecanismos de retry, backoff, limites de tentativas e prevenção contra requisições duplicadas já presentes no projeto.

---

## 2. Contexto *offline-first* e sincronização (somente quando confirmado)

Aplicar exclusivamente em projetos cujo contexto confirme operação *offline-first* (como `gal-mobile`). **Não introduzir** mecanismos offline, filas locais ou SQLite em projetos *online-only* (como `eon`) sem necessidade demonstrada e fluxo autorizado.

Quando *offline-first* estiver confirmado:

- **Reuso de infraestrutura:** preservar persistência local, filas de sincronização, schedulers, managers e handlers existentes, sem criar filas paralelas nem alterar protocolos de sincronização automaticamente.
- **Falhas parciais e confirmação:** considerar falhas intermediárias entre a persistência remota e a confirmação local; **nunca marcar uma operação como sincronizada sem cumprir os critérios reais de confirmação** definidos pelo contrato e pelo handler.
- **Estados e ordenação:** preservar estados de pendência, sucesso e erro, respeitando dependências e ordenação entre tarefas na fila quando existentes.
- **Fronteira de banco local:** não alterar schemas SQLite ou criar migrations no escopo padrão de `flutter-api-integration`; quando houver necessidade estrutural, registrar e encaminhar para fluxo separado autorizado.
