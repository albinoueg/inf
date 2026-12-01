# Memory — Memória dos agentes

> INF Harness v0.1.0 — Workspace Foundation

## 1. Responsabilidade

Organizar informações recuperáveis entre atividades, distinguindo conhecimento revisado de estado operacional e observações ainda não validadas.

## 2. Organização

Separar conhecimento global, de domínio e de projeto. Registrar origem, data, escopo e estado de validação. A documentação oficial continua em `../../docs/`.

Estrutura de referência (arquivos futuros são ilustrativos):

```text
memory/
  README.md
  # Estrutura futura:
  global/
  domains/fis/
  domains/gal/
  projects/
  runtime/
```

## 3. Diretrizes

Não tratar uma lembrança como fonte de verdade. Confrontar informações com código, contratos e documentação aprovada. Não armazenar credenciais, dados pessoais ou conteúdo fiscal sensível. O diretório `runtime/` deve permanecer fora do Git.

## 4. Status na v0.1.0

Memória persistente desabilitada. Nesta versão, o contexto durável vem principalmente da documentação e dos arquivos de instruções.

## 5. Referências internas

- [Instruções globais do INF](../../AGENTS.md)
- [Configuração do harness](../config.yaml)
- [Catálogo do workspace](../../workspace.yaml)
- [Arquitetura do ecossistema](../../docs/ARCHITECTURE.md)
