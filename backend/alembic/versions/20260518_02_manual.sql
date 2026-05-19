-- Migration: Create pages and role_permissions tables
-- Date: 2026-05-18
-- Revision: 20260518_02

CREATE TABLE pages (
    id SMALLSERIAL PRIMARY KEY,
    page_key VARCHAR(50) NOT NULL,
    page_name VARCHAR(100) NOT NULL,
    page_description VARCHAR(255),
    display_order SMALLINT NOT NULL DEFAULT 0,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT ux_pages_page_key UNIQUE (page_key)
);

CREATE TABLE role_permissions (
    id SERIAL PRIMARY KEY,
    tenant_id VARCHAR(36) NOT NULL,
    role_id SMALLINT NOT NULL,
    page_id SMALLINT NOT NULL,
    can_access BOOLEAN NOT NULL DEFAULT false,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_role_permissions_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE CASCADE,
    CONSTRAINT fk_role_permissions_role FOREIGN KEY (role_id) REFERENCES user_roles(id) ON DELETE CASCADE,
    CONSTRAINT fk_role_permissions_page FOREIGN KEY (page_id) REFERENCES pages(id) ON DELETE CASCADE,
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
('analytics', 'Analises', 'Vendas, cancelamentos e performance', 4),
('configuracoes', 'Configuracoes', 'Usuarios e preferencias do tenant', 5);