---
validationTarget: "_bmad-output/planning-artifacts/prd.md"
validationDate: "2026-05-16"
inputDocuments:
  - "_bmad-output/project-context.md"
  - "docs/api-contracts.md"
classification:
  domain: restaurant-operations
  projectType: saas-b2b-analytics
  phase: pilot-fase-1
stepsCompleted: ["prd-validation-revision-2026-05-16"]
---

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
- Integracoes iniciais do cliente: iFood, Goomer, Food Delivery, ACCO e **Saipos** (POS).

### 1.4 Objetivos de Negocio (Fase 1)
- Entregar visibilidade unificada da operacao.
- Reduzir consolidacao manual de relatorios.
- Demonstrar ROI por canal (comissao, liquido, ticket e cancelamentos).
- Criar base tecnica pronta para escala multi-tenant.

### 1.5 Criterios de Sucesso (SMART)

| ID | Criterio | Medicao |
|----|----------|---------|
| CS-01 | Dashboard utilizavel no dia a dia | Carregamento inicial da visao geral **< 3s** (p95) com filtro padrao 30 dias e tenant piloto em producao |
| CS-02 | Dados atualizados para decisao | Latencia de atualizacao de fontes em polling **< 60s** (ultima sincronizacao visivel na UI de integracoes) |
| CS-03 | Reducao de trabalho manual | Cliente piloto deixa de consolidar planilhas manuais para KPIs cobertos pelo dashboard (validacao em entrevista de aceite) |
| CS-04 | ROI por canal demonstravel | KPIs de comissao, liquido, ticket e cancelamento disponiveis por canal (iFood, Goomer, Food Delivery, ACCO, Saipos) no periodo filtrado |
| CS-05 | Base multi-tenant operacional | Dev Global provisiona tenant + Admin; Admin cadastra usuarios internos; isolamento de dados validado entre tenants |
| CS-06 | Integracoes sob controle | Conectores piloto com saude, teste de conexao e credenciais gerenciadas conforme RF-07/RF-08 |

## 2. Escopo da Fase 1

### 2.1 Incluido
- Dashboard com visao geral e abas analiticas.
- Tela **Logistica** (somente leitura): KPIs de entregas, ranking de motoboys com ordenacao por coluna, filtros de **periodo** e **canal de origem** da entrega (alinhados ao padrao do dashboard), e modal com lista de entregas **em andamento** (atualizacao periodica enquanto aberto).
- Consolidacao de pedidos e dados financeiros por integracao.
- Indicadores financeiros e operacionais.
- **Configuracoes**: gestao de usuarios e perfis por tenant (Admin Tenant); provisionamento de tenants (Dev Global).
- Modulo de **Integracoes** (somente Dev/Admin Global): catalogo, credenciais, teste de conexao e saude por tenant.
- Monitoramento de saude das integracoes.

### 2.2 Fora do Escopo
- Tela de fila operacional para acao direta em pedidos.
- CRM/fidelizacao.
- Estoque.
- Financeiro completo (contas a pagar/receber).
- Emissao fiscal.
- App mobile nativo.
- Admin Tenant configurar credenciais de integracao na UI (Fase 1).

## 3. Estrutura do Produto (Frontend)

Navegacao principal:
- Dashboard (Visao Geral)
- Pedidos
- Analise de Vendas
- Cancelamentos
- Performance (operacao/cozinha)
- Logistica (entregas / motoboys — leitura)
- Integracoes (**somente Dev/Admin Global**)
- Configuracoes (usuarios, perfis; aba Tenants somente Dev Global)

Diretriz de UX:
- Preservar identidade visual aprovada no mock.
- Permitir melhorias de usabilidade e legibilidade sem descaracterizar a base.

## 4. Usuarios, Jornadas e Permissoes (RBAC)

### 4.1 Perfis
- Dev/Admin Global
- Admin Tenant
- Diretoria
- Gerencia
- Operacional

