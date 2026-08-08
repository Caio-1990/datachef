---
createdDate: "2026-08-01"
updatedDate: "2026-08-01"
module: "ifood-portal"
status: draft-for-review
related:
  - "prd-ifood-portal.md"
  - "architecture-ifood-portal.md"
  - "access-control-matrix-ifood-portal.md"
  - "deprecation-inventory-ifood-goomer-api.md"
  - "spreadsheet-data-dictionary-ifood-portal.md"
---

# Épicos e histórias — Módulo iFood Portal

Padrão alinhado a `epics-and-stories.md` (Como/Quero/Para + critérios de aceite).  
**Fase 0 aprovada** (2026-08-01). Implementação sob demanda após este marco.

## Visão de priorização

0. **Épico D** — Descontinuação APIs iFood + Goomer (pode paralelizar com Épico 1)  
1. Modelo de lojas  
2. Fundação do módulo  
3. Importações  
4. Pedidos / Operação básica  
5. Financeiro  
6. Cancelamentos  
7. Entregas (UI completa — dados já preservados no import)  
8. Promoções (UI completa — idem)  
9. Endurecimento e escala  

Prioridade de produto MVP: Importações → Visão Geral → Financeiro → Cancelamentos → Operação básica.  

---

## Épico D — Descontinuação APIs iFood e Goomer

Ver detalhe em `deprecation-inventory-ifood-goomer-api.md`.

### Story D.1 — Remover runtime iFood Merchant API e Goomer Open Delivery
**Status:** **implementada** (2026-08-02)

**Como** equipe de plataforma  
**Quero** desligar e remover as integrações diretas iFood API e Goomer  
**Para** alinhar à arquitetura Saipos + iFood Portal e reduzir superfície operacional.

**Critérios de aceite:** (resumo)
- [x] Remover clients/pollers/schedulers/rotas sync/test-connection específicos.
- [x] Lifespan sem init iFood/Goomer.
- [x] Settings/env docs atualizados (sem exigir IFOOD_*/GOOMER_*).
- [x] Conectores `ifood` e `goomer` **não** aparecem como configuráveis na UI.
- [x] `OrderSource.IFOOD` / `GOOMER` e ingestão Saipos **permanecem**.
- [x] Open Delivery base + Accon intactos.
- [x] Nenhuma migration antiga apagada; sem DELETE de dados.
- [x] Testes API iFood/Goomer removidos; suite backend verde (34 passed).
- [x] Documentação BMAD/ops atualizada.

**Não feito nesta story (por design):** Épico 1; limpeza automática de rows de connectors no banco.

---

## Épico 1 — Modelo de lojas

**Objetivo:** entidade `stores` + mapeamentos externos reutilizáveis.  
**Status do épico:** **concluído** (Stories 1.1, 1.2 e 1.3 implementadas e testadas — 2026-08-02).

### Story 1.1 — Entidade store e isolamento por tenant
**Status:** **implementada** (2026-08-02)

**Como** Admin Tenant  
**Quero** cadastrar lojas do meu tenant  
**Para** filtrar e atribuir dados por unidade.

**Critérios de aceite:**
- [x] Tabela/modelo `stores` com `tenant_id`, `name`, `slug`, `is_active`, `timezone`, opcionais `legal_name`/`document_number`.
- [x] Unique `(tenant_id, slug)`; FK para `tenants`; índices `tenant_id` e `is_active`.
- [x] Soft-deactivate via `is_active` (sem soft-delete column; alinhado a `tenants`).
- [x] Sem auto-criação via importação; sem endpoints admin (Story 1.3); sem `store_external_identifiers` (1.2).
- [x] Migration Alembic aditiva `20260802_01`; downgrade dropa só `stores`.
- [x] Testes de modelo/constraints + import FastAPI.

**Modelo final:** ver `data-model-ifood-portal.md` §stores.

### Story 1.2 — Mapeamentos externos
**Status:** **implementada** (2026-08-02) — modelo/migration/testes; endpoints na 1.3.

**Como** Admin Tenant  
**Quero** vincular IDs externos da **loja/unidade** (provider + external_id + external_name) à store  
**Para** resolver unidades nas importações e futuras integrações.

