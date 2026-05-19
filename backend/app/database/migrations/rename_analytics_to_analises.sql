-- Migration: Rename analytics to analises
-- Date: 2026-05-18
-- Idempotente: so atualiza linhas com page_key = 'analytics'

UPDATE pages
SET page_key = 'analises',
    page_name = 'Análises',
    page_description = 'Vendas, cancelamentos e performance'
WHERE page_key = 'analytics';