### 4.2 Jornadas de Usuario (Fase 1)

**J1 — Dev Global provisiona restaurante**
1. Acessa Configuracoes → Tenants.
2. Cria tenant (nome, slug) e usuario Administrador (e-mail, senha).
3. Configura credenciais dos conectores em Integracoes para aquele tenant.
4. Valida saude e ultima sincronizacao.

**J2 — Admin Tenant monta equipe**
1. Acessa Configuracoes → Usuarios.
2. Cadastra Diretoria, Gerencia e Operacional.
3. Ativa/desativa usuarios conforme necessidade.

**J3 — Diretoria acompanha resultado**
1. Abre Dashboard com filtro de periodo e canal.
2. Analisa faturamento, ticket, cancelamentos e comparativo por canal.
3. Navega para Analise de Vendas e Cancelamentos para detalhe.

**J4 — Gerencia acompanha operacao**
1. Consulta Pedidos, Performance e Logistica no mesmo periodo/canal.
2. Identifica gargalos (status, tempos, ranking de motoboys).

**J5 — Operacional monitora execucao**
1. Acessa **Pedidos** e **Performance** (aba Analises) — sem Dashboard, Logistica, demais analises, Configuracoes ou Integracoes.
2. Acompanha indicadores operacionais agregados permitidos ao perfil.

### 4.3 Regras
- **UI:** matriz fixa por `role_id` (`GET /api/permissions/me`); documento de referencia `access-control-matrix.md`.
- **API:** RBAC por endpoint (`USER_MANAGE`, `SYSTEM_ADMIN`, `TENANT_CREATE`, etc.).
- Isolamento estrito por tenant.
- Auditoria para eventos administrativos e de seguranca.
- Integracoes: acesso exclusivo `dev_admin_global` na UI e API (`system:admin`).
- **Senha:** politica forte (8+, maiuscula, minuscula, numero, especial); `must_change_password` forca troca em `/trocar-senha` antes do painel.
- **Sem** edicao de matriz de paginas por tenant na Fase 1 (removido modelo dinamico `role_permissions`).

## 5. Plataforma de Integracoes (Requisito Estrategico)

### 5.1 Objetivo
Atender o parceiro atual e preparar o produto para clientes com stacks diferentes sem refatoracao estrutural.

### 5.2 Requisitos
- Catalogo de conectores.
- Ativacao/desativacao por tenant (operada pelo Dev/Admin Global).
- Credenciais configuradas **somente pelo Dev/Admin Global** (Fase 1); credenciais isoladas por tenant no backend.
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

**Evolucao (pos-Fase 1):** self-service de credenciais pelo Admin Tenant.

## 6. Requisitos Funcionais

| ID | Requisito | Validacao |
|----|-----------|-----------|
| RF-01 | Consolidar dados das integracoes no modelo canonico. | Dados de iFood, Goomer, Food Delivery, ACCO e Saipos persistidos e consultaveis |
| RF-02 | Exibir dashboard geral com KPIs principais. | CS-01; filtros periodo/canal |
| RF-03 | Exibir abas analiticas por dominio. | Pedidos, Vendas, Cancelamentos, Performance entregues |
| RF-04 | Exibir contabilizacao por status operacional (somente analitico). | Sem edicao de status na UI |
| RF-05 | Filtrar por periodo e canal. | Padrao BRT; presets hoje/7d/30d/personalizado |
| RF-06 | Gerenciar usuarios e perfis por tenant. | Configuracoes; Admin cadastra Diretoria/Gerencia/Operacional; acesso a telas fixo por perfil |
| RF-06b | Restringir navegacao por perfil. | `GET /api/permissions/me`; guards no frontend; matriz em `access-control-matrix.md` |
| RF-06c | Troca de senha obrigatoria e politica forte. | `POST /api/auth/change-password`; flag `must_change_password` no login/me/refresh |
| RF-07 | Exibir saude das integracoes. | Tela Integracoes (global) |
| RF-08 | Permitir cadastro e teste de credenciais por tenant. | **Somente Dev/Admin Global**; API protegida |
| RF-09 | Exibir logistica consolidada (KPIs, ranking, lista em andamento). | Contrato `docs/api-contracts.md` secao 6; `origin_source`; `status=in_progress` |

