# iFood Portal — Homologation Readiness (Story 9.1 + H1)

**Data:** 2026-08-08  
**Base commit (Story 9.1):** `0445511`  
**Correção H1:** commit `fix: support real ifood cancellation types` (ver `git log -1`)  
**Classificação:** `READY_FOR_HOMOLOGATION`

## Critérios

| Critério | Status |
|----------|--------|
| Migrations sobem (fresh + incremental) até `20260802_13` | OK |
| Suíte backend completa (pós-H1) | **235 passed, 5 skipped** (0 failed; skips ambientais PG/extras) |
| TypeScript / build frontend | OK (KPI unknown opcional na UI) |
| Três tipos de importação (sintético) | OK |
| Analytics carregam + consistência cruzada | OK (E2E + amostra real pós-H1) |
| Tenant isolation / RBAC | OK |
| Sem vazamento de PII conhecido | OK |
| Sem BLOCKER aberto | OK |
| HIGH que impede homologação | **Nenhum** (H1 CLOSED) |

**Distinção:**
- **Development complete:** sim (MVP Portal 4–8 + imports)
- **Homologation ready (controlada):** **sim** — `READY_FOR_HOMOLOGATION`
- **Production ready:** **não** (sem Redis/worker/object storage; volume local obrigatório)

---

## Baseline desta correção (H1)

| Item | Valor |
|------|-------|
| Git inicial | HEAD `0445511`; working tree só `frontend/Dockerfile` (não tocado) |
| Backend | 235 passed / 5 skipped / 0 failed |
| Amostras | `local-samples/ifood/` ignoradas (`git check-ignore`) |

---

## Migrations

- Cadeia linear `20260802_01` … `20260802_13`; **head único** `20260802_13`.
- **Sem migration** na correção H1 (`cancellation_type` já é string; `unknown` cabe no contrato).

---

## Amostras reais (`local-samples/ifood/`, ignoradas no Git)

| Arquivo | Antes (9.1) | Depois (H1) |
|---------|-------------|-------------|
| cancelamento.xlsx | valid=36 rej=48; exact=36 | **valid=84 rej=0; exact=84** |

### Diagnóstico sanitizado — coluna `Status do pedido`

| Valor normalizado (domínio) | Quantidade | Aceito antes | Interpretação |
|-----------------------------|----------:|--------------|---------------|
| CANCELAMENTO PARCIAL | 36 | sim → partial | parcial |
| CANCELADO | 48 | **não** → `CANCELLATION_TYPE_INVALID` | **total** |

Causa raiz: o export real usa `CANCELADO` / `CANCELAMENTO PARCIAL`, enquanto o parser só aceitava aliases `TOTAL` / `PARCIAL` / `cancelamento total` / etc.

### Agregados pós-correção (sem PII)

- total_rows=84; valid_rows=84; rejected_rows=0; duplicate_rows=0
- total=48; partial=36; unknown=0
- exact=84; time_window=0; unresolved=0
- Analytics summary alinhado à Visão Geral nos campos compartilhados (ocorrências, afetados, valor, taxa, unresolved, contestáveis) no período jul/2026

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
| H1 | 48/84 cancelamentos rejeitados (`CANCELLATION_TYPE_INVALID`) | Analytics incompletos | **CLOSED** — alias `CANCELADO`→total; unknown persiste+warning |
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
| K1 | `KNOWN_LIMITATION_BACKGROUND_TASK_DURABILITY` (BackgroundTasks sem durabilidade distribuída) |
| K2 | Workbook load não-streaming (memória ↑ em ~26k linhas) |
| K3 | Storage local; object storage/Redis/Celery fora do MVP |
| K4 | Sem ROI causal / campanhas / exportações |

---

## Regra de normalização (H1)

**Antiga:** apenas `total`/`tot`/`cancelamento total` e `parcial`/`partial`/`cancelamento parcial`; demais → rejeição `CANCELLATION_TYPE_INVALID`.

**Nova:**
- trim + lower + remoção de acentos + colapso de espaços (só para comparação);
- total: `total`, `tot`, `cancelamento total`, **`cancelado`**;
- partial: `parcial`, `partial`, `cancelamento parcial`;
- demais valores não vazios → `cancellation_type=unknown` + warning (persiste; não rejeita);
- matching **não** alterado (exact / ±5min / unresolved).

---

## Correções nesta story / H1

1. Loader openpyxl compatível com exports Portal (9.1).
2. Health `imports_enabled` + modules `data_available` (9.1).
3. **H1:** aliases reais de status de cancelamento + unknown controlado.
4. Testes sintéticos para aliases reais / caixa / espaços / unknown.
5. Artefato BMAD + dicionário / data-model atualizados.

## Classificação final

**`READY_FOR_HOMOLOGATION`**

Justificativa: 0 BLOCKER, 0 HIGH impeditivo, H1 fechado com amostra 84/84 válida e matching exact, migrations OK, suíte verde. **Não** é `PRODUCTION_READY` — limitações K1–K3 permanecem (BackgroundTasks, storage local, ausência de Redis/worker/object storage).
