# PRD - DataChef (Fase 1 Piloto)

## 1. Visao Geral

### 1.1 Problema
Restaurantes operam em multiplos canais (marketplaces, PDV, salao e canal proprio), com dados fragmentados e baixa visibilidade em tempo real. Isso reduz a qualidade da tomada de decisao e aumenta ineficiencias operacionais e financeiras.

### 1.2 Solucao
DataChef e uma plataforma SaaS de torre de controle operacional e analitica para restaurantes. O sistema consolida dados de pedidos e vendas em dashboards unificados com recortes por canal, periodo e status.

### 1.3 Contexto do Piloto
- Projeto fechado com cliente parceiro.
- Frontend mockado e aprovado como base visual.
- Entrega da Fase 1 orientada a analytics (sem fluxo transacional de fila).
- Integracoes iniciais do cliente: iFood, Goomer, Food Delivery e ACCO.

### 1.4 Objetivos de Negocio (Fase 1)
- Entregar visibilidade unificada da operacao.
- Reduzir consolidacao manual de relatorios.
- Demonstrar ROI por canal (comissao, liquido, ticket e cancelamentos).
- Criar base tecnica pronta para escala multi-tenant.

## 2. Escopo da Fase 1

### 2.1 Incluido
- Dashboard com visao geral e abas analiticas.
- Tela **Logistica** (somente leitura): KPIs de entregas, ranking de motoboys com ordenacao por coluna, filtros de **periodo** e **canal de origem** da entrega (alinhados ao padrao do dashboard), e modal com lista de entregas **em andamento** (atualizacao periodica enquanto aberto).
- Consolidacao de pedidos e dados financeiros por integracao.
- Indicadores financeiros e operacionais.
- Gestao de usuarios e perfis por tenant.
- Modulo de Integracoes com credenciais self-service por tenant.
- Monitoramento de saude das integracoes.

### 2.2 Fora do Escopo
- Tela de fila operacional para acao direta em pedidos.
- CRM/fidelizacao.
- Estoque.
- Financeiro completo (contas a pagar/receber).
- Emissao fiscal.
- App mobile nativo.

## 3. Estrutura do Produto (Frontend)

Navegacao principal:
- Dashboard (Visao Geral)
- Pedidos
- Analise de Vendas
- Cancelamentos
- Performance (operacao/cozinha)
- Logistica (entregas / motoboys — leitura)
- Integracoes
- Usuarios e Perfis

Diretriz de UX:
- Preservar identidade visual aprovada no mock.
- Permitir melhorias de usabilidade e legibilidade sem descaracterizar a base.

## 4. Usuarios e Permissoes (RBAC)

Perfis:
- Dev/Admin Global
- Admin Tenant
- Diretoria
- Gerencia
- Operacional

Regras:
- Controle por rota, endpoint e acao.
- Isolamento estrito por tenant.
- Auditoria para eventos administrativos e de seguranca.

## 5. Plataforma de Integracoes (Requisito Estrategico)

### 5.1 Objetivo
Atender o parceiro atual e preparar o produto para clientes com stacks diferentes sem refatoracao estrutural.

### 5.2 Requisitos
- Catalogo de conectores.
- Ativacao/desativacao por tenant.
- Credenciais configuradas pelo Admin Tenant.
- Suporte a API Key, Client ID/Secret, Token e Webhook Secret.
- Acao "Testar conexao" antes de ativar.
- Estados da integracao:
  - ativa
  - pendente
  - erro_auth
  - erro_rate_limit
  - desconectada
- Exibicao de ultima sincronizacao e ultimo erro.
- Credenciais criptografadas em repouso e mascaradas na UI.
- Audit log de mudancas em configuracoes sensiveis.

## 6. Requisitos Funcionais

- RF-01: Consolidar dados das integracoes no modelo canonico.
- RF-02: Exibir dashboard geral com KPIs principais.
- RF-03: Exibir abas analiticas por dominio.
- RF-04: Exibir contabilizacao por status operacional (somente analitico).
- RF-05: Filtrar por periodo e canal.
- RF-06: Gerenciar usuarios e perfis por tenant.
- RF-07: Exibir saude das integracoes.
- RF-08: Permitir cadastro e teste de credenciais por tenant.
- RF-09: Exibir logistica consolidada (KPIs, ranking, lista em andamento) via API e tela dedicada, com filtro opcional por **origem da entrega** (`origin_source`: iFood, Accon, Goomer, sem origem) nas rotas de overview, ranking e listagem; listagem suporta `status=in_progress` conforme contrato em `docs/api-contracts.md`.

## 7. Requisitos Nao Funcionais

