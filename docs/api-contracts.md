# DataChef API Contracts - EPIC 3

Objetivo: definir o contrato dos endpoints consumidos pelo frontend no EPIC 3 antes da implementacao.

## Convencoes gerais

- Base URL: `/api`
- Formato: JSON
- Timezone: UTC (`ISO-8601`)
- Autenticacao: `Authorization: Bearer <access_token>`
- Tenant: inferido do token do usuario autenticado
- Valores monetarios: `number` com 2 casas decimais
- Percentuais: `number` de `0` a `100`

---

## 1) GET `/api/dashboard/overview`

Retorna os KPIs principais da visao geral.

### Query params

- `start_date` (`string`, opcional, formato `YYYY-MM-DD`)
- `end_date` (`string`, opcional, formato `YYYY-MM-DD`)
- `source` (`string`, opcional) - um de: `ifood`, `goomer`, `food_delivery`, `acco` (canal **Accon**; slug técnico `acco`), `saipos` (vendas presenciais ingeridas só pelo POS; pedidos de marketplace costumam aparecer como `ifood` / `accon` / `goomer` quando deduplicados)
- `status` (`string`, opcional) - um de: `pending`, `confirmed`, `preparing`, `dispatched`, `delivered`, `cancelled`

### Response JSON (tipado)

```json
{
  "period": {
    "start_date": "string(date)",
    "end_date": "string(date)"
  },
  "filters": {
    "source": "string|null",
    "status": "string|null"
  },
  "kpis": {
    "gross_revenue": "number",
    "net_revenue": "number",
    "commission_total": "number",
    "avg_ticket": "number",
    "orders_count": "integer",
    "cancellation_rate": "number"
  },
  "updated_at": "string(datetime)"
}
```

### Exemplo de resposta

```json
{
  "period": {
    "start_date": "2026-04-01",
    "end_date": "2026-04-30"
  },
  "filters": {
    "source": null,
    "status": null
  },
  "kpis": {
    "gross_revenue": 68742.35,
    "net_revenue": 54118.92,
    "commission_total": 9542.11,
    "avg_ticket": 57.88,
    "orders_count": 1188,
    "cancellation_rate": 8.16
  },
  "updated_at": "2026-04-29T19:30:12Z"
}
```

---

## 2) GET `/api/orders/summary`

Retorna resumo de volume por status e serie temporal de pedidos.

### Query params

- `start_date` (`string`, opcional, `YYYY-MM-DD`)
- `end_date` (`string`, opcional, `YYYY-MM-DD`)
- `source` (`string`, opcional)
- `group_by` (`string`, opcional) - `day` (default) ou `hour`

### Response JSON (tipado)

```json
{
  "period": {
    "start_date": "string(date)",
    "end_date": "string(date)"
  },
  "group_by": "string",
  "filters": {
    "source": "string|null"
  },
  "totals": {
    "orders_count": "integer"
  },
  "status_distribution": [
    {
      "status": "string",
      "orders_count": "integer",
      "percentage": "number"
    }
  ],
  "timeseries": [
    {
      "bucket": "string(datetime)",
      "orders_count": "integer"
    }
  ]
}
```

### Exemplo de resposta

```json
{
  "period": {
    "start_date": "2026-04-23",
    "end_date": "2026-04-29"
  },
  "group_by": "day",
  "filters": {
    "source": "ifood"
  },
  "totals": {
    "orders_count": 212
  },
  "status_distribution": [
    {
      "status": "delivered",
      "orders_count": 170,
      "percentage": 80.19
    },
    {
      "status": "cancelled",
      "orders_count": 18,
      "percentage": 8.49
    },
    {
      "status": "dispatched",
      "orders_count": 24,
      "percentage": 11.32
    }
  ],
  "timeseries": [
    {
      "bucket": "2026-04-23T00:00:00Z",
      "orders_count": 28
    },
    {
      "bucket": "2026-04-24T00:00:00Z",
      "orders_count": 31
    }
  ]
}
```

---

## 3) GET `/api/analytics/sales`

Retorna metricas de vendas por canal e ranking de itens.

### Query params

- `start_date` (`string`, opcional, `YYYY-MM-DD`)
- `end_date` (`string`, opcional, `YYYY-MM-DD`)
- `source` (`string`, opcional) - quando enviado, filtra um canal especifico
- `top_n` (`integer`, opcional, default `10`, max `20`)

### Response JSON (tipado)

