# Integrações do Ecossistema INF

## 1. Objetivo

Documentar as integrações internas e externas
das aplicações do ecossistema.

## 2. Integrações internas

### INT-001 — EON e FIS-SERVICE

- Consumidor: EON (domínio FIS).
- Provedor: FIS-SERVICE (domínio FIS).
- Protocolo: HTTP/REST (`/fis-service`).
- Autenticação: pendente de levantamento detalhado.
- Contratos: pendente de levantamento detalhado.
- Status: confirmado por inspeção estática no código-fonte.

### INT-002 — GAL-MOBILE e GAL-SERVICE

- Consumidor: GAL-MOBILE (domínio GAL).
- Provedor: GAL-SERVICE (domínio GAL).
- Protocolo: HTTP/REST (`/infotransito-service`).
- Autenticação: pendente de levantamento detalhado.
- Contratos: pendente de levantamento detalhado.
- Status: confirmado por inspeção estática no código-fonte (`baseUrlInfoTransito`).

### INT-003 — GAL-MOBILE e FIS-SERVICE (Cross-Domain)

- Consumidor: GAL-MOBILE (domínio GAL).
- Provedor: FIS-SERVICE (domínio FIS).
- Protocolo: HTTP/REST (`/fis-service`).
- Autenticação: pendente de levantamento detalhado.
- Contratos: pendente de levantamento detalhado (consumo observado em módulos `lib/modules/fis/*` e `gerenciamento_apreensoes`).
- Status: confirmado por inspeção estática no código-fonte (`urlFisService`).

## 3. Dependências de compilação

As dependências de compilação entre projetos
estão documentadas em DEPENDENCIES.md.

## 4. Integrações com bancos de dados

Pendente de levantamento por aplicação.

Registrar:

- Tipo de banco de dados.
- Aplicações consumidoras.
- Responsabilidade sobre os dados.
- Estratégia de persistência.
- Controle de transações.

Não registrar credenciais ou senhas.

## 5. Integrações externas

Pendente de levantamento detalhado.

Serviços externos ao workspace INF identificados em
configurações estáticas dos aplicativos mobile
(sem detalhamento de contratos ainda):

- `EON`: referências a `/eon-service`, `/sfc-rs`, `/nfeweb` e gateway WSO2.
- `GAL-MOBILE`: referência a `/token-service` (ambiente local).
- `GAL-COMMON`: modelos/serviços de integração com WSO2 (NFe/CTe/MDFe), UCM, DTE, FTP e e-mail.

## 6. Integrações futuras do Harness

### GitLab

Finalidade:

- Análise de commits.
- Análise de merge requests.
- Consulta de alterações.

Status: planejado.

### Redmine

Finalidade:

- Consulta de atividades.
- Recuperação de requisitos.
- Consolidação de evidências.

Status: planejado.

### VERA

Finalidade:

- Validação de evidências.
- Apoio à classificação de atividades.
- Consolidação de informações de faturamento.

Status: planejado para integração ao INF Harness.

## 7. Regras de segurança

- Não armazenar tokens.
- Não armazenar senhas.
- Não acessar produção automaticamente.
- Preservar contratos existentes.
- Utilizar apenas ambientes autorizados.
- Não enviar informações corporativas
  a serviços externos não autorizados.