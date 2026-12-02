# <NOME_DA_APLICACAO> — Integrações

> **Estado da descoberta:** `not-started` | **Revisão humana:** `pending`  
> **Projeto ID (`workspace.yaml`):** `<project-id>`  
> **Última inspeção:** `<YYYY-MM-DD ou unknown>` | **Commit:** `<hash ou unknown>` | **Working tree:** `<clean | dirty | unknown>`

> **Aviso de segurança:** Não registrar credenciais, senhas, tokens, chaves de API, URLs internas com segredos ou dados sensíveis neste documento.  
> **Regra de evidência:** Não inferir que a aplicação utiliza diretamente determinado banco de dados ou serviço externo somente porque uma biblioteca compartilhada ou dependência interna o utiliza.

## 1. Dependências de compilação

| Artefato / Projeto | Tipo | Uso (`usage`) | Escopo de busca (`search_scope`) | Status | Evidência (`path#locator`) |
|---|---|---|---|---|---|
| `<group:artifact:version>` | `<bom / build / library>` | `<managed-only / consumed / no-usage-observed / transitive>` | `<escopo inspecionado>` | `pending-verification` | `<caminho#localizador>` |

## 2. Integrações diretas

### 2.1 APIs e serviços expostos diretamente

| Contexto / Base Path | Protocolo | Autenticação | Status | Evidência (`path#locator`) |
|---|---|---|---|---|
| `<base-path ou N/A>` | `<HTTP/REST/etc.>` | `<mecanismo ou unknown>` | `pending-verification` | `<caminho#localizador>` |

### 2.2 APIs, serviços e bancos consumidos diretamente

| Destino | Escopo | Protocolo / Client | Autenticação | Status | Evidência (`path#locator`) |
|---|---|---|---|---|---|
| `<servico ou banco>` | `<intra-domain / cross-domain / externo / local>` | `<HTTP/SQLite/etc.>` | `<mecanismo ou unknown>` | `pending-verification` | `<caminho#localizador>` |

## 3. Integrações delegadas a bibliotecas internas

Integrações cuja execução, configuração de datasource ou cliente reside em um módulo/biblioteca compartilhada (ex.: `fis-domain`, `gal-common`), e não diretamente no código desta aplicação:

| Biblioteca interna | Recurso / Serviço delegado | Evidência indireta observada nesta aplicação | Status |
|---|---|---|---|
| `<ex.: fis-domain>` | `<ex.: persistência JPA, Solr, WSO2>` | `<ex.: ExceptionHandler, DomainInitializer, imports>` | `pending-verification` |

## 4. Consumidores conhecidos

| Consumidor (`project_id`) | Domínio | Protocolo / Contrato | Status | Evidência (`path#locator`) |
|---|---|---|---|---|
| `<consumidor ou N/A>` | `<fis / gal / external>` | `<HTTP/REST / build>` | `pending-verification` | `<caminho#localizador>` |

## 5. Integrações externas ainda não verificadas e lacunas

- `<Listar integrações externas apenas referenciadas em logs, filtros, propriedades ou documentação sem verificação direta de contrato, marcando explicitamente como pending-verification ou unknown.>`