- RNF-01: Carregamento inicial do dashboard < 3s (cenario padrao).
- RNF-02: Latencia de atualizacao < 60s para fontes em polling.
- RNF-03: HTTPS, JWT, RBAC, rate limiting e audit log.
- RNF-04: Observabilidade com logs estruturados.
- RNF-05: Retry/backoff para falhas externas.
- RNF-06: Base multi-tenant desde o piloto.

## 8. Arquitetura e Stack

### 8.0 Principio de Negocio
- Toda regra de negocio deve viver na camada de backend (API/services).
- O banco de dados nao deve conter logica de dominio (sem triggers, procedures ou funcoes de negocio).
- O banco deve ser usado para persistencia, integridade estrutural e consultas otimizadas.

### 8.1 Stack
- Backend/API: Python + FastAPI
- Banco: PostgreSQL
- Analise: Pandas / DuckDB
- Frontend: React (base DYAD aprovada)
- Graficos: Recharts ou ApexCharts
- Scheduler: APScheduler
- Infra: Docker Swarm + Portainer + Traefik
- Autenticacao: JWT + RBAC

Complementos de seguranca implementados:
- Correlation ID por requisicao (middleware + header `X-Correlation-ID`).
- Revogacao de refresh token com persistencia de `jti`.
- Audit log estruturado com correlation id em eventos criticos.
- Rate limiting em camadas:
  - Global: 200 req/min por IP.
  - Auth (`/api/auth/login` e `/api/auth/refresh`): 10 req/min por IP.
  - Analytics: 60 req/min por token (fallback por IP).
  - Integracoes: 30 req/min por token (fallback por IP).
- Handler global de excecoes nao tratadas sem vazamento de stack trace para cliente:
  - resposta padrao: `{ "error": "internal_server_error", "correlation_id": "..." }`
  - stack trace apenas em log interno, com correlation id para rastreio.
- CORS restrito via `ALLOWED_ORIGINS` (default local):
  - `http://localhost:5173`
  - `http://localhost:8080`

### 8.2 Fluxo de Dados
1. Coleta por polling/webhook.
2. Normalizacao em modelo canonico.
3. Persistencia no PostgreSQL.
4. Exposicao via REST.
5. Atualizacao de dashboards em cadencia quase real-time.

Decisao para snapshot operacional (Fase 1):
- Estrategia de atualizacao: polling REST pelo frontend a cada 15 segundos.
- WebSocket fica como evolucao futura, caso haja necessidade de push em tempo real com maior frequencia.

### 8.3 Multi-Tenant
- Metadados globais em camada de sistema.
- Dados operacionais isolados por tenant.
- Provisionamento por Dev/Admin Global.
- Gestao interna por Admin Tenant.

## 9. Integracoes Externas (Piloto)

### 9.1 iFood (prioridade alta)
- OAuth2
- Polling de eventos
- Renovacao automatica de token
- Tratamento de rate limit (429 com backoff)
- Dados de pedidos, itens, descontos/promocoes, comissao e liquido

### 9.2 Goomer
- Coleta de pedidos conforme API disponivel
- Normalizacao para modelo canonico

### 9.3 Food Delivery
- Polling/webhook conforme API disponivel
- Normalizacao para modelo canonico
- **Limite da API Foody:** 100 requisicoes por minuto (controle no cliente de carga historica e no polling).
- **Script operacional** `backend/app/scripts/load_historical_data.py`: carga historica por janelas mensais (`get_orders`), com **paginacao** quando a API retorna exatamente **500** pedidos (cursor: `date` do ultimo pedido + 1s, conforme doc Foody); **0,5 s** entre paginas do mesmo mes; **1 s** entre meses; em **HTTP 429** aguarda **60 s** e retenta; idempotente via `DeliveryService.upsert_foody_delivery` (`deliveries`). iFood e Goomer no script permanecem `NotImplemented`; ACCO com estrutura preparada ate confirmacao do endpoint de listagem por periodo na documentacao Accon.
- **Limpeza de dados demo (operacao pontual):** removidos pedidos seed de iFood, Goomer e ACCO; em `food_delivery` na tabela `orders` mantidos apenas registros com `created_at` a partir de **maio/2026** (fuso America/Sao_Paulo); script SQL versionado em `backend/app/scripts/_etapa1_limpeza_fake_orders.sql`.

### 9.4 ACCO
- Ingestao via webhook/API
- Pedidos sem comissao de marketplace quando aplicavel

## 10. Modelo Canonico de Dados (Base)

Entidade `order`:
- id (uuid)
- tenant_id (uuid)
- source (ifood|goomer|food_delivery|acco|pdv|outro)
- external_id (string)
- status (enum canonico)
- gross_value (decimal)
- commission_value (decimal)
- net_value (decimal)
- discount_platform_value (decimal)
- discount_store_value (decimal)
- items (jsonb)
- customer (jsonb, quando permitido)
- created_at
- updated_at

