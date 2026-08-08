---
createdDate: "2026-08-01"
updatedDate: "2026-08-04"
module: "ifood-portal"
status: phase-0-approved
phase0ApprovedDate: "2026-08-01"
samplesAnalyzed:
  - "local-samples/ifood/pedidos.xlsx"
  - "local-samples/ifood/consiliacao.xlsx"
  - "local-samples/ifood/cancelamento.xlsx"
note: "Sem valores de linhas. Amostras em local-samples/ (gitignore). IDs de pedido ≠ store_external_identifiers. Layouts v1 implementados no registry Story 3.3 (app/integrations/ifood_portal/)."
---

# Dicionário de dados — Planilhas iFood Portal

**Fase 0 aprovada.**

Layouts versionados:

| file_type | layout_version | Arquivo amostra (disco) | Aba |
|-----------|----------------|-------------------------|-----|
| `orders` | `orders_v1` | `pedidos.xlsx` | `Página 1` |
| `financial` | `financial_reconciliation_v1` | `consiliacao.xlsx` | `Relatório de Conciliação` |
| `cancellations` | `cancellations_v1` | `cancelamento.xlsx` | `Relatório de cancelamentos` |

**Regras gerais de layout**

- Identificação por **conjunto de colunas** (nome), não por nome de arquivo nem posição.
- Colunas novas desconhecidas: **ignorar com warning** no log da importação (preservar raw opcionalmente em JSON), sem falhar o job.
- Coluna obrigatória ausente: status `failed`, mensagem listando colunas faltantes.
- Alias: aceitar igualdade case-insensitive e trim; aliases explícitos só se documentados abaixo.
- Datas: parsear formatos observados; armazenar em UTC após interpretar BRT quando o formato for local sem timezone.
- Valores monetários: decimal; sinais conforme célula (conciliação tem negativos).
- Placeholder `-` ou vazio: tratar como null quando campo opcional.

Classificação: `pessoal` | `operacional` | `financeira` | `identificador` | `loja`.

---

## 1. `orders_v1` (Pedidos)

**Granularidade:** 1 linha = 1 pedido.  
**Chave natural:** `(tenant_id, store_id, ifood_order_uuid)`.  
**Amostra:** 5043 linhas · 56 colunas · 1 loja · período 01–31/07/2026.

IDs de pedido (`ifood_order_uuid`, `ifood_order_short_id`) ficam em `ifood_portal_orders`.  
`ID DA LOJA` / nome resolvem `store_id` via `store_external_identifiers` (IDs de **unidade** apenas).

### Colunas obrigatórias (validação de layout — mínimo Story 3.4)

| Coluna original | Campo normalizado | Tipo | Obrig. | Limpeza / validação | Destino conceitual | Classificação |
|-----------------|-------------------|------|--------|---------------------|--------------------|---------------|
| ID COMPLETO DO PEDIDO | ifood_order_uuid | uuid/string | sim | trim; não vazio; único no arquivo | ifood_portal_orders.ifood_order_uuid | identificador |
| ID CURTO DO PEDIDO | ifood_order_short_id | string | sim | trim; auxiliar | ifood_portal_orders.ifood_order_short_id | identificador |
| ID DA LOJA | external_store_id | string | sim | trim; resolver via store_external_identifiers (provider ifood) | store mapping | loja |
| DATA E HORA DO PEDIDO | ordered_at | datetime | sim | formato `DD/MM/YYYY HH:MM:SS` (amostra) | ifood_portal_orders.ordered_at | operacional |
| STATUS FINAL DO PEDIDO | status_final | string | sim | enum observado: CONCLUIDO, CANCELADO, CANCELAMENTO PARCIAL | ifood_portal_orders.status_raw | operacional |
| VALOR DOS ITENS (R$) | items_value | decimal | sim | | orders | financeira |
| TOTAL PAGO PELO CLIENTE (R$) | total_paid_by_customer | decimal | sim | | orders | financeira |

**Opcionais no layout mínimo (Story 3.4):** `NOME DA LOJA`, forma de pagamento, tipo de entrega, produto logístico, canal de venda e demais campos operacionais/promocionais.

