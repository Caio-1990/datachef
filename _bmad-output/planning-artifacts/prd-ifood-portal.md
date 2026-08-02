---
validationTarget: "_bmad-output/planning-artifacts/prd-ifood-portal.md"
createdDate: "2026-08-01"
updatedDate: "2026-08-01"
phase: "fase-0-planejamento"
module: "ifood-portal"
status: phase-0-approved
phase0ApprovedDate: "2026-08-01"
---

# PRD — Módulo iFood Portal (Importação de Planilhas)

**Fase 0 aprovada** (2026-08-01).

## 1. Problema

A rede opera no iFood com relatórios do **Portal do Parceiro** (Excel) que concentram conciliação financeira, cancelamentos e visão operacional detalhada. Esses arquivos ficam fora do DataChef.

A integração **direta** com a Merchant API do iFood **não será utilizada** (aplicativo não aprovado). Pedidos iFood (e Goomer) já chegam via **Saipos**. O Portal continua necessário como fonte **analítica complementar** (financeiro/cancelamentos/promoções/tempos) que o ERP não substitui integralmente.

## 2. Objetivo

Entregar o módulo **iFood Portal** que:

1. Importa XLSX (Pedidos, Conciliação, Cancelamentos) com layouts versionados (`orders_v1`, `financial_reconciliation_v1`, `cancellations_v1`).
2. Valida por colunas (não pelo nome do arquivo).
3. Persiste em domínio próprio `ifood_portal_*`, isolado por `tenant_id` e `store_id`.
4. Exige mapeamento administrativo de lojas (`stores` + `store_external_identifiers` com IDs de **unidade** por `provider`); sem auto-criação. Pedidos guardam `ifood_order_uuid` / `ifood_order_short_id` no domínio de pedidos.
5. Expõe áreas analíticas prioritárias: Importações, Visão Geral, Financeiro, Cancelamentos, Operação básica.
6. Preserva campos de Entregas/Promoções desde a 1ª importação; UI completa dessas áreas em fase posterior.

## 3. Usuários

| Perfil | Uso |
|--------|-----|
| Dev/Admin Global | Acesso total; stores; imports |
| Admin Tenant | Imports; stores; análises |
| Diretoria / Gerência | Análises (sem upload no MVP) |
| Operacional | Fora do módulo no MVP |

## 4. Escopo

### Incluído (MVP)

- Fundação `stores` / mapeamentos externos.
- Shell `/ifood/*` + APIs `/api/ifood-portal/*`.
- Pipeline de importação (upload → validação → job → fatos → erros).
- Três tipos de planilha conforme dicionário.
- Status `awaiting_store_mapping` quando loja externa não mapeada.
- Prioridade de produto: Importações → Visão Geral → Financeiro → Cancelamentos → Operação básica.

### Fora de escopo (MVP)

- Gravar em `orders`.
- Integração transacional iFood API / Goomer API (descontinuadas — ver inventário).
- UI completa de Entregas/Promoções (dados preservados).
- Object storage / Redis (Épico 9).
- Auto-criação de stores.

## 5. Arquitetura de fontes (aprovada)

| Fonte | Papel |
|-------|-------|
| Saipos | Pedidos canônicos (incl. origens iFood e Goomer/Abrão) |
| Accon | Site próprio |
| Food Delivery | Entregas próprias |
| iFood Portal | Analítico complementar via planilhas |

## 6. Experiência de importação

1. Usuário autenticado seleciona o tipo.  
2. Envia `.xlsx`.  
3. Backend cria importação (`pending`).  
4. Arquivo temporário + hash SHA-256.  
5. Job in-process (BackgroundTasks).  
6. Valida layout_version.  
7. Resolve lojas; se falhar → `awaiting_store_mapping` / erros de linha.  
8. Normaliza, deduplica, grava válidos.  
9. Registra erros; apaga temp; status final na UI.

## 7. Áreas do módulo

| Área | MVP |
|------|-----|
| Importações | Sim |
| Visão Geral | Sim |
| Financeiro | Sim |
| Cancelamentos | Sim |
| Operação | Básica |
| Entregas / Promoções | Dados persistidos; UI completa depois |

## 8. Filtros globais

Período BRT; `store_id`; sempre `tenant_id` do JWT.

## 9. Evidência das amostras (agregada)

Ver `spreadsheet-data-dictionary-ifood-portal.md`. Resumo:

- Pedidos: ~5k linhas/mês amostra; chave UUID completa única; short ID com colisões.
- Conciliação: ~26k lançamentos; ~5,3 linhas/pedido; órfãos raros; sinais +/−.
- Cancelamentos: só ID curto; match exact short+datetime 100% na amostra vs pedidos.

## 10. Requisitos funcionais / NFR / segurança

Mantidos do draft anterior (RF-IP-*, NFR-IP-*, auditoria, max 20 MB), com atualizações:

- RF: status `awaiting_store_mapping`.  
- RF: API prefix `/api/ifood-portal` (padrão do sistema: `api_prefix=/api`, sem `/v1`).  
- RF: libs recomendadas openpyxl + pandas + python-multipart (instalar só na implementação).  
- RF: matching de cancelamentos com `exact` | `time_window` | `unresolved`.

## 11. Critérios de sucesso

Incluem CS anteriores + layouts reais validados com fixtures derivadas das amostras (sem versionar os XLSX originais).

## 12. Relação com descontinuação API

PRD do Portal **não** depende da Merchant API. A remoção iFood/Goomer API é história **D.1** separada (`deprecation-inventory-ifood-goomer-api.md`).