```json
{
  "period": {
    "start_date": "string(date)",
    "end_date": "string(date)"
  },
  "filters": {
    "source": "string|null"
  },
  "sales_by_source": [
    {
      "source": "string",
      "gross_revenue": "number",
      "net_revenue": "number",
      "commission_total": "number",
      "orders_count": "integer",
      "avg_ticket": "number"
    }
  ],
  "top_items_by_volume": [
    {
      "item_name": "string",
      "quantity": "number"
    }
  ],
  "top_items_by_revenue": [
    {
      "item_name": "string",
      "revenue": "number"
    }
  ]
}
```

### Exemplo de resposta

```json
{
  "period": {
    "start_date": "2026-04-01",
    "end_date": "2026-04-29"
  },
  "filters": {
    "source": null
  },
  "sales_by_source": [
    {
      "source": "ifood",
      "gross_revenue": 28754.3,
      "net_revenue": 21741.5,
      "commission_total": 4888.23,
      "orders_count": 501,
      "avg_ticket": 57.39
    },
    {
      "source": "acco",
      "gross_revenue": 12401.75,
      "net_revenue": 11396.89,
      "commission_total": 371.86,
      "orders_count": 168,
      "avg_ticket": 73.82
    }
  ],
  "top_items_by_volume": [
    {
      "item_name": "Combo Executivo",
      "quantity": 194
    },
    {
      "item_name": "Pizza Calabresa",
      "quantity": 163
    }
  ],
  "top_items_by_revenue": [
    {
      "item_name": "Pizza Margherita",
      "revenue": 8421.6
    },
    {
      "item_name": "Poke de Salmao",
      "revenue": 6934.2
    }
  ]
}
```

---

## 4) GET `/api/analytics/cancellations`

Retorna visao de taxa e impacto financeiro de cancelamentos.

### Query params

- `start_date` (`string`, opcional, `YYYY-MM-DD`)
- `end_date` (`string`, opcional, `YYYY-MM-DD`)
- `source` (`string`, opcional)
- `group_by` (`string`, opcional) - `day` (default) ou `week`

### Response JSON (tipado)

```json
{
  "period": {
    "start_date": "string(date)",
    "end_date": "string(date)"
  },
  "filters": {
    "source": "string|null"
  },
  "summary": {
    "cancelled_orders": "integer",
    "total_orders": "integer",
    "cancellation_rate": "number",
    "gross_lost_value": "number"
  },
  "timeseries": [
    {
      "bucket": "string(datetime)",
      "cancelled_orders": "integer",
      "total_orders": "integer",
      "cancellation_rate": "number",
      "gross_lost_value": "number"
    }
  ],
  "by_source": [
    {
      "source": "string",
      "cancelled_orders": "integer",
      "cancellation_rate": "number",
      "gross_lost_value": "number"
    }
  ]
}
```

### Exemplo de resposta

```json
{
  "period": {
    "start_date": "2026-04-01",
    "end_date": "2026-04-29"
  },
  "filters": {
    "source": null
  },
  "summary": {
    "cancelled_orders": 97,
    "total_orders": 1188,
    "cancellation_rate": 8.16,
    "gross_lost_value": 5461.4
  },
  "timeseries": [
    {
      "bucket": "2026-04-01T00:00:00Z",
      "cancelled_orders": 4,
      "total_orders": 36,
      "cancellation_rate": 11.11,
      "gross_lost_value": 237.9
    },
    {
      "bucket": "2026-04-02T00:00:00Z",
      "cancelled_orders": 2,
      "total_orders": 33,
      "cancellation_rate": 6.06,
      "gross_lost_value": 98.4
    }
  ],
  "by_source": [
    {
      "source": "ifood",
      "cancelled_orders": 43,
      "cancellation_rate": 8.58,
      "gross_lost_value": 2460.75
    },
    {
      "source": "acco",
      "cancelled_orders": 11,
      "cancellation_rate": 6.55,
      "gross_lost_value": 711.2
    }
  ]
}
```

---

## 5) GET `/api/analytics/performance`

Retorna visao operacional por status e faixas horarias.

### Query params

- `start_date` (`string`, opcional, `YYYY-MM-DD`)
- `end_date` (`string`, opcional, `YYYY-MM-DD`)
- `source` (`string`, opcional)
- `hour_from` (`integer`, opcional, `0..23`)
- `hour_to` (`integer`, opcional, `0..23`)

### Response JSON (tipado)

