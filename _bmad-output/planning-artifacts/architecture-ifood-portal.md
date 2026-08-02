---
createdDate: "2026-08-01"
updatedDate: "2026-08-01"
module: "ifood-portal"
phase: "fase-0-aprovada"
status: phase-0-approved
phase0ApprovedDate: "2026-08-01"
related:
  - "prd-ifood-portal.md"
  - "deprecation-inventory-ifood-goomer-api.md"
  - "spreadsheet-data-dictionary-ifood-portal.md"
  - "data-model-ifood-portal.md"
---

# Arquitetura — Módulo iFood Portal (Fase 0 aprovada)

## 0. Aprovação da Fase 0

A Fase 0 está **aprovada** em 2026-08-01, com estas decisões:

| Decisão | Status |
|---------|--------|
| `tenant_id` = rede/cliente | Aprovado |
| `stores` = unidades | Aprovado |
| `store_external_identifiers` = IDs externos da **unidade** por provider | Aprovado |
| Pedidos Portal: `ifood_order_uuid` + `ifood_order_short_id` no domínio de pedidos | Aprovado |
| Portal separado de `orders` no MVP | Aprovado |
| Saipos = fonte canônica dos pedidos iFood e Goomer | Aprovado |
| APIs diretas iFood e Goomer → Story D.1 | **Implementada** (2026-08-02) |
| Rota: `/api/ifood-portal` | Aprovado |
| Libs futuras MVP: openpyxl, pandas, python-multipart | Aprovado (não instaladas) |
| Importação inicial in-process; fila no futuro | Aprovado |
| Escopo inicial: Importações, Visão Geral, Financeiro, Cancelamentos, Operação básica | Aprovado |

**Pendência encerrada:** “dual ID UUID+curto em `store_external_identifiers`” era conceitualmente incorreta. UUID/short de **pedido** ficam em `ifood_portal_orders`. A tabela de mapeamento guarda só IDs de **loja**.

## 1. Arquitetura de fontes

```text
Saipos ──► orders (canônico: ifood/goomer/…)
Accon ───► orders (site)
Foody ───► deliveries
Portal XLSX ──► ifood_portal_* (analítico; sem write em orders no MVP)
```

## 2. Multiempresa / multiunidade

- `stores` 1:N `tenant` — **Story 1.1 implementada** (migration `20260802_01`).  
- Campos: `name`, `slug` (unique por tenant), `legal_name?`, `document_number?`, `is_active`, `timezone` default `America/Sao_Paulo`.  
- `store_external_identifiers`: **Story 1.2 implementada** (migration `20260802_02`) — só IDs de unidade; unique `(tenant_id, provider, external_id)`.  
- **Story 1.3:** API `/api/stores` + RBAC + audit; UI administrativa ainda pendente.  
- Sem auto-create; loja não mapeada → `awaiting_store_mapping` (importações futuras usam `/api/stores`).

## 3. Domínio de pedidos Portal

| Campo | Uso |
|-------|-----|
| ifood_order_uuid | chave principal do pedido |
| ifood_order_short_id | auxiliar (matching cancelamentos) |
| store_id, tenant_id, ordered_at | escopo e tempo |

Chave natural: `(tenant_id, store_id, ifood_order_uuid)`.

## 4. Conciliação — identidade vs fingerprint

| Camada | Mecanismo | Efeito |
|--------|-----------|--------|
| Arquivo | SHA-256 do conteúdo | Detecta reenvio do mesmo arquivo |
| Linha no import | `import_id` + `source_row_number` | Preserva cada linha recebida |
| Negócio | fingerprint financeiro | Sinaliza possível repetição entre arquivos |
| Dedupe cross-file | regra explícita futura | Nunca drop automático só por fingerprint igual |

## 5. Cancelamentos — matching

`(tenant_id, store_id, ifood_order_short_id, ordered_at)` exact → `exact`; ±5 min único → `time_window`; senão `unresolved`.

## 6. API e processamento

- Prefixo: `/api/ifood-portal`.  
- MVP: BackgroundTasks / in-process.  
- Futuro: Redis + worker + object storage.

## 7. Runtime APIs iFood/Goomer

**Story D.1 implementada (2026-08-02):** schedulers/clients das APIs diretas removidos do lifespan.  
Saipos, Accon e Food Delivery permanecem. Inventário e evidências: `deprecation-inventory-ifood-goomer-api.md`.
