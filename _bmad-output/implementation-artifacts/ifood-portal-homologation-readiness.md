# iFood Portal — Homologation Readiness (Story 9.1)

**Data:** 2026-08-08  
**Base commit:** `8987bec` (Story 8.1)  
**Classificação:** `READY_WITH_KNOWN_LIMITATIONS`

## Critérios

| Critério | Status |
|----------|--------|
| Migrations sobem (fresh + incremental) até `20260802_13` | OK |
| Suíte backend completa | **238 passed, 1 skipped** |
| TypeScript / build frontend | OK |
| Três tipos de importação (sintético) | OK |
| Analytics carregam + consistência cruzada | OK (E2E sintético) |
| Tenant isolation / RBAC | OK |
| Sem vazamento de PII conhecido | OK |
| Sem BLOCKER aberto | OK |
| HIGH que impede homologação plena | Ver H1 (cancelamentos parciais na amostra) |

**Distinção:**
- **Development complete:** sim (MVP Portal 4–8 + imports)
- **Homologation ready (controlada):** sim, com limitações abaixo
- **Production ready:** não (sem Redis/worker/object storage; volume local obrigatório)

---

## Baseline

| Item | Valor |
|------|-------|
| Git inicial | `8987bec` + só `frontend/Dockerfile` sujo |
| Backend pré | 229 passed / 1 skipped |
| Backend pós | 238 passed / 1 skipped |
| Frontend lint | 3 errors + 11 warnings **pré-existentes** em `ui/*` / `tailwind.config.ts` (não introduzidos pelo Portal) |
| tsc / build | OK |

---

## Migrations

- Cadeia linear `20260802_01` … `20260802_13`; **head único** `20260802_13`.
- **Cenário A (fresh PG):** `alembic upgrade head` OK; `alembic current` = head.
- **Cenário B (incremental):** upgrade até `20260524_03` depois até head OK.
- Downgrades: funções `downgrade()` presentes em todas as 13; downgrade destrutivo em massa **não** executado.
- Índices analytics: `tenant_ordered_store` (orders/canc), `tenant_competence_store` (fin).

---

## Schema audit (domínio)

Tabelas: `stores`, `store_external_identifiers`, `ifood_portal_imports`, `ifood_portal_import_errors`, `ifood_portal_import_stores`, `ifood_portal_orders`, `ifood_portal_financial_entries`, `ifood_portal_cancellations`.

Todas com `tenant_id`, PK, FKs e índices compostos relevantes. Sem alteração de schema nesta story.

---

## E2E sintético

- Orders → Financial → Cancellations via orchestrator → analytics Overview/Ops/Fin/Canc/Deliveries/Promotions consistentes.
- Mapping wait/resume: já coberto (3.5).
- `completed_with_errors` via orchestrator: coberto.
- Failed layout + lock release: já coberto.

---

## Amostras reais (`local-samples/ifood/`, ignoradas no Git)

`git check-ignore` confirma ignore. Nenhum XLSX adicionado ao repositório.

| Arquivo | Scan rows | Stores | Período | Import | Persistido |
|---------|-----------|--------|---------|--------|------------|
| pedidos.xlsx | 5043 | 1 | 2026-07 | completed 5043/5043 (~23s) | 5043 |
| consiliacao.xlsx | 26531 | 1 | 2026-07 | completed 26531/26531 (~51s) | 26531 (dup informativo 20) |
| cancelamento.xlsx | 84 | 1 | 2026-07 | completed_with_errors valid=36 rej=48 (~0.4s) | 36 exact |

### Pedidos (agregado)
- Layout OK; promoção observada em ~4964 pedidos; sem rejeições.

### Financeiro (agregado)
- Link: linked=26518, no_order_reference=13.
- Categorias presentes incluem inflow, fees, store_promotion, ifood_subsidy, etc.
- `unclassified` = 0 nesta amostra.
- Líquido agregado registrado apenas como métrica de sanidade (sem linhas).

### Cancelamentos (agregado)
- Match exact=36 (100% dos válidos).
- **48 rejeitados:** `CANCELLATION_TYPE_INVALID` (tipos fora de TOTAL/PARCIAL).
- Divergência vs histórico “84/84 exact”: não corrigido silenciosamente — ver issue H1.

---

## Consistência cruzada

- Sintético: Overview ≡ Ops/Fin/Canc; Ops ≡ Promoções; Deliveries com sinal.
- Real: pedidos×financeiro linkagem ~99.95%; pedidos×cancelamentos limitada pelo H1.

---

## RBAC

| Permissão | Dev/Admin/Dir/Ger | Operacional |
|-----------|-------------------|-------------|
| overview/operations/financial/cancellations/deliveries/promotions/read | Sim | Não |
| import | Dev + Admin Tenant | Não |
| system admin maintenance | Dev | Não |

Cross-tenant: 404 (testes existentes).

---

## Frontend / APIs

- Rotas Portal funcionais; UI **não** chama `process-*` (legado admin documentado).
- Sem endpoints órfãos novos nesta story.
- Lint erros: só libs `ui/*` pré-existentes.

---

