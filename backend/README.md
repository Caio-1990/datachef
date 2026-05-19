# DataChef Backend

Backend service for DataChef Phase 1 pilot.

## Planned stack
- Python
- FastAPI
- PostgreSQL
- APScheduler

## Setup rapido
1. Crie e ative um ambiente virtual Python 3.11+.
2. Instale dependencias:
   - Runtime: `pip install -e .`
   - Desenvolvimento: `pip install -e .[dev]`
3. Execute a API:
   - `uvicorn app.main:app --reload`

## Project structure
- `app/api`: API routes and routers
- `app/core`: settings, security, shared core logic
- `app/models`: ORM models
- `app/schemas`: request/response schemas
- `app/services`: business use cases
- `app/repositories`: data access layer
- `app/integrations`: provider integrations (iFood, Goomer, Food Delivery, Accon, Saipos, etc.)
- `app/workers`: scheduled jobs and async workers
- `app/db`: database session/migrations bootstrap
- `tests`: automated tests

## Variáveis de ambiente (integração Saipos)

| Variável | Descrição |
|----------|-----------|
| `SAIPOS_POLLING_ENABLED` | `true` / `false` — liga ou desliga o job agendado |
| `SAIPOS_API_BASE_URL` | Base da API (padrão `https://data.saipos.io/v1`) |
| `SAIPOS_REQUEST_TIMEOUT_SECONDS` | Timeout HTTP em segundos (padrão `30`) |
| `REFRESH_TOKEN_COOKIE_DOMAIN` | Opcional (ex.: `.flowbee.com.br`). Define `Domain` do cookie `refresh_token` quando o front e a API não compartilham exatamente o mesmo host; evita `POST /api/auth/refresh` 401 por cookie ausente. |

Credencial por tenant: conector `saipos`, tipo `api_key`, label **Saipos JWT**. Sincronização manual: `POST /api/integrations/saipos/sync` (202). Credenciais e rotas de integração exigem perfil global (`SYSTEM_ADMIN`).

## APIs de plataforma (piloto)

| Área | Rotas | Quem |
|------|-------|------|
| Auth | `POST /api/auth/login`, `refresh`, `logout`, `change-password`; `GET /api/auth/me` | Autenticado / público (login) |
| Permissões UI | `GET /api/permissions/me` | Qualquer usuário autenticado |
| Tenants | `GET/POST /api/tenants`, `POST /api/tenants/provision`, `DELETE /api/tenants/{id}` | Dev/Admin Global |
| Usuários | `GET/POST/PATCH/DELETE /api/users`, `GET /api/users/roles` | Admin Tenant (`USER_MANAGE`) |
| Integrações | `/api/integrations/*` | Dev/Admin Global |

**Navegação por perfil:** matriz fixa em `app/services/permission_service.py` (sem tabelas `role_permissions`). Ver `_bmad-output/planning-artifacts/access-control-matrix.md`.

**Migrações recentes (maio/2026):** `must_change_password` (`20260518_01`); drop `pages`/`role_permissions` (`20260518_04`).

Contratos detalhados: `docs/api-contracts.md` (§7–11, §13). Segurança: `SECURITY.md` na raiz do repositório.