Detalhe RF-09: filtro opcional por **origem da entrega** (`origin_source`: iFood, Accon, Goomer, sem origem) nas rotas de overview, ranking e listagem.

## 7. Requisitos Nao Funcionais

| ID | Requisito | Medicao |
|----|-----------|---------|
| RNF-01 | Carregamento inicial do dashboard | **< 3s p95** com tenant piloto, filtro 30 dias, producao |
| RNF-02 | Latencia de atualizacao | **< 60s** para fontes em polling (timestamp ultima sync) |
| RNF-03 | Seguranca de acesso | HTTPS, JWT, RBAC, rate limiting, audit log, lockout de login |
| RNF-04 | Observabilidade | Logs estruturados + correlation id (`X-Correlation-ID`) |
| RNF-05 | Resiliencia integracoes | Retry/backoff; tratamento 429 (ex.: Foody) |
| RNF-06 | Multi-tenant | Isolamento por `tenant_id` em todas as queries de negocio |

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
- Provisionamento (tenant + Admin inicial) por Dev/Admin Global via `POST /api/tenants`.
- Gestao de usuarios internos por Admin Tenant em Configuracoes.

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
- Normalizacao para modelo canonico (`deliveries`)
- **Limite da API Foody:** 100 requisicoes por minuto (controle no cliente de carga historica e no polling).
- **Script operacional** `backend/app/scripts/load_historical_data.py`: carga historica por janelas mensais (`get_orders`), com **paginacao** quando a API retorna exatamente **500** pedidos (cursor: `date` do ultimo pedido + 1s, conforme doc Foody); **0,5 s** entre paginas do mesmo mes; **1 s** entre meses; em **HTTP 429** aguarda **60 s** e retenta; idempotente via `DeliveryService.upsert_foody_delivery` (`deliveries`).
- **Limpeza de dados demo (operacao pontual):** removidos pedidos seed de iFood, Goomer e ACCO; em `food_delivery` na tabela `orders` mantidos apenas registros com `created_at` a partir de **maio/2026** (fuso America/Sao_Paulo); script SQL versionado em `backend/app/scripts/_etapa1_limpeza_fake_orders.sql`.

### 9.4 ACCO
- Ingestao via webhook/API
- Pedidos sem comissao de marketplace quando aplicavel

### 9.5 Saipos (POS)
- API `data.saipos.io` (JWT configurado em Integracoes)
- Scheduler diario (~05:30 BRT / 08:30 UTC) para vendas e itens
- Normalizacao para modelo canonico (`orders` / itens)
- Fonte `saipos` nos filtros de canal quando aplicavel

## 10. Modelo Canonico de Dados (Base)

Entidade `order`:
- id (uuid)
- tenant_id (uuid)
- source (ifood|goomer|food_delivery|acco|saipos|pdv|outro)
- external_id (string)
- status (enum canonico)
- gross_value (decimal)
- commission_value (decimal)
- net_value (decimal)
- discount_platform_value (decimal)
- discount_store_value (decimal)
- items (jsonb)
- customer (jsonb, quando permitido — tratar conformidade LGPD no piloto)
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
- pedidos por dia da semana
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
- distribuicao por status operacional (pedidos + entregas quando aplicavel)
- tempos medios entre etapas (se timestamps existirem)
- gargalos por horario/canal
- produtividade agregada da operacao

