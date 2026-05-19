# DataChef - Epicos e Historias (Fase 1 Piloto)

## Estrutura Atual dos Artefatos

Para organizar a execucao por disciplina, este backlog foi desdobrado em:
- `epics-and-stories-frontend.md`
- `epics-and-stories-backend.md`

Use este documento como visao consolidada e os dois arquivos acima como fonte principal de planejamento detalhado.

**Fonte de verdade de produto:** `prd.md` (revisado maio/2026). Rastreio:
- **CS-01 a CS-06** — criterios de sucesso do piloto
- **J1 a J5** — jornadas (provisionamento global, gestao de equipe, consulta analitica)

---

## Visao de Priorizacao

Ordem de execucao orientada para reduzir risco:
1. Fundacao de plataforma (auth, RBAC, tenant, Configuracoes, seguranca)
2. Integracao iFood e modelo canonico (+ Saipos no piloto)
3. Estrutura de frontend e dashboard geral
4. Abas analiticas e KPIs (incl. Logistica RF-09)
5. Plataforma de integracoes operada pelo **Dev/Admin Global** (nao self-service do Admin Tenant na Fase 1)
6. Integracoes adicionais (Goomer, Food Delivery, ACCO)
7. Hardening, testes e entrega

Diretriz transversal:
- Regras de negocio devem ser implementadas no backend.
- Banco de dados sem logica de dominio (sem trigger/procedure de regra de negocio).

---

## EPIC 1 - Fundacao Multi-tenant e Seguranca

Objetivo: estabelecer base segura e escalavel para o piloto.

### Story 1.1 - Provisionamento de tenant e isolamento de dados
**Como** Dev/Admin Global  
**Quero** criar tenant e usuario Administrador inicial  
**Para** isolar dados por cliente e permitir escala SaaS (J1).

Criterios de aceite:
- `POST /api/tenants` cria tenant (nome, slug) e admin (`admin_email`, `admin_password`, `admin_name`).
- `GET /api/tenants` lista tenants (somente permissao global).
- Dados de usuarios e operacao ficam isolados por tenant.
- Acesso cruzado entre tenants e bloqueado.
- UI: Configuracoes → aba Tenants (Dev Global).
- `DELETE /api/tenants/{id}` remove tenant, usuarios e dados operacionais (Dev Global).

### Story 1.2 - Autenticacao JWT com refresh token
**Como** usuario autenticado  
**Quero** autenticar com token de acesso e refresh  
**Para** manter sessao segura com expiracao controlada.

Criterios de aceite:
- Login gera access token e refresh token.
- Rotas protegidas exigem access token valido.
- Refresh token emite novo access token sem novo login.

### Story 1.3 - RBAC por perfil e permissao de acao (parcial — UI entregue)
**Como** administrador  
**Quero** controle de acesso por perfil  
**Para** garantir que cada usuario veja e execute apenas o permitido.

Criterios de aceite:
- Perfis implementados: Dev/Admin Global, Admin Tenant, Diretoria, Gerencia, Operacional.
- **UI:** matriz fixa por `role_id` (`permission_service.py`, `GET /api/permissions/me`, guards no frontend).
- **API:** permissoes por endpoint (`SYSTEM_ADMIN`, `USER_MANAGE`, etc.) nos routers existentes.
- Tentativas sem permissao retornam erro de autorizacao (API) ou redirect (UI).
- Referencia: `access-control-matrix.md`.

### Story 1.4 - Auditoria e seguranca de segredos
**Como** responsavel tecnico  
**Quero** registrar eventos criticos e proteger segredos  
**Para** garantir rastreabilidade e conformidade minima.

Criterios de aceite:
- Audit log registra login, alteracao de permissao e alteracao de credenciais.
- Segredos nao ficam hardcoded no codigo.
- Segredos sao carregados por variavel de ambiente/Docker Secrets.

### Story 1.5 - Configuracoes (usuarios e perfis por tenant)
**Como** Admin Tenant  
**Quero** cadastrar e editar usuarios internos (Diretoria, Gerencia, Operacional)  
**Para** controlar acesso da equipe (J2).

Criterios de aceite:
- APIs `GET/POST/PATCH /api/users` e `GET /api/users/roles` com `USER_MANAGE`.
- UI Configuracoes → aba Usuarios com criacao, edicao e inativacao.
- Admin Tenant nao cria outro Admin Tenant nem acessa aba Tenants.
- `DELETE /api/users/{id}` com confirmacao na UI; sem autoexclusao; Admin Tenant nao exclui outro Admin.

