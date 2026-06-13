# DataChef — Documento para validação com o cliente

**Versão:** maio/2026 (Fase 1 — piloto)  
**Uso:** reunião de validação de dados e apresentação do painel  
**Ambiente de referência:** produção `https://datachef.flowbee.com.br`

---

## 1. Resumo executivo

O DataChef consolida pedidos e entregas de **várias fontes** em um **modelo canônico** no PostgreSQL e expõe indicadores no painel web (React).

| Camada | O que faz |
|--------|-----------|
| **Ingestão** | Jobs agendados (polling) + sync manual Saipos |
| **Persistência** | Tabelas `orders`, `deliveries`, logs de sync |
| **API interna** | FastAPI (`/api/*`) — tenant isolado por JWT |
| **Painel** | Dashboard, Pedidos, Análises, Logística, Configurações |

**Fuso dos relatórios:** `America/Sao_Paulo` (BRT). Períodos “Hoje / 7 dias / 30 dias / Personalizado” são calculados nesse fuso.

---

## 2. Fluxo de dados (visão geral)

```mermaid
flowchart LR
  subgraph fontes [Fontes externas]
    IF[iFood API]
    GM[Goomer Open Delivery]
    AC[Accon Open Delivery]
    FD[Foody Delivery API]
    SP[Saipos API data.saipos.io]
  end

  subgraph backend [Backend DataChef]
    POLL[Pollers / Schedulers]
    MAP[Mapeadores → modelo canônico]
    DB[(PostgreSQL)]
    API[REST /api]
  end

  subgraph painel [Frontend]
    UI[Páginas do painel]
  end

  IF --> POLL
  GM --> POLL
  AC --> POLL
  FD --> POLL
  SP --> POLL
  POLL --> MAP --> DB
  DB --> API --> UI
```

---

## 3. Onde cada informação é buscada

### 3.1 Pedidos (`orders`)

| Fonte | API / protocolo | Como entra no sistema | Intervalo típico |
|-------|-----------------|------------------------|------------------|
| **iFood** | Merchant API — OAuth + `events:polling` | Variáveis de ambiente por tenant (`IFOOD_*`); eventos viram pedidos | ~45 s (configurável) |
| **Goomer** | Open Delivery — `partner-api.goomer.app/opendelivery` | Credenciais na tela **Integrações** (Client ID, Secret, Merchant ID) | ~60 s |
| **Accon** | Open Delivery — base URL `ACCO_API_BASE_URL` | Mesmo padrão Goomer + header `x-mid` | ~60 s |
| **Food Delivery (Foody)** | `https://app.foodydelivery.com/rest/1.2/orders` | Token na Integrações; pedidos + tracking | ~30 s |
| **Saipos (POS)** | `https://data.saipos.io/v1` — `GET /search_sales`, `GET /sales_items` | JWT na Integrações; job diário ~05:30 BRT + botão sync manual | Diário + manual |

**Observação importante (Saipos):** o Saipos é usado para vendas de salão e canais **iFood / Goomer / Outros** vindos do ERP. Vendas identificadas como **Accon no Saipos são ignoradas** (Accon entra pela API Open Delivery direta). Isso evita duplicar o mesmo pedido.

### 3.2 Entregas (`deliveries`)

| Fonte | Uso no painel |
|-------|----------------|
| **Foody Delivery** | Única fonte da tabela `deliveries` — página **Logística** |

Campos de motoboy, status, tempos e endereço vêm do payload Foody. Quando possível, o sistema **vincula** a entrega ao pedido canônico (`origin_source` + `origin_external_id`) usando o campo `notes` do Foody (ex.: “Pago Site Online” → Accon; `(Id. …)` → iFood).

---

## 4. Modelo canônico de pedido (o que guardamos)

Cada registro em `orders` representa um pedido único por **tenant + source + external_id**.