### Colunas financeiras (preservar na 1ª importação)

| Coluna original | Campo normalizado | Tipo | Obrig. | Destino | Classificação |
|-----------------|-------------------|------|--------|---------|---------------|
| VALOR DOS ITENS (R$) | items_value | decimal | sim | orders | financeira |
| TOTAL PAGO PELO CLIENTE (R$) | total_paid_by_customer | decimal | sim | orders | financeira |
| TAXA DE ENTREGA PAGA PELO CLIENTE (R$) | delivery_fee_customer | decimal | não* | orders | financeira |
| INCENTIVO PROMOCIONAL DO IFOOD (R$) | promo_incentive_ifood | decimal | não* | orders / promotions payload | financeira |
| INCENTIVO PROMOCIONAL DA LOJA (R$) | promo_incentive_store | decimal | não* | orders / promotions | financeira |
| INCENTIVO PROMOCIONAL DA REDE (R$) | promo_incentive_network | decimal | não* | orders / promotions | financeira |
| TAXA DE SERVIÇO (R$) | service_fee | decimal | não* | orders | financeira |
| TAXAS E COMISSÕES (R$) | fees_and_commissions | decimal | não* | orders | financeira |
| VALOR LIQUIDO (R$) | net_value | decimal | não | orders (nullable ~1,5% na amostra) | financeira |
| VALOR DOS ITENS CANCELADOS | cancelled_items_value | decimal | não | orders | financeira |

\*Presentes e preenchidas na amostra; tratar como obrigatórias de layout `orders_v1` se header existir — valor pode ser 0.

### Operação / entrega / promo (preservar; UI completa depois)

