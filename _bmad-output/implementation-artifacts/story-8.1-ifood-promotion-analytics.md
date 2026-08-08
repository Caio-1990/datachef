# Story 8.1 — APIs, KPIs e página analítica de Promoções (iFood Portal)

**Status:** concluída (2026-08-08)  
**Commit alvo:** `feat: add ifood portal promotion analytics`  
**Base:** `f0ab40d` (Story 7.1 Entregas)

## Escopo

- Namespace `/api/ifood-portal/promotions/*`
- Página funcional `/ifood/promocoes`
- Permissão `ifood_portal:promotions` (Dev/Admin/Diretoria/Gerência; Operacional fora — matriz)
- Separação explícita: promoções observadas em **pedidos** vs impactos em **conciliação financeira**
- Filtro preferencial **mensal** (`ordered_at` vs `competence`)
- `causal_inference = false` — sem ROI, atribuição, vendas incrementais

## Fora de escopo

ROI causal, retorno incremental, atribuição, previsão, recomendações, IA, Redis, MV, exportação, push, deploy, criação/edição de campanhas, CAC/LTV/CMV/DRE.

## Auditoria de campos

| Conceito | Campo persistido | Tipo | Origem | Cobertura | Usável |
| --- | --- | --- | --- | --- | --- |
| Promoção custeada pela loja (pedido) | `store_promotion_value` | Decimal | pedidos | variável | sim |
| Promoção custeada pelo iFood (pedido) | `ifood_promotion_value` | Decimal | pedidos | variável | sim |
| Incentivo rede | `network_promotion_value` | Decimal | pedidos | variável | sim (regra is_promoted; soma observada à parte) |
| Indicador de promoção | derivado (`valor > 0`) | bool | pedidos | = conhecidos com >0 | sim — igual Operação 4.2 |
| Tipo / campanha / cupom / mecanismo | — | — | — | 0 | **não** (ausentes no modelo) |
| Valor dos itens | `items_value` | Decimal | pedidos | alta | sim |
| Total pago | `customer_paid_total` | Decimal | pedidos | alta | sim |
| Pedido / store / data | uuid, `store_id`, `ordered_at` | — | pedidos | alta | sim |
| Promoção loja (conciliação) | `store_promotion` | categoria | financeiro | variável | apenas composição |
| Subsídio iFood (conciliação) | `ifood_subsidy` | categoria | financeiro | variável | apenas composição |

**Não misturar** valor promocional do pedido, lançamento financeiro, subsídio e desconto ao cliente.

## Regras

- **Pedido promocionado:** `store_promotion_value > 0 OR ifood_promotion_value > 0 OR network_promotion_value > 0` (igual Operação).
- **Conhecido:** ao menos um dos três não-null; desconhecido = três null.
- **% promocionado:** promovidos / conhecidos (não / total se cobertura incompleta).
- **Valor observado no pedido:** `COALESCE(store,0)+COALESCE(ifood,0)`.
- **Ticket com/sem:** mesma fórmula `ticket_medio` da Operação.
- **Financeiro:** reutiliza categorias 5.2; link para `/ifood/financeiro` (sem listagem duplicada).
- **Tipos:** endpoint retorna `available=false` (não inventar agrupamentos).
- **`data_available` Promoções:** pedidos com campo promo preenchido **ou** lançamentos `store_promotion`/`ifood_subsidy`.

## Endpoints

- `GET .../availability`
- `GET .../summary`
- `GET .../trend` (mensal)
- `GET .../by-store`
- `GET .../types`
- `GET .../by-hour`
- `GET .../by-weekday`
- `GET .../comparison` (`causal_inference=false`)
- `GET .../financial-composition`
- `GET .../orders`

## Arquivos

- `ifood_portal_promotion_formulas.py`
- `ifood_portal_promotion_analytics_repository.py`
- `ifood_portal_promotion_analytics_service.py`
- `schemas/ifood_portal_promotions.py`
- `routes/ifood_portal_promotions.py`
- `tests/test_ifood_portal_promotions.py`
- Frontend: `IfoodPromotionsPage.tsx`, `types/ifoodPromotions.ts`, client API

## Migration

Nenhuma — índices `(tenant_id, ordered_at, store_id)` e `(tenant_id, competence, store_id)` suficientes.

## Riscos / limitações

- Tipo/campanha/cupom ausentes → seção de tipos indisponível.
- Pedidos e financeiro podem não coincidir (origens/momentos diferentes).
- Comparações descritivas não demonstram causalidade.
- `by_hour` / `by_weekday` processam linhas filtradas em Python (timezone local).

## Épico 8

Story 8.1 concluída. Épico 8 **não** marcado 100% se houver follow-ups de produto (ROI/campanhas) fora deste MVP.