**Critérios de aceite:**
- [x] Tabela `store_external_identifiers` com `tenant_id`, `store_id`, `provider`, `external_id`, `external_name?`, `is_active`, `metadata?`.
- [x] Unique `(tenant_id, provider, external_id)` — `ux_store_ext_ids_tenant_provider_external`.
- [x] **Não** armazena IDs de pedido (`ifood_order_uuid` / short).
- [x] Providers (StrEnum app / String(50) DB): `ifood`, `saipos`, `accon`, `food_delivery`, `goomer` (histórico).
- [x] Sem `UNIQUE (store_id, provider)` — vários `external_id` no mesmo provider permitidos.
- [x] Helper `ensure_tenant_matches_store` (app); banco **não** garante `tenant_id` ↔ `store.tenant_id`.
- [x] Migration `20260802_02`; downgrade dropa só a tabela nova.
- [x] Testes modelo/constraints + import FastAPI.
- [x] Conflito HTTP 409 + `ensure_tenant_matches_store` nos writes → **Story 1.3**.
- [ ] Fluxo import `awaiting_store_mapping` → épicos de import (usa `/api/stores`).

**Modelo final:** ver `data-model-ifood-portal.md` §store_external_identifiers.

### Story 1.3 — APIs, permissões e administração de stores
**Status:** **implementada** (2026-08-02) — backend completo; **sem UI administrativa** nesta story.

**Como** Admin Tenant / usuário analítico  
**Quero** administrar stores e identificadores externos via API  
**Para** mapear unidades e filtrar análises futuras.

**Critérios de aceite:**
- [x] Endpoints sob `/api/stores` (domínio reutilizável; não sob `/api/ifood-portal`).
- [x] CRUD lógico: list/create/get/patch + activate/deactivate (sem exclusão física).
- [x] External identifiers: list/create/patch + activate/deactivate.
- [x] Permissões RBAC: `store:read`, `store:write`, `store:manage_external_identifiers`.
- [x] Isolamento por `current_user.tenant_id` (padrão existente; sem header inseguro).
- [x] Slug: explícito ou gerado do nome; normalização (lowercase, acentos, `[a-z0-9-]`).
- [x] Conflitos slug / external_id → `409` (mensagem sem expor outra loja).
- [x] Metadata bloqueia chaves de segredo conhecidas (schema + service).
- [x] `ensure_tenant_matches_store` em writes de identifiers.
- [x] Audit log nas mutações.
- [x] Testes service/API (`test_stores_api.py`) + suíte backend verde.
- [ ] UI administrativa `/ifood/lojas` ou Configurações — **pendente** (Épico 2+).

**Uso futuro `awaiting_store_mapping`:** o Portal listará stores (`GET /api/stores`), criará unidade se necessário (`POST`), vinculará `external_id` (`POST .../external-identifiers`) ou reativará vínculo (`.../activate`), sem auto-create na importação.

---

## Épico 2 — Fundação do módulo iFood

**Objetivo:** shell navegável + namespace API, **sem** persistência de importações.  
**Status do épico:** **concluído** (Stories **2.1–2.3**, 2026-08-02).

**Escopo do épico (fechamento):** rotas UI `/ifood/*`, menu, permissões de navegação, `GET /api/ifood-portal/modules|health`.  
**Fora do escopo de fechamento:** tabelas de importação (eram 2.4) — ver decisão abaixo.

### Story 2.1 — Rotas e menu frontend
**Status:** **implementada** (2026-08-02)

**Como** Diretoria  
**Quero** ver o menu iFood com as 7 áreas  
**Para** navegar o módulo.

**Critérios de aceite:**
- [x] Rotas `/ifood` + `/ifood/{aba}` registradas; shells com empty state (sem dados fake).
- [x] Um item lateral **iFood** + abas horizontais internas.
- [x] Menu filtrado por `allowed_routes`.
- [x] Operacional **não** vê o menu.

### Story 2.2 — Permissões backend + `permissions/me`
**Status:** **implementada** (2026-08-02)

**Como** sistema  
**Quero** expor rotas e ações do módulo na matriz fixa  
**Para** guards de UI e API.

**Critérios de aceite:**
- [x] `permission_service` + `fallbackPermissions.ts` com rotas `/ifood*`.
- [x] RBAC `ifood_portal:read` para API de fundação.
- [x] Upload **não** implementado (permissão de importação fica para Épico 3).

### Story 2.3 — Estrutura backend do domínio
**Status:** **implementada** (2026-08-02)

**Como** desenvolvedor  
**Quero** router `/api/ifood-portal` montado  
**Para** evoluir sem colidir com integrações.