Eventos:
- order_status_events
- integration_sync_events
- financial_reconciliation_events (quando aplicavel)

Diretriz de implementacao:
- Calculos e regras de status/conciliacao devem ser executados no backend.
- Views SQL sao permitidas apenas para apoio de leitura, sem regra de negocio.

## 11. Indicadores (Fase 1)

### 11.1 Dashboard - Visao Geral
- faturamento bruto
- faturamento liquido
- comissao total
- ticket medio
- volume de pedidos
- taxa de cancelamento
- comparativo por canal
- snapshot por status operacional

### 11.2 Aba Pedidos
- pedidos por periodo
- distribuicao por status
- pedidos por hora/faixa
- tendencia temporal

### 11.3 Aba Analise de Vendas
- receita por canal
- ticket medio por canal
- top itens por volume/receita
- curva ABC (quando dados suportarem)
- evolucao de vendas

### 11.4 Aba Cancelamentos
- taxa por canal
- cancelamentos por periodo/faixa
- motivos (quando disponiveis)
- impacto financeiro

### 11.5 Aba Performance
- distribuicao por status operacional
- tempos medios entre etapas (se timestamps existirem)
- gargalos por horario/canal
- produtividade agregada da operacao

### 11.6 Logistica (tela dedicada)
- entregas no dia (KPI), tempos medios (total e pos-despacho), entregas em andamento no momento
- ranking de motoboys no periodo (totais, finalizadas, em andamento, medias), com ordenacao interativa por coluna
- filtros: periodo (hoje / 7 / 30 / personalizado) e canal de origem da entrega
- detalhe de entregas em andamento (modal): canal, status em portugues, motoboy, endereco, hora do pedido; dados via API com atualizacao automatica enquanto o painel estiver aberto

## 12. Seguranca

- TLS/HTTPS obrigatorio
- JWT com expiracao controlada
- RBAC por perfil e acao
- Refresh token com `jti` unico e bloqueio por lista de revogacao
- segredos via Docker Secrets
- rate limiting por IP/usuario
- CORS restrito
- queries parametrizadas/ORM
- audit log de eventos criticos
- mascaramento de dados sensiveis em logs/erros
- handler global de erro para excecoes nao tratadas sem exposicao de stack trace em resposta

Eventos de auditoria obrigatorios:
- login (sucesso/falha)
- refresh token (sucesso/falha)
- logout
- criacao de tenant
- alteracao de permissao

Campos minimos de auditoria:
- correlation_id, tenant_id, user_id, action, resource, resource_id, ip_address, user_agent, result, detail, created_at

## 13. Criterios de Aceite - Fase 1

### 13.1 Funcionais
- Dashboard geral entregue com filtros por periodo e canal.
- Abas Pedidos, Analise de Vendas, Cancelamentos e Performance entregues.
- Tela Logistica entregue com KPIs, ranking ordenavel, filtros de periodo e origem, e modal de entregas em andamento alinhados ao RF-09 e ao contrato em `docs/api-contracts.md` (secao 6).
- Indicadores por status operacional exibidos corretamente.
- iFood refletido nos KPIs principais.
- Modulo Integracoes com cadastro/teste de credenciais por tenant.
- Gestao de usuarios e perfis ativa por tenant.

### 13.2 Nao Funcionais
- HTTPS valido em producao.
- Meta de desempenho atendida.
- Meta de latencia de atualizacao atendida.
- Auditoria e segregacao de dados validadas.
- Segredos fora do codigo.
- Ausencia de regras de negocio implementadas no banco validada em code review.

## 14. Cronograma (20 dias)

- Dias 1-3: base tecnica, auth, RBAC, estrutura multi-tenant.
- Dias 3-6: iFood conector + normalizacao.
- Dias 5-8: dashboard geral + estrutura das abas.
- Dias 7-12: conectores Goomer, Food Delivery, ACCO.
- Dias 10-14: consolidacao dos KPIs por aba.
- Dias 13-16: modulo Integracoes + seguranca/hardening.
- Dias 16-18: testes e ajustes com cliente.
- Dias 19-20: deploy, validacao final e handoff.

## 15. Dependencias, Riscos e Mitigacoes

Dependencias:
- credenciais e documentacao final das APIs
- definicoes finais de campos para conciliacao financeira

Riscos:
- diferenca semantica de status entre plataformas
- rate limits e indisponibilidade de APIs externas
- inconsistencias de payload entre fontes

Mitigacoes:
- tabela de mapeamento de status por fonte
- retry/backoff por conector
- indicadores com sinalizacao de qualidade/completude de dados

## 16. Roadmap (Fora da Fase 1)

- Canal proprio (WhatsApp/PWA/pagamento)
- CRM/fidelizacao
- Estoque
- Financeiro completo
- Emissao fiscal
- Escala SaaS com onboarding automatizado e white-label