| Coluna original | Campo normalizado | Tipo | Obrig. layout | Notas amostra | Classificação |
|-----------------|-------------------|------|---------------|---------------|---------------|
| FORMA DE PAGAMENTO | payment_method | string | sim | — | financeira |
| TIPO DE ENTREGA | delivery_type | string | sim | 100% preenchido | operacional |
| PRODUTO LOGISTICO | logistics_product | string | sim | ex. ENTREGA PROPRIA | operacional |
| CANAL DE VENDA | sales_channel | string | sim | iFood | operacional |
| TURNO | shift | string | não | — | operacional |
| PEDIDO AGENDADO | is_scheduled | bool/string | não | SIM/NÃO | operacional |
| DATA DE AGENDAMENTO | scheduled_at | datetime | não | ~0% preenchido | operacional |
| PEDIDO ACEITO PELA LOJA | accepted_by_store | bool/string | não | | operacional |
| TIPO DE CANCELAMENTO | cancellation_type | string | não | ~1,7% | operacional |
| MOTIVO DO CANCELAMENTO | cancellation_reason | string | não | | operacional |
| ORIGEM DO CANCELAMENTO | cancellation_origin | string | não | | operacional |
| DATA DO CANCELAMENTO | cancelled_at | date | não | | operacional |
| CANCELAMENTO É CONTESTAVEL | contestable | string | não | | operacional |
| MOTIVO DA IMPOSSIBILIDADE DE CONTESTAR | contest_block_reason | string | não | | operacional |
| TEMPO DE PREPARO DO PEDIDO (MIN) | prep_time_min | decimal | não | ~1,6% preenchido | operacional |
| TEMPO DE ALOCAÇÃO DO ENTREGADOR (MIN) | courier_alloc_min | decimal | não | esparso | operacional |
| TEMPO DE ACIONAMENTO DO BOTÃO PRONTO (MIN) | ready_button_min | decimal | não | esparso | operacional |
| TEMPO DO ENTREGADOR À CAMINHO DA LOJA (MIN) | courier_to_store_min | decimal | não | esparso | operacional |
| TEMPO DO ENTREGADOR ESPERANDO NA LOJA (MIN) | courier_wait_store_min | decimal | não | esparso | operacional |
| TEMPO DO ENTREGADOR À CAMINHO DO CLIENTE (MIN) | courier_to_customer_min | decimal | não | esparso | operacional |
| TEMPO DO ENTREGADOR ESPERANDO NO CLIENTE (MIN) | courier_wait_customer_min | decimal | não | esparso | operacional |
| TEMPO PROMETIDO DE ENTREGA (MIN) | promised_delivery_min | decimal | não | esparso | operacional |
| TEMPO DA ENTREGA REALIZADA (MIN) | actual_delivery_min | decimal | não | esparso | operacional |
| TEMPO DE ATRASO … (MIN) | delivery_delay_min | decimal | não | esparso | operacional |
| DISTÂNCIA PERCORRIDA ATÉ O CLIENTE (KM) | distance_km | decimal | não | esparso | operacional |
| DISTÂNCIA CONSIDERADA NA COTAÇÃO | quote_distance_band | string | não | | operacional |
| DISTÂNCIA CONSIDERADA NA COTAÇÃO (APENAS SOB DEMANDA) | quote_distance_ondemand | string | não | | operacional |
| FRETE COBRADO DO RESTAURANTE (APENAS SOB DEMANDA) | restaurant_freight_ondemand | decimal | não | | financeira |
| CONFIRMAÇÃO DE ENTREGA PRÓPRIA | own_delivery_confirmation | string | não | 100% vazio na amostra | operacional |
| AGRUPAMENTO DE ROTA | route_grouping | string | não | esparso | operacional |
| PRIORIDADE DO PEDIDO | order_priority | string | não | esparso | operacional |
| ORIGEM DA NEGOCIAÇÃO NO PREPARO | prep_negotiation_origin | string | não | | operacional |
| TIPO DE NEGOCIAÇÃO NO PREPARO | prep_negotiation_type | string | não | | operacional |
| CLIENTE SOLICITOU NOVA PREVISÃO… | customer_requested_new_eta | string | não | pode conter indício pessoal — **não expor em UI pública**; armazenar se necessário com cuidado | pessoal/operacional |
| RESPOSTA DA LOJA A SOLICITAÇÃO… | store_response_new_eta | string | não | | operacional |
| RESPOSTA DO CLIENTE SOBRE A NOVA PREVISÃO… | customer_response_new_eta | string | não | tratar como pessoal | pessoal |
| CLIENTE INFORMOU PROBLEMA… | customer_reported_issue | string | não | pessoal | pessoal |
| RESPOSTA DA LOJA SOBRE PROBLEMA… | store_response_issue | string | não | | operacional |
| NEGOCIAÇÃO ENVIADA PELA LOJA… | store_post_delivery_offer | string | não | pode ser pessoal | pessoal |
| RESPOSTA DO CLIENTE NA NEGOCIAÇÃO… | customer_post_delivery_response | string | não | pessoal | pessoal |

**PII / sensível (MVP Story 4.1 — não persistir em `ifood_portal_orders`):**

| Coluna (conceitual) | Motivo |
|---------------------|--------|
| CLIENTE SOLICITOU NOVA PREVISÃO… | pessoal/operacional |
| RESPOSTA DO CLIENTE SOBRE A NOVA PREVISÃO… | pessoal |
| CLIENTE INFORMOU PROBLEMA… | pessoal |
| NEGOCIAÇÃO ENVIADA PELA LOJA… | potencial pessoal |
| RESPOSTA DO CLIENTE NA NEGOCIAÇÃO… | pessoal |
| nome/telefone/endereço do consumidor | não presentes de forma estruturada na amostra de pedidos; se aparecerem, ignorar |
| dados pessoais de entregador | não persistir |

Campos operacionais de loja (nome da loja, motivo de cancelamento genérico) **podem** ser persistidos.

---

## 2. `financial_reconciliation_v1` (Conciliação)

**Granularidade:** 1 linha = 1 lançamento (várias por pedido; média ~5,3 na amostra).  
**Relação com pedido:** `pedido_associado_ifood` → `ifood_order_uuid`; 13 linhas sem ID na amostra (órfãos permitidos).

### Identidade da linha vs fingerprint (aprovado)

