---
createdDate: "2026-08-01"
updatedDate: "2026-08-02"
module: "ifood-portal"
status: phase-0-approved
---

# Contrato conceitual de APIs — iFood Portal

**Fase 0 aprovada.** Auth: Bearer access token. Prefixo do módulo Portal (futuro): `/api/ifood-portal` (sem `/v1`).

## Stores (Story 1.3 — implementada)

Domínio reutilizável sob **`/api/stores`** (não aninhado em `/api/ifood-portal`, para uso por Portal e outras integrações).

### Permissões RBAC (`app/core/rbac.py`)

| Permissão | Dev Global | Admin Tenant | Diretoria | Gerência | Operacional |
|-----------|------------|--------------|-----------|----------|-------------|
| `store:read` | Sim | Sim | Sim | Sim | Não |
| `store:write` | Sim | Sim | Não | Não | Não |
| `store:manage_external_identifiers` | Sim | Sim | Não | Não | Não |

Isolamento: `tenant_id` = `current_user.tenant_id` (JWT/contexto). Sem `tenant_id` no payload.

### Endpoints

| Método | Path | Permissão |
|--------|------|-----------|
| GET | `/api/stores` | read (`?is_active=` opcional) |
| POST | `/api/stores` | write |
| GET | `/api/stores/{store_id}` | read |
| PATCH | `/api/stores/{store_id}` | write |
| POST | `/api/stores/{store_id}/activate` | write |
| POST | `/api/stores/{store_id}/deactivate` | write |
| GET | `/api/stores/{store_id}/external-identifiers` | read |
| POST | `/api/stores/{store_id}/external-identifiers` | manage_external |
| PATCH | `/api/stores/{store_id}/external-identifiers/{identifier_id}` | manage_external |
| POST | `.../external-identifiers/{id}/activate` | manage_external |
| POST | `.../external-identifiers/{id}/deactivate` | manage_external |

### Erros HTTP

| Código | Caso |
|--------|------|
| 404 | Store/identifier inexistente **neste** tenant (não vaza outro tenant) |
| 409 | Conflito de slug `(tenant_id, slug)` ou `(tenant_id, provider, external_id)` |
| 422 | Validação (slug vazio pós-normalização, provider inválido, metadata com secrets) |
| 403 | Sem permissão RBAC |
| 400 | Incompatibilidade tenant×store (`ensure_tenant_matches_store`) |

### Slug

Aceita slug explícito **ou** gera a partir do `name`. Normalização: trim, lowercase, remove acentos, espaços→`-`, só `[a-z0-9-]`.

### Metadata

JSON opcional; rejeita chaves: `token`, `access_token`, `refresh_token`, `api_key`, `api_secret`, `password`, `secret`, `credential`.

### Uso pelo futuro `awaiting_store_mapping`

1. `GET /api/stores` — listar unidades do tenant.  
2. `POST /api/stores` — cadastrar se admin criar unidade.  
3. `POST .../external-identifiers` — vincular ID externo da planilha.  
4. `POST .../activate` — reativar vínculo desativado.  

Importação **não** auto-cria store (RN-ST-05).

## Imports (futuro — `/api/ifood-portal`)

- `POST /imports` — multipart `file` + `file_type`
- `GET /imports`
- `GET /imports/{id}`
- `GET /imports/{id}/errors`
- `POST /imports/{id}/map-stores` (conceitual) — resolver `awaiting_store_mapping` via `/api/stores`

## Analytics (MVP prioritário, futuro)

- `GET /overview/kpis`, `/financial/*`, `/cancellations/*`, `/orders/*` sob `/api/ifood-portal`

## Fora deste módulo

- `POST /api/integrations/ifood/sync` — **removido** (Story D.1).  
- Endpoints canônicos de `orders` / analytics globais inalterados.
