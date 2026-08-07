# Story 4.2 — Checklist / decisões BMAD (Operação iFood Portal)

## Pré-suíte (obrigatória)

- HEAD: `07eebca` (Story 6.2)
- Working tree: somente `frontend/Dockerfile` pré-existente
- Suíte completa antes da impl: **202 passed, 1 skipped, 0 failed**

## Decisões

| Tema | Decisão |
|------|---------|
| Dimensão | `ordered_at` |
| Timezone | store filtrada; multi-store → `America/Sao_Paulo` (documentado) |
| Pedido | 1 linha = 1 pedido (upsert UUID) |
| Ticket | `SUM(customer_paid_total) / COUNT(com valor)` |
| Cancelamento operacional | status ∈ {CANCELADO, CANCELAMENTO PARCIAL} / total |
| Diff vs Cancelamentos | ocorrências/contestabilidade ficam na 6.2; não forçar igualdade |
| Espera | **não persistida** → null + `wait_time_available=false` |
| Tempo total ciclo | **não persistido** → null; não somar preparo+espera+entrega |
| Entrega realizada | `actual_delivery_seconds` (métrica de entrega, não ciclo total) |
| Atraso | `delivery_delay_seconds`: >0 atrasado; 0 pontual; null desconhecido; % sobre conhecidos |
| Promoção | qualquer valor promocional > 0 |
| Permissão | `ifood_portal:operations`; Operacional **fora** (matriz) |
| Granularidade tendência | ≤2d hora; ≤90d dia; senão semana/mês |
| Modules data_available | estático nesta story |

## Fora de escopo

Previsão, IA, metas, CMV, margem, DRE, repasse, épico entregas, Redis, MV, export, push, deploy.

## Endpoints

`/api/ifood-portal/operations/{summary,trend,statuses,by-hour,by-weekday,by-store,channels,delivery,payments,promotions,orders}`

## Migration

`20260802_13` — `(tenant_id, ordered_at, store_id)`
