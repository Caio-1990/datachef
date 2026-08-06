# Story 6.2 — Checklist / decisões BMAD (Cancelamentos iFood Portal)

## Decisões

| Tema | Decisão |
|------|---------|
| Dimensão temporal | **`ordered_at`** (padrão). `cancelled_at` não é filtro de dimensão — layout atual não preenche de forma confiável. |
| Valor cancelado | `SUM(cancellation_value_with_delivery)` — nunca somar com `cancellation_value`. |
| Ocorrência | 1 linha em `ifood_portal_cancellations`. |
| Pedidos afetados (KPI) | `COUNT(DISTINCT ifood_portal_order_id)` **somente vinculados** (exact + time_window). |
| Unresolved | Quantidade/valor separados; `estimated_distinct_unresolved_keys` opcional; **não** entra no numerador da taxa. |
| Taxa de cancelamento | pedidos distintos vinculados / pedidos totais (`ifood_portal_orders`, mesmo tenant/store/`ordered_at`); `null` se denom=0. |
| Prazo próximo | até **3** dias corridos; timezone `America/Sao_Paulo`. |
| Permissão | `ifood_portal:cancellations` — Dev/Admin/Diretoria/Gerência; Operacional 403. |
| Origem | API retorna `available=false` / vazio se campo nulo; sem inventar. |
| Modules `data_available` | permanece estático nesta story (atualizar dinamicamente → futura). |
| Relação financeira | Valor cancelado ≠ perda líquida; conciliação/ressarcimento em analytics financeiro. |

## Fora de escopo (confirmado)

- Contestação automática / envio ao iFood
- Rematching
- Inferência de ressarcimento / perda líquida
- DRE / repasse / KPIs operacionais ou entregas
- IA / Redis / materialized views / export / deploy

## Checklist manual UI

1. [ ] Página sem dados (mensagem de importar)
2. [ ] Pedidos sem cancelamentos no período
3. [ ] Cards (taxa, pedidos, valor, ocorrências, total/parcial, contestáveis, unresolved)
4. [ ] Filtros período + store + avançados
5. [ ] Gráfico evolução
6. [ ] Motivos
7. [ ] Matching
8. [ ] Contestabilidade / prazos
9. [ ] Tabela + paginação
10. [ ] Loading / erro / 403
11. [ ] Aviso de perda líquida
12. [ ] Responsivo
13. [ ] Nenhum dado fake

## Endpoints

- `GET /api/ifood-portal/cancellations/summary`
- `GET /api/ifood-portal/cancellations/trend`
- `GET /api/ifood-portal/cancellations/reasons`
- `GET /api/ifood-portal/cancellations/origins`
- `GET /api/ifood-portal/cancellations/matching`
- `GET /api/ifood-portal/cancellations/contestability`
- `GET /api/ifood-portal/cancellations/by-store`
- `GET /api/ifood-portal/cancellations/entries`

## Migration

`20260802_12` — índice `(tenant_id, ordered_at, store_id)`
