-- Migration: Drop role permissions tables (permissions now hardcoded)
-- Date: 2026-05-18

DROP TABLE IF EXISTS role_permissions CASCADE;
DROP TABLE IF EXISTS pages CASCADE;
