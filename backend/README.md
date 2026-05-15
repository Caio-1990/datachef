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

Credencial por tenant: conector `saipos`, tipo `api_key`, label **Saipos JWT**. Sincronização manual: `POST /api/integrations/saipos/sync` (202).
1. Add app settings module (`app/core/settings.py`) and load `.env`.
2. Implement auth + RBAC foundation.
3. Implement canonical order model and repository layer.
4. Create first analytics endpoint contracts for dashboard.
