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
| POST | `/api/ifood-portal/imports/{import_id}/start` | `ifood_portal:import` |
| POST | `/api/ifood-portal/imports/{import_id}/process-orders` | `ifood_portal:import` (legado/admin) |
| POST | `/api/ifood-portal/imports/{import_id}/process-financial-reconciliation` | `ifood_portal:import` (legado/admin) |
| POST | `/api/ifood-portal/imports/{import_id}/process-cancellations` | `ifood_portal:import` (legado/admin) |

**Orquestração (Story 3.5):**  
- Upload → `uploaded` + agenda BackgroundTasks automaticamente (se falhar o agendamento, permanece `uploaded` e usa `/start`).  
- `POST .../start` (202): elegível `uploaded` | `awaiting_store_mapping` (mappings OK) | `processing` sem lock.  
- Lock: `locked_at` + `run_id`; segundo start → 409 `JOB_ALREADY_ACTIVE`.  
- Terminal (`completed`/`failed`/…) → 409 sem retry nesta story.  
- `/continue` = alias de retomada pós-mapping (agenda parser).  
- `/process-*` = legado; UI deve usar só `/start` + upload.  
- Sem Redis/Celery; arquivo mantido após terminal (retenção futura).  
- Detalhe inclui `job_active`, `run_id`, `attempt_count`, `locked_at`.

**Process-orders (Story 4.1):** somente `processing` + tipo `orders` + `orders_v1`; lojas mapped ativas.  
Resultado: `completed` / `completed_with_errors` / `failed`. Sem listagem de pedidos nesta story. Sem Pandas/BackgroundTasks. Sem write em `orders`.  
Limitação: sem lock distribuído — um processo por backend.

**Process-financial-reconciliation (Story 5.1):** somente `processing` + tipo `financial_reconciliation` + `financial_reconciliation_v1`; lojas mapped ativas.  
Persiste `ifood_portal_financial_entries` (1 linha = 1 lançamento). Órfãos permitidos. Fingerprint sinaliza duplicidade sem eliminar.  
Classificador determinístico `financial_classifier_v1`. Competência = primeiro dia do mês.  
**Não** calcula repasse bancário / DRE. Sem listagem financeira nesta story. Sem write em `orders`.  
Limitação: sem lock distribuído.

**Process-cancellations (Story 6.1):** somente `processing` + tipo `cancellations` + `cancellations_v1`.  
Matching: `exact` → `time_window` (±5 min, 1 candidato) → `unresolved`. Sem rejeitar por unresolved.  
Resposta inclui `matched_exact`, `matched_time_window`, `unresolved`. Sem dashboard. Sem write em `orders`.  
Limitação: sem lock distribuído.

## Fora deste módulo

- `POST /api/integrations/ifood/sync` — **removido** (Story D.1).
