# Taxonomia de Classificação de Impactos, Risco e Matriz

> **Referência sob demanda de `impact-analysis`** (carregar na Etapa 5 para classificar separadamente confiança, compatibilidade contratual, alcance e severidade potencial, e estruturar a matriz de impactos).

---

## 1. Dimensões independentes de classificação

Classificar cada impacto separadamente, sem misturar níveis de certeza com gravidade:

### 1.1 Confiança da evidência
- **`confirmed`:** impacto diretamente observado e comprovado por evidência localizada (`path#locator`) no código/configuração da revisão analisada.
- **`inferred`:** impacto deduzido logicamente a partir de arquitetura, dependências ou contratos observados, sem confirmação direta linha a linha no consumidor.
- **`pending-verification`:** impacto plausível que exige inspeção adicional localizada ainda não realizada (ex.: consumidor não inspecionado campo a campo ou divergência de revisão).
- **`unknown`:** impossibilidade objetiva de determinar o impacto com as fontes locais disponíveis (ex.: consumidor externo fora do workspace).

### 1.2 Compatibilidade contratual
- **Compatível:** clientes existentes continuam operando sem alteração obrigatória.
- **Potencialmente incompatível:** pode afetar consumidores conforme desserialização, validação, tratamento de erro ou regras específicas.
- **Quebra contratual confirmada:** incompatibilidade objetiva no contrato publicado (rota, verbo, campo removido/renomeado, tipo alterado, obrigatório adicionado).
- **Compatibilidade pendente de verificação:** dados insuficientes sobre o contrato atual ou pretendido.
- **Não aplicável:** impacto puramente interno que não envolve contrato público ou interface entre componentes/serviços.

> **Distinção obrigatória:** separar sempre **(a)** quebra no contrato publicado de **(b)** impacto efetivamente confirmado em consumidores mediante evidência localizada. Para **alterações ainda propostas**, consequências confirmadas estaticamente representam **efeitos condicionais à implementação da mudança**, não falhas operacionais já ocorridas.

### 1.3 Alcance
- **Componente ou feature** (localizado em uma única unidade/tela/classe).
- **Módulo** (afeta múltiplas unidades dentro de um submódulo).
- **Projeto** (transversal a um repositório completo).
- **Entre repositórios** (propaga entre dois ou mais projetos do workspace INF).
- **Consumidores externos desconhecidos** (pode alcançar sistemas fora do workspace INF).

### 1.4 Severidade potencial
- **`crítica`:** risco de falha bloqueante, corrupção/perda de dados, quebra grave de segurança ou indisponibilidade ampla.
- **`alta`:** quebra de contrato confirmado em fluxo principal, regressão funcional relevante ou impacto amplo entre projetos.
- **`média`:** degradação localizada, ajuste coordenado necessário em fluxo secundário ou risco moderado de compatibilidade.
- **`baixa`:** impacto pontual de baixo risco, fácil mitigação ou ajuste isolado.

> **Regras de integridade:** **não reduzir severidade automaticamente** porque a evidência ainda é inconclusiva (`inferred`/`pending-verification`/`unknown`), e **não fabricar probabilidades nem pontuações numéricas**.

---

## 2. Formato da matriz de impactos (relatório)

A matriz abaixo é um formato de apresentação do relatório (não constitui schema adicional):

| Projeto | Componente | Alteração ou consequência | Evidência (`path#locator`) | Confiança | Alcance | Compatibilidade contratual | Severidade potencial | Ação recomendada |
|---|---|---|---|---|---|---|---|---|
| `<project_id>` | `<classe/rota/módulo>` | `<descrição objetiva>` | `<caminho#localizador ou limite>` | `confirmed \| inferred \| pending-verification \| unknown` | `componente \| módulo \| projeto \| entre repositórios \| consumidores externos desconhecidos` | `compatível \| potencialmente incompatível \| quebra contratual confirmada \| pendente de verificação \| não aplicável` | `crítica \| alta \| média \| baixa` | `<próxima ação / fluxo>` |
