# Tools — Ferramentas dos agentes

> INF Harness v0.1.0 — Workspace Foundation

## 1. Responsabilidade

Disponibilizar futuramente operações controladas para que agentes interajam com arquivos, Git, testes, dependências e integrações autorizadas.

## 2. Organização

Cada ferramenta deverá possuir nome, descrição, esquema de entrada, formato de saída, tratamento de erros e requisitos de autorização. Operações sobre repositórios devem identificar explicitamente o projeto de destino.

Estrutura de referência (arquivos futuros são ilustrativos):

```text
tools/
  README.md
  # Estrutura futura:
  filesystem.py
  git.py
  dependencies.py
  validation.py
  registry.py
```

## 3. Diretrizes

Validar argumentos, caminhos e limites de execução. Não permitir acesso fora do workspace sem autorização. Evitar comandos de shell arbitrários; aplicar isolamento e políticas antes da execução. Registrar resultados verificáveis.

## 4. Status na v0.1.0

Nenhuma ferramenta própria implementada. Os agentes utilizam apenas as ferramentas disponibilizadas e autorizadas pelo ambiente de programação existente.

## 5. Referências internas

- [Instruções globais do INF](../../AGENTS.md)
- [Configuração do harness](../config.yaml)
- [Catálogo do workspace](../../workspace.yaml)
- [Arquitetura do ecossistema](../../docs/ARCHITECTURE.md)
