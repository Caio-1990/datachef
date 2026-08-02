---
createdDate: "2026-08-01"
updatedDate: "2026-08-02"
module: "ifood-portal"
topic: "deprecacao-apis-ifood-goomer"
status: story-d1-implemented
storyD1CompletedDate: "2026-08-02"
decision: "Descontinuar integracoes diretas iFood Merchant API e Goomer Open Delivery; manter Saipos como fonte canonica desses canais; Accon e Food Delivery permanecem; iFood Portal e dominio analitico de planilhas."
---

# Inventário e classificação — Remoção das APIs iFood e Goomer

## Status Story D.1

**Implementada em 2026-08-02.** Runtime das APIs diretas removido. Connectors seed no banco **não** foram excluídos (limpeza administrativa separada). Nenhuma migration destrutiva. Épico 1 **não** iniciado.

## Arquitetura de fontes (vigente)

| Fonte | Papel |
|-------|-------|
| **Saipos** | Fonte canônica de pedidos iFood / Goomer / outros canais ERP |
| **Accon** | Site próprio (API Open Delivery) |
| **Food Delivery** | Entregas próprias |
| **iFood Portal** | Analítico XLSX (ainda não implementado) |

## Removido (D.1)

### iFood API
- `backend/app/integrations/ifood_client.py`
- `backend/app/integrations/ifood/mock_events.py`
- `backend/app/services/ifood_polling_service.py`
- `backend/app/services/ifood_financial_parser.py`
- `backend/app/workers/ifood_scheduler.py`
- `POST /api/integrations/ifood/sync`
- Settings `IFOOD_*` / `IfoodTenantConfig` em `settings.py`
- Testes `test_ifood_pipeline.py`, `test_ifood_financial_parser.py`
- Test-connection e wiring no lifespan

### Goomer API
- Pacote `backend/app/integrations/goomer/*`
- `backend/app/workers/goomer_scheduler.py`
- Settings `GOOMER_*`
- Test-connection Goomer; UI de credenciais Goomer

## Adaptado

- `backend/app/main.py` — lifespan só Accon, Food Delivery, Saipos
- `backend/app/services/integration_service.py` — filtra slugs `ifood`/`goomer` da listagem/health; `410 Gone` em credentials/test
- `frontend/src/pages/Integracoes.tsx` — não exibe nem configura iFood/Goomer diretos
- `load_historical_data.py` — rejeita sources ifood/goomer com mensagem D.1
- Docs operacionais (`DOCUMENTO-APRESENTACAO-CLIENTE.md`, `backend/README.md`)

## Preservado (obrigatório)

- `OrderSource.IFOOD` / `GOOMER`
- Migrations Alembic e seeds de connectors (histórico)
- Saipos channel mapper + upserts canônicos
- `canonical_mapper.map_ifood_status_to_canonical`
- Open Delivery base (Accon)
- Filtros de canal / logística `origin_source`
- Dados em banco (sem DELETE)

## Pendência administrativa (fora desta story)

Inativar/ocultar no banco registros de `connectors`/`credentials` legado `ifood`/`goomer` com auditoria — **não** executado automaticamente.

## Testes D.1

- `pytest` backend: **34 passed**
- Import FastAPI OK; rota `/integrations/ifood/sync` ausente
- Frontend `npm run build` OK
- Lint: avisos pré-existentes em UI shadcn; warning hooks em Integracoes (não bloqueante do build)