**Critérios de aceite:**
- [x] Prefixo `/api/ifood-portal` (`GET /health`, `GET /modules`).
- [x] Respostas sem métricas inventadas (`data_available=false`).
- [x] Sem tabelas / migrations / pandas / openpyxl / multipart nesta story.

### Story 2.4 — Tabelas básicas de importação
**Status:** **movida formalmente** para o **Épico 3** e **absorvida pela Story 3.1** (2026-08-02).

| Item | Decisão |
|------|---------|
| Escopo original | Migrations `ifood_portal_imports` + `ifood_portal_import_errors` + status enum |
| Por que saiu do Épico 2 | Épico 2 = fundação de **navegação/namespace**; persistência de importação pertence ao fluxo de upload/processamento (Épico 3). Incluí-la no 2 misturaria “shell vazio” com modelo de job. |
| Para onde foi | **Story 3.1** — Fundação persistente das importações |
| Épico 2 concluído? | **Sim** — critério de aceite do épico reafirmado como 2.1–2.3 apenas |
| Critério para encerrar a pendência | Story **3.1** implementada e testada (tabelas + APIs de leitura + transições documentadas) |

---

## Épico 3 — Importações

**Status do épico:** **em andamento** (Story 3.1; demais stories não iniciadas).

### Story 3.1 — Fundação persistente das importações
**Status:** **implementada** (2026-08-02)  
**Absorve:** Story 2.4 (tabelas de controle).

**Como** Admin Tenant / sistema  
**Quero** persistir e consultar o controle de cada importação e seus erros  
**Para** acompanhar o pipeline antes e depois do upload.

**Critérios de aceite:**
- [x] Tabelas `ifood_portal_imports` + `ifood_portal_import_errors` (migration `20260802_03`).
- [x] Status + transições no service (sem alteração livre via API).
- [x] `GET /api/ifood-portal/imports` (+ detail + errors + summary).
- [x] Sem upload, multipart, parsers ou BackgroundTasks.
- [x] Isolamento por tenant (404 cross-tenant).
- [x] `ifood_portal:import` cadastrada, **sem** grants (Story 3.2).
- [x] Helpers internos: create_pending, transition, counters, register_error, finalize.
- [x] Dedupe de SHA-256: índice composto + regra de service (sem UNIQUE rígida).
- [x] `awaiting_store_mapping` documentado; tabela `ifood_portal_import_stores` **não** criada (futuro se necessário).
- [x] Testes (`test_ifood_portal_imports_model.py`).

### Story 3.2 — Upload seguro e registro do arquivo
**Status:** **implementada** (2026-08-02)

**Como** Admin Tenant  
**Quero** enviar XLSX com tipo selecionado  
**Para** iniciar o pipeline (`pending` → `uploaded`).

**Critérios de aceite:**
- [x] `POST /api/ifood-portal/imports` multipart (`file` + `import_type`).
- [x] Permissão `ifood_portal:import` (Dev Global + Admin Tenant).
- [x] Limite `IFOOD_PORTAL_MAX_UPLOAD_BYTES` (default 50MB); gravação em chunks + SHA-256.
- [x] Storage: `{root}/{tenant_id}/{import_id}/source.xlsx` + campo `storage_key` (não exposto na API).
- [x] Validação estrutural XLSX (ZIP + openpyxl); **sem** validação de colunas/layout.
- [x] Duplicidade por hash+tipo+tenant (bloqueia uploaded…completed*; não bloqueia failed/cancelled/pending).
- [x] Falha: limpa arquivo, marca `failed`, sem stack/path na resposta.
- [x] Deps: `python-multipart`, `openpyxl` (sem pandas).
- [x] Produção: montar volume em `IFOOD_PORTAL_UPLOAD_ROOT` (documentado; Docker não alterado).
- [ ] Layout/colunas → Story **3.3**; UI de upload → story futura.

### Story 3.3 — Validação de layout
**(ex-3.2)**  
**Status:** **implementada** (2026-08-04)

**Como** sistema  
**Quero** validar colunas vs tipo e layout_version (`orders_v1` / `financial_reconciliation_v1` / `cancellations_v1`)  
**Para** rejeitar arquivos incompatíveis.

