---
createdDate: "2026-08-01"
updatedDate: "2026-08-02"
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

## Importações — leitura (Story 3.1 — implementada)

| Método | Path | Permissão |
|--------|------|-----------|
| GET | `/api/ifood-portal/imports` | `ifood_portal:read` (filtros: type, status, created_from/to, limit/offset) |
| GET | `/api/ifood-portal/imports/summary` | `ifood_portal:read` |
| GET | `/api/ifood-portal/imports/{import_id}` | `ifood_portal:read` (404 cross-tenant) |
| GET | `/api/ifood-portal/imports/{import_id}/errors` | `ifood_portal:read` |

Sem POST/PATCH de status ou upload nesta story.

## Imports / upload (Story 3.2+ — não iniciado)

- Multipart, openpyxl, pandas, BackgroundTasks — **ainda não**.
- Tabelas analíticas `ifood_portal_orders` etc. — épicos posteriores.

## Fora deste módulo

- `POST /api/integrations/ifood/sync` — **removido** (Story D.1).
