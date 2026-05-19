# Backend Architecture Checklist - DataChef

## Objetivo

Garantir que a regra de negocio fique integralmente na aplicacao backend e nao no banco.

## Regras obrigatorias

- Nao criar trigger com regra de negocio.
- Nao criar procedure/function SQL para calculo de KPI de dominio.
- Nao mover validacao de permissao para o banco.
- Matriz de **rotas de UI** fixa em codigo (`permission_service.py`); nao usar tabelas `pages`/`role_permissions` (removidas na Fase 1).
- Nao acoplar fluxo de status de pedido a logica SQL procedural.

## Permitido no banco

- Persistencia de dados.
- Chaves, indices e constraints estruturais.
- Consultas e agregacoes para leitura/performance.
- Views de apoio para leitura (sem decisao de negocio).

## Checklist de PR (Backend)

- Regras de negocio novas foram implementadas em `app/services`.
- Endpoints apenas orquestram fluxo e validam entrada/saida.
- Repositorios fazem acesso a dados sem decisao de negocio.
- Nao foram adicionadas triggers/procedures de dominio em migrations.
- KPI alterado possui formula documentada e teste correspondente.