**Critérios de aceite:**
- [x] `POST /api/ifood-portal/imports/{id}/validate` (`ifood_portal:import`); somente status `uploaded` → `validating` → …
- [x] Registry `backend/app/integrations/ifood_portal/` (layouts v1, normalizer, detector, store scan).
- [x] Tipo errado / colunas faltando → `failed` com códigos controlados (sem stack).
- [x] Colunas novas → warning + ignore.
- [x] Tabela `ifood_portal_import_stores` + mapping via `store_external_identifiers` (provider `ifood`); sem auto-create.
- [x] Loja não mapeada / vínculo inativo → `awaiting_store_mapping`; todas mapeadas → `processing` (= pronto para parser).
- [x] `GET .../imports/{id}/stores` (`ifood_portal:read`).
- [x] Período + `total_rows` (sem cabeçalho) + `detected_store_count`; sem parsers de fatos / Pandas / BackgroundTasks.
- [x] Nome do arquivo não influencia o tipo.
- [x] Layout mínimo revisado na Story **3.4** (campos logísticos opcionais; conciliação: só `loja_id_curto` obrigatório).
- [ ] Job async / parsers / UI completa → Stories **3.5+**.

### Story 3.4 — Resolver lojas pendentes e continuar
**Status:** **implementada** (2026-08-04)

**Como** Admin Tenant  
**Quero** vincular lojas externas detectadas e continuar a importação  
**Para** sair de `awaiting_store_mapping` sem auto-create de store.

**Critérios de aceite:**
- [x] `GET .../stores` enriquecido (nome store, provider, ações, pending).
- [x] `POST .../stores/{detected_store_id}/map` (`ifood_portal:import`); provider fixo `ifood`; external_id do detected.
- [x] Cria / reutiliza / reativa (`reactivate_existing`) identifier; 409 se aponta outra store; store inativa 409.
- [x] `POST .../unmap` — só desvincula o registro da importação (não desativa identifier global).
- [x] `POST .../continue` — só com todas `mapped` + identifiers/stores ativos → `processing` (idempotente se já processing).
- [x] Sem auto-advance após último map; sem parser/Pandas/BackgroundTasks; UI shell mantida.
- [x] Auditoria sem dados financeiros; isolamento tenant 404.

### Story 3.5 — Job async + status ✅ implementada (2026-08-04)
**(ex-3.4)**  
**Como** Admin Tenant  
**Quero** acompanhar status sem travar a UI  
**Para** saber quando os dados estão prontos.

**Critérios de aceite:**
- [x] Orquestrador `IfoodPortalImportOrchestrator` + `BackgroundTasks` in-process.
- [x] `POST .../start` (202) — endpoint unificado; upload agenda automaticamente.
- [x] `/continue` adapta-se a alias de retomada (mappings OK → processing + agenda parser).
- [x] Lock lógico: `run_id`, `locked_at`, `attempt_count`, `last_attempt_at` (migration `20260802_09`).
- [x] Seleção automática: orders / financial_reconciliation / cancellations.
- [x] `GET /imports/{id}` expõe job_active / run_id / attempt_count.
- [x] Endpoints `/process-*` mantidos como **legado/admin** (não usar na UI).
- [x] Arquivo **não** apagado ao terminal nesta story (retenção → Story 3.7).
- Limitação: sem Redis/Celery; job pode perder-se em restart; 1 réplica.

### Story 3.6 — Tela funcional de importações (UI)
**(ex-3.5)**  
**Status:** **implementada** (2026-08-05)

**Como** Admin Tenant / leitor autorizado  
**Quero** enviar planilhas, acompanhar processamento, ver histórico/erros e vincular lojas  
**Para** operar o fluxo completo de importação sem dados simulados.

**Critérios de aceite:**
- [x] Página `/ifood/importacoes` funcional (lista, summary, upload, detalhe, erros, mapping).
- [x] Consome apenas APIs `/api/ifood-portal/imports*` + `/api/stores` (sem `/process-*`).
- [x] Permissão visual: `ifood_portal:import` espelhada por role (Dev Global / Admin Tenant); leitores sem upload/map/continue/start; 403 tratado.
- [x] Polling TanStack Query (~4s) em `pending|uploaded|validating|processing`; para em `awaiting_store_mapping` e terminais.
- [x] Labels de status em português + badge com ícone/texto.
- [x] Mapping com seleção de store ativa, unmap, reativação confirmada, continue (202), start em `uploaded`.
- [x] Sem dashboards/KPIs/dados fake/multi-upload/retenção/exclusão.
- [x] Contrato mínimo: list item com contadores/período; `POST .../continue` → **202**.
- [x] Frontend sem framework de testes UI: build/tsc/lint + selftest de labels + checklist manual.

