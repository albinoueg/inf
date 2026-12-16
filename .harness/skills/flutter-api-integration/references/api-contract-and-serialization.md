# Verificação de Contrato REST, Serialização, Paginação e Arquivos (Flutter)

> **Referência sob demanda de `flutter-api-integration`** (carregar nas Etapas 2 e 3 ao verificar contratos REST, planejar serialização/desserialização tipada, paginação ou transferência de arquivos).

---

## 1. Verificação do contrato REST

Confirmar explicitamente a partir de fontes autorizadas (Context Repository, código do cliente semelhante e, quando permitido, inspeção somente leitura estritamente localizada do backend):

- **Rota e verbo:** método HTTP, *context root*, versão da API (`/v1`, `/v2`, etc.), parâmetros de caminho e query.
- **Cabeçalhos e mídia:** cabeçalhos obrigatórios, `Content-Type` e `Accept` quando pertinentes, e exigências de autenticação/autorização.
- **Payloads e respostas:** corpo da requisição, status HTTP de sucesso (incluindo `204 No Content` / respostas sem corpo e `202 Accepted` / processamento assíncrono) e de erro, estrutura de resposta, campos obrigatórios, opcionais e *nullable*.
- **Separação de confiabilidade e estágios do contrato:** distinguir explicitamente quatro estados distintos: **(1)** contrato documentado (possivelmente desatualizado), **(2)** contrato identificado no código-fonte e respectiva revisão/commit, **(3)** contrato aprovado para implementação futura e **(4)** contrato efetivamente implantado em ambiente. **Nunca tratar cenários sintéticos ou contratos encontrados localmente como comprovação do comportamento de ambientes reais**, e nunca consultar endpoints reais para descobrir contratos sem autorização específica.
- **Incompatibilidade contratual:** quando o contrato observado divergir do esperado, registrar a evidência e as consequências e encaminhar para o fluxo do backend sem alterar o servidor.

---

## 2. Serialização e desserialização fortemente tipadas

- **Reuso estrito:** utilizar exatamente o mecanismo de serialização já presente no projeto (`fromJson`/`toJson` manuais ou o já adotado) — **não instalar** `freezed`, `built_value` ou outros pacotes nem executar geradores de código automaticamente.
- **Mapeamento seguro Java ↔ Dart:** verificar nomes exatos de campos JSON, tipos compatíveis, *nullability* (respeitando a versão real de Dart sem assumir recursos de Dart 3 sem confirmação), identificadores, datas/horários/fusos, listas e objetos aninhados.
- **Precisão e compatibilidade:** preservar precisão de valores monetários/fiscais (evitando conversões imprecisas), tratar enums e valores desconhecidos de forma defensiva e suportar estruturas padronizadas/envelopes genéricos com compatibilidade retroativa.
- **Tratamento de incompatibilidades de tipo:** validar e tratar explicitamente divergências entre valores recebidos no JSON e os tipos esperados em Dart (ex.: número vs. string, campo ausente ou nulo inesperado), evitando falhas silenciosas ou casts inseguros.
- **DTOs compartilhados:** não alterar DTOs reutilizados por outras features sem avaliar impactos sobre todos os consumidores locais.
- **Parsing em background:** considerar execução de parsing pesado em *isolate* somente quando houver necessidade demonstrada, compatibilidade com a versão de Flutter/Dart e adequação à plataforma; não introduzir *isolates* desnecessariamente.

---

## 3. Paginação, filtros, ordenação e transferência de arquivos

### Paginação, filtros e ordenação
- Respeitar integralmente a convenção vigente da API (índice inicial `0` vs. `1`, nomes dos parâmetros de página/tamanho, formato de resposta paginada) sem impor um novo formato.
- Preservar apenas filtros e campos de ordenação autorizados pelo contrato.
- Em carregamento incremental (*infinite scroll* / paginação sob demanda), evitar duplicidades ou perda de ordem causadas por requisições concorrentes.

### Upload e download (quando aplicável)
- Seguir contratos `multipart` ou binários já suportados pela API, verificando tipos de arquivo, limites de tamanho e metadados obrigatórios.
- Considerar acompanhamento de progresso, cancelamento, falhas intermediárias e tratamento seguro de arquivos temporários, evitando carregar arquivos grandes integralmente em memória.
- Não acessar arquivos corporativos, dispositivos ou endpoints reais automaticamente para validação.
