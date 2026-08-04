---
createdDate: "2026-08-01"
updatedDate: "2026-08-04"
module: "ifood-portal"
status: phase-0-approved
---

# Contrato conceitual de APIs — iFood Portal

**Fase 0 aprovada.** Auth: Bearer access token.

## Stores (Story 1.3)

Domínio reutilizável sob **`/api/stores`**.

Permissões: `store:read` / `store:write` / `store:manage_external_identifiers`.  
Isolamento: `current_user.tenant_id`.

## Fundação iFood Portal (Épico 2 — implementada)

Permissão API: `ifood_portal:read`. Constante preparada: `ifood_portal:import` (**sem** grants até Story 3.2).

| Método | Path | Notas |
|--------|------|-------|
| GET | `/api/ifood-portal/health` | `imports_enabled=false` |
| GET | `/api/ifood-portal/modules` | 7 áreas; `data_available=false` (temporário; futuro derivado de imports reais) |

## Importações — leitura (Story 3.1) + upload (Story 3.2)

| Método | Path | Permissão |
|--------|------|-----------|
| GET | `/api/ifood-portal/imports` | `ifood_portal:read` |
| GET | `/api/ifood-portal/imports/summary` | `ifood_portal:read` |
| GET | `/api/ifood-portal/imports/{import_id}` | `ifood_portal:read` |
| GET | `/api/ifood-portal/imports/{import_id}/errors` | `ifood_portal:read` |
| POST | `/api/ifood-portal/imports` | `ifood_portal:import` (multipart `file` + `import_type`) |

**Upload:** max 50MB (`IFOOD_PORTAL_MAX_UPLOAD_BYTES`); root `IFOOD_PORTAL_UPLOAD_ROOT` (volume persistente em produção); `storage_key` interno; resposta 201 sem path físico.  
**Duplicidade:** 409 se mesmo hash+tipo+tenant em status uploaded…completed*; failed/cancelled/pending não bloqueiam.  
**Libs:** python-multipart + openpyxl (estrutura apenas). **Sem** pandas / layout / parsers de linha.

## Layout / processamento (Story 3.3 — validação; parsers 3.4+)

| Método | Path | Permissão |
|--------|------|-----------|
| POST | `/api/ifood-portal/imports/{import_id}/validate` | `ifood_portal:import` |
| GET | `/api/ifood-portal/imports/{import_id}/stores` | `ifood_portal:read` |

**Validate:** somente `uploaded` → `validating` → `awaiting_store_mapping` \| `processing` \| `failed`.  
`processing` = layout OK e lojas mapeadas (pronto para parser; **sem** gravar fatos nesta story).  
Revalidação de `failed` / `awaiting_store_mapping` / outros: **409**. Arquivo permanece no storage.  
Layouts: `orders_v1`, `financial_reconciliation_v1`, `cancellations_v1` (registry; identificação por colunas).  
**Não nesta story:** BackgroundTasks, parsers de pedidos/conciliação/cancelamentos, endpoint de resolução de mapping, Pandas.

## Fora deste módulo

- `POST /api/integrations/ifood/sync` — **removido** (Story D.1).