### Story 3.7 — Retenção e auditoria
**(ex-3.6)**  
**Status:** **implementada** (2026-08-05)

**Como** auditor / Dev Global  
**Quero** reter temporariamente XLSX, limpar com segurança e auditar  
**Para** compliance mínima sem apagar dados analíticos.

**Critérios de aceite:**
- [x] Settings: `IFOOD_PORTAL_RETENTION_*_DAYS`, `ORPHAN_FILE_RETENTION_HOURS`, `STALE_LOCK_MINUTES` (defaults 30/30/30/7/24h/60m).
- [x] Campos: `storage_status`, `retention_until`, `file_deleted_at`, `file_delete_reason`, `cleanup_last_checked_at` (migration `20260802_10`).
- [x] Terminal → calcula `retention_until` via `apply_terminal_retention` (centralizado em `transition_status`); **não** apaga no parser/orchestrator.
- [x] `IfoodPortalRetentionService` + `POST /api/ifood-portal/maintenance/cleanup` (`system:admin` / Dev Global; Admin Tenant **não**).
- [x] `dry_run`, limite, órfãos, missing, delete_failed, path security (sem symlink externo / traversal).
- [x] `POST .../release-stale-lock` (Dev Global); não inicia parser.
- [x] Auditoria: file.deleted/missing/delete_failed, orphan.deleted, lock.stale_detected/released, cleanup.executed.
- [x] API detalhe expõe `storage_status` / `retention_until` / `file_deleted_at` (sem path).
- [x] UI: disponibilidade do arquivo; botão import via `allowed_permissions` contém `ifood_portal:import`.
- [x] Produção: montar volume em `IFOOD_PORTAL_UPLOAD_ROOT`. Agendamento diário futuro via worker (não nesta story).
- [x] `uploaded_by_user_id`, hash, parser_version, contagens já persistidos (stories anteriores).

---

## Épico 3 — status

**Concluído** (Stories 3.1–3.7). Retenção automática agendada e object storage ficam para evolução.

---

## Épico 4 — Pedidos e operação

### Story 4.1 — Parser de pedidos
**Status:** **implementada** (2026-08-04)

**Como** sistema  
**Quero** normalizar linhas de pedidos  
**Para** popular `ifood_portal_orders`.

**Critérios de aceite:**
- [x] Tabela `ifood_portal_orders` + migration `20260802_06`; chave `(tenant_id, store_id, ifood_order_uuid)`.
- [x] `POST /api/ifood-portal/imports/{id}/process-orders` (`ifood_portal:import`); somente `processing` + `orders` + `orders_v1`.
- [x] Parser openpyxl streaming (`orders_parser` / mapper / normalizers); sem Pandas; sem BackgroundTasks.
- [x] Upsert com `first_import_id` / `last_import_id`; duplicatas no arquivo → última válida + `duplicate_rows`.
- [x] Contadores `valid_rows` / `duplicate_rows` / `rejected_rows`; status `completed` | `completed_with_errors` | `failed`.
- [x] PII de cliente/negociação **não** persistida; `canonical_order_id` sempre null; **sem** write em `orders`.
- [x] Durações em **segundos** (origem minutos na planilha).
- [ ] Dashboards / listagem de pedidos / parsers financeiro e cancelamentos → stories posteriores.

### Story 4.2 — Indicadores de operação / visão geral (parcial) ✅ implementada (2026-08-06)
**Como** Gerência  
**Quero** ver volume, GMV e ticket dos pedidos importados  
**Para** acompanhar a operação iFood Portal.

**Critérios de aceite:**
- [x] Endpoints `/api/ifood-portal/operations/{summary,trend,statuses,by-hour,by-weekday,by-store,channels,delivery,payments,promotions,orders}`.
- [x] Permissão `ifood_portal:operations` (Dev/Admin/Diretoria/Gerência; **Operacional 403** — matriz iFood: fora do módulo).
- [x] Dimensão: **`ordered_at`** (fallback `America/Sao_Paulo`; store TZ quando filtrada).
- [x] Pedido = registro único `(tenant_id, store_id, ifood_order_uuid)` — sem contar imports/linhas.
- [x] Ticket = `SUM(customer_paid_total)/COUNT(com valor)`; cancelamento operacional = status CANCELADO|CANCELAMENTO PARCIAL / total (≠ taxa Cancelamentos 6.2).
- [x] Tempos: preparo e entrega realizada com cobertura; espera e tempo total de ciclo **não persistidos** → null.
- [x] Atraso: `delivery_delay_seconds` (>0 atrasado; null desconhecido); % sobre conhecidos.
- [x] UI `/ifood/operacao`; migration índice `20260802_13`.
- [x] Sem DRE/repasse/IA/Redis/MV; sem PII; sem dados fake.
- `data_available` estático nos modules permanece (atualizar dinamicamente → futura).

