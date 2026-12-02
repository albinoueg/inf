# Context Validator — INF Harness

> INF Harness v0.2.0 (em desenvolvimento) — Ferramenta hardened de validação estática do Context Repository (`REF-001` / `CV-001` a `CV-006`)

## 1. Objetivo

Validar formalmente, em modo **estritamente somente leitura e offline (fail-closed)**, a integridade estrutural, semântica e de caminhos do Context Repository do INF Harness (`.harness/context/`).

## 2. Fases de validação (`CV-003`)

O validador executa cinco fases sequenciais e isoladas:

1. **Parsing (`parsing`):** leitura UTF-8 estrita de `workspace.yaml`, `index.yaml`, `project-profile.schema.json` e `templates/PROFILE.yaml` com rejeição de chaves duplicadas e chaves não textuais.
2. **Validação estrutural (`structural`):** validação do próprio JSON Schema Draft 2020-12 (`check_schema`), estrutura mínima de `workspace.yaml` e `index.yaml`, neutralidade do template e validação de cada `PROFILE.yaml` contra o schema. Um perfil inválido **não interrompe** a validação dos demais.
3. **Validação semântica (`semantic`):** executada apenas para perfis aprovados na Fase 2 — verifica consistência de IDs (`workspace.yaml` ↔ `index.yaml` ↔ perfis), IDs duplicados, estados `REF-004`, integridade de dependências (distinguindo auto-referência de submódulo do mesmo projeto de ciclos entre repositórios), `search_scope` obrigatório para `no-usage-observed`, consumidores internos e unicidade de `evidence[].id`.
4. **Verificação de caminhos (`paths`):** caminhos relativos seguros (bloqueio de absolutos e path traversal `..`), existência física dos diretórios de repositórios e de contexto (inclusive para projetos `not-started`), documentos obrigatórios e caminhos de evidências (com tratamento seguro de wildcards).
5. **Consolidação do relatório:** emissão textual ou JSON sanitizada e código de saída padronizado.

> **Nota sobre evidências (`CV-006`):** a verificação de caminhos de evidência confirma apenas existência física e segurança do caminho no workspace; **não comprova** a veracidade semântica das afirmações técnicas registradas.

## 3. Subconjunto YAML aceito (`CV-002`)

Por segurança e previsibilidade, o `UniqueKeySafeLoader` aceita apenas:
- Arquivos codificados em **UTF-8**.
- Documento raiz do tipo **mapeamento** (objeto YAML).
- **Chaves exclusivamente textuais (`str`)** e **únicas** em cada mapeamento (rejeita chaves numéricas, booleanas, nulas, compostas ou duplicadas).
- Tipos padrão de `yaml.SafeLoader` (sem tags YAML customizadas ou execução de construtores arbitrários).

## 4. Segurança, sanitização e execução offline (`CV-001`, `CV-004`)

- **Sanitização *redact-by-default* (`CV-001`):** mensagens de erro nunca reproduzem valores brutos da instância YAML/JSON nem utilizam diretamente `ValidationError.message`. Reportam apenas fase, código, alvo relativo, caminho seguro do campo e regra violada.
- **Offline *fail-closed* (`CV-004`):** exige `referencing.Registry` para bloquear qualquer tentativa de recuperação remota de `$ref`. Se `referencing` não estiver instalado, o validador encerra imediatamente com **código `2`**.
- Nunca modifica arquivos, nunca acessa a rede e nunca executa comandos das aplicações.

## 5. Pré-requisitos e instalação

Requer **Python 3.10+** e as dependências em `requirements.txt` (`PyYAML`, `jsonschema`, `referencing`).

> **Importante:** Não instale dependências em ambientes corporativos sem autorização adequada. Utilize um ambiente virtual isolado fora do versionamento Git.

### Windows (PowerShell)

```powershell
python -m venv .venv-context-validator
.\.venv-context-validator\Scripts\Activate.ps1
pip install -r .harness\tools\context-validator\requirements.txt
```

### macOS / Linux (bash/zsh)

```bash
python3 -m venv .venv-context-validator
source .venv-context-validator/bin/activate
pip install -r .harness/tools/context-validator/requirements.txt
```

## 6. Execução

A partir da raiz do workspace INF:

### Windows (PowerShell)

```powershell
python .harness\tools\context-validator\validate_context.py
python .harness\tools\context-validator\validate_context.py --json
```

### macOS / Linux

```bash
python3 .harness/tools/context-validator/validate_context.py
python3 .harness/tools/context-validator/validate_context.py --json
```

## 7. Execução dos testes automatizados

Os testes utilizam exclusivamente fixtures sintéticas em diretórios temporários (`tempfile.TemporaryDirectory`):

```powershell
# Windows (PowerShell)
python -m unittest discover -s .harness\tools\context-validator\tests -v
```

```bash
# macOS / Linux
python3 -m unittest discover -s .harness/tools/context-validator/tests -v
```

## 8. Códigos de saída

| Código | Significado |
|---|---|
| `0` | Todas as validações passaram sem erros. |
| `1` | Uma ou mais falhas de validação (parsing, schema, semântica ou caminhos). |
| `2` | Erro operacional (dependência offline ausente, argumento inválido ou workspace/arquivo raiz inexistente). |
