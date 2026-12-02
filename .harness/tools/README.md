# Tools — Ferramentas dos agentes

> INF Harness v0.2.0 (em desenvolvimento) — Context Engineering

## 1. Responsabilidade

Disponibilizar ferramentas controladas, offline e auditáveis para apoiar a validação e manutenção do INF Harness sem violar os limites de segurança ou modificar repositórios corporativos.

## 2. Organização

Cada ferramenta deve possuir documentação própria (`README.md`), requisitos explícitos, escopo de operação, tratamento de erros sanitizado e testes com fixtures sintéticas.

Estrutura atual (arquivos futuros são ilustrativos):

```text
tools/
  README.md
  context-validator/
    README.md
    requirements.txt
    validate_context.py
    tests/
      test_validate_context.py
  # Estrutura futura:
  filesystem.py
  git.py
  dependencies.py
  registry.py
```

## 3. Diretrizes

Validar argumentos, caminhos e limites de execução. Não permitir acesso fora do workspace nem acesso à rede sem autorização. Não instalar dependências automaticamente. Registrar resultados verificáveis sem expor valores sensíveis.

## 4. Status na v0.2.0 (em desenvolvimento)

- **[context-validator](context-validator/README.md)** (REF-001): validador Python estático e offline para o Context Repository (YAML seguro sem chaves duplicadas, JSON Schema Draft 2020-12 sem `$ref` remoto, consistência de IDs, caminhos físicos e evidências).
- O runtime de execução de agentes permanece desativado (`runtime_enabled: false`).

## 5. Referências internas

- [Instruções globais do INF](../../AGENTS.md)
- [Configuração do harness](../config.yaml)
- [Context Repository](../context/README.md)
- [Catálogo do workspace](../../workspace.yaml)
- [Arquitetura do ecossistema](../../docs/ARCHITECTURE.md)
