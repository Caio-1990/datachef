# Project Context - DataChef

## 1. Project Overview

DataChef is a SaaS control tower platform for restaurant operations, focused on unifying data from multiple order channels into a single analytical experience.

The current delivery is a **Phase 1 pilot** for a partner restaurant, with a strong focus on:
- operational and financial indicators,
- near real-time consolidated dashboards,
- multi-integration ingestion,
- tenant-ready architecture for future SaaS commercialization.

This phase does **not** include operational transactional screens (e.g., production queue action screen).

## 2. Business Context

Restaurants often operate on multiple platforms (marketplaces, POS and first-party channels). Data is fragmented, reporting is manual, and management decisions lose speed and precision.

DataChef solves this by centralizing order and sales data, exposing actionable metrics by period, source and operational status.

## 3. Current Pilot Scope (Phase 1)

### In Scope
- Dashboard with a general view and domain tabs.
- Indicator-focused product (analytics-first).
- Integrations for the partner's current ecosystem:
  - iFood
  - Goomer
  - Food Delivery
  - Accon
  - Saipos (POS — vendas e itens via API `data.saipos.io`; scheduler diário ~05:30 BRT / 08:30 UTC; credencial JWT na tela Integrações)
- Integration health monitoring.
- Tenant user/role management.
- Integration credentials managed by Dev/Admin Global (Fase 1); self-service by Tenant Admin planned post-pilot.

### Out of Scope
- Transactional order operations in UI (status editing workflow screen).
- CRM/fidelity.
- Inventory.
- Full finance suite (A/P, A/R, cash flow).
- Native mobile app.
- Fiscal module.

## 4. Product Structure (Frontend)

Main navigation for Phase 1 (visibility per profile — see **§5.1**):
- Dashboard (`/dashboard`)
- Pedidos (`/pedidos`)
- Analise de Vendas (`/analise-vendas`)
- Cancelamentos (`/cancelamentos`)
- Performance (`/performance`)
- Logistica (`/logistica` — delivery KPIs, courier ranking, in-progress list; read-only UI; PRD RF-09, `docs/api-contracts.md` §6)
- Integracoes (`/integracoes` — Dev/Admin Global only)
- Configuracoes (`/configuracoes` — usuarios; aba Tenants somente Dev Global)

**Auth UX (maio/2026):**
- Login em layout 2 colunas (branding + formulario), identidade laranja `#FF6B35`, fonte Inter.
- Troca de senha obrigatoria em `/trocar-senha` quando `must_change_password=true`.
- Menu e rotas filtrados via `GET /api/permissions/me` + `RouteGuard`.

UI baseline from approved mock; login and settings evolved without breaking core product direction.

## 5. User Roles

- **Dev/Admin Global:** platform administration, tenant provisioning (`POST /api/tenants`), integration credentials (Integrações UI + API), acesso total a rotas do painel.
- **Admin Tenant:** team users in **Configurações** (Diretoria, Gerência, Operacional); no integration credentials in Phase 1; no Integrações.
- **Diretoria:** same **page/routes** scope as Gerência (executive visibility); no Configurações/Integrações.
- **Gerencia:** dashboard, pedidos, entregas, todas as analises; no Configurações/Integrações.
- **Operacional:** **somente** Pedidos + Performance (analises); sem dashboard, logistica, configuracoes ou integracoes.

### 5.1 Page access (fixed matrix)

Authoritative matrix: `_bmad-output/planning-artifacts/access-control-matrix.md`.  
Implementation: `backend/app/services/permission_service.py`, exposed at `GET /api/permissions/me`.  
**Not** tenant-configurable in Phase 1 (removed `pages` / `role_permissions` tables).

## 6. Technical Direction

### Stack
- Backend/API: Python + FastAPI
- Database: PostgreSQL
- Analytics processing: Pandas / DuckDB
- Frontend: React + Vite + Tailwind + shadcn/ui
- Charts: Recharts or ApexCharts
- Scheduler: APScheduler
- Infra: Docker Swarm + Portainer + Traefik
- Auth: JWT + RBAC (endpoint) + fixed route matrix (UI)

### Data Flow
1. Polling/webhook collection from each integration.
2. Canonical normalization layer.
3. PostgreSQL persistence.
4. REST endpoints for analytics consumption.
5. Dashboard updates in near real-time cadence.

