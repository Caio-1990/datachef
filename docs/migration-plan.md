# DataChef - Migration Plan (Ordem de Criacao de Tabelas)

Objetivo: definir a ordem de criacao das tabelas com base em dependencias de chave estrangeira, mantendo apenas regras estruturais no banco.

## Regras de arquitetura para migrations

- Sem trigger de regra de negocio.
- Sem procedure/function SQL de regra de negocio.
- Permitido apenas:
  - constraints estruturais (PK, FK, UNIQUE, CHECK simples),
  - indices,
  - default tecnicos (timestamps, boolean flags).

---

## 1) `tenants`

- **Proposito:** registrar cada cliente/restaurante da plataforma.
- **Colunas principais:**
  - `id UUID PRIMARY KEY`
  - `name VARCHAR(120) NOT NULL`
  - `slug VARCHAR(120) NOT NULL UNIQUE`
  - `is_active BOOLEAN NOT NULL DEFAULT TRUE`
  - `created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`
  - `updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`
- **Indices recomendados:**
  - `UNIQUE INDEX ux_tenants_slug (slug)`
  - `INDEX ix_tenants_is_active (is_active)`

## 2) `user_roles`

- **Proposito:** padronizar papeis de acesso (RBAC).
- **Colunas principais:**
  - `id SMALLSERIAL PRIMARY KEY`
  - `code VARCHAR(50) NOT NULL UNIQUE` (ex.: `dev_admin_global`, `admin_tenant`)
  - `name VARCHAR(100) NOT NULL`
  - `created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`
- **Indices recomendados:**
  - `UNIQUE INDEX ux_user_roles_code (code)`

## 3) `users`

- **Proposito:** armazenar usuarios da plataforma e dos tenants.
- **Colunas principais:**
  - `id UUID PRIMARY KEY`
  - `tenant_id UUID NOT NULL REFERENCES tenants(id)`
  - `role_id SMALLINT NOT NULL REFERENCES user_roles(id)`
  - `email VARCHAR(255) NOT NULL`
  - `full_name VARCHAR(150) NOT NULL`
  - `password_hash VARCHAR(255) NOT NULL`
  - `is_active BOOLEAN NOT NULL DEFAULT TRUE`
  - `created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`
  - `updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`
- **Constraints recomendadas:**
  - `UNIQUE (tenant_id, email)`
- **Indices recomendados:**
  - `INDEX ix_users_tenant_id (tenant_id)`
  - `INDEX ix_users_role_id (role_id)`
  - `INDEX ix_users_is_active (is_active)`

## 4) `connectors`

- **Proposito:** catalogo de provedores de integracao disponiveis na plataforma.
- **Colunas principais:**
  - `id SMALLSERIAL PRIMARY KEY`
  - `code VARCHAR(50) NOT NULL UNIQUE` (ex.: `ifood`, `goomer`)
  - `display_name VARCHAR(120) NOT NULL`
  - `is_active BOOLEAN NOT NULL DEFAULT TRUE`
  - `created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`
- **Indices recomendados:**
  - `UNIQUE INDEX ux_connectors_code (code)`
  - `INDEX ix_connectors_is_active (is_active)`

## 5) `tenant_connectors`

- **Proposito:** ativacao de conectores por tenant.
- **Colunas principais:**
  - `id UUID PRIMARY KEY`
  - `tenant_id UUID NOT NULL REFERENCES tenants(id)`
  - `connector_id SMALLINT NOT NULL REFERENCES connectors(id)`
  - `status VARCHAR(30) NOT NULL DEFAULT 'pending'`
  - `last_sync_at TIMESTAMPTZ NULL`
  - `last_error TEXT NULL`
  - `created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`
  - `updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`
- **Constraints recomendadas:**
  - `UNIQUE (tenant_id, connector_id)`
  - `CHECK (status IN ('active', 'pending', 'erro_auth', 'erro_rate_limit', 'disconnected'))`
- **Indices recomendados:**
  - `INDEX ix_tenant_connectors_tenant_id (tenant_id)`
  - `INDEX ix_tenant_connectors_status (status)`

## 6) `integration_credentials`

- **Proposito:** armazenar credenciais de integracao por tenant/conector (sempre criptografadas pela aplicacao).
- **Colunas principais:**
  - `id UUID PRIMARY KEY`
  - `tenant_connector_id UUID NOT NULL REFERENCES tenant_connectors(id)`
  - `credential_type VARCHAR(40) NOT NULL`
  - `secret_ciphertext TEXT NOT NULL`
  - `metadata JSONB NULL`
  - `is_active BOOLEAN NOT NULL DEFAULT TRUE`
  - `created_by UUID NULL REFERENCES users(id)`
  - `created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`
  - `updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`
- **Indices recomendados:**
  - `INDEX ix_integration_credentials_tenant_connector_id (tenant_connector_id)`
  - `INDEX ix_integration_credentials_is_active (is_active)`

## 7) `orders`

- **Proposito:** tabela canonica de pedidos consolidando todas as fontes.
- **Colunas principais:**
  - `id UUID PRIMARY KEY`
  - `tenant_id UUID NOT NULL REFERENCES tenants(id)`
  - `external_id VARCHAR(100) NOT NULL`
  - `source VARCHAR(40) NOT NULL`
  - `status VARCHAR(30) NOT NULL`
  - `gross_value NUMERIC(12,2) NOT NULL DEFAULT 0`
  - `commission_value NUMERIC(12,2) NOT NULL DEFAULT 0`
  - `net_value NUMERIC(12,2) NOT NULL DEFAULT 0`
  - `discount_platform_value NUMERIC(12,2) NOT NULL DEFAULT 0`
  - `discount_store_value NUMERIC(12,2) NOT NULL DEFAULT 0`
  - `customer JSONB NULL`
  - `table_number INTEGER NULL` — mesa do salão (ex.: Saipos `notes` com `Referência Mesa: N`)
  - `table_notes TEXT NULL` — observações de mesa quando houver menção a mesa
  - `created_at TIMESTAMPTZ NOT NULL`
  - `updated_at TIMESTAMPTZ NOT NULL`
- **Constraints recomendadas:**
  - `UNIQUE (tenant_id, source, external_id)`
- **Indices recomendados:**
  - `INDEX ix_orders_tenant_id_created_at (tenant_id, created_at)`
  - `INDEX ix_orders_tenant_id_source (tenant_id, source)`
  - `INDEX ix_orders_tenant_id_status (tenant_id, status)`
  - `INDEX idx_orders_table_number (table_number) WHERE table_number IS NOT NULL`
  - `INDEX idx_orders_table_analytics (tenant_id, table_number, created_at) WHERE table_number IS NOT NULL`

## 8) `order_items`

- **Proposito:** itens associados aos pedidos para analises de volume e receita.
- **Colunas principais:**
  - `id UUID PRIMARY KEY`
  - `order_id UUID NOT NULL REFERENCES orders(id) ON DELETE CASCADE`
  - `item_external_id VARCHAR(100) NULL`
  - `item_name VARCHAR(255) NOT NULL`
  - `quantity NUMERIC(12,3) NOT NULL DEFAULT 0`
  - `unit_price NUMERIC(12,2) NOT NULL DEFAULT 0`
  - `total_price NUMERIC(12,2) NOT NULL DEFAULT 0`
  - `created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`
- **Indices recomendados:**
  - `INDEX ix_order_items_order_id (order_id)`
  - `INDEX ix_order_items_item_name (item_name)`

## 9) `order_status_history`

- **Proposito:** historico de transicoes de status para rastreabilidade operacional.
- **Colunas principais:**
  - `id UUID PRIMARY KEY`
  - `order_id UUID NOT NULL REFERENCES orders(id) ON DELETE CASCADE`
  - `old_status VARCHAR(30) NULL`
  - `new_status VARCHAR(30) NOT NULL`
  - `event_at TIMESTAMPTZ NOT NULL`
  - `source VARCHAR(40) NOT NULL`
  - `raw_payload JSONB NULL`
- **Indices recomendados:**
  - `INDEX ix_order_status_history_order_id_event_at (order_id, event_at DESC)`

## 10) `integration_sync_log`

- **Proposito:** registrar execucoes de sincronizacao por conector/tenant.
- **Colunas principais:**
  - `id UUID PRIMARY KEY`
  - `tenant_connector_id UUID NOT NULL REFERENCES tenant_connectors(id)`
  - `sync_started_at TIMESTAMPTZ NOT NULL`
  - `sync_finished_at TIMESTAMPTZ NULL`
  - `status VARCHAR(30) NOT NULL`
  - `items_received INTEGER NOT NULL DEFAULT 0`
  - `items_processed INTEGER NOT NULL DEFAULT 0`
  - `error_message TEXT NULL`
  - `created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`
- **Indices recomendados:**
  - `INDEX ix_integration_sync_log_tenant_connector_id (tenant_connector_id)`
  - `INDEX ix_integration_sync_log_status (status)`
  - `INDEX ix_integration_sync_log_started_at (sync_started_at DESC)`

## 11) `audit_log`

- **Proposito:** trilha de auditoria de acoes sensiveis de seguranca e administracao.
- **Colunas principais:**
  - `id UUID PRIMARY KEY`
  - `tenant_id UUID NULL REFERENCES tenants(id)`
  - `user_id UUID NULL REFERENCES users(id)`
  - `action VARCHAR(120) NOT NULL`
  - `resource VARCHAR(120) NOT NULL`
  - `resource_id VARCHAR(120) NULL`
  - `ip_address INET NULL`
  - `metadata JSONB NULL`
  - `created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`
- **Indices recomendados:**
  - `INDEX ix_audit_log_tenant_id_created_at (tenant_id, created_at DESC)`
  - `INDEX ix_audit_log_user_id_created_at (user_id, created_at DESC)`
  - `INDEX ix_audit_log_action (action)`

---

## Ordem final de migrations

1. `tenants`
2. `user_roles`
3. `users`
4. `connectors`
5. `tenant_connectors`
6. `integration_credentials`
7. `orders`
8. `order_items`
9. `order_status_history`
10. `integration_sync_log`
11. `audit_log`

Essa ordem respeita dependencias de FK e permite evolucao incremental sem logica de negocio no banco.
