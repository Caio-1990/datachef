# DataChef - KPI Dictionary (Fase 1)

Este documento define as formulas oficiais dos KPIs do dashboard para garantir consistencia entre backend, frontend e validacao com o cliente.

## Convencoes gerais

- Base principal de dados: tabela `orders`.
- Base de itens: tabela `order_items`.
- Status de cancelamento canonico: `cancelled`.
- Para calculos financeiros, considerar sempre `DECIMAL`.
- Em divisao por zero, retornar `0` (nunca erro).
- Regra de nulos:
  - `SUM`: tratar nulos como `0`.
  - `AVG`: considerar apenas valores nao nulos; se nao houver valores, retornar `0`.

---

## 1) Faturamento Bruto

- **Nome:** Faturamento Bruto
- **Definicao de negocio:** Soma total do valor bruto dos pedidos no periodo selecionado.
- **Formula tecnica:** `SUM(orders.gross_value)`
- **Fonte de dados:** `orders.gross_value`
- **Filtros suportados:** periodo, canal (`source`), tenant, status (opcional)
- **Tratamento nulo/zero:** `COALESCE(gross_value, 0)`; se sem pedidos, retornar `0`
- **Unidade de exibicao:** moeda (BRL)

## 2) Faturamento Liquido

- **Nome:** Faturamento Liquido
- **Definicao de negocio:** Receita apos descontos/comissoes conforme valor liquido consolidado por pedido.
- **Formula tecnica:** `SUM(orders.net_value)`
- **Fonte de dados:** `orders.net_value`
- **Filtros suportados:** periodo, canal, tenant, status (opcional)
- **Tratamento nulo/zero:** `COALESCE(net_value, 0)`; se sem pedidos, retornar `0`
- **Unidade de exibicao:** moeda (BRL)

## 3) Comissao Total

- **Nome:** Comissao Total
- **Definicao de negocio:** Valor total pago de comissao para marketplaces/canais no periodo.
- **Formula tecnica:** `SUM(orders.commission_value)`
- **Fonte de dados:** `orders.commission_value`
- **Filtros suportados:** periodo, canal, tenant, status (opcional)
- **Tratamento nulo/zero:** `COALESCE(commission_value, 0)`; se sem pedidos, retornar `0`
- **Unidade de exibicao:** moeda (BRL)

## 4) Percentual Medio de Comissao

- **Nome:** Percentual Medio de Comissao
- **Definicao de negocio:** Percentual medio de comissao sobre o bruto dos pedidos validos no periodo.
- **Formula tecnica:** `SUM(commission_value) / NULLIF(SUM(gross_value), 0) * 100`
- **Fonte de dados:** `orders.commission_value`, `orders.gross_value`
- **Filtros suportados:** periodo, canal, tenant
- **Tratamento nulo/zero:** se `SUM(gross_value) = 0`, retornar `0`
- **Unidade de exibicao:** percentual (%)

## 5) Ticket Medio

- **Nome:** Ticket Medio
- **Definicao de negocio:** Valor medio bruto por pedido no periodo.
- **Formula tecnica:** `SUM(gross_value) / NULLIF(COUNT(orders.id), 0)`
- **Fonte de dados:** `orders.gross_value`, `orders.id`
- **Filtros suportados:** periodo, canal, tenant, status (opcional)
- **Tratamento nulo/zero:** se `COUNT = 0`, retornar `0`
- **Unidade de exibicao:** moeda (BRL)

## 6) Volume de Pedidos

- **Nome:** Volume de Pedidos
- **Definicao de negocio:** Quantidade total de pedidos registrados no periodo.
- **Formula tecnica:** `COUNT(orders.id)`
- **Fonte de dados:** `orders.id`
- **Filtros suportados:** periodo, canal, tenant, status
- **Tratamento nulo/zero:** se sem pedidos, retornar `0`
- **Unidade de exibicao:** inteiro

## 7) Taxa de Cancelamento

- **Nome:** Taxa de Cancelamento
- **Definicao de negocio:** Proporcao de pedidos cancelados em relacao ao total de pedidos no periodo.
- **Formula tecnica:** `COUNT(CASE WHEN status = 'cancelled' THEN 1 END) / NULLIF(COUNT(id), 0) * 100`
- **Fonte de dados:** `orders.status`, `orders.id`
- **Filtros suportados:** periodo, canal, tenant
- **Tratamento nulo/zero:** se `COUNT(total) = 0`, retornar `0`
- **Unidade de exibicao:** percentual (%)

## 8) Receita por Canal

- **Nome:** Receita por Canal
- **Definicao de negocio:** Receita bruta total segmentada por origem do pedido.
- **Formula tecnica:** `SUM(gross_value) GROUP BY source`
- **Fonte de dados:** `orders.gross_value`, `orders.source`
- **Filtros suportados:** periodo, tenant, status (opcional)
- **Tratamento nulo/zero:** `COALESCE(gross_value, 0)`; canais sem pedido retornam `0` se exibidos
- **Unidade de exibicao:** moeda (BRL)

## 9) Ticket Medio por Canal

- **Nome:** Ticket Medio por Canal
- **Definicao de negocio:** Valor medio bruto por pedido para cada canal.
- **Formula tecnica:** `SUM(gross_value) / NULLIF(COUNT(id), 0) GROUP BY source`
- **Fonte de dados:** `orders.gross_value`, `orders.id`, `orders.source`
- **Filtros suportados:** periodo, tenant, status (opcional)
- **Tratamento nulo/zero:** se `COUNT` por canal for `0`, retornar `0`
- **Unidade de exibicao:** moeda (BRL)

## 10) Top Itens por Volume

- **Nome:** Top Itens por Volume
- **Definicao de negocio:** Ranking dos itens mais vendidos em quantidade no periodo.
- **Formula tecnica:** `SUM(order_items.quantity) GROUP BY order_items.item_name ORDER BY SUM(quantity) DESC LIMIT 10`
- **Fonte de dados:** `order_items.quantity`, `order_items.item_name`, `orders.created_at`, `orders.source`, `orders.tenant_id`
- **Filtros suportados:** periodo, canal (via join com `orders`), tenant
- **Tratamento nulo/zero:** `COALESCE(quantity, 0)`; sem itens, retornar lista vazia
- **Unidade de exibicao:** inteiro (quantidade)

## 11) Top Itens por Receita

- **Nome:** Top Itens por Receita
- **Definicao de negocio:** Ranking dos itens com maior receita total no periodo.
- **Formula tecnica:** `SUM(order_items.total_price) GROUP BY order_items.item_name ORDER BY SUM(total_price) DESC LIMIT 10`
- **Fonte de dados:** `order_items.total_price`, `order_items.item_name`, `orders.created_at`, `orders.source`, `orders.tenant_id`
- **Filtros suportados:** periodo, canal (via join com `orders`), tenant
- **Tratamento nulo/zero:** `COALESCE(total_price, 0)`; sem itens, retornar lista vazia
- **Unidade de exibicao:** moeda (BRL)

---

## Regras de implementacao

- Todas as formulas devem ser implementadas na camada de servico backend.
- Banco de dados deve ser usado para persistencia e agregacao de leitura, sem regra de negocio procedural.
- Qualquer alteracao de formula exige atualizacao deste documento e dos testes de regressao de KPI.