```json
{
  "period": {
    "start_date": "string(date)",
    "end_date": "string(date)"
  },
  "filters": {
    "source": "string|null",
    "hour_from": "integer|null",
    "hour_to": "integer|null"
  },
  "status_snapshot": [
    {
      "status": "string",
      "orders_count": "integer"
    }
  ],
  "hourly_distribution": [
    {
      "hour": "integer",
      "orders_count": "integer"
    }
  ],
  "source_mix": [
    {
      "source": "string",
      "orders_count": "integer",
      "percentage": "number"
    }
  ]
}
```

### Exemplo de resposta

```json
{
  "period": {
    "start_date": "2026-04-23",
    "end_date": "2026-04-29"
  },
  "filters": {
    "source": null,
    "hour_from": 10,
    "hour_to": 22
  },
  "status_snapshot": [
    {
      "status": "delivered",
      "orders_count": 232
    },
    {
      "status": "dispatched",
      "orders_count": 36
    },
    {
      "status": "cancelled",
      "orders_count": 23
    }
  ],
  "hourly_distribution": [
    {
      "hour": 12,
      "orders_count": 54
    },
    {
      "hour": 13,
      "orders_count": 47
    },
    {
      "hour": 19,
      "orders_count": 58
    }
  ],
  "source_mix": [
    {
      "source": "ifood",
      "orders_count": 126,
      "percentage": 41.31
    },
    {
      "source": "goomer",
      "orders_count": 71,
      "percentage": 23.28
    },
    {
      "source": "food_delivery",
      "orders_count": 64,
      "percentage": 20.98
    },
    {
      "source": "acco",
      "orders_count": 44,
      "percentage": 14.43
    }
  ]
}
```

---

## 5.1) GET `/api/analytics/table-heatmap`

Agrega pedidos **Saipos** (`source = saipos`) com `table_number` preenchido, para mapa de calor do salão. Periodo interpretado no fuso de relatorios (`America/Sao_Paulo`), como os demais endpoints de analytics. `tenant_id` vem do token (nao e query param).

### Query params

- `start_date` (`string`, opcional, `YYYY-MM-DD`)
- `end_date` (`string`, opcional, `YYYY-MM-DD`)

### Response JSON

Array de objetos:

```json
[
  {
    "table_number": "integer",
    "order_count": "integer",
    "total_revenue": "number",
    "avg_ticket": "number"
  }
]
```

Pedidos com `status = cancelled` sao excluidos. Linhas ordenadas por `order_count` descendente.

---

## 6) Logistica — endpoints `/api/logistics/*`

Contrato usado pela pagina **Logistica** (KPIs, ranking de motoboys, lista de entregas). Implementados no backend FastAPI; o OpenAPI em `/docs` reflete os mesmos parametros.

### 6.1 GET `/api/logistics/overview`

KPIs agregados (inclui entregas do dia em fuso `America/Sao_Paulo`, medias no periodo e contagem em andamento).

**Query params**

- `start_date` (`string`, opcional, `YYYY-MM-DD`)
- `end_date` (`string`, opcional, `YYYY-MM-DD`)
- `origin_source` (`string`, opcional) — filtra entregas pela origem canonica: `ifood`, `acco` (Accon), `goomer`, ou `none` (sem origem: `NULL` ou vazio). Omitir = todos os canais.

### 6.2 GET `/api/logistics/couriers`

Ranking por `courier_name` no periodo.

**Query params**

- `start_date`, `end_date` (opcionais, `YYYY-MM-DD`)
- `origin_source` (opcional) — mesmos valores que em **6.1**.

### 6.3 GET `/api/logistics/deliveries`

Lista paginada de entregas.

**Query params**

- `start_date`, `end_date` (opcionais, `YYYY-MM-DD`)
- `status` (`string`, opcional) — valor especial `in_progress`: retorna apenas entregas com `LOWER(status)` em `open`, `ready`, `dispatched`, `accepted`, `ongoing`; **neste caso o filtro por data de criacao e ignorado** (todas as em andamento do tenant). Outros valores: igualdade exata ao campo `status` no periodo informado.
- `courier_name` (`string`, opcional)
- `origin_source` (opcional) — mesmos valores que em **6.1**.
- `page` (default `1`), `page_size` (default `20`, max `200`)

---

## 7) Autenticacao — endpoints `/api/auth/*`

Contrato de autenticacao atualizado para reduzir exposicao do refresh token em producao.

