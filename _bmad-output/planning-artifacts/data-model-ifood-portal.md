---
createdDate: "2026-08-01"
updatedDate: "2026-08-04"
module: "ifood-portal"
status: phase-0-approved
phase0ApprovedDate: "2026-08-01"
---

# Modelo conceitual de dados — iFood Portal

Fase 0 aprovada. Stories 1.1–1.2: migrations Alembic aditivas no backend.

## Diagrama

```text
tenants 1──* stores 1──* store_external_identifiers
                │
                ├──* ifood_portal_imports
                ├──* ifood_portal_orders
                ├──* ifood_portal_financial_entries
                └──* ifood_portal_cancellations

ifood_portal_imports 1──* ifood_portal_import_errors
ifood_portal_imports 1──* ifood_portal_financial_entries  (via import_id + source_row_number)
```

## `stores` (Story 1.1 — implementada 2026-08-02)

| Campo | Tipo | Notas |
|-------|------|-------|
| id | String(36) PK | UUID, padrão do projeto |
| tenant_id | String(36) FK → tenants.id | isolamento; index `ix_stores_tenant_id` |
| name | String(150) | descrição para o usuário |
| slug | String(120) | único **por tenant** (`ux_stores_tenant_slug`) |
| legal_name | String(200) nullable | opcional |
| document_number | String(32) nullable | opcional; sem validação fiscal nesta story |
| is_active | Boolean | default true; desativação lógica |
| timezone | String(64) | default `America/Sao_Paulo` |
| created_at / updated_at | timestamptz | server default CURRENT_TIMESTAMP |

**Constraints/índices:** PK `id`; FK `fk_stores_tenant_id`; UNIQUE `(tenant_id, slug)`; `ix_stores_tenant_id`; `ix_stores_is_active`.  
**ORM:** `StoreORM` + `TenantORM.stores` relationship.  
**Migration:** `backend/alembic/versions/20260802_01_create_stores_table.py`.  
**Não nesta story:** endpoints, `store_external_identifiers`, `store_id` em orders/deliveries.

## `store_external_identifiers` (Story 1.2 — implementada 2026-08-02)

**Somente identificadores externos da loja/unidade** por integração.  
**Não** guarda IDs de pedido, entrega ou lançamento financeiro.

| Campo | Tipo | Notas |
|-------|------|-------|
| id | String(36) PK | UUID |
| tenant_id | String(36) FK → tenants.id | denormalizado para unique + isolamento; index |
| store_id | String(36) FK → stores.id | index; sem `ON DELETE CASCADE` |
| provider | String(50) | valores conhecidos via `StoreExternalProvider` (`ifood`, `saipos`, `accon`, `food_delivery`, `goomer`); **não** é enum PG |
| external_id | String(120) | ID da unidade no provedor |
| external_name | String(200) nullable | auditoria; nome oficial continua em `stores.name` |
| is_active | Boolean | default true; vínculo inativo não deve ser escolhido em imports (regra nas stories posteriores) |
| metadata | JSONB nullable | complementar não sensível; ORM `extra_metadata` (coluna SQL `metadata`) |
| created_at / updated_at | timestamptz | server default CURRENT_TIMESTAMP |

**Decisões:**
- **tenant_id mantido** (padrão multi-tenant + unique eficiente). Consistência com `store.tenant_id` **não** é CHECK SQL; app usa `StoreExternalIdentifierORM.ensure_tenant_matches_store` (obrigatório nos writes da Story 1.3).
- **provider** = string controlada (StrEnum Python), não ENUM PostgreSQL — facilita novos providers sem migration de tipo.
- **metadata** = JSONB opcional (padrão do projeto); proibido tokens/secrets/PII desnecessária.
- Sem `UNIQUE (store_id, provider)` — vários IDs no mesmo provider OK.

**Constraints/índices:** PK; FK `fk_store_ext_ids_tenant_id`, `fk_store_ext_ids_store_id` (NO ACTION); UNIQUE `ux_store_ext_ids_tenant_provider_external`; `ix_store_external_identifiers_tenant_id`; `ix_store_external_identifiers_store_id`. Sem índice só em `provider`; sem índice parcial em `is_active`.

**ORM:** `StoreExternalIdentifierORM` + `StoreORM.external_identifiers`.  
**Migration:** `backend/alembic/versions/20260802_02_create_store_external_identifiers.py`.  
**API (Story 1.3):** ver `api-contracts-ifood-portal.md` §Stores (`/api/stores`).  
**Não no Portal ainda:** UI administrativa; auto-create; backfill.

