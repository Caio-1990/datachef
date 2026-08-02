---
createdDate: "2026-08-01"
updatedDate: "2026-08-01"
module: "ifood-portal"
status: phase-0-approved
---

# Contrato conceitual de APIs — iFood Portal

**Fase 0 aprovada.** **Prefixo:** `/api/ifood-portal`  
(Alinhado a `api_prefix=/api`; **sem** `/v1`.)

Auth: Bearer access token.

## Stores

- `GET /stores`
- `POST /stores`
- `PATCH /stores/{store_id}`
- `PUT /stores/{store_id}/external-identifiers`

## Imports

- `POST /imports` — multipart `file` + `file_type`
- `GET /imports`
- `GET /imports/{id}`
- `GET /imports/{id}/errors`
- `POST /imports/{id}/map-stores` (conceitual) — resolver `awaiting_store_mapping`

## Analytics (MVP prioritário)

- `GET /overview/kpis`
- `GET /financial/entries`, `/financial/kpis`
- `GET /cancellations`, `/cancellations/kpis`
- `GET /orders`, `/orders/kpis` (operação básica)

Entregas/Promoções: endpoints podem retornar empty/partial até fase seguinte.

## Fora deste prefixo

- `POST /api/integrations/ifood/sync` — **removido** (Story D.1).  
- Endpoints canônicos de `orders` / analytics globais inalterados no MVP do Portal.
