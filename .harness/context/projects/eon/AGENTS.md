# EON (Economia Online) — Contexto e Instruções da Aplicação

> **Estado da descoberta:** `completed` | **Revisão humana:** `pending`  
> **Projeto ID (`workspace.yaml`):** `eon`  
> **Domínio:** `fis` (Fiscalização Inteligente Seletiva)  
> **Repositório:** `projects/fis/eon`  
> **Última inspeção:** `2026-12-02` | **Commit:** `4ab4c87a806c215ed1575ec199da73d444dcf95f` (`master`, working tree `clean`)

## 1. Hierarquia de instruções

Este documento complementa — e não flexibiliza — as instruções superiores:

1. Global: `AGENTS.md` (raiz do workspace INF).
2. Domínio: `projects/fis/AGENTS.md`.
3. Aplicação (Context Repository): `.harness/context/projects/eon/AGENTS.md`.
4. Harness local no repositório (ver `docs/adr/ADR-0003-local-harness-coexistence.md`): `projects/fis/eon/.agents/` (`projeto.json`, `rules/`, `skills/`, `hooks/`) e `projects/fis/eon/docs/projeto.md` *(atenção: `docs/projeto.md` possui trechos `stale` frente ao código atual — confrontar sempre com o código-fonte)*.

Em caso de conflito, reportar ao desenvolvedor antes de prosseguir.

## 2. Escopo e responsabilidade da aplicação

- **Papel no ecossistema (`confirmed`):** aplicativo mobile Flutter/Dart (Android `br.gov.goias.eon` e iOS) da Secretaria da Economia de Goiás com duas áreas:
  - **Área pública:** agendamento de serviços, boletins informativos, Melhor Compra, pagamento de tributos, tutoriais e login.
  - **Área restrita (FIS):** fiscalização em trânsito integrada ao `fis-service` (`/fis-service`: notificações, abordagem, placas, Detran, DF-e, blacklist, antenas, monitoramento).
- **Diferença essencial frente ao `gal-mobile`:** `eon` **não** é offline-first (usa `Hive` apenas para sessão/biometria e `SharedPreferences` pontual; sem SQLite/fila de sincronização).
- **Perfil técnico estruturado:** consultar `PROFILE.yaml` nesta mesma pasta.

## 3. Dependências e consumidores críticos

- **Dependência interna INF (`confirmed`):** `fis-service` (`/fis-service`, `36` endpoints em `url_store_producao.dart`). Qualquer alteração de contrato REST em `fis-service` deve avaliar impacto em `eon` (e em `gal-mobile`).
- **Dependências externas ao INF (`confirmed`):** `eon-service` (`/eon-service`, `27` endpoints) e `nfeweb`.
- **Consumidores internos:** nenhum (aplicativo final publicado nas lojas Google Play e Apple App Store).

## 4. Regras e cuidados específicos da aplicação

- Não atualizar automaticamente a constraint `sdk: '>=2.12.0 <3.0.0'` ou dependências em `pubspec.yaml` sem autorização explícita.
- Preservar o plugin local vendorizado `packages/simple_rsa3-2.0.2` utilizado na criptografia RSA do login.
- **Troca de ambiente:** ocorre em `lib/updated_app/infraestrutura/store/ambiente_aplicacao.dart` (`TipoAmbiente.PRODUCAO`); não alterar para homologação/desenvolvimento e commitar acidentalmente.
- **Coexistência de código legado:** `lib/main.dart` é o único entrypoint ativo (`main_{development,homolog,production}.dart` estão comentados e `lib/app/core/` é legado).
- **Atenção a achados conhecidos (`docs/findings/TECHNICAL-FINDINGS.md`):** `TF-041` (`docs/projeto.md` e `Readme.MD` desatualizados), `TF-042` (sem `analysis_options.yaml`/lockfile/CI), `TF-043` (pacotes `no-usage-observed` e legado), `TF-044` (ambiente hardcoded, `dio`+`http`, `catch` vazios) e `TF-045` (cobertura de testes restrita a `1` arquivo).

## 5. Segurança e informações sensíveis

- **Nunca** ler, copiar ou expor conteúdos de `android/key.properties`, `android/app/key.jks`, `android/app/my-release-key.jks`, `android/app/google-services.json` ou tokens comentados em `main_*.dart` (`SEC-024`, `SEC-027`).
- Evitar introduzir novos `badCertificateCallback => true` (`SEC-025`), novos `print(...)` com payloads/URLs (`SEC-027`) ou armazenamento não criptografado de credenciais no Hive (`SEC-026`).
- Não executar `flutter pub get`, `flutter build` ou `flutter test` automaticamente sem autorização explícita.

## 6. Pendências e incertezas conhecidas

- Versão exata do Flutter SDK / Dart SDK utilizada nos builds oficiais (`conflicting` / `unknown`).
- Resultado da execução do teste unitário existente (`1` arquivo / `12` casos `test()`, não executado).
- Uso indireto/runtime de `back_button_interceptor`, `flutter_widget_from_html_core` e `fwfh_webview` (`pending-verification`).
- Pipeline de publicação Android/iOS e contratos detalhados de `eon-service` (`unknown`).