### Story 1.6 - Hardening de autenticacao e CI de seguranca
**Como** equipe de engenharia  
**Quero** reforcar superficie de ataque em auth e dependencias  
**Para** reduzir risco no piloto.

Criterios de aceite:
- Headers HTTP de seguranca (`middleware/security.py`).
- Cookie refresh: `HttpOnly`, `Secure` (fora de localhost), `SameSite=strict`, `path=/api/auth/refresh`.
- Lockout progressivo de login (5 falhas / 5 min; 10 falhas / 30 min).
- Workflow `security-scan.yml` (pip-audit + npm audit) bloqueia HIGH/CRITICAL.
- Documentado em `SECURITY.md`.

---

## EPIC 2 - Modelo Canonico e Integracao iFood

Objetivo: entregar primeira fonte real de dados com confiabilidade.

### Story 2.1 - Modelo canonico de pedidos e status
**Como** sistema DataChef  
**Quero** normalizar pedidos em estrutura unica  
**Para** calcular KPIs de forma consistente entre fontes.

Criterios de aceite:
- Entidade `order` contem campos minimos definidos no PRD.
- Mapeamento de status iFood para status canonico implementado.
- Historico de eventos de status persistido.

### Story 2.2 - Polling iFood com resiliencia
**Como** plataforma de integracao  
**Quero** coletar eventos do iFood em janela recorrente  
**Para** manter indicadores atualizados em quase tempo real.

Criterios de aceite:
- Polling configurado com scheduler.
- Tratamento de expiracao/renovacao de token ativo.
- Tratamento de 429 com backoff exponencial.

### Story 2.3 - Persistencia financeira iFood para conciliacao
**Como** diretoria e gerencia  
**Quero** valores de bruto, comissao, descontos e liquido  
**Para** analisar resultado por canal e impacto de marketplace.

Criterios de aceite:
- Valores financeiros essenciais sao persistidos por pedido.
- Desconto de plataforma e desconto de loja ficam separados quando disponivel.
- Dados suportam KPIs de receita, comissao, ticket e cancelamento.

### Story 2.4 - Seed de pedidos simulados multi-fonte
**Como** time de desenvolvimento  
**Quero** dados simulados de pedidos por fonte  
**Para** desenvolver e validar frontend sem depender de credenciais externas reais.

Criterios de aceite:
- Script de seed cria pedidos de iFood, Goomer, Food Delivery e ACCO.
- Seed contem itens, valores financeiros e status variados.
- Dados permitem validar KPIs do dashboard e abas analiticas.
- Execucao de seed e idempotente por tenant de teste.

---

## EPIC 3 - Frontend Base e Dashboard Geral

Objetivo: transformar o mock aprovado em produto navegavel conectado.

### Story 3.1 - Estrutura de navegacao por abas
**Como** usuario do sistema  
**Quero** navegar por Dashboard, Pedidos, Analise de Vendas, Cancelamentos, Performance, Logistica e Configuracoes  
**Para** consumir indicadores por dominio de forma clara.

Criterios de aceite:
- Menu principal conforme PRD; **Integracoes** visivel apenas para Dev/Admin Global.
- **Configuracoes** substitui legado "Usuarios e Perfis"; `/usuarios` redireciona.
- Estado de aba ativa e consistente; RBAC refletido no menu.
- Layout respeita identidade visual aprovada.

### Story 3.2 - Dashboard Visao Geral com filtros globais
**Como** diretoria/gerencia  
**Quero** visualizar KPIs resumidos com filtros de periodo e canal  
**Para** ter panorama rapido da operacao.

Criterios de aceite:
- Filtros: hoje, 7 dias, 30 dias e periodo customizado (fuso `America/Sao_Paulo`).
- KPIs minimos: faturamento bruto, liquido, comissao, ticket medio, volume, cancelamento.
- Cards da primeira linha com codigo visual alinhado a Logistica (CS-01).
- Top produtos com coluna **Cresc.** (% receita vs periodo anterior em calendario BRT).
- Falhas de carregamento exibem estado de erro amigavel.

### Story 3.3 - Snapshot de status operacional
**Como** gerente operacional  
**Quero** ver contagem atual por status  
**Para** acompanhar gargalos sem tela transacional de fila.