## 7. Multi-Tenant Strategy

The system must be tenant-ready from day one:
- strict tenant data isolation,
- tenant-scoped user and permission management,
- tenant-scoped integration credentials and activation.

Global admin provisions tenant + initial Admin via Configurações → Tenants; tenant admin manages internal users only. Integration credentials and connector activation are operated by Dev/Admin Global in Phase 1 (self-service by Tenant Admin is post-pilot).

## 8. Integrations Platform Requirement

Even though Phase 1 starts with partner-specific providers, the product must support future providers through a connector architecture.

Core expectations:
- connector catalog,
- activation/deactivation per tenant (by Dev/Admin Global in Phase 1),
- credential setup by Dev/Admin Global (`Permission.SYSTEM_ADMIN` on `/api/integrations/*`),
- "test connection" workflow,
- encrypted secrets at rest,
- masked secrets in UI,
- integration status tracking (active, pending, auth error, rate limit error, disconnected),
- last sync and last error visibility,
- audit logging for credentials/configuration changes.

## 9. Canonical Data Model Baseline

Order entity must include at minimum:
- internal id,
- tenant id,
- external id,
- source,
- canonical status,
- gross value,
- commission value,
- net value,
- platform/store discount split,
- items payload,
- timestamps.

Status/event history and sync event logs are required for traceability.

## 10. KPI Priorities for Phase 1

Primary KPI groups:
- Revenue and net performance,
- Commission impact,
- Order volume and status distribution,
- Cancellation behavior and impact,
- Sales analysis (channel mix, ticket, top items, ABC when data supports),
- Operational performance view (aggregated, non-transactional).

## 10.1 iFood Portal — Phase 0 approved (2026-08-01)

Spreadsheet import from iFood Partner Portal is **approved for implementation planning**. Artifacts: `_bmad-output/planning-artifacts/*-ifood-portal.md`, `spreadsheet-data-dictionary-ifood-portal.md`, `deprecation-inventory-ifood-goomer-api.md`.

**Source architecture:** Saipos = canonical orders for iFood/Goomer; Accon = own-site; Food Delivery = own deliveries; iFood Portal = complementary XLSX analytics (no `orders` writes in MVP). Direct iFood/Goomer APIs **removed** (Story D.1, 2026-08-02).

**Data:** `tenant_id` = network; `stores` = units (Story 1.1 implemented 2026-08-02: table `stores`, unique `(tenant_id, slug)`, timezone default `America/Sao_Paulo`). `store_external_identifiers` = Story 1.2 (pending). Order IDs (`ifood_order_uuid`, `ifood_order_short_id`) live on portal orders. Financial lines: technical id `(import_id, source_row_number)`; business fingerprint signals repeats without auto-drop. API: `/api/ifood-portal`. Future libs: openpyxl, pandas, python-multipart. Samples: `local-samples/` (gitignored).

## 11. Constraints and Dependencies

- External API credentials and final docs may arrive progressively.
- iFood is expected to be the most complex integration and likely the baseline reference for reconciliation modeling.
- Semantic status differences across providers must be handled through mapping tables.
- **Foody Delivery API:** limite de **100 req/min**; `load_historical_data.py` usa **paginacao** quando vem **500** pedidos (cursor pelo `date` do ultimo + 1s), **0,5 s entre paginas**, **1 s entre meses**, **60 s + retry** em **429**.
- **Dados reais vs seed:** pedidos demo foram removidos por canal exceto `food_delivery` em `orders` antes de maio/2026 (SP); entregas Foody ativas em `deliveries`. Carga historica Food Delivery: CLI acima com janela mensal.

## 12. Timeline Context

Pilot target window: 20 days.

Execution should prioritize:
1. platform foundations (auth, JWT refresh, fixed UI permissions, tenant provisioning, Configurações, troca de senha obrigatoria),
2. iFood connector and canonical ingestion,
3. dashboard shell + KPI views,
4. remaining connectors (incl. Saipos),
5. integration management UI (global admin only),
6. security hardening (headers, lockout, dependency scan) and deploy.

Reporting timezone for analytics date filters: `America/Sao_Paulo` (BRT).

