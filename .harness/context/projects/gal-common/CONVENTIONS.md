# FIS-INFOTRANSITO-COMMON (`gal-common`) — Convenções de Código

> **Estado da descoberta:** `completed` | **Revisão humana:** `pending`  
> **Projeto ID (`workspace.yaml`):** `gal-common`  
> **Última inspeção:** `2026-12-02` | **Commit:** `c90bb7d5d40b918dcd2a5ca0094ea18472394bb3` (`master`, working tree `clean`)

## 1. Estrutura de pacotes / pastas

- **Pacote raiz Java (`confirmed`):** `br.gov.go.sefaz` (sem subpacote `infotransito` em `src/main/java`; os arquivos `.properties` em `src/main/resources` utilizam o caminho `br/gov/go/sefaz/infotransito/common/`).
- **Organização observada (`confirmed`):** híbrida — primariamente por camada técnica (`config`, `constants`, `dte`, `exception`, `ftp`, `model`, `repository/{jpa,jdbc}`, `service`, `support`, `util`, `validation`), com subdivisão interna no modelo `v2` (`model.v2.{entities,dtos,mappers,converters,enums,vo}`) agrupada por prefixo de domínio de banco (`tae`, `gen`, `srh`, `cce`, `ccn`) e integrações em subpacotes de `service/` (`cad`, `cce`, `crede`, `dte`, `email`).

## 2. Nomenclatura

- **Entidades JPA (`confirmed`):** sufixo `*JPAModel` no modelo legado (ex.: `MinutaJPAModel`, `MunicipioJPAModel`) e `*JpaModel` no modelo `v2` (ex.: `TaeMinutaTermoApreeensaoJpaModel`, `GenMunicipioJpaModel`), além de `TaeTermoCredenciamentoGal` em `model.termo_credenciamento`.
- **DTOs / Beans (`confirmed`):** sufixos `*DTO` / `*Dto` e `*Bean` (ex.: `CnhDTO`, `TaeAgenteFiscalPartctTermoDto`, `PessoaFisicaRFEBean`).
- **Mappers (`confirmed`):** sufixo `*Mapper` com métodos estáticos manuais (`toDto`, `toEntity`, `toModel`, `mapear*`) utilizando Lombok `@Builder`.
- **Services (`confirmed`):** interface em `br.gov.go.sefaz.service` (`*Service` ou `Integracao*`) e implementação em `service.impl` (`*ServiceImpl`, `*Impl`, `*Client`) anotada com `@Service`.
- **Repositories (`confirmed`):** JPA em `repository.jpa` (`*JpaRepository` / `*Repository` estendendo `JpaRepository` ou `PagingAndSortingRepository`); JDBC com interface em `repository.jdbc` e implementação em `repository.jdbc.impl` anotada com `@Repository`.
- **Exceções (`confirmed`):** sufixo `*Exception` em `br.gov.go.sefaz.exception` (`15` classes, ex.: `FisInfotransitoCommonException`, `FisInfotransitoIntegracaoException`, `FisInfotransitoJdbcException`).

## 3. Padrões de implementação

- **Lombok vs MapStruct (`confirmed`):** Lombok `1.18.16` amplamente adotado (`273` arquivos com `@Getter`, `@Setter`, `@Builder`, `@Data`, `@RequiredArgsConstructor`). MapStruct `1.4.2.Final` está no `pom.xml`, mas tem `0` ocorrências em `src/main/java` e `src/test/java`; novos mappers no projeto seguem implementação manual estática.
- **Injeção de dependências (`confirmed`):** mista — `@Autowired` em campos e construtores, além de `@RequiredArgsConstructor(onConstructor = @__(@Autowired))` em classes mais recentes (ex.: `MailSenderConfiguration`).
- **Tratamento de exceções e erros (`confirmed`):** exceções de domínio/integração dedicadas em `br.gov.go.sefaz.exception` (`15` classes) e `PersistenceExceptionTranslationPostProcessor` para tradução de exceções de persistência.
- **Logging (`confirmed`):** Log4j 2 (`org.apache.logging.log4j.LogManager` e `Logger`) em `35` arquivos; `org.slf4j.*` em `1` arquivo; `@Slf4j` do Lombok não é utilizado (`0` ocorrências).
- **Serialização e validação (`confirmed`):** Jackson (`193` arquivos) como padrão principal de serialização JSON (com `ObjectMapper` customizado por cliente em `FisInfotransitoCommonServiceConfiguration` e `RestTemplateBuilder`) e `org.json` em `5` arquivos; `0` ocorrências de `javax.validation.*` e `0` de `com.google.gson.*`.
- **Configuração externa (`confirmed`):** propriedades acessadas via `FisInfotransitoCommonPropertiesSupport#getProperty(key)` alimentado por `@PropertySources` e filtrado por profiles Maven (`local`, `desenv`, `homolog`, `prod`).

## 4. Estilo e formatação

- **Encoding (`confirmed`):** `UTF-8` (`project.build.sourceEncoding` e `project.reporting.outputEncoding` em `pom.xml`, e `CharEncoding.UTF_8` em `@PropertySource` e `ThymeleafEmailConfig`).
- **Ferramentas de lint / análise estática configuradas (`unknown`):** nenhum arquivo local de Checkstyle, PMD, SpotBugs, EditorConfig ou Sonar properties foi encontrado na raiz do repositório; eventuais verificações podem existir no template remoto do GitLab CI (`pipeline/project-java/build-deploy.yml`), não inspecionado.

## 5. Evidências e pendências

- **Evidências principais:** varredura estática dos `894` arquivos em `fis-infotransito-common-domain/src/main/java/**/*.java`, `pom.xml` (raiz e submódulo), `FisInfotransitoCommonPropertiesSupport.java`, `MailSenderConfiguration.java`, `CnhMapper.java` e `TaeAgenteFiscalPartctTermoMapper.java`.
- **Pendências:** confirmar se existem regras de qualidade/Sonar no pipeline corporativo remoto `pipeline/project-java/build-deploy.yml` (`pending-verification`).
- Não impor convenções externas (como adoção compulsória de MapStruct ou migração de pacote raiz) que conflitem com os consumidores existentes.