Criterios de aceite:
- Exibe contagens por status canonico configurado.
- Atualizacao respeita cadencia definida no backend.
- Sem acao de alterar status via interface nesta fase.

---

## EPIC 4 - Abas Analiticas e Dicionario de KPIs

Objetivo: consolidar leitura operacional/financeira por dominio.

### Story 4.1 - Aba Pedidos
**Como** gerencia  
**Quero** ver volume e distribuicao de pedidos  
**Para** entender comportamento operacional por periodo/canal.

Criterios de aceite:
- Grafico de volume por tempo.
- Distribuicao por status.
- Grafico **pedidos por dia da semana** (ISO 1=seg … 7=dom), estilo Performance por hora.
- Filtros por periodo e canal aplicados.

### Story 4.2 - Aba Analise de Vendas
**Como** diretoria  
**Quero** comparar desempenho de vendas por canal  
**Para** orientar estrategia comercial e margem.

Criterios de aceite:
- Receita por canal.
- Ticket medio por canal.
- Top itens por volume/receita (quando dados disponiveis).

### Story 4.3 - Aba Cancelamentos
**Como** gerencia  
**Quero** monitorar taxa e impacto de cancelamentos  
**Para** reduzir perda operacional e financeira.

Criterios de aceite:
- Taxa de cancelamento por canal.
- Evolucao temporal dos cancelamentos.
- Impacto financeiro agregado.

### Story 4.4 - Aba Performance (Operacao/Cozinha)
**Como** gerencia operacional  
**Quero** visualizar gargalos da operacao  
**Para** melhorar produtividade.

Criterios de aceite:
- Distribuicao por status operacional.
- Tempos medios entre etapas (quando timestamps existirem).
- Leitura por faixa horaria/canal.

### Story 4.5 - Dicionario de KPIs oficial do piloto
**Como** time de produto e engenharia  
**Quero** formulas unicas por indicador  
**Para** evitar divergencia entre tela, API e validacao com cliente.

Criterios de aceite:
- Cada KPI tem definicao, formula, fonte e filtros.
- Documento revisado com stakeholders do piloto.
- Frontend e backend usam a mesma definicao.

---

## EPIC 5 - Modulo de Integracoes (Operacao Global — Fase 1)

Objetivo: permitir que o **Dev/Admin Global** configure credenciais e saude por tenant (RF-07, RF-08). Self-service pelo Admin Tenant fica para pos-piloto.

### Story 5.1 - Catalogo de conectores (global)
**Como** Dev/Admin Global  
**Quero** ver conectores e estado por tenant  
**Para** ativar provedores do restaurante apos provisionamento (J1 passo 3).

Criterios de aceite:
- Tela Integracoes acessivel apenas a `dev_admin_global` (menu + rota).
- API `/api/integrations/*` exige `SYSTEM_ADMIN`.
- Estado de ativacao por conector visivel.

### Story 5.2 - Cadastro e atualizacao de credenciais (global)
**Como** Dev/Admin Global  
**Quero** cadastrar credenciais por conector e tenant  
**Para** habilitar coleta de dados do piloto.

Criterios de aceite:
- Suporta tipos de credencial definidos no PRD (incl. Saipos JWT).
- Campos sensiveis mascarados na UI.
- Credenciais criptografadas em repouso; segredo nao retorna completo na API.

### Story 5.3 - Teste de conexao e status da integracao
**Como** Dev/Admin Global  
**Quero** validar conexao antes de ativar  
**Para** evitar integracoes quebradas em producao.

Criterios de aceite:
- Acao de "Testar conexao" retorna resultado claro.
- Status padronizados (ativa, pendente, erro_auth, erro_rate_limit, desconectada).
- Ultima sincronizacao e ultimo erro visiveis.

### Story 5.4 - Auditoria de mudancas de credenciais
**Como** time tecnico  
**Quero** trilha de alteracoes de configuracao  
**Para** suportar seguranca e troubleshooting.

Criterios de aceite:
- Eventos de criacao/edicao/remocao sao registrados.
- Registro guarda usuario, tenant, acao e timestamp.
- Segredo nunca aparece em texto claro no log.

---

## EPIC 6 - Integracoes Secundarias e Normalizacao

Objetivo: ampliar cobertura de fontes do parceiro dentro do mesmo modelo canonico.

