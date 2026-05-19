-- Migration: Add must_change_password to users table
-- Date: 2026-05-18

-- Adicionar coluna must_change_password
ALTER TABLE users
ADD COLUMN must_change_password BOOLEAN NOT NULL DEFAULT true;

-- Comentário explicativo
COMMENT ON COLUMN users.must_change_password IS 'Flag que indica se o usuário deve trocar a senha no próximo login';

-- Setar false para usuários existentes (já estão usando o sistema)
UPDATE users SET must_change_password = false WHERE must_change_password = true;

-- Índice para performance (opcional, mas recomendado)
CREATE INDEX idx_users_must_change_password ON users(must_change_password) WHERE must_change_password = true;
