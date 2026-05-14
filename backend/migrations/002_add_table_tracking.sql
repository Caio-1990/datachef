-- Rastreamento de mesa (Saipos) para analytics de salão.
-- Em produção, preferir Alembic: revision 20260514_01_orders_table_tracking.py
-- (não existe coluna order_date em orders; índice analítico usa created_at, alinhado aos dashboards)

ALTER TABLE orders ADD COLUMN IF NOT EXISTS table_number INTEGER;
ALTER TABLE orders ADD COLUMN IF NOT EXISTS table_notes TEXT;

CREATE INDEX IF NOT EXISTS idx_orders_table_number ON orders(table_number) WHERE table_number IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_orders_table_analytics ON orders(tenant_id, table_number, created_at) WHERE table_number IS NOT NULL;
