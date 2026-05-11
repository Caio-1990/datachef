-- Etapa 1: limpeza seed (tenant t-platform-001) — executar em transação única
BEGIN;

UPDATE deliveries d
SET origin_order_id = NULL
WHERE d.tenant_id = 't-platform-001'
  AND d.origin_order_id IS NOT NULL
  AND EXISTS (
    SELECT 1
    FROM orders o
    WHERE o.id = d.origin_order_id
      AND o.tenant_id = 't-platform-001'
      AND (
            o.source IN ('acco', 'goomer', 'ifood')
         OR (o.source = 'food_delivery' AND (o.created_at AT TIME ZONE 'America/Sao_Paulo')::date < DATE '2026-05-01')
      )
  );

DELETE FROM orders
WHERE tenant_id = 't-platform-001'
  AND source = 'acco';

DELETE FROM orders
WHERE tenant_id = 't-platform-001'
  AND source = 'goomer';

DELETE FROM orders
WHERE tenant_id = 't-platform-001'
  AND source = 'ifood';

DELETE FROM orders
WHERE tenant_id = 't-platform-001'
  AND source = 'food_delivery'
  AND (created_at AT TIME ZONE 'America/Sao_Paulo')::date < DATE '2026-05-01';

DELETE FROM order_items
WHERE order_id NOT IN (SELECT id FROM orders);

DELETE FROM order_status_history
WHERE order_id NOT IN (SELECT id FROM orders);

COMMIT;
