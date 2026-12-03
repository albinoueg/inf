# Skill Validator — INF Harness

> INF Harness v0.3.0 (in-development) — Ferramenta determinística, somente leitura e offline (fail-closed) para validação de skills nativas, comunitárias e adaptadas.

## 1. Objetivo

Validar formalmente a estrutura, os caminhos, o frontmatter Agent Skills, a catalogação híbrida (`.harness/skills/registry.yaml`), a consistência com o manifesto de vendoring (`.harness/vendor/skills.lock.yaml`) e a integridade SHA-256 das skills do INF Harness, sem modificar arquivos, sem acessar a rede e sem executar scripts das skills.

> **Aviso importante:** A validação estrutural e de integridade **não comprova** qualidade semântica, eficácia comportamental ou segurança das instruções, e **não substitui** avaliações manuais nem revisão humana.

## 2. Fases de validação

1. **Parsing (`parsing`):** leitura UTF-8 estrita de `.harness/skills/registry.yaml`, `.harness/vendor/skills.lock.yaml` e seus JSON Schemas em `.harness/skills/_schemas/`, rejeitando chaves duplicadas e chaves não textuais (`UniqueKeySafeLoader`).
2. **Validação estrutural (`structural`):** verificação dos próprios JSON Schemas Draft 2020-12 (`check_schema`) em modo offline *fail-closed* (`referencing.Registry` bloqueando `$ref` remoto) e validação estrutural de `registry.yaml` e `skills.lock.yaml`.
3. **Validação de frontmatter e semântica (`semantic`):** executada de forma contínua (uma skill inválida não interrompe a validação das demais):
   - Existência de `SKILL.md` e frontmatter YAML obrigatório (`name` e `description` conforme Agent Skills).
   - Correspondência exata `registry.id == diretório == frontmatter.name`.
   - Detecção de IDs duplicados, nomes duplicados e skills não catalogadas em `.harness/skills/` e `.harness/vendor/skills/`.
   - Correspondência estrita entre `origin` e localização (`native`/`adapted` em `.harness/skills/`; `community` em `.harness/vendor/skills/`).
   - Presença de metadados obrigatórios de procedência (`provenance`) para `community` e `adapted`.
   - Integridade referencial de `references_skills` (destino existente, sem auto-referência e sem ciclos).
   - Consistência bidirecional entre `registry.yaml` e `.harness/vendor/skills.lock.yaml`.
4. **Verificação de caminhos e integridade (`paths` / `integrity`):**
   - Bloqueio de caminhos absolutos e *path traversal* (`..`) em `path`, `evaluation_evidence`, `local_path` e links locais documentados.
   - Verificação de links Markdown locais explicitamente documentados no `SKILL.md`, ignorando blocos de código cercados (```` ``` ````) e código inline para não gerar falsos positivos com exemplos ilustrativos.
   - Recálculo e comparação do hash canônico SHA-256 sobre os arquivos sob `local_path` quando `integrity_hash` estiver registrado em `skills.lock.yaml`.
5. **Consolidação do relatório:** emissão textual ou `--json` com sanitização *redact-by-default* (nunca reproduz valores brutos de instância YAML/JSON em mensagens de erro) e códigos de saída padronizados.

## 3. Pré-requisitos

Requer **Python 3.10+** e as dependências em `requirements.txt` (`PyYAML`, `jsonschema`, `referencing`).

> **Importante:** Não instale dependências em ambientes corporativos sem autorização adequada. Utilize o ambiente virtual isolado autorizado (`.venv`) fora do versionamento Git.

## 4. Execução

A partir da raiz do workspace INF:

### Windows (PowerShell)

```powershell
.\.venv\Scripts\python.exe .harness\tools\skill-validator\validate_skills.py
.\.venv\Scripts\python.exe .harness\tools\skill-validator\validate_skills.py --json
```

### macOS / Linux

```bash
python3 .harness/tools/skill-validator/validate_skills.py
python3 .harness/tools/skill-validator/validate_skills.py --json
```

## 5. Execução dos testes automatizados

Os testes utilizam exclusivamente `unittest` e fixtures sintéticas em diretórios temporários (`tempfile.TemporaryDirectory`):

```powershell
# Windows (PowerShell)
.\.venv\Scripts\python.exe -m unittest discover -s .harness\tools\skill-validator\tests -v
```

```bash
# macOS / Linux
python3 -m unittest discover -s .harness/tools/skill-validator/tests -v
```

## 6. Códigos de saída

| Código | Significado |
|---|---|
| `0` | Todas as validações passaram sem erros. |
| `1` | Uma ou mais falhas de validação (parsing, schema, frontmatter, semântica, caminhos ou integridade). |
| `2` | Erro operacional (dependência offline ausente, argumento inválido ou workspace raiz inexistente). |