### Story 6.1 - Conector Goomer
**Como** sistema  
**Quero** ingerir dados Goomer  
**Para** consolidar operacao do cliente parceiro.

Criterios de aceite:
- Coleta inicial funcionando com credenciais validas.
- Mapeamento minimo para order canonico aplicado.
- Dados aparecem nos KPIs com filtro por fonte.

### Story 6.2 - Conector Food Delivery
**Como** sistema  
**Quero** ingerir dados Food Delivery  
**Para** consolidar operacao do cliente parceiro.

Criterios de aceite:
- Coleta inicial funcionando.
- Mapeamento para modelo canonico aplicado.
- Dados visiveis nas abas analiticas.

### Story 6.3 - Conector ACCO
**Como** sistema  
**Quero** ingerir dados do site proprio ACCO  
**Para** comparar canal proprio versus marketplaces.

Criterios de aceite:
- Ingestao via API/webhook conforme disponibilidade.
- Pedidos consolidados no mesmo modelo canonico.
- Canal ACCO disponivel em filtros e comparativos.

### Story 6.4 - Conector Saipos (POS)
**Como** sistema  
**Quero** ingerir vendas Saipos com canal e mesa  
**Para** alimentar analytics de salao e deduplicar parceiros.

Criterios de aceite:
- Polling agendado e sync manual (`POST /api/integrations/saipos/sync`).
- Mapeamento de parceiros (iFood, Accon, Goomer) e `table_number` quando aplicavel.
- Dados visiveis em Performance (heatmap) e filtros por fonte.

### Story 6.5 - Logistica (API + UI somente leitura)
**Como** gerencia  
**Quero** KPIs e lista de entregas  
**Para** acompanhar operacao de delivery (RF-09).

Criterios de aceite:
- Endpoints documentados em `docs/api-contracts.md` secao 6.
- UI Logistica com cards coloridos e filtros alinhados ao dashboard.

---

## EPIC 7 - Hardening, Testes e Entrega

Objetivo: garantir qualidade minima para go-live do piloto.

### Story 7.1 - Testes de integracao e regressao de KPIs
**Como** time tecnico  
**Quero** validar pipeline e calculos  
**Para** garantir confiabilidade dos dashboards.

Criterios de aceite:
- Casos principais de ingestao cobertos por teste.
- KPIs criticos validados contra amostras conhecidas.
- Erros recorrentes mapeados e tratados.

### Story 7.2 - Hardening de seguranca e observabilidade
**Como** equipe de engenharia  
**Quero** reforcar controles de seguranca e monitoramento  
**Para** reduzir risco operacional em producao.

Criterios de aceite:
- HTTPS ativo e validado.
- Rate limiting ativo (auth, analytics, integracoes, global).
- Headers de seguranca, lockout de login e scan de dependencias (Story 1.6).
- Logs estruturados com correlacao por requisicao/integracao.
- CORS restrito por lista de origens permitidas (`ALLOWED_ORIGINS`).
- Handler global de erro sem vazamento de stack trace para cliente, com `correlation_id` para suporte.

### Story 7.3 - Deploy e handoff do piloto
**Como** parceiro e equipe interna  
**Quero** ambiente produtivo com documentacao basica de operacao  
**Para** iniciar uso real com suporte controlado.

Criterios de aceite:
- Deploy em ambiente de producao concluido.
- Rotina de verificacao de integracoes definida.
- Guia rapido de uso/admin entregue.

---

## Mapeamento para Janela de 20 Dias

- Dias 1-3: EPIC 1
- Dias 3-6: EPIC 2 (iFood base)
- Dias 5-8: EPIC 3
- Dias 8-14: EPIC 4
- Dias 13-16: EPIC 5 (operacao global)
- Dias 7-12 e 14-16: EPIC 6 (conectores secundarios)
- Dias 16-20: EPIC 7

---

## Backlog de Historias Prioritarias (MVP Piloto)

Prioridade P0:
- 1.1, 1.2, 1.3, 1.4, 1.5, 1.6
- 2.1, 2.2, 2.3, 2.4
- 3.1, 3.2, 3.3
- 4.1, 4.2, 4.3, 4.4, 4.5
- 5.1, 5.2, 5.3
- 6.4, 6.5
- 7.1, 7.2, 7.3

Prioridade P1:
- 5.4
- 6.1, 6.2, 6.3

