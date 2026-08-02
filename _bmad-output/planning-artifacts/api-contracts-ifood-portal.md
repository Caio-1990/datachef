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

Permissão API: `ifood_portal:read`.

| Método | Path | Notas |
|--------|------|-------|
| GET | `/api/ifood-portal/health` | `imports_enabled=false` |
| GET | `/api/ifood-portal/modules` | 7 áreas; `data_available=false` (sem métricas fake) |

**Frontend:** `/ifood` + abas; empty states; período via `FilterContext` (`ifood`); store filter futuro via `/api/stores`.

## Imports / analytics (Épico 3+ — não iniciado)

- Upload multipart e tabelas `ifood_portal_*` ainda **não** existem.
- Libs `openpyxl` / `pandas` / `python-multipart` **não** instaladas.

## Fora deste módulo

- `POST /api/integrations/ifood/sync` — **removido** (Story D.1).