**Épico 4 status:** 4.1 + 4.2 + **4.3** feitos; épico **não** marcado como 100% concluído no sentido de fechar follow-ups de produto (Entregas/Promoções são épicos 7–8). Escopo obrigatório de Visão Geral + operação básica do Épico 4 está coberto.

### Story 4.3 — Visão Geral consolidada ✅ implementada (2026-08-06)
**Como** Diretoria / Gerência  
**Quero** um painel executivo mensal que consolide operação, financeiro e cancelamentos  
**Para** decidir sem repetir as páginas especializadas.

**Critérios de aceite:**
- [x] Endpoints `/api/ifood-portal/overview/{summary,trend,by-store,attention}`.
- [x] Permissão `ifood_portal:overview` (Dev/Admin/Diretoria/Gerência; **Operacional 403**).
- [x] Dimensão **mensal**: ops/canc por `ordered_at` no mês; financeiro por `competence` = 1º dia do mês; disclaimer na UI/API.
- [x] Reutiliza services de Operação / Financeiro / Cancelamentos — sem fórmulas paralelas divergentes; testes de consistência.
- [x] Comparação com período imediatamente anterior de mesma duração (valor atual/anterior, Δ abs/%, direção; % null se anterior = 0).
- [x] Tendência mensal com séries separáveis; comparativo por store com disponibilidade parcial por domínio.
- [x] Atenção determinística (info/warning/critical documentados); qualidade sem score 0–100.
- [x] UI `/ifood/visao-geral` com cards, comparação, gráficos, stores, atenção, CTAs por permissão.
- [x] `data_available` da Visão Geral dinâmico quando há pedidos **ou** financeiro **ou** cancelamentos.
- [x] Sem IA/recomendações/DRE/repasse/Redis/MV/dados fake; sem migration nova (índices existentes).
- [x] Commit: `feat: add ifood portal executive overview`.

---

## Épico 5 — Financeiro e conciliação

### Story 5.1 — Parser financeiro ✅ implementada (2026-08-04)
**Como** sistema  
**Quero** gravar lançamentos por linha  
**Para** conciliar custos e receitas do Portal.

**Critérios de aceite:**
- Órfãos (sem pedido) permitidos (`order_link_status`: linked | no_order_reference | order_not_found).
- Toda linha persistida com identidade técnica `(import_id, source_row_number)` UNIQUE.
- Fingerprint financeiro (SHA-256) **sinaliza** possíveis repetições; **não** drop automático; `duplicate_rows` informativo.
- SHA-256 do arquivo detecta reenvio do mesmo conteúdo (já na 3.2).
- Dedupe entre arquivos fora do MVP.
- Classificação determinística versionada (`financial_classifier_v1`); desconhecido → `unclassified` (ainda persiste).
- Endpoint: `POST .../process-financial-reconciliation`.
- Migration: `20260802_07_create_ifood_portal_financial_entries.py`.
- Competência = `date` no 1º dia do mês. Sinal de `amount` preservado. CNPJ só mascarado.
- **Não** calcula repasse bancário; soma de `valor` ≠ depósito. Sem write em `orders`. Sem parser de cancelamentos.
- Limitação de concorrência: sem lock distribuído (documentada).

### Story 5.2 — KPIs financeiros
**Status:** **implementada** (2026-08-05)

**Como** Diretoria  
**Quero** ver composição de custos e líquido estimado  
**Para** decidir sobre margem do canal.

