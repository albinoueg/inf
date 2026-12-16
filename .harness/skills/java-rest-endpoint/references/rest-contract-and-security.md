# Guia de Contratos REST, Compatibilidade e Segurança (Java)

> **Referência sob demanda de `java-rest-endpoint`** (carregar nas Etapas 3 e 4 durante a definição de contrato REST, avaliação de consumidores e análise de segurança e consistência de dados).

---

## 1. Definição de contrato REST e classificação de compatibilidade

### 1.1 Checklist de contrato

Para cada endpoint novo ou alterado, explicitar:

- **Semântica dos métodos HTTP e URI:** respeitar a semântica de `GET` (leitura segura), `POST`, `PUT`, `PATCH` e `DELETE`, bem como o *context root* e o versionamento existentes (ex.: `/v1/...`, `/v2/...`), sem impor padrões incompatíveis com convenções legadas já publicadas e sem criar nova versão sem necessidade demonstrada e autorização.
- **Separação entre persistência e contrato público:** expor DTOs específicos na camada REST em vez de serializar diretamente entidades de persistência (`@Entity`), evitando vazamento de estrutura interna e acoplamento de contrato ao banco.
- **Entradas, paginação, ordenação e filtros:** explicitar parâmetros (`@PathVariable`, `@RequestParam`, cabeçalhos, `@RequestBody`), tipos compatíveis com Java/Jackson reais, obrigatoriedade e validações; definir limites seguros de paginação (padrão e máximo) e validar campos permitidos de ordenação e filtros contra lista explícita (*allowlist*) compatível com o projeto.
- **Saídas e contrato de erro:** definir DTO de resposta, códigos HTTP (sucesso e falha) e alinhamento com o tratador global existente (ex.: `@ControllerAdvice` e estrutura padrão de erro/mensagem do projeto), evitando vazar *stack traces* ou detalhes internos.
- **Documentação de API:** documentar entradas, respostas e erros usando exclusivamente a infraestrutura já disponível no projeto (ex.: interfaces `*Documentable` / Swagger 2), sem introduzir novas bibliotecas.

### 1.2 Classificação de alterações em endpoints existentes

Ao modificar um endpoint já publicado, classificar explicitamente o impacto contratual:

| Classificação | Critério técnico | Exemplos típicos |
|---|---|---|
| **Alteração compatível** | Clientes existentes continuam operando sem ajuste obrigatório. | Novo campo opcional na resposta (quando clientes ignoram campos desconhecidos confirmadamente) ou novo parâmetro de query opcional com padrão preservado. |
| **Alteração potencialmente incompatível** | Pode afetar clientes dependendo de desserialização estrita, ordem, valores esperados ou tratamento de erro. | Alteração de código HTTP de erro, mudança de formato de data/precisão numérica, ampliação de validação de entrada ou novo valor de enum. |
| **Quebra de contrato confirmada** | Invalida explicitamente chamadas ou desserialização de consumidores existentes. | Renomear/remover rota ou campo, tornar opcional em obrigatório na entrada, alterar tipo de campo ou método HTTP. |
| **Impacto pendente de verificação** | Existência, versão ou forma de desserialização do consumidor não pôde ser confirmada estaticamente. | Consumidor externo não mapeado ou campo cujo uso no cliente não foi inspecionado. |

### 1.3 Distinção entre contrato publicado e impacto em consumidores

- Separar explicitamente três níveis de análise:
  1. **Quebra do contrato publicado:** incompatibilidade objetiva na rota, verbo, parâmetros, DTO ou código HTTP exposto pela API.
  2. **Impacto potencial em consumidores:** risco inferido sobre clientes identificados em `workspace.yaml`, `PROFILE.yaml` ou `INTEGRATIONS.md` (ex.: `eon`, `gal-mobile`) cujo consumo específico do campo/rota ainda não foi verificado.
  3. **Impacto confirmado em consumidores:** impacto comprovado mediante evidência localizada (`path#locator`) no código do consumidor inspecionado.
- **Não presumir falhas operacionais em clientes apenas por sua identificação no Context Repository.**
- Registrar exatamente quais contratos ou DTOs podem ser afetados, sem modificar automaticamente os repositórios consumidores (encaminhar ajustes de clientes para fluxo separado e autorizado).

---

## 2. Segurança e consistência de dados

### 2.1 Autenticação, autorização e validação

- **Autenticação:** verificar se a rota exige token/sessão conforme a configuração real de segurança do projeto (filtros, `HttpSecurity`, listas de rotas isentas em `WebSecurity.ignoring()` ou filtros corporativos).
- **Autorização funcional:** confirmar papéis/permissões necessários em fonte confiável; **nunca inventar roles** nem presumir que ausência ou presença isolada de `@PreAuthorize` comprova vulnerabilidade ou proteção integral sem inspecionar toda a cadeia de segurança.
- **Restrições de propriedade e acesso a recursos:** verificar se o usuário autenticado pode acessar ou modificar apenas recursos aos quais tem direito, evitando exposição indevida por identificador previsível.
- **Validação de entradas:** validar campos obrigatórios, tamanhos, faixas, formatos e referências antes de acionar regras de negócio ou persistência.
- **Proteção de informações sensíveis:** não retornar segredos, credenciais, dados fiscais desnecessários ou detalhes internos em respostas ou logs.
- **Integridade dos controles:** nunca desativar autenticação, autorização, filtros ou validações existentes para facilitar desenvolvimento ou teste.

### 2.2 Transações, concorrência e idempotência

- **Limites transacionais:** posicionar transações na camada de serviço adequada (evitando lógica transacional ou acesso direto a repositórios no controller), respeitando o modelo de persistência do projeto.
- **Concorrência:** considerar atualizações simultâneas sobre o mesmo recurso e riscos de condição de corrida em operações de escrita.
- **Idempotência:** em operações sujeitas a reenvio, falhas de rede ou filas de sincronização mobile (ex.: cadastro/emissão reenviados por retentativa), avaliar explicitamente como evitar duplicidade ou efeitos colaterais repetidos.
- **Estrutura de dados:** não alterar schemas de banco, tabelas, índices ou migrations dentro do escopo de `java-rest-endpoint`; quando houver necessidade, registrar a dependência e encaminhar para autorização e fluxo dedicados.
