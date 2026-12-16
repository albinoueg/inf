# Orientações Específicas de Testes Unitários — Java

> **Referência sob demanda de `unit-testing`** (carregar na Etapa 2 somente quando o projeto alvo for Java).

---

## 1. Inspeção obrigatória antes de planejar ou escrever

1. Consultar `PROFILE.yaml`, `BUILD-AND-TEST.md` e `CONVENTIONS.md` do projeto alvo no Context Repository (via `context-selection`).
2. Conferir a estrutura real de módulos Maven (ex.: `domain`, `rest`, `web`, `batch`, `ear`) e os `pom.xml` pertinentes para confirmar:
   - Versão efetiva de Java (`maven.compiler.source` / `target`, tipicamente Java 8 nos projetos INF).
   - Versão exata de JUnit (ex.: JUnit 4 vs. JUnit 5), Mockito, Spring Test e plugins de execução (`maven-surefire-plugin` ou equivalentes).
   - Convenções existentes em `src/test/java` e `src/test/resources` (nomenclatura de classes, runners, anotações e utilitários de teste já presentes).
3. Não presumir disponibilidade de JUnit 5 (`@ExtendWith`, `@ParameterizedTest`, `assertAll`), recursos de Mockito recentes ou APIs de Java 9+ (ex.: `List.of`, `var`, `Optional.isEmpty`, *records*) quando o projeto utiliza Java 8 e JUnit 4.

---

## 2. Alvos prioritários de testes unitários em Java

- **Regras de negócio em services:** cálculos, validações de domínio, fluxos condicionais e transições de estado (incluindo precisão `BigDecimal`, escala e arredondamento em valores monetários/fiscais).
- **Validações de entrada:** campos obrigatórios, formatos inválidos, limites numéricos, strings vazias, nulos e coleções vazias.
- **Conversão e mapeamento de DTOs / mappers:** mapeamento de campos opcionais/nulos, listas vazias e compatibilidade de contrato.
- **Tratamento de exceções:** lançamento e tradução de exceções de negócio e validação, preservando mensagens ou códigos esperados.
- **Interações com repositories e colaboradores simulados:** verificação de comportamento diante de retorno vazio, ausência de registro ou falha controlada do colaborador.

---

## 3. Organização, ciclo de vida e isolamento

- Preservar o layout `src/test/java` do módulo correspondente ao código testado e os padrões já usados no projeto (ex.: `@RunWith(MockitoJUnitRunner.class)`, `@Before`/`@After`, `MockitoAnnotations` conforme a versão real de JUnit/Mockito disponível).
- Manter preparação e limpeza de estado determinísticas para cada teste, evitando campos estáticos mutáveis ou dependências entre métodos de teste.
- **Evitar contexto Spring completo em testes unitários** sem necessidade concreta: instanciar diretamente o serviço/mapper com colaboradores reais simples ou doubles controlados.
- **Testes de controllers com `MockMvc`:** identificar explicitamente quando o teste opera em escopo de camada web/serialização/segurança (`standaloneSetup` vs. contexto web), respeitando a versão real de Spring Test do projeto e distinguindo-o de um teste unitário puro de lógica de domínio.
- Não criar testes triviais para getters/setters gerados ou construtores sem comportamento relevante apenas para inflar cobertura.

---

## 4. Pré-condições para `Test Execution` (quando autorizado)

- Confirmar o comando compatível com o projeto (ex.: `mvn test` ou `mvn clean test` com módulo/classe alvo e perfil local apropriado, conforme `BUILD-AND-TEST.md` e `pom.xml`).
- Verificar se há dependência de artefatos internos previamente instalados no repositório Maven local (ex.: `gal-common` ou `fis`) ou acesso ao Nexus corporativo — se o ambiente estiver offline ou sem pré-requisitos, reportar o bloqueio (`fail-closed`).
- Garantir que perfis de homologação/produção e recursos ligados a bancos corporativos ou serviços externos não sejam acionados durante testes unitários.
- Lembrar que a execução de Maven pode disparar plugins de build, *resource filtering* e geração de arquivos em `target/`; jamais executar sem autorização específica de execução.
