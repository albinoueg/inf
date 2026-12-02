# GAL-MOBILE (InfoTrânsito) — Contexto e Instruções da Aplicação

> **Estado da descoberta:** `completed` | **Revisão humana:** `pending` | **Validação formal:** `passed`  
> **Projeto ID (`workspace.yaml`):** `gal-mobile`  
> **Domínio:** `gal`  
> **Repositório:** `projects/gal/fis-infotransito-mobile`  
> **Última inspeção:** `2026-12-02` | **Commit:** `7c3f1b026408b2b91f1a9175cde264c84537e262` | **Working tree:** `clean`

## 1. Hierarquia de instruções e coexistência com o harness local

Este documento segue o modelo de coexistência definido em `docs/adr/ADR-0003-local-harness-coexistence.md`, complementando sem flexibilizar as restrições globais de segurança:

1. Global: `AGENTS.md` (raiz do workspace INF).
2. Domínio: `projects/gal/AGENTS.md`.
3. Aplicação (Context Repository central): `.harness/context/projects/gal-mobile/AGENTS.md`.
4. Local no repositório (existente e preservado): `projects/gal/fis-infotransito-mobile/AGENTS.md` (`harness-manutencao` em `.agents/`, `docs/projeto.md`, `docs/decisoes.md` e `.agents/projeto.json`).

**Nota de reconciliação:** ao consultar `docs/projeto.md` local, confrontar sempre fatos mutáveis (versão, branch, contagem de testes) com o código-fonte atual, pois foram observadas divergências `stale` (`1.4.10+162` vs `1.4.11+163`, `49` vs `53` testes).

## 2. Escopo e responsabilidade da aplicação

- **Papel no ecossistema:** Aplicativo mobile Flutter **InfoTrânsito** (`infotransito`, versão `1.4.11+163`) voltado a auditores fiscais para fiscalização de mercadorias em trânsito (minutas, termo de apreensão, termo de liberação, consultas FIS, alertas, registro de passagem), com operação **offline-first** em SQLite e sincronização por fila.
- **Perfil técnico estruturado:** consultar [PROFILE.yaml](PROFILE.yaml) nesta mesma pasta.

## 3. Dependências e integrações críticas

- **`gal-service` (`/infotransito-service`, `INT-002`):** backend REST principal do domínio GAL (via `DioRestClient` + `DioAuthInterceptor`, JWT `Authorization`).
- **`fis-service` (`/fis-service`, `INT-003`, cross-domain):** backend REST do domínio FIS (via `DioRestClientFis` + `DioAuthInterceptorFis`, JWT `Authorization-inf` e `MensagemRetornoParser`). Consultar `.harness/context/projects/fis-service/INTEGRATIONS.md` ao avaliar alterações de integração com o FIS.

## 4. Regras e cuidados específicos da aplicação

- Preservar a restrição Dart SDK `>=3.7.0-0 <4.0.0` e não atualizar Flutter, Dart ou dependências sem autorização explícita.
- Não introduzir geração de código (`build_runner`) ou novo gerenciador de estado; manter `provider` (`ChangeNotifier`) + `InfotransitoModule`.
- Preservar integridade do banco local SQLite (`INFOTRANSITO`, versão `15`, `PRAGMA foreign_keys = ON`): toda mudança estrutural requer nova migration sequencial em `SqliteMigrationFactory` (evitar quebra de dados offline existentes).
- Avaliar impactos nos fluxos offline-first (`ConnectivityService`, `SqliteSyncQueue`, `SyncScheduler`, `SyncManager`, `MinutaSyncHandler`) em qualquer alteração de minuta, apreensão, liberação ou anexos.
- Preservar a regra local de **não adicionar novas chamadas `print()`** em `lib/` (usar `dart:developer` ou `PerformanceLogger`).
- Não modificar `.agents/projeto.json` nem o `AGENTS.md` local sem autorização explícita.

## 5. Segurança e informações sensíveis

- **Nunca reproduzir** valores de `android/key.properties`, `android/apikey.properties` ou `lib/core/flavors/environments.dart` (contêm segredos/credenciais de teste versionados — registrar apenas de forma sanitizada).
- Não expor tokens JWT (`Authorization` / `Authorization-inf`), senhas ou dados pessoais em logs, relatórios ou documentos de contexto.
- Não executar `flutter build`, `flutter test`, `flutter pub get` ou acessos a ambientes externos sem autorização explícita.

## 6. Pendências e incertezas conhecidas

- Versão exata do Flutter SDK de build não está travada em `.fvm`/`pubspec.lock` (`docs/projeto.md` local cita `3.29.3` — `inferred`/`pending-verification`).
- Divergência observada em `android/app/build.gradle` linha 82: flavor `prod` declara `applicationIdSuffix ".infotransito.homolog"` (`conflicting`).
- Pacote `encrypt_shared_preferences: ^0.8.0` declarado em `pubspec.yaml` sem uso observado em `lib/`.