### 7.1 POST `/api/auth/login`

- Request body: `email`, `password`.
- Response body:
  - Sempre retorna `access_token` e `token_type`.
  - Em `ENVIRONMENT=development`, tambem retorna `refresh_token` no body para fallback local.
- Cookie:
  - `refresh_token` e setado como `HttpOnly`.
  - **Desenvolvimento** (`localhost` / `127.0.0.1`): `secure=false`, `samesite=strict`, `path=/api/auth/refresh`.
  - **Producao**: `secure=true`, `samesite=strict`, `path=/api/auth/refresh`; opcional `REFRESH_TOKEN_COOKIE_DOMAIN` quando front e API compartilham dominio pai.
- Lockout de login: apos 5 falhas, bloqueio 5 min; apos 10 falhas, 30 min (estado em memoria do processo).

### 7.2 POST `/api/auth/refresh`

- Prioridade de leitura do refresh token:
  1. Cookie `refresh_token`.
  2. Fallback pelo body (`refresh_token`) quando cookie nao estiver disponivel (uso em dev).
- Response body: novo `access_token` e `token_type`.
- Nao retorna novo `refresh_token`.

### 7.3 POST `/api/auth/logout`

- Revoga o refresh token quando recebido.
- Sempre limpa o cookie `refresh_token` na resposta.

### 7.4 GET `/api/auth/me`

- Requer `Authorization: Bearer <access_token>`.
- **Resposta:** `{ "id", "email", "full_name", "tenant_id", "role", "must_change_password" }`.

### 7.5 POST `/api/auth/change-password`

- Requer usuario autenticado.
- **Body:** `current_password`, `new_password` (politica forte: min 8, maiuscula, minuscula, numero, caractere especial).
- **Resposta:** `AuthUserResponse` com `must_change_password: false` apos sucesso.
- **Erros:** `400` senha atual invalida ou nova senha fora da politica; `401` nao autenticado.

### 7.6 Flag `must_change_password`

- Presente em login (`TokenResponse`), refresh (`TokenResponse`) e `/api/auth/me`.
- Quando `true`, o frontend deve redirecionar para `/trocar-senha` antes do painel.
- Usuarios novos ou com senha redefinida pelo admin iniciam com `must_change_password=true` (padrao no banco).

### 7.7 Comportamento frontend em desenvolvimento

- `credentials: "include"` habilitado nas chamadas.
- Em dev, o frontend armazena `refresh_token` no `sessionStorage` como fallback local para portas diferentes (`localhost:8080` -> `localhost:8000`).
- Em producao, o fluxo esperado e cookie `HttpOnly` com HTTPS no mesmo dominio/aplicacao.

## 8) Integrações — Saipos e jobs agendados

### 8.1 POST `/api/integrations/saipos/sync`

- **Autenticação:** Bearer do usuário do tenant (mesmo padrão dos demais endpoints autenticados).
- **Resposta:** `202 Accepted` com corpo JSON `{ "message": "..." }` quando o serviço de polling está disponível.
- **Erro:** `503` se o `SaiposPollingService` não foi registrado no estado da aplicação (ex.: falha de bootstrap).
- **Efeito:** executa um ciclo de sincronização (`run_polling_cycle`) na hora — janela de vendas recentes conforme implementação do poller.

### 8.2 Scheduler (backend)

- O worker `SaiposPollingScheduler` agenda `run_polling_cycle` em **cron 08:30 UTC** (equivalente a **05:30** no fuso padrão de Brasília, UTC−3).
- Pode ser desabilitado com `SAIPOS_POLLING_ENABLED=false`.

## 9) Tenants — endpoints `/api/tenants` (Dev/Admin Global)

Requer permissao de provisionamento global (`TENANT_CREATE` / equivalente no RBAC).

### 9.1 GET `/api/tenants`

- **Resposta:** `{ "tenants": [ { "id", "name", "slug", "is_active", "created_at", "updated_at" } ] }`

### 9.2 POST `/api/tenants` (canônico)

Cria tenant e usuario **Administrador** inicial. **Use este endpoint** na UI e em novas integrações.

**Body (JSON):**

| Campo | Tipo | Obrigatorio |
|-------|------|-------------|
| `name` | string | sim |
| `slug` | string (regex `^[a-z0-9-]+$`) | sim |
| `admin_email` | email | sim |
| `admin_password` | string (min 8) | sim |
| `admin_name` | string | sim (alias aceito: `admin_full_name`) |