| Campo canônico | Significado | Uso no painel |
|----------------|-------------|---------------|
| `external_id` | ID na origem | Rastreio / deduplicação |
| `source` | Canal: `ifood`, `goomer`, `food_delivery`, `accon`, `saipos`, `outros` | Filtro “Canal” |
| `status` | `pending`, `confirmed`, `preparing`, `dispatched`, `delivered`, `cancelled` | KPIs, cancelamentos, distribuição |
| `gross_value` | Valor bruto | Faturamento, ticket |
| `commission_value` | Comissão / taxas marketplace | Impacto financeiro |
| `net_value` | Líquido (quando calculado) | Receita líquida |
| `platform_discount` | Desconto plataforma | Análises financeiras |
| `store_discount` | Desconto loja | Análises financeiras |
| `items` | JSON com itens (nome, qtd, preços) | Detalhamento (quando disponível) |
| `table_number` / `table_notes` | Mesa (Saipos) | Mapa de calor de mesas |
| `created_at` | Data/hora do pedido (BRT para filtros) | Todos os períodos |

**Status canônicos** são mapeados de cada API (Open Delivery, Foody, iFood, Saipos) para a lista acima — o cliente vê sempre os mesmos rótulos no painel.

---

## 5. Campos utilizados por integração (origem → canônico)

### 5.1 iFood

| Etapa | Endpoint / dado | Campos principais lidos |
|-------|-----------------|-------------------------|
| Auth | `POST` OAuth token URL | `accessToken`, `expiresIn` |
| Eventos | `POST` events polling | Janela `createdFrom` / `createdTo` |
| Pedido | Payload do evento | `orderId` / `id`, `status` / `eventType`, bloco `order` |
| Financeiro | Parser dedicado | `grossValue`, `commissionValue`, `platformDiscount`, `storeDiscount`, totais em `order.total.*` |
| Itens | Evento / order | `items[]` com `name`, `quantity`, preços |

Credenciais: configuradas no servidor (não na UI de Integrações na Fase 1).

### 5.2 Goomer e Accon (Open Delivery)

Padrão comum (Goomer e Accon):

| Etapa | Endpoint | Campos principais |
|-------|----------|-------------------|
| Token | `POST /oauth/token` | `client_credentials` |
| Eventos | `GET/POST …/events:polling` | `orderId`, `id` do evento |
| Detalhe | `GET …/orders/{orderId}` | `status`, `items[]`, totais |
| ACK | `…/events/acknowledgment` | Confirmação de eventos processados |

**Mapeamento de status (exemplos Open Delivery):** `CREATED` → pendente, `PREPARING` → preparando, `DISPATCHED` → despachado, `DELIVERED` / `CONCLUDED` → entregue, `CANCELLED` → cancelado.

**Accon — específicos:**

- `externalId` ou `id` como chave do pedido  
- Status em `lastEvent` (prioridade sobre `status` genérico)  
- Valor bruto: `total.orderAmount.value`  
- Comissão: soma de `otherFees[]`  
- Descontos: soma de `discounts[]`  

**Goomer — base URL padrão:** `https://partner-api.goomer.app/opendelivery`

### 5.3 Food Delivery (Foody)

| Endpoint | Uso |
|----------|-----|
| `GET /rest/1.2/orders?startDate&endDate` | Lista pedidos (janela ~2 h por ciclo) |
| `POST /rest/1.2/orders/checkupdates` | Atualiza pedidos já conhecidos |
| `GET /rest/1.2/orders/{uid}` | Detalhe completo |
| `GET /rest/1.2/orders/tracking/{uid}` | Tempos / rastreio (logística) |

**Campos do pedido Foody → canônico:**

| Campo API | Uso |
|-----------|-----|
| `uid` / `id` | `external_id` |
| `status` | Status canônico (mapa Foody: open, ready, dispatched, delivered, cancelled…) |
| `orderTotal` / `totals.orderTotal` | Valor bruto |
| `items[]` | Itens (nome, quantidade, preços) |
| `notes` | Origem do pedido (Accon / Goomer / iFood) para vínculo com `orders` |

Persistência: pedido em `orders` (`source = food_delivery`) **e** registro em `deliveries` para logística.

### 5.4 Saipos (POS)

