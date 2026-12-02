# Integrações do Ecossistema INF

## 1. Objetivo

Documentar as integrações internas e externas
das aplicações do ecossistema.

## 2. Integrações internas

Detalhes granulares por aplicação estão centralizados em `.harness/context/projects/{project_id}/INTEGRATIONS.md`.

### INT-001 — EON e FIS-SERVICE

- Consumidor: EON (domínio FIS).
- Provedor: FIS-SERVICE (domínio FIS).
- Protocolo: HTTP/REST (`/fis-service`) via `MyHttpClient` (`package:http`).
- Autenticação: login via `eon-service` (CPF + senha RSA) e validação JWT stateless no `fis-service` (PortalSEFAZ, sigla `INF`, módulo `Servicos`).
- Contratos: 36 URLs `/fis-service/` mapeadas em `url_store_producao.dart` (notificações, abordagem, Detran, DF-e, blacklist, antenas, placas, monitoramento).
- Status: confirmado e reconciliado na v0.2.0.

### INT-002 — GAL-MOBILE e GAL-SERVICE

- Consumidor: GAL-MOBILE (domínio GAL).
- Provedor: GAL-SERVICE (domínio GAL).
- Protocolo: HTTP/REST (`/infotransito-service`) via `DioRestClient` (timeout 240s).
- Autenticação: login dual-token em `POST /v1/auth/usuario` (senha RSA) retornando headers `Authorization` (GAL) e `Authorization-inf` (FIS); 11/12 endpoints de `GET /v2/informacoes-basicas/*` isentos de JWT.
- Contratos: tabelas básicas (carga integral offline-first), fila `MinutaSyncHandler` (`POST /v2/minutas/cadastrar` e `/v2/minutas/emitir`, sem protocolo delta/ETag), termos de apreensão/liberação, consultas fiscais, SEFAZ e logs.
- Status: confirmado e reconciliado na v0.2.0.

### INT-003 — GAL-MOBILE e FIS-SERVICE (Cross-Domain)

- Consumidor: GAL-MOBILE (domínio GAL).
- Provedor: FIS-SERVICE (domínio FIS).
- Protocolo: HTTP/REST (`/fis-service`) via `DioRestClientFis` (timeout 120s) + `MensagemRetornoParser`.
- Autenticação: JWT stateless via header `Authorization-inf` obtido no login dual-token do `gal-service`.
- Contratos: consumo observado em `lib/modules/fis/*` e `gerenciamento_apreensoes` (alertas, consultas DF-e/placa/contribuinte, equipamentos, passagens).
- Status: confirmado e reconciliado na v0.2.0.

## 3. Dependências de compilação

As dependências de compilação entre projetos
estão documentadas em DEPENDENCIES.md.

## 4. Integrações com bancos de dados

Visão consolidada da descoberta v0.2.0 (detalhes por aplicação em `.harness/context/projects/{id}/PROFILE.yaml`):

- **Domínio FIS:**
  - **Oracle Database (`jdbc/fis` principal + `jdbc/javaee_{corporativo,portalsefaz,cce,srh}`):** acessado via Spring `JdbcTemplate` (`fis-domain:2.4.12`, `0` `@Entity`) por `fis`, `fis-service` e `fis-batch`.
  - **Oracle SBT (`jdbc/fisbatch`):** metadados Spring Batch configurados em `fis-batch`.
  - **Apache Solr (`SolrJ 8.11.1` / `Spring Data Solr 2.1.8.RELEASE`):** busca, indexação e controle de execução distribuída (`DefaultJob` em `fis-batch`), encapsulado em `fis-domain`.
- **Domínio GAL:**
  - **Oracle Database (`jdbc/tae`):** acessado via JPA 2/Hibernate (62 `@Entity` em 58 tabelas) e Spring `JdbcTemplate` em `gal-common:1.9.1`, compartilhado por `gal-service`, `gal-web` e `gal-batch`.
  - **Oracle SBT (`jdbc/tae_bach`):** metadados Spring Batch do `gal-batch`.
  - **SQLite local (`INFOTRANSITO`, v15):** persistência offline-first no `gal-mobile` (33 DAOs, 15 migrations, fila `SqliteSyncQueue`).

Não registrar credenciais ou senhas.

## 5. Integrações externas

Serviços externos ao workspace INF confirmados por inspeção estática na v0.2.0 (detalhes e evidências em `.harness/context/projects/{id}/INTEGRATIONS.md`):

- **Domínio FIS:** Portal SEFAZ (JWT/cookie/X.509), ONE/SOAP (Apache Axis2), Apache Kafka (SASL_PLAINTEXT/Kerberos), WSO2, S3/OBS corporativo, FTP, Telegram Bot API (`fis`/`fis-domain`); `eon-service` (27 URLs) e `nfeweb` (`eon`).
- **Domínio GAL:** Portal SEFAZ (JWT/cookie/X.509 + API REST em `SefazService`), WSO2 (NF-e/CT-e/MDF-e), CAD/RFB, CCE, CRED-E, Oracle UCM, DTE, FTP, SMTP (`gal-common`/`gal-service`/`gal-web`/`gal-batch`); `nfeweb`, Ipify e Google Maps SDK (`gal-mobile`).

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