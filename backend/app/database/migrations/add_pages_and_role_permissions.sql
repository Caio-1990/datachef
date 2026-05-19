-- Migration: pages and role_permissions for tenant page access control
-- Date: 2026-05-18

CREATE TABLE pages (
    id SMALLSERIAL PRIMARY KEY,
    page_key VARCHAR(50) NOT NULL,
    page_name VARCHAR(100) NOT NULL,
    page_description VARCHAR(255),
    display_order SMALLINT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT ux_pages_page_key UNIQUE (page_key)
);

CREATE TABLE role_permissions (
    id SERIAL PRIMARY KEY,
    tenant_id VARCHAR(36) NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    role_id SMALLINT NOT NULL REFERENCES user_roles(id) ON DELETE CASCADE,
    page_id SMALLINT NOT NULL REFERENCES pages(id) ON DELETE CASCADE,
    can_access BOOLEAN NOT NULL DEFAULT false,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT ux_role_permissions_tenant_role_page UNIQUE (tenant_id, role_id, page_id)
);

CREATE INDEX ix_role_permissions_tenant_id ON role_permissions(tenant_id);
CREATE INDEX ix_role_permissions_role_id ON role_permissions(role_id);
CREATE INDEX ix_role_permissions_page_id ON role_permissions(page_id);
CREATE INDEX ix_role_permissions_tenant_can_access ON role_permissions(tenant_id, can_access);

INSERT INTO pages (page_key, page_name, page_description, display_order) VALUES
    ('dashboard', 'Dashboard', 'Visao geral e indicadores principais', 1),
    ('pedidos', 'Pedidos', 'Listagem e resumo de pedidos', 2),
    ('entregas', 'Entregas', 'Logistica e entregas em andamento', 3),
    ('analises', 'Análises', 'Vendas, cancelamentos e performance', 4),
    ('configuracoes', 'Configuracoes', 'Usuarios e preferencias do tenant', 5);