## BackgroundTasks

`KNOWN_LIMITATION_BACKGROUND_TASK_DURABILITY` — in-process; restart pode perder job; lock libera em sucesso/erro; stale lock configurável.

## Storage

- `IFOOD_PORTAL_UPLOAD_ROOT` (default `var/ifood_portal_uploads`).
- **Produção:** volume persistente obrigatório.
- Docker **não** alterado nesta story.

## Production Configuration Checklist

| Variável | Obrigatória | Default | Prod recomendado | Segredo |
|----------|-------------|---------|------------------|---------|
| `IFOOD_PORTAL_UPLOAD_ROOT` | sim (prod) | `var/ifood_portal_uploads` | path em volume persistente | não |
| `IFOOD_PORTAL_MAX_UPLOAD_BYTES` | não | 50MB | ≥ tamanho max esperado | não |
| `IFOOD_PORTAL_RETENTION_COMPLETED_DAYS` | não | 30 | política do tenant | não |
| `IFOOD_PORTAL_RETENTION_COMPLETED_WITH_ERRORS_DAYS` | não | 30 | idem | não |
| `IFOOD_PORTAL_RETENTION_FAILED_DAYS` | não | 30 | idem | não |
| `IFOOD_PORTAL_RETENTION_CANCELLED_DAYS` | não | 7 | idem | não |
| `IFOOD_PORTAL_ORPHAN_FILE_RETENTION_HOURS` | não | 24 | 24–72 | não |
| `IFOOD_PORTAL_STALE_LOCK_MINUTES` | não | 60 | 60–120 | não |
| `DATABASE_URL` / `JWT_SECRET_KEY` | sim | — | gerenciados fora deste doc | sim |

## Health

- `/api/health` — liveness genérico.
- `/api/ifood-portal/health` — `imports_enabled=true` (corrigido); nota de limitação BackgroundTasks.
- `/modules` — `data_available` derivado de fatos (fin/ops/canc/imports corrigidos).

## Logging / PII

- Sem log de células/PII nos parsers.
- Orchestrator: ids/run_id/tenant_id apenas.
- Erros: `raw_value_preview` sanitizado no DB.

## Segurança

- Upload XLSX, size, ZIP, path traversal, tenant isolation: cobertos por testes existentes.
- Correção HIGH: loader openpyxl compatível com exports reais.

## Dependências

- `openpyxl` + `python-multipart` sincronizados em requirements/pyproject.
- Sem Redis/Celery.

## Performance básica (amostra real local)

- Pedidos ~23s; Financeiro ~51s; Cancelamentos <1s.
- Sem OOM observado no ambiente de validação.
- Loader não-streaming: maior uso de memória (limitação conhecida K2).

---

## Issues

### BLOCKER
_Nenhum aberto._

| ID | Antes | Resolução |
|----|-------|-----------|
| B1 | Exports reais falhavam com `REQUIRED_COLUMNS_MISSING` (`openpyxl read_only`) | **Resolvido** — `workbook_loader.py` |

### HIGH

| ID | Descrição | Impacto | Resolvido? |
|----|-----------|---------|------------|
| H1 | 48/84 cancelamentos rejeitados (`CANCELLATION_TYPE_INVALID`) | Analytics de cancelamentos incompletos na amostra | **Não** — investigar tipos reais; não alterar classificação às cegas |
| H2 | `imports_enabled=false` / `data_available` fixo false | Readiness/UX enganosos | **Sim** |

### MEDIUM

| ID | Descrição | Resolvido? |
|----|-----------|------------|
| M1 | Endpoints `process-*` legados ainda existem | Não (compat) — UI não usa |
| M2 | Lint pré-existente em `components/ui/*` | Não (fora de escopo) |

### LOW

| ID | Descrição |
|----|-----------|
| L1 | Warning openpyxl “no default style” nas amostras |
| L2 | 1 warning `UNKNOWN_COLUMNS` em cancelamentos |

### KNOWN_LIMITATIONS

| ID | Descrição |
|----|-----------|
| K1 | `KNOWN_LIMITATION_BACKGROUND_TASK_DURABILITY` |
| K2 | Workbook load não-streaming (memória ↑ em ~26k linhas) |
| K3 | Storage local; object storage/Redis/Celery fora do MVP |
| K4 | Sem ROI causal / campanhas / exportações |

---

## Correções nesta story

1. Loader openpyxl compatível com exports Portal.
2. Health `imports_enabled=true` + nota.
3. Modules `data_available` para financeiro/operação/cancelamentos/importações.
4. Testes migration PG, E2E homologação, scan amostras.
5. Script local de validação agregada (sem PII).
6. Artefato BMAD + atualização épico/readiness.

## Classificação final

**`READY_WITH_KNOWN_LIMITATIONS`**

Justificativa: módulo válido para homologação controlada (migrations, imports, analytics, RBAC, isolamento). Limitações explícitas (BackgroundTasks, storage local, H1 cancelamentos, memória do parser) impedem selo de production-ready e reduzem a classificação de “READY_FOR_HOMOLOGATION” plena para esta variante com limitações conhecidas.
