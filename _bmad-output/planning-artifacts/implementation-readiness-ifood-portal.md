---
createdDate: "2026-08-01"
updatedDate: "2026-08-04"
module: "ifood-portal"
phase: "fase-0-aprovada"
status: phase-0-approved
phase0ApprovedDate: "2026-08-01"
---

# Prontidão para implementação — iFood Portal

## 1. Status da Fase 0

**Aprovada em 2026-08-01**, com correções conceituais registradas (IDs de loja vs pedido; fingerprint vs identidade de linha).

| # | Item | Status |
|---|------|--------|
| 1 | PRD / regras / arquitetura / modelo / APIs / matriz / épicos | Aprovado |
| 2 | Amostras analisadas + dicionário layouts v1 | Aprovado |
| 3 | `store_external_identifiers` = só IDs de **unidade** | Aprovado (pendência dual-ID **encerrada**) |
| 4 | Pedidos: `ifood_order_uuid` + `ifood_order_short_id` no domínio de pedidos | Aprovado |
| 5 | Fingerprint financeiro não elimina linha automaticamente | Aprovado |
| 6 | `/api/ifood-portal`; libs futuras; job in-process | Aprovado |
| 7 | `local-samples/` no `.gitignore` | Validado |
| 8 | Story D.1 (remoção APIs) | **Implementada** (2026-08-02) |
| 9 | Épico 1 — modelo de lojas | **Concluído** (1.1 + 1.2 + 1.3, 2026-08-02) |
| 10 | Épico 2 — fundação UI/API Portal | **Concluído** (2.1–2.3; 2.4 movida → Story 3.1) |
| 11 | Épico 3 — importações | **Concluído** — 3.1–**3.7** (retenção/cleanup); agendamento diário futuro |
| 12 | Épico 4 — pedidos / operação / visão geral | **4.1 + 4.2 + 4.3 feitos** (2026-08-06); escopo Visão Geral + operação cobertos; épico não fecha Entregas/Promoções (7–8) |
| 13 | Épico 5 — financeiro | **Em andamento** — **5.1** parser + **5.2** KPIs feitos; demais stories (se houver) pendentes |
| 14 | Épico 6 — cancelamentos | **Em andamento** — **6.1** + **6.2** feitos; épico aberto para follow-ups |
| 15 | Épico 7 — entregas | **7.1 feito** (2026-08-06); merge Foody fora do escopo |
| 16 | Épico 8 — promoções | **8.1 feito** (2026-08-08); sem ROI causal / gestão de campanhas |
| 17 | Épico 9 — endurecimento | **9.1 homologation readiness** feito (`READY_WITH_KNOWN_LIMITATIONS`); object storage/Redis/worker pendentes |


## 2. Riscos atualizados

| ID | Risco | Mitigação |
|----|-------|-----------|
| R1 | Layout Portal muda | layout_version + failed |
| R2 | Confusão API vs Portal vs Saipos | namespaces; D.1 futura |
| R3 | Job in-process órfão | reaper; Épico 9 |
| R4 | Store não mapeada | `awaiting_store_mapping` |
| R5 | Short ID de pedido colide | chave natural usa UUID; cancelamentos usam short+ordered_at+store |
| R6 | Upload malicioso | size + openpyxl |
| R7 | Fingerprints financeiros iguais | esperado; preservar linhas; dedupe cross-file só com regra auditável |
| R8 | Rotas cancelamentos duplicadas | labels Portal |
| R9 | Schedulers API ainda no lifespan | Story D.1 |
| R10 | PII/CNPJ | mascarar; não logar |
| R11 | Amostras no Git | `local-samples/` ignorado |
| R12 | Soma `valor` ≠ depósito | não afirmar líquido depositado |

### Bloqueios para Épico 1

**Nenhum bloqueio conceitual restante** após esta correção.  
Ainda fora do Épico 1: execução da D.1; install de libs; migrations (só quando iniciar implementação).

## 3. Critérios Fase 0

- [x] Amostras analisadas sem copiar para `_bmad-output`
- [x] Dicionário criado/atualizado
- [x] Inventário remoção iFood/Goomer (não executado)
- [x] Matching cancelamentos documentado
- [x] Correção store IDs vs order IDs
- [x] Correção fingerprint vs identidade de linha
- [x] `local-samples/` no `.gitignore` validado
- [x] Fase 0 marcada como aprovada
- [x] Remoção D.1 executada (runtime); limpeza DB connectors = ops separada
- [x] Story 1.1 (`stores`) implementada
- [ ] Stories 1.2 / 1.3 pendentes
- [ ] Épico 1 **não** concluído (correto)

## 4. `.gitignore` × `local-samples/`

Entrada na raiz:

```gitignore
# Local files containing real operational and financial data
local-samples/
```

Validação: arquivos existem localmente; `git check-ignore` aplica; não tracked; não staged; não aparecem como candidatos a commit.
