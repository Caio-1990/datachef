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
- `app/integrations`: provider integrations (iFood, Goomer, etc.)
- `app/workers`: scheduled jobs and async workers
- `app/db`: database session/migrations bootstrap
- `tests`: automated tests

## Next implementation steps
1. Add app settings module (`app/core/settings.py`) and load `.env`.
2. Implement auth + RBAC foundation.
3. Implement canonical order model and repository layer.
4. Create first analytics endpoint contracts for dashboard.