### 11.6 Logistica (tela dedicada)
- entregas no dia (KPI), tempos medios (total e pos-despacho), entregas em andamento no momento
- ranking de motoboys no periodo (totais, finalizadas, em andamento, medias), com ordenacao interativa por coluna
- filtros: periodo (hoje / 7 / 30 / personalizado) e canal de origem da entrega
- detalhe de entregas em andamento (modal): canal, status em portugues, motoboy, endereco, hora do pedido; dados via API com atualizacao automatica enquanto o painel estiver aberto

## 12. Seguranca

### 12.1 Requisitos
- TLS/HTTPS obrigatorio
- JWT com expiracao controlada
- RBAC por perfil e acao
- Refresh token com `jti` unico e bloqueio por lista de revogacao
- Cookie refresh: `HttpOnly`, `SameSite=Strict`, `path=/api/auth/refresh`
- Lockout progressivo em login (5 falhas → 5 min; 10 falhas → 30 min)
- Segredos via Docker Secrets / variaveis de ambiente
- Rate limiting por IP/token (ver Anexo 12.2)
- CORS restrito (`ALLOWED_ORIGINS`)
- Headers de seguranca HTTP (`X-Content-Type-Options`, `X-Frame-Options`, etc.)
- Queries parametrizadas/ORM
- Audit log de eventos criticos
- Mascaramento de dados sensiveis em logs/erros
- Handler global sem stack trace na resposta ao cliente
- Pipeline CI: `pip-audit` + `npm audit` (workflow `security-scan.yml`)

Eventos de auditoria obrigatorios:
- login (sucesso/falha)
- refresh token (sucesso/falha)
- logout
- criacao de tenant / provisionamento
- criacao e alteracao de usuario
- alteracao de credenciais de integracao

Campos minimos de auditoria:
- correlation_id, tenant_id, user_id, action, resource, resource_id, ip_address, user_agent, result, detail, created_at

### 12.2 Anexo — Seguranca implementada (as-built)

- Correlation ID por requisicao (middleware + header `X-Correlation-ID`).
- Revogacao de refresh token com persistencia de `jti`.
- Rate limiting: global 200/min IP; auth 10/min; analytics 60/min token; integracoes 30/min token.
- Resposta padrao de erro interno: `{ "error": "internal_server_error", "correlation_id": "..." }`.

## 13. Criterios de Aceite - Fase 1

### 13.1 Funcionais
- Dashboard geral entregue com filtros por periodo e canal.
- Abas Pedidos, Analise de Vendas, Cancelamentos e Performance entregues.
- Tela Logistica entregue com KPIs, ranking ordenavel, filtros de periodo e origem, e modal de entregas em andamento alinhados ao RF-09 e ao contrato em `docs/api-contracts.md` (secao 6).
- Indicadores por status operacional exibidos corretamente.
- iFood, Goomer, Food Delivery, ACCO e Saipos refletidos nos KPIs quando integrados.
- Modulo Integracoes com cadastro/teste de credenciais **acessivel somente ao Dev/Admin Global**.
- Configuracoes: provisionamento de tenant (global) e gestao de usuarios (Admin Tenant).
- CS-01 a CS-06 validados com cliente piloto.

### 13.2 Nao Funcionais
- HTTPS valido em producao.
- RNF-01 e RNF-02 atendidos em ambiente piloto.
- Auditoria e segregacao de dados validadas.
- Segredos fora do codigo.
- Ausencia de regras de negocio implementadas no banco validada em code review.
- Workflow de security scan executando no CI.

## 14. Cronograma (20 dias)

- Dias 1-3: base tecnica, auth, RBAC, estrutura multi-tenant.
- Dias 3-6: iFood conector + normalizacao.
- Dias 5-8: dashboard geral + estrutura das abas.
- Dias 7-12: conectores Goomer, Food Delivery, ACCO, Saipos.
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

- Self-service de credenciais pelo Admin Tenant
- Canal proprio (WhatsApp/PWA/pagamento)
- CRM/fidelizacao
- Estoque
- Financeiro completo
- Emissao fiscal
- Escala SaaS com onboarding automatizado e white-label
