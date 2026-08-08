---
createdDate: "2026-08-01"
module: "ifood-portal"
status: phase-0-approved
extends: "access-control-matrix.md"
---

# Matriz de permissões — Módulo iFood Portal

**Fase 0 aprovada.** Complementa `access-control-matrix.md` (Fase 1).

## 1. Rotas de UI propostas

| Rota | Descrição |
|------|-----------|
| `/ifood` | Redirect para visão geral ou primeira subrota permitida |
| `/ifood/visao-geral` | Visão Geral |
| `/ifood/financeiro` | Financeiro |
| `/ifood/operacao` | Operação |
| `/ifood/cancelamentos` | Cancelamentos (módulo iFood — distinto de `/cancelamentos` global) |
| `/ifood/entregas` | Entregas |
| `/ifood/promocoes` | Promoções |
| `/ifood/importacoes` | Importações |
| `/ifood/lojas` | Cadastro/mapeamento de stores (opcional submenu Configurações vs iFood) |

## 2. Acesso por perfil (proposta MVP)

| Rota / capacidade | Dev Global | Admin Tenant | Diretoria | Gerência | Operacional |
|-------------------|------------|--------------|-----------|----------|-------------|
| Visão Geral | Sim | Sim | Sim | Sim | Não |
| Financeiro | Sim | Sim | Sim | Sim | Não |
| Operação | Sim | Sim | Sim | Sim | Não |
| Cancelamentos (módulo) | Sim | Sim | Sim | Sim | Não |
| Entregas | Sim | Sim | Sim | Sim | Não |
| Promoções | Sim | Sim | Sim | Sim | Não |
| Importações (leitura histórico) | Sim | Sim | Sim | Sim | Não |
| **Upload / reprocessar** | Sim | Sim | **Não** | **Não** | Não |
| CRUD Stores / mapeamentos | Sim | Sim | Não | Não | Não |

**Racional:** alinhado a Integrações (mutação restrita) e a analises executivas (leitura ampla). Operacional permanece fora do módulo no MVP.

## 3. Menu

- Item de topo **iFood** com **abas horizontais** internas (não sete itens no sidebar).
- Visível se o usuário tiver `/ifood` ou qualquer `/ifood/*` em `allowed_routes`.
- Implementado (Épico 2): `AppSidebar` + `IfoodTabNav` + `permission_service` / `fallbackPermissions`.
- Operacional: **fora** do módulo.

## 4. API

| Endpoint group | Dev Global | Admin Tenant | Diretoria / Gerência | Operacional |
|----------------|------------|--------------|----------------------|-------------|
| GET `/api/ifood-portal/modules` + `/health` (`ifood_portal:read`) | Sim | Sim | Sim | Não |
| GET `/api/ifood-portal/financial/*` (`ifood_portal:financial`) | Sim | Sim | Sim | Não |
| GET `/api/ifood-portal/cancellations/*` (`ifood_portal:cancellations`) | Sim | Sim | Sim | Não |
| GET `/api/ifood-portal/operations/*` (`ifood_portal:operations`) | Sim | Sim | Sim | Não |
| GET `/api/ifood-portal/overview/*` (`ifood_portal:overview`) | Sim | Sim | Sim | Não |
| GET `/api/ifood-portal/deliveries/*` (`ifood_portal:deliveries`) | Sim | Sim | Sim | Não |
| GET `/api/ifood-portal/promotions/*` (`ifood_portal:promotions`) | Sim | Sim | Sim | Não |
| GET imports | Sim | Sim | Sim | Não |
| POST imports / upload (`ifood_portal:import`) | Sim | Sim | Não | Não |
| Stores write (`store:write` / `store:manage_external_identifiers`) | Sim | Sim | Não | Não |
| Stores read (`store:read` — `/api/stores`) | Sim | Sim | Sim (filtros) | Não |

**Implementado:** Épico 1 (stores API) + Épico 2 (shell UI + fundação `/api/ifood-portal`) + analytics 4.2–7.1 + **8.1 Promoções**. Upload conforme permissão `ifood_portal:import`.

## 5. Pendência de produto

Confirmar se **Gerência** deve poder importar (hoje: não). Se sim, ajustar linha Upload antes da implementação.