**Resposta:** `201` — objeto tenant (`TenantResponse`).

### 9.3 POST `/api/tenants/provision` (legado)

Alias com resposta estendida: `{ "tenant", "admin_user_id", "admin_email" }`. Mesmo comportamento de **9.2**; mantido para compatibilidade. Novos clientes devem usar **9.2**.

### 9.4 DELETE `/api/tenants/{tenant_id}`

- **Autorização:** Dev/Admin Global (`TENANT_CREATE`).
- **Resposta:** `204 No Content`.
- **Efeito:** remove o tenant, todos os usuários do tenant e dados operacionais associados (pedidos, entregas, logs de sync, etc.). Credenciais de integração vinculadas ao tenant são removidas em cascata no banco.

---

## 10) Usuarios — endpoints `/api/users` (Admin Tenant)

Requer `USER_MANAGE`. Escopo sempre do `tenant_id` do token (exceto fluxos globais de tenant).

### 10.1 GET `/api/users`

- **Resposta:** `{ "users": [ { "id", "tenant_id", "email", "full_name", "role", "is_active", "created_at", "updated_at" } ] }`

### 10.2 POST `/api/users`

**Body:** `email`, `full_name`, `password` (min 8), `role` — um de: `diretoria`, `gerencia`, `operacional`, `admin_tenant` (uso restrito; admin inicial vem do provisionamento).

### 10.3 PATCH `/api/users/{user_id}`

**Body parcial:** `full_name`, `role`, `is_active`, `password` (opcional).

### 10.4 GET `/api/users/roles`

- **Resposta:** `{ "roles": [ { "code", "name", "permissions": [...] } ] }` — perfis que o solicitante pode atribuir.

### 10.5 DELETE `/api/users/{user_id}`

- **Autorização:** Dev/Admin Global ou Admin Tenant (`USER_MANAGE`).
- **Resposta:** `204 No Content`.
- **Regras:**
  - Não é permitido excluir o próprio usuário (`403`).
  - Admin Tenant não pode excluir outro Admin Tenant (`403`).
  - Admin Tenant só exclui perfis Diretoria, Gerência ou Operacional do próprio tenant.

---

## 11) Integracoes — autorizacao

Todos os endpoints em `/api/integrations/*` (exceto comportamento documentado em **8**) exigem **Dev/Admin Global** (`SYSTEM_ADMIN` no backend). Admin Tenant **nao** configura credenciais na Fase 1.

---

## 12) RBAC demo (somente desenvolvimento)

Rotas `/api/rbac/*` (validacao de permissoes e auditoria de exemplo) sao registradas apenas quando `ENVIRONMENT=development`. Nao expor em producao.

---

## 13) Permissoes de navegacao — `GET /api/permissions/me`

Matriz **fixa** por `role_id` (nao editavel por tenant na Fase 1). Implementacao: `app/services/permission_service.py`. Documento de negocio: `_bmad-output/planning-artifacts/access-control-matrix.md`.

- **Autenticacao:** Bearer obrigatorio.
- **Resposta:**

```json
{
  "role": "gerencia",
  "role_id": 4,
  "allowed_pages": ["dashboard", "pedidos", "entregas", "analises"],
  "allowed_routes": [
    "/dashboard",
    "/pedidos",
    "/logistica",
    "/analise-vendas",
    "/cancelamentos",
    "/performance"
  ]
}
```

- **`allowed_pages`:** chaves logicas para agrupamento (ex.: submenu Analises).
- **`allowed_routes`:** paths do React Router; o frontend usa em `RouteGuard` e sidebar.
- **Operacional (`role_id=5`):** `allowed_routes` = `["/pedidos", "/performance"]` apenas.
- **Dev/Admin Global (`role_id=1`):** inclui `/integracoes`; demais perfis de tenant nao.

**Removido (maio/2026):** `GET/PUT /api/role-permissions/*` e tabelas `pages` / `role_permissions`.

---

## Status desta especificacao

- Este documento define somente contrato (referencia para frontend e integracoes).
- Secoes **1 a 5**: dashboard e analytics; **6**: logistica; **7**: autenticacao; **8**: Saipos/sync; **9**: tenants; **10**: usuarios; **11**: politica de integracoes; **13**: permissoes de navegacao (UI).
- Para detalhes de schema JSON atualizados, use o OpenAPI gerado pela API (`/docs`).
