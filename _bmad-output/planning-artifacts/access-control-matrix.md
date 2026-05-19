# Matriz de Acesso — DataChef (Fase 1)

**Atualizado:** 2026-05-18  
**Modelo:** permissoes **fixas por `role_id`** no codigo (`backend/app/services/permission_service.py`).  
**Removido:** tabelas `pages` / `role_permissions` e UI de edicao por tenant (migracao `20260518_04`).

## Resumo por perfil

| Perfil | `role_id` | Dashboard | Pedidos | Entregas (`/logistica`) | Analises | Configuracoes | Integracoes |
|--------|-----------|-----------|---------|-------------------------|----------|---------------|-------------|
| Dev/Admin Global | 1 | Sim | Sim | Sim | Todas as rotas | Sim | Sim |
| Admin Tenant | 2 | Sim | Sim | Sim | Todas as rotas | Sim | Nao |
| Diretoria | 3 | Sim | Sim | Sim | Todas as rotas | Nao | Nao |
| Gerencia | 4 | Sim | Sim | Sim | Todas as rotas | Nao | Nao |
| Operacional | 5 | Nao | Sim | Nao | **Somente** `/performance` | Nao | Nao |

### Rotas de analises

| Rota | Dev Global | Admin Tenant | Diretoria / Gerencia | Operacional |
|------|------------|--------------|----------------------|-------------|
| `/analise-vendas` | Sim | Sim | Sim | Nao |
| `/cancelamentos` | Sim | Sim | Sim | Nao |
| `/performance` | Sim | Sim | Sim | Sim |

## API

- **`GET /api/permissions/me`** — retorna `role`, `role_id`, `allowed_pages`, `allowed_routes` para o usuario autenticado.
- Autorizacao de **endpoints** de negocio continua via RBAC (`USER_MANAGE`, `SYSTEM_ADMIN`, `TENANT_CREATE`, etc.).

## Frontend

- **`RouteGuard`** — bloqueia rotas nao listadas em `allowed_routes`; redireciona para `/pedidos`.
- **`AppSidebar`** — menu filtrado por `allowed_routes`; submenu Analises so com itens permitidos.
- **`HomeRedirect`** — `/` redireciona para a primeira rota permitida (prioridade: dashboard → pedidos → performance → …).

## Seguranca de conta

- **`must_change_password`** — usuarios novos ou com senha redefinida devem trocar senha em `/trocar-senha` antes do painel.
- **Politica de senha** — minimo 8 caracteres, maiuscula, minuscula, numero e caractere especial (`password_policy.py`).

## Evolucao (pos-Fase 1)

- Matriz editavel por tenant (se necessario) voltaria como feature explicita; hoje o produto prioriza simplicidade e previsibilidade.