**Critérios de aceite:**
- [x] Endpoints `/api/ifood-portal/financial/{summary,composition,trend,entries,unclassified-summary}`.
- [x] Permissão `ifood_portal:financial` (Dev/Admin/Diretoria/Gerência; Operacional bloqueado).
- [x] Dimensão padrão: **competência mensal** (1º dia do mês); sem série diária inventada.
- [x] Resultado líquido = soma de `amount` com sinal; custos de canal = Σ|amount| das categorias documentadas; % custo = custos_abs / entradas positivas (null se zero).
- [x] Não calcula repasse bancário / DRE / depósito.
- [x] UI `/ifood/financeiro` com aviso de conciliação, cards, gráficos Recharts, tabela, não classificados.
- [x] Índice composto `(tenant_id, competence, store_id)` — migration `20260802_11`.
- [x] Isolamento tenant; store cross-tenant → 404.

---

## Épico 6 — Cancelamentos

### Story 6.1 — Parser e matching ✅ implementada (2026-08-04)
**Como** sistema  
**Quero** importar cancelamentos e vincular ao pedido Portal  
**Para** analisar motivos e impacto.

**Critérios de aceite:**
- Match (1) `(tenant_id, store_id, ifood_order_short_id, ordered_at)` exact → `exact`.
- Match (2) fallback ±5 minutos somente com um candidato → `time_window`.
- Zero ou vários candidatos → `unresolved` (persiste + warning; nunca escolhe o mais próximo).
- Status TOTAL/PARCIAL (e aliases reais CANCELADO / CANCELAMENTO PARCIAL) → `cancellation_type` total/partial; desconhecido → unknown + warning (não rejeitar).
- Itens cancelados = texto sanitizado (`cancelled_items_text`); **sem** tabela filha (estrutura inconsistente).
- Fingerprint sinaliza duplicidade sem eliminar; UNIQUE `(import_id, source_row_number)`.
- Contestação: campos opcionais; prazo inválido → warning + campo null.
- Endpoint: `POST .../process-cancellations`. Migration: `20260802_08`.
- **Não** infere ressarcimento; **não** escreve em `orders`; sem dashboard.
- Limitação: sem lock distribuído.

### Story 6.2 — KPIs de cancelamentos do módulo ✅ implementada (2026-08-05)
**Como** Gerência  
**Quero** ver taxa e top motivos  
**Para** ações operacionais.

**Critérios de aceite:**
- KPIs no escopo `/ifood/cancelamentos` (não confundir com `/cancelamentos` global).
- Endpoints `/api/ifood-portal/cancellations/{summary,trend,reasons,origins,matching,contestability,by-store,entries}`.
- Permissão `ifood_portal:cancellations` (Dev/Admin/Diretoria/Gerência; Operacional 403).
- Dimensão temporal: **`ordered_at`** (`cancelled_at` não é dimensão padrão — layout atual não preenche de forma confiável).
- Ocorrência = 1 linha em `ifood_portal_cancellations`; pedidos afetados = `COUNT DISTINCT ifood_portal_order_id` só vinculados.
- Taxa = pedidos distintos vinculados / pedidos totais em `ifood_portal_orders` (mesmo tenant/store/período); unresolved fora do numerador; null se denominador 0.
- Valor = `SUM(cancellation_value_with_delivery)` (nunca somar com `cancellation_value`).
- Matching exact / time_window / unresolved separados; vinculado = exact + time_window.
- Contestabilidade e prazos a partir de campos persistidos; due soon = 3 dias corridos (`America/Sao_Paulo`).
- Aviso UI: valor cancelado ≠ perda líquida; sem rematching; sem inferência de ressarcimento.
- Migration índice: `20260802_12` `(tenant_id, ordered_at, store_id)`.
- `data_available` estático nos modules permanece `false` (atualizar dinamicamente → story futura).

**Épico 6 status:** 6.1 + 6.2 concluídas; épico **não** marcado como concluído (sem stories adicionais obrigatórias no MVP além destas duas — manter aberto se houver follow-ups de produto).

---

## Épico 7 — Entregas

### Story 7.1 — APIs, KPIs e página analítica de Entregas ✅ implementada (2026-08-06)
**Como** Gerência  
**Quero** ver tempos/distâncias/atrasos/taxas quando houver colunas no relatório de pedidos  
**Para** decidir sobre a operação de entrega do canal iFood Portal.

**Auditoria de campos (`ifood_portal_orders`):**