## `ifood_portal_imports` (Story 3.1 — implementada 2026-08-02)

Controle de cada tentativa de importação (**sem** blob do arquivo).

| Campo | Notas |
|-------|-------|
| id | PK UUID |
| tenant_id | FK tenants; isolamento |
| uploaded_by_user_id | FK users nullable (preenchido no upload 3.2) |
| import_type | `orders` / `financial_reconciliation` / `cancellations` (StrEnum app) |
| status | ver enum + transições no service |
| original_filename, file_sha256, file_size_bytes | nullable até upload |
| layout_version, parser_version | nullable até validação/parser |
| period_start / period_end | nullable até parsing |
| started_at / completed_at | preenchidos nas transições |
| total_rows, valid_rows, duplicate_rows, rejected_rows, detected_store_count | default 0 |
| error_code / error_message | falha de job |
| created_at / updated_at | |

**Status:** `pending`, `uploaded`, `validating`, `awaiting_store_mapping`, `processing`, `completed`, `completed_with_errors`, `failed`, `cancelled`.  
**Transições:** centralizadas em `IfoodPortalImportService.transition_status` (ver `ALLOWED_STATUS_TRANSITIONS`).  
**SHA-256:** índice `(tenant_id, import_type, file_sha256)` **não** UNIQUE — dedupe na service (Story 3.2): bloqueia se status ∈ uploaded…completed*; **não** bloqueia pending/failed/cancelled.  
**storage_key** (Story 3.2): caminho relativo `{tenant_id}/{import_id}/source.xlsx` sob `IFOOD_PORTAL_UPLOAD_ROOT`; **não** retornar na API.  
**Orquestração (Story 3.5):** `run_id`, `locked_at`, `attempt_count`, `last_attempt_at` — lock lógico in-process; `job_active` = `locked_at IS NOT NULL`. Migration `20260802_09`. Arquivo **não** removido ao terminal nesta story.  
**awaiting_store_mapping:** import pausa até vínculo via `/api/stores` (Story 3.3+).  
**Migration:** `20260802_03` (+ `20260802_04` storage_key; `20260802_05` import_stores; `20260802_09` lock).  
**API:** GET leitura (3.1); POST upload (3.2); POST validate + GET stores (3.3); POST start/continue (3.5).

## `ifood_portal_import_errors` (Story 3.1)

| Campo | Notas |
|-------|-------|
| id, tenant_id, import_id | isolamento + FK import |
| source_row_number | opcional |
| severity | `error` / `warning` / `info` |
| error_code, field_name?, message | message ≤ 1000 |
| raw_value_preview | ≤ 200, sanitizado; sem linha completa |
| created_at | |

## `ifood_portal_import_stores` (Story 3.3 — implementada 2026-08-04)

Uma linha por `external_store_id` detectado na validação.

| Campo | Notas |
|-------|-------|
| id, tenant_id, import_id | isolamento + FK import |
| external_store_id | ID unidade no Portal |
| external_store_name | opcional |
| store_id | preenchido só se vínculo ativo |
| mapping_status | `mapped` / `unmapped` / `inactive_mapping` (`ambiguous` reservado) |
| matched_external_identifier_id | FK opcional para `store_external_identifiers` |
| source_row_count | linhas com este ID |
| created_at / updated_at | |

**UNIQUE** `(import_id, external_store_id)`. **Não** cria `stores` nem identifiers na validação.  
Mapping: tenant + provider `ifood` + external_id; ativo → mapped; inativo → inactive_mapping; ausente → unmapped.  
**Story 3.4:** `POST .../map` cria/reutiliza/reativa identifier; `unmap` só limpa o registro da importação; `continue` exige todas mapped → `processing` (explícito).  
**Migration:** `20260802_05_create_ifood_portal_import_stores.py`.

## `ifood_portal_orders` (Story 4.1 — implementada 2026-08-04)

| Campo | Papel |
|-------|-------|
| tenant_id / store_id | isolamento + unidade |
| ifood_order_uuid | identificador **principal** (UUID completo) |
| ifood_order_short_id | auxiliar (matching futuro de cancelamentos) |
| ordered_at | timestamptz (interpretado em TZ da store → UTC) |
| status | CONCLUIDO / CANCELADO / CANCELAMENTO PARCIAL |
| import_id / first_import_id / last_import_id / source_row_number | rastreio |
| valores Decimal | items, total pago, taxas, promoções, cancelamento, líquido |
| operação/entrega | payment, delivery_type, logistics, shift, durações em **segundos**, distance_km |
| canonical_order_id | sempre null no MVP |
| layout_version | ex. orders_v1 |