| Camada | Chave | Comportamento |
|--------|-------|---------------|
| Arquivo | `content_sha256` | Detecta reenvio do mesmo arquivo |
| Linha técnica | `(import_id, source_row_number)` | **Preserva** cada linha recebida |
| Fingerprint financeiro | SHA-256 de campos de negócio (tenant, store, competência, pedido associado, fato gerador, tipo, descrição, valor, datas, período de apuração, demais estáveis) | **Sinaliza** possível repetição; **não** elimina linha automaticamente |

Na amostra, fingerprints idênticos ocorreram (~20/26531). Isso é esperado: lançamentos podem ser legitimamente iguais. Dedupe entre arquivos exige regra de negócio explícita e auditável — **não** embutir `source_row_number` no fingerprint para “forçar unicidade”.

Não afirmar que a soma de `valor` é o depósito bancário.

### Colunas obrigatórias

| Coluna original | Campo normalizado | Tipo | Obrig. | Destino | Classificação |
|-----------------|-------------------|------|--------|---------|---------------|
| competencia | competence | string/period | sim | `YYYY-MM` | financeira |
| fato_gerador | generating_fact | string | sim | | financeira |
| tipo_lancamento | entry_type | string | sim | | financeira |
| descricao_lancamento | entry_description | string | sim | | financeira |
| valor | amount | decimal | sim | sinal +/− | financeira |
| loja_id | external_store_id_uuid | uuid/string | não* | mapeamento store (opcional no mínimo 3.4) | loja |
| loja_id_curto | external_store_id_short | string | sim | mapeamento principal (mesmo formato típico de ID DA LOJA) | loja |

\*Preservar quando presente; não exigir junto com `loja_id_curto` para reconhecer o layout.

### Colunas importantes (layout)

| Coluna original | Campo normalizado | Tipo | Obrig. | Notas | Classificação |
|-----------------|-------------------|------|--------|-------|---------------|
| base_calculo | calculation_base | decimal | sim | | financeira |
| percentual_taxa | fee_percent | decimal | sim | | financeira |
| pedido_associado_ifood | ifood_order_uuid | uuid | não | null → órfão; **não** vai para store_external_identifiers | identificador |
| pedido_associado_ifood_curto | ifood_order_short_id | string | não | auxiliar; domínio de pedido | identificador |
| motivo_cancelamento | cancellation_reason | string | não | ~98% vazio | operacional |
| descricao_ocorrencia | occurrence_description | string | não | quase vazio | operacional |
| data_criacao_pedido_associado | associated_order_created_at | datetime | não | ISO Z | operacional |
| data_repasse_esperada | expected_payout_date | date | sim | | financeira |
| valor_transacao | transaction_amount | decimal | sim | | financeira |
| cnpj | store_cnpj | string | sim no arquivo | **dado sensível** — armazenar mascarado na UI | pessoal/empresarial |
| data_faturamento | billing_at | datetime | sim | ISO Z | financeira |
| data_apuracao_inicio | apuration_start | date | sim | | financeira |
| data_apuracao_fim | apuration_end | date | sim | | financeira |
| valor_cesta_final | basket_final_value | decimal | sim | | financeira |
| responsavel_transacao | transaction_owner | string | sim | | financeira |
| canal_vendas | sales_channel | string | sim | | operacional |
| impacto_no_repasse | impacts_payout | string | sim | SIM/NÃO | financeira |
| pedido_detalhes | order_details | string | não | 100% vazio na amostra | operacional |
| id_saldo | balance_id | string | sim | | identificador |
| metodo_pagamento | payment_method | string | não | | financeira |
| bandeira_pagamento | payment_brand | string | não | | financeira |

**Tipos observados (amostra):** Subsídio, Entrada Financeira, Retenção, Cobrança, Reembolso, Ocorrência, Ressarcimento, Correção, Desconto, …  
**Fatos geradores:** Venda, Cancelamento Total/Parcial, Solicitação frete, Ocorrência Avulsa, Ressarcimento/Indenização, …

---

## 3. `cancellations_v1` (Cancelamentos)