| Conceito | Persistido | Tipo | Cobertura | Usável |
| --- | --- | --- | --- | --- |
| Produto logístico | `logistics_product` | string | variável | sim |
| Tipo/modalidade | `delivery_type` | string | variável | sim |
| Responsável | derivado de `logistics_product` (%PROPRIA%) | — | variável | sim (mesma regra da Operação) |
| Distância | `distance_km` | Decimal | variável | sim (**km**) |
| Tempo realizado | `actual_delivery_seconds` | int | variável | sim |
| Tempo prometido | `promised_delivery_seconds` | int | variável | **info** — não usa pontualidade nesta story |
| Atraso | `delivery_delay_seconds` | int | variável | sim (>0 atrasado; 0 no prazo; null desconhecido) |
| Taxa cobrada do cliente | `delivery_fee` | Decimal | variável | sim (não custo do restaurante) |
| ordered_at / store / status | campos próprios | — | alta | sim |

**Critérios de aceite:**
- [x] Endpoints `/api/ifood-portal/deliveries/{availability,summary,trend,logistic-products,types,by-hour,by-weekday,by-store,distance-bands,delays,fees,orders}`.
- [x] Permissão `ifood_portal:deliveries` (Dev/Admin/Diretoria/Gerência; Operacional 403).
- [x] Dimensão `ordered_at`; reutiliza `delay_rate` / classificação entrega própria da Operação.
- [x] UI `/ifood/entregas` com cobertura, cards condicionais, gráficos, tabela; empty states distintos.
- [x] `data_available` de Entregas só com pedidos **e** sinal de campo de entrega; Promoções permanece false.
- [x] Sem IA/mapa/rastreamento/Redis/MV/DRE; sem migration nova; mediana adiada (portabilidade SQLite/PG).
- [x] Ponte futura com `deliveries` (Foody) documentada — **não** implementada.
- [x] Commit: `feat: add ifood portal delivery analytics`.

**Épico 7 status:** Story 7.1 (única story obrigatória listada) implementada; épico pode ser considerado coberto no MVP, mantendo follow-ups de merge Foody fora do escopo.

---

## Épico 8 — Promoções e marketing

### Story 8.1 — Subsídios e anúncios
**Como** Diretoria  
**Quero** ver impacto de promoções (loja vs iFood)  
**Para** avaliar ROI de campanhas.

**Critérios de aceite:**
- [x] Persistir campos se presentes nas planilhas financeiras/pedidos (já no parser; Story 8.1 consome).
- [x] KPIs básicos ou empty state — APIs + página `/ifood/promocoes` (2026-08-08).
- [x] Separação pedidos vs conciliação; sem ROI causal / atribuição / IA.
- [x] Permissão `ifood_portal:promotions`; Operacional fora (matriz).

**Épico 8 status:** Story 8.1 MVP feita; épico **não** fecha follow-ups de ROI causal / gestão de campanhas (fora de escopo).

---

## Épico 9 — Endurecimento e escala

### Story 9.1 — Validação integrada / hardening / readiness de homologação
**Status:** concluída (2026-08-08) — classificação `READY_WITH_KNOWN_LIMITATIONS`.  
Artefato: `implementation-artifacts/ifood-portal-homologation-readiness.md`.

Object storage / fila dedicada / observabilidade permanecem como follow-ups abaixo (antigo escopo de escala).

### Story 9.2 — Object storage
Arquivo em bucket; DB guarda key; worker baixa.

### Story 9.3 — Redis + worker dedicado
Fila, retry, claim, DLQ.

### Story 9.4 — Observabilidade e carga
Métricas, logs estruturados, teste de carga de upload/parse.

### Story 9.5 — Recuperação de jobs
Reaper de `processing` órfão; reprocessamento seguro.

---

## Ordem recomendada das histórias (MVP)

0. **D.1** (paralelo permitido com Épico 1; não bloqueia stores)  
1. 1.1 → 1.2 → 1.3  
2. 2.3 → 2.4 → 2.2 → 2.1  
3. 3.1 → 3.2 → 3.3 (layout) → 3.4 (mapping/continue) → 3.5 (job) → 3.6–3.7
4. 4.1 → 4.2 → **4.3 (Visão Geral consolidada)** → operação básica já em 4.2  
5. 5.1 → 5.2  
6. 6.1 → 6.2 (`exact` / `time_window` / `unresolved`)  
7. 7.1 e 8.1 depois (dados já persistidos no parser de pedidos/financeiro)  
8. Épico 9 após estabilização do MVP  

## Critérios de aceite transversais (todos os épicos de dados)

- Isolamento por `tenant_id`.  
- Sem write em `orders` no MVP.  
- Sem exposição de segredos em logs.  
- Regras no backend (`services`), não em triggers.