**Chave natural:** `UNIQUE (tenant_id, store_id, ifood_order_uuid)`.  
**Upsert:** preserva `first_import_id`; atualiza `last_import_id`; `None` não apaga campos existentes.  
**PII descartada no MVP:** colunas de negociação/resposta do cliente (ver dicionário).  
**Migration:** `20260802_06_create_ifood_portal_orders.py`.  
**API:** `POST .../process-orders` — sem listagem pública nesta story.  
**Não** escreve na tabela canônica `orders`.

## `ifood_portal_financial_entries` (Story 5.1 — implementada 2026-08-04)

**Granularidade:** 1 linha do arquivo = 1 lançamento. Várias linhas por pedido são esperadas.

| Campo | Papel |
|-------|-------|
| import_id + source_row_number | identidade técnica UNIQUE — preserva cada linha |
| financial_fingerprint | SHA-256 de campos estáveis; **índice sem UNIQUE** — só sinaliza |
| competence | `date` = 1º dia do mês (YYYY-MM-01) |
| accrual_period_start/end, expected_payout_date, billing_at | períodos/datas do layout; `payment_date` sempre null (layout sem pagamento efetivo) |
| ifood_order_uuid / ifood_portal_order_id | vínculo opcional; órfão permitido |
| order_link_status | `linked` \| `no_order_reference` \| `order_not_found` |
| trigger_event / entry_type / entry_description | originais sanitizados |
| amount (Decimal) | sinal original preservado; **não** é depósito bancário |
| normalized_category + classification_rule_version | classificador determinístico `financial_classifier_v1` |
| store_cnpj_masked | CNPJ mascarado; nunca completo |

**Categorias:** financial_inflow, ifood_subsidy, store_promotion, ifood_fee, transaction_fee, service_fee, logistics, advertising, retention, refund, reimbursement, adjustment, cancellation, other, unclassified.

**Contadores:** `valid_rows` = persistidos; `duplicate_rows` = fingerprints repetidos no arquivo (informativo, não reduz valid); `rejected_rows` = inválidas.

**API:** `POST .../process-financial-reconciliation` — sem listagem/dashboard nesta story.  
**Migration:** `20260802_07_create_ifood_portal_financial_entries.py`.  
**Não** escreve na tabela canônica `orders`. Sem DRE/repasse.

## `ifood_portal_cancellations` (Story 6.1 — implementada 2026-08-04)

**Granularidade:** 1 linha = 1 ocorrência (total ou parcial). Sem UUID no arquivo.

| Campo | Papel |
|-------|-------|
| import_id + source_row_number | identidade técnica UNIQUE |
| cancellation_fingerprint | SHA-256 estável; índice **sem** UNIQUE |
| ifood_order_short_id + ordered_at | matching (zeros à esquerda preservados) |
| match_method | `exact` \| `time_window` \| `unresolved` |
| match_time_difference_seconds | 0 no exact; abs(segundos) no time_window |
| ifood_portal_order_id / ifood_order_uuid | preenchidos após match |
| order_status | original da planilha (ex.: CANCELADO, CANCELAMENTO PARCIAL, TOTAL, PARCIAL) |
| cancellation_type | `total` \| `partial` \| `unknown` (derivado do status textual, não do valor) |
| cancellation_value_with_delivery | Decimal obrigatório do layout |
| cancellation_value | null no MVP (layout sem coluna separada sem entrega) |
| cancelled_items_text | texto sanitizado ≤1000; **sem** tabela filha |
| contestação | is_contestable, contest_deadline, contest_status, … |

**Matching:** sempre filtra tenant+store+short_id; exact → janela ±300s se 1 candidato → unresolved.  
**Semântica:** valor cancelado com entrega ≠ ressarcimento financeiro (esse vem da conciliação).  
**API:** `POST .../process-cancellations` — resposta com matched_exact / matched_time_window / unresolved.  
**Migration:** `20260802_08_create_ifood_portal_cancellations.py`.  
**Não** escreve em `orders`. Relação futura com `ifood_portal_financial_entries` não implementada.

## Relação com `orders`

Sem write no MVP. Saipos = fonte canônica de pedidos iFood/Goomer no canônico.
