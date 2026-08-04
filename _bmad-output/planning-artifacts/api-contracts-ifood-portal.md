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

## Layout / validação / mapping (Stories 3.3–3.4)

| Método | Path | Permissão |
|--------|------|-----------|
| POST | `/api/ifood-portal/imports/{import_id}/validate` | `ifood_portal:import` |
| GET | `/api/ifood-portal/imports/{import_id}/stores` | `ifood_portal:read` |
| POST | `/api/ifood-portal/imports/{import_id}/stores/{detected_store_id}/map` | `ifood_portal:import` |
| POST | `/api/ifood-portal/imports/{import_id}/stores/{detected_store_id}/unmap` | `ifood_portal:import` |
| POST | `/api/ifood-portal/imports/{import_id}/continue` | `ifood_portal:import` |

**Validate:** somente `uploaded` → …  
**Map:** somente `awaiting_store_mapping`; payload `{store_id, reactivate_existing?, external_name?}` — sem tenant/provider/external_id no body.  
**Unmap:** remove vínculo só do detected store da importação; **não** desativa `store_external_identifiers`.  
**Continue:** todas mapped + identifiers/stores ativos → `processing`; se já `processing`, resposta idempotente. 409 com `pending_detected_store_ids` se pendências.  
**Não nesta story:** BackgroundTasks, parsers, UI de resolução, Pandas.

## Fora deste módulo

- `POST /api/integrations/ifood/sync` — **removido** (Story D.1).
