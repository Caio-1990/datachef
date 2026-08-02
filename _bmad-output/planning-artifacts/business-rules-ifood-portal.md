---
createdDate: "2026-08-01"
updatedDate: "2026-08-01"
module: "ifood-portal"
status: phase-0-approved
phase0ApprovedDate: "2026-08-01"
---

# Regras de negócio — Módulo iFood Portal

**Fase 0 aprovada** (2026-08-01), com as correções conceituais desta revisão.

## 1. Princípios

1. `tenant_id` = rede/cliente; `stores` = unidades.  
2. Domínio Portal separado de `orders` no MVP.  
3. Tipo declarado + layout versionado por colunas.  
4. Sem auto-criação de store.  
5. Pedidos canônicos iFood/Goomer vêm da **Saipos**.  
6. iFood Portal é analítico, não transacional.  
7. IDs de **pedido** vivem no domínio de pedidos; IDs de **loja** em `store_external_identifiers`.

## 2. Stores

| ID | Regra |
|----|-------|
| RN-ST-01 | 1 tenant → N stores |
| RN-ST-02 | `store_external_identifiers` guarda só IDs externos de **loja/unidade** (`provider`, `external_id`, `external_name?`, `is_active`, `metadata?`) |
| RN-ST-03 | Unique `(tenant_id, provider, external_id)`; vários IDs no mesmo `(store, provider)` permitidos |
| RN-ST-04 | Providers: `ifood`, `saipos`, `accon`, `food_delivery`; `goomer` só se necessário historicamente |
| RN-ST-05 | Importação **não** cria store |
| RN-ST-06 | Loja não mapeada → `awaiting_store_mapping` até vínculo admin |
| RN-ST-07 | `loja_id` / `loja_id_curto` / `ID DA LOJA` do Portal são IDs de **unidade** (podem gerar um ou mais registros em `store_external_identifiers`). **Não** confundir com IDs de pedido |
| RN-ST-08 | `tenant_id` do vínculo deve coincidir com `store.tenant_id` — enforced via `ensure_tenant_matches_store` nos writes da API Story 1.3 |

## 3. Arquivo e layout

| ID | Regra |
|----|-------|
| RN-FILE-01 | Tipos: orders / financial / cancellations |
| RN-FILE-02 | Layouts: `orders_v1`, `financial_reconciliation_v1`, `cancellations_v1` |
| RN-FILE-03 | Não usar nome do arquivo |
| RN-FILE-04 | Coluna obrigatória ausente → failed |
| RN-FILE-05 | Coluna nova → ignore + warning |
| RN-FILE-06 | SHA-256 do arquivo identifica reenvio do mesmo conteúdo |

## 4. Pedidos

| ID | Regra |
|----|-------|
| RN-ORD-01 | 1 linha = 1 pedido |
| RN-ORD-02 | Campos: `ifood_order_uuid` (principal), `ifood_order_short_id` (auxiliar), `store_id`, `tenant_id`, `ordered_at` |
| RN-ORD-03 | Chave natural: `(tenant_id, store_id, ifood_order_uuid)` |
| RN-ORD-04 | Short ID **não** é chave única sozinho |
| RN-ORD-05 | IDs de pedido **não** entram em `store_external_identifiers` |
| RN-ORD-06 | Preservar campos de entrega/promo mesmo sem UI completa |

## 5. Conciliação

| ID | Regra |
|----|-------|
| RN-FIN-01 | 1 linha = 1 lançamento |
| RN-FIN-02 | Várias linhas por `ifood_order_uuid` |
| RN-FIN-03 | Órfãos (sem pedido) permitidos |
| RN-FIN-04 | Identidade técnica da linha: `(import_id, source_row_number)` — sempre preservar a linha recebida |
| RN-FIN-05 | Fingerprint financeiro (SHA-256 de campos de negócio) **sinaliza** possível repetição entre arquivos; **não** elimina linha automaticamente |
| RN-FIN-06 | Dois lançamentos podem ser legitimamente idênticos |
| RN-FIN-07 | Dedupe entre arquivos só com regra de negócio explícita e auditável |
| RN-FIN-08 | Sinais +/− conforme `valor` |
| RN-FIN-09 | **Não** afirmar que soma de `valor` = depósito bancário sem evidência adicional |

## 6. Cancelamentos

| ID | Regra |
|----|-------|
| RN-CAN-01 | Total ou parcial |
| RN-CAN-02 | Match sem UUID: `(tenant_id, store_id, ifood_order_short_id, ordered_at)` exact → `exact`; ±5 min com candidato único → `time_window`; senão `unresolved` |
| RN-CAN-03 | Após match, FK ao pedido Portal (+ UUID resolvido) |
| RN-CAN-04 | Persistir motivo, origem, contestação, prazos, itens, valores |

## 7. Domínios externos

| ID | Regra |
|----|-------|
| RN-DOM-01 | Não escrever em `orders` no MVP |
| RN-DOM-02 | APIs diretas iFood/Goomer removidas (Story D.1, 2026-08-02) |
| RN-DOM-03 | Filtros de canal `ifood`/`goomer` no dashboard = `orders.source` (Saipos), distintos do módulo Portal |