**Granularidade:** 1 linha = 1 ocorrência de cancelamento.  
**ID:** apenas **ID curto** (`Id do pedido`) — sem UUID completo no arquivo.  
**Amostra:** 84 linhas; 48 total + 36 parcial; 100% dos short IDs existem em pedidos; match exact short+datetime = 84/84.

### Matching aprovado

1. `(tenant_id, store_id, ifood_order_short_id, ordered_at)` **exato** → `exact`  
2. Fallback janela **±5 minutos**, somente se **um** candidato → `time_window`  
3. 0 ou N candidatos → `unresolved`  
4. Persistir `match_method`: `exact` | `time_window` | `unresolved`

### Colunas

| Coluna original | Campo normalizado | Tipo | Obrig. | Destino | Classificação |
|-----------------|-------------------|------|--------|---------|---------------|
| Nome da marca | brand_name | string | não | raw | loja |
| Nome da loja | store_name_raw | string | não | raw / external_name | loja |
| Cidade | city | string | não | | operacional |
| Estado | state | string | não | | operacional |
| Id da loja | external_store_id | string | sim | store_external_identifiers (unidade) | loja |
| Id do pedido | ifood_order_short_id | string | sim | matching no domínio de pedidos | identificador |
| Data e hora do pedido | ordered_at | datetime | sim | `YYYY-MM-DD HH:MM:SS` | operacional |
| Turno | shift | string | não | | operacional |
| Grupo de hora do pedido (2-2Hrs) | hour_group | string | não | | operacional |
| Status do pedido | status | string | sim | CANCELADO→total; CANCELAMENTO PARCIAL→partial; aliases TOTAL/PARCIAL; outros→unknown+warning | operacional |
| Motivo do cancelamento | reason | string | sim | | operacional |
| Impactou o super? | impacted_super | string | não | | operacional |
| Valor do pedido (R$) | order_value | decimal | não | | financeira |
| Valor total do cancelamento com entrega (R$) | cancellation_total_with_delivery | decimal | sim | | financeira |
| Itens cancelados | cancelled_items | string | não | texto de itens | operacional |
| Origem do cancelamento | origin | string | sim | CLIENTE/… | operacional |
| Teve tentativa de negociação? | negotiation_attempted | string | não | | operacional |
| Cancelamento é contestável? | contestable | string | não | | operacional |
| Data limite para contestação | contest_deadline | date/mixed | não | pode vir serial Excel ou `-` | operacional |
| Loja solicitou contestação? | store_requested_contest | string | não | | operacional |
| Motivo da impossibilidade de contestar | contest_block_reason | string | não | | operacional |
| Status da contestação | contest_status | string | não | | operacional |

**PII:** arquivo de cancelamentos da amostra **não** traz nome/telefone de consumidor; itens cancelados são descrição de produto (operacional) — persistidos como texto sanitizado limitado (`cancelled_items_text`), sem tabela filha (estrutura inconsistente / livre).

**Story 6.1 / H1:** matching exact → time_window ±5min → unresolved; fingerprint sem UNIQUE; `Status do pedido` define tipo (`CANCELADO`/`TOTAL`→total, `CANCELAMENTO PARCIAL`/`PARCIAL`→partial; desconhecido→`unknown`+warning, sem rejeitar); sem inferência de ressarcimento.

---

## 4. Dados pessoais / sensíveis (resumo)

| Fonte | Campos | Tratamento |
|-------|--------|------------|
| Conciliação | `cnpj` | **persistir mascarado** (`store_cnpj_masked`); nunca logar completo; mascarar na UI |
| Conciliação | `pedido_detalhes` | ignorar no MVP (vazio na amostra) |
| Pedidos | colunas de resposta/negociação com cliente | classificar pessoal; minimizar exposição em dashboards |
| Todos | nomes de loja/marca | operacionais da rede; não publicar em docs públicos |

**Semântica financeira:** soma de `valor` / composição de categorias ≠ depósito bancário / repasse efetivo. `data_repasse_esperada` ≠ pagamento efetivo (`payment_date` não inferido).

Não copiar amostras para `_bmad-output` nem versionar no Git.