| Endpoint | Parâmetros | Retorno usado |
|----------|------------|---------------|
| `GET /search_sales` | `p_date_column_filter` (`created_at` / `updated_at` / `shift_date`), `p_filter_date_start/end`, paginação | Lista de vendas |
| `GET /sales_items` | Mesmos filtros de data | Itens por venda |

**Campos da venda (`sale`) → canônico:**

| Campo Saipos | Campo canônico |
|--------------|----------------|
| `id_sale`, `partner_sale.cod_sale1` | `external_id` (prefixo `ifood_`, `goomer_`, `outros_`) |
| `total_amount_items` / `total_amount` | `gross_value` / `net_value` |
| `total_discount` | `store_discount` |
| `notes` (ex.: “Referência Mesa: 19”) | `table_number`, `table_notes` |
| `partner_sale.*` (textos) | Define canal (`ifood`, `goomer`, `outros`) — ver `channel_mapper.py` |
| Itens em `/sales_items` | `items[]` |

**Canal no painel após Saipos:**

- iFood / Goomer vindos do Saipos aparecem como `ifood` / `goomer` (podem coexistir com pedidos da API direta; deduplicação por `external_id` quando alinhados).  
- Vendas sem parceiro marketplace → `outros` (ex.: salão).  
- `source = saipos` no filtro refere-se a pedidos classificados com origem Saipos/POS no fluxo de mesas e heatmap.

---

## 6. Telas do painel e origem dos números

| Tela | Endpoint(s) API | O que mostra |
|------|-----------------|--------------|
| **Dashboard** | `GET /api/dashboard/overview` | Faturamento bruto/líquido, comissão, ticket médio, qtd pedidos, taxa cancelamento |
| **Pedidos** | `GET /api/orders/summary` | Volume por status, série temporal, distribuição por dia da semana |
| **Análise de Vendas** | `GET /api/analytics/sales` | Receita por canal, mix, evolução |
| **Cancelamentos** | `GET /api/analytics/cancellations` | Taxa, impacto financeiro, série temporal |
| **Performance** | `GET /api/analytics/performance` | Indicadores operacionais agregados |
| **Logística** | `GET /api/logistics/overview`, `/couriers`, `/deliveries` | KPIs entrega, ranking motoboys, lista em andamento |
| **Integrações** | `/api/integrations/*` | Saúde, credenciais, teste de conexão (somente Dev Admin Global) |
| **Configurações** | `/api/users`, `/api/tenants` | Usuários e tenants |

Mapa de calor de mesas (quando disponível): `GET /api/analytics/table-heatmap` — apenas pedidos Saipos com `table_number`, exclui cancelados.

---

## 7. Filtros disponíveis no painel

### 7.1 Filtros globais (maioria das telas)

Definidos no **FilterContext** e enviados como query string para a API.

| Filtro | Valores | Comportamento |
|--------|---------|---------------|
| **Período** | Hoje, 7 dias, 30 dias, Personalizado | Datas `start_date` e `end_date` em `YYYY-MM-DD` (BRT) |
| **Canal** | Todos, iFood, Goomer, Food Delivery, Accon, Outros | `source` na API; `all` não envia filtro |

**Telas que usam período + canal:** Dashboard, Pedidos, Análise de Vendas, Cancelamentos, Performance.

**Padrão ao abrir:** últimos 30 dias, todos os canais.

### 7.2 Filtros da Logística

| Filtro | Parâmetro API | Observação |
|--------|---------------|------------|
| Período | `start_date`, `end_date` | Mesmo padrão BRT |
| Origem da entrega | `origin_source` | `ifood`, `accon`, `goomer`, `none` (sem origem identificada) |
| Status (lista) | `status` | Ex.: `in_progress` ignora filtro de data e traz todas em andamento |
| Motoboy | `courier_name` | Filtro textual |
| Paginação | `page`, `page_size` | Lista de entregas |

### 7.3 Filtros por perfil de usuário (acesso)

Não é filtro de dado, mas impacta o que cada pessoa vê:

| Perfil | Telas |
|--------|-------|
| Dev Admin Global | Todas + Integrações |
| Admin Tenant | Todas exceto Integrações |
| Diretoria / Gerência | Dashboard, Pedidos, Logística, 3 análises |
| Operacional | Pedidos + Performance |

Matriz detalhada: `_bmad-output/planning-artifacts/access-control-matrix.md`

---

## 8. Sincronização e credenciais

| Conector | Onde configurar | Credenciais típicas |
|----------|-----------------|----------------------|
| iFood | Ambiente servidor (`IFOOD_TENANT_CONFIGS`) | Client ID, Secret, Refresh Token |
| Goomer | UI Integrações | Client ID, Client Secret, Merchant ID |
| Accon | UI Integrações | Client ID, Client Secret, Merchant ID |
| Food Delivery | UI Integrações | Token Foody |
| Saipos | UI Integrações | JWT (label “Saipos JWT”) |

Logs de cada ciclo: tabela `integration_sync_log` (status, última mensagem, pedidos processados).

---

## 9. Roteiro sugerido para validação na reunião (sábado)

### 9.1 Conferência por canal

Para cada canal ativo no piloto, comparar **um dia fechado** (ex.: ontem):

1. Total de pedidos no painel vs. relatório da plataforma (iFood, Goomer, etc.).  
2. Faturamento bruto — tolerância: diferenças de cancelamento tardio, timezone ou pedidos ainda em trânsito.  
3. Taxa de cancelamento — conferir se status `cancelled` bate com o portal.  

### 9.2 Conferência Saipos / salão

1. Vendas `outros` e mesas no mapa de calor vs. relatório Saipos.  
2. Confirmar que pedidos Accon **não** duplicam (só via API Accon + Foody, não via Saipos).

### 9.3 Conferência Logística (Foody)

1. Entregas “em andamento” vs. painel Foody.  
2. Tempo médio de entrega no período.  
3. Filtro por origem (iFood / Accon / Goomer) em entregas delegadas.

### 9.4 Perguntas úteis para o cliente

- O **external_id** usado no iFood/Goomer é o mesmo que vocês usam internamente?  
- Descontos e comissões devem seguir portal ou nota fiscal?  
- Pedidos Saipos “Outros” incluem quais tipos de venda (balcão, telefone)?  
- Meta de tempo de entrega (minutos) para KPI “abaixo da meta” em Logística?

---

## 10. Limitações conhecidas (transparência)

| Tópico | Detalhe |
|--------|---------|
| **Latência** | Dados de polling não são tempo real absoluto; intervalos de 30–60 s (iFood ~45 s). |
| **iFood** | Configuração por variáveis de ambiente, não self-service na UI. |
| **Duplicatas** | Possível divergência se mesmo pedido entrar por API marketplace e Saipos com IDs diferentes. |
| **Foody rate limit** | 100 req/min; cargas históricas usam paginação e delays. |
| **Accon no Saipos** | Ignorado de propósito na ingestão Saipos. |
| **Fase 1** | Painel analítico (sem alterar status de pedido na UI). |

---

## 11. Referências técnicas no repositório

| Documento | Conteúdo |
|-----------|----------|
| `docs/api-contracts.md` | Contratos REST consumidos pelo frontend |
| `_bmad-output/project-context.md` | Escopo e regras do piloto |
| `_bmad-output/planning-artifacts/access-control-matrix.md` | Permissões por perfil |
| `backend/app/services/permission_service.py` | Rotas permitidas por perfil |
| `backend/app/integrations/*` | Mapeadores e clientes HTTP |

---

## 12. Contatos para suporte técnico na reunião

Em caso de divergência de número durante a demo:

1. Anotar **tenant**, **data (BRT)**, **canal** e **KPI** divergente.  
2. Verificar última sync em **Integrações** (timestamp / erro).  
3. Se necessário, rodar sync manual Saipos (`POST /api/integrations/saipos/sync`) antes de revalidar.

---

*Documento gerado para apoio à reunião de validação. Atualize após mudanças de integração ou regras de negócio.*
