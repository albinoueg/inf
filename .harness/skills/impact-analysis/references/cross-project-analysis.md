# Guia de Análise Direta, Transitiva e Entre Projetos

> **Referência sob demanda de `impact-analysis`** (carregar nas Etapas 3 e 4 para orientar a expansão controlada de impactos diretos e transitivos no ecossistema INF).

---

## 1. Análise de impacto direto (Etapa 3)

Focar inicialmente no projeto e módulo de origem, registrando cada achado com `projeto + path#locator + revisão`:

- **Chamadores e referências:** consumidores diretos de classes, interfaces, métodos, endpoints, widgets, controllers ou serviços alterados.
- **Contratos e DTOs:** assinaturas públicas, campos serializados, mappers, validações e códigos/estruturas de erro.
- **Módulos dependentes:** submódulos Maven ou módulos Flutter internos diretamente acoplados.
- **Testes e segurança:** testes unitários/integração existentes diretamente afetados e configurações de autenticação, autorização ou filtros pertinentes.
- **Regra anti-presunção:** uma dependência declarada em `pom.xml` ou `pubspec.yaml` comprova apenas relação de build/manifest — **não comprova uso efetivo do componente específico alterado** até que haja evidência no código.

---

## 2. Análise de impacto transitivo e entre repositórios (Etapa 4)

Expandir a investigação progressivamente somente quando justificada pelo grafo de `workspace.yaml`, pelas consultas read-only da Dependency Intelligence (conforme [USAGE-CONTRACT.md](../../../dependencies/USAGE-CONTRACT.md)) e pelas evidências encontradas:

- **Uso rigoroso da Dependency Intelligence:** diferenciar `bom_import` (gerenciamento de versões) de `build_library` (dependência de compilação) e `rest_api` (consumo HTTP); utilizar contagens de projetos únicos (`unique_direct_consumers_count`), preservar caminhos transitivos como **alcance potencial** (não impacto confirmado) e nunca confundir versão própria do projeto com versão consumida de uma dependência.
- **Bibliotecas compartilhadas e módulos Maven:** alterações em bibliotecas como `gal-common` ou `fis` podem propagar para `gal-service`, `gal-web`, `gal-batch`, `fis-service` ou `fis-batch` conforme consumo real das classes/DTOs/serviços alterados.
- **Contratos REST e serialização Java ↔ Dart:** alterações em APIs (`fis-service`, `gal-service`) exigem avaliar consumidores mapeados (`eon`, `gal-mobile`) quanto a rotas, verbos, parâmetros, DTOs, nullability, precisão decimal, envelopes de erro e autenticação — **sem presumir falha no cliente apenas por ele constar como consumidor no Context Repository**.
- **Infraestrutura compartilhada mobile e *offline-first*:** mudanças em componentes compartilhados, clientes HTTP, persistência SQLite ou filas de sincronização (ex.: `gal-mobile`) podem afetar múltiplas features, estados da interface e garantias de sincronização.
- **Batch, persistência e ambientes:** alterações em entidades, consultas SQL, transações, jobs batch, autenticação/autorização ou configurações de ambiente exigem verificar efeitos indiretos sobre consistência de dados e perfis de execução.

### Limites obrigatórios da investigação estática

Registrar explicitamente no relatório quando aplicáveis:
- Mecanismos não totalmente resolvíveis estaticamente (*reflection*, proxies dinâmicos, injeção/configuração por ambiente, filtros externos).
- Possível divergência entre o código-fonte local analisado e a versão efetivamente implantada em ambientes reais.
- Consumidores externos ou não mapeados no workspace INF (classificar como `consumidores externos desconhecidos`).
- Ausência de correspondência em busca textual **não comprova** ausência de impacto.
