# DataChef - Epicos e Historias Backend (Fase 1)

## Escopo Backend

Este backlog contem apenas entregas de API, integracoes, modelo de dados, seguranca e infraestrutura de aplicacao para a Fase 1.

Fora deste documento:
- detalhamento de componentes visuais de frontend.
- implementacao de regra de negocio dentro do banco de dados.

---

## BE-EPIC 1 - Fundacao Multi-tenant, Auth e RBAC

### BE-Story 1.1 - Provisionamento de tenant
**Como** Dev/Admin Global  
**Quero** provisionar tenant e administrador inicial  
**Para** suportar multiplos clientes com seguranca (J1).

Criterios de aceite:
- `POST /api/tenants` e `POST /api/tenants/provision` criam tenant + admin (`admin_email`, `admin_password`, `admin_name`).
- `GET /api/tenants` lista tenants (permissao `TENANT_CREATE` / global).
- Isolamento de dados garantido por tenant.
- Acesso cruzado entre tenants bloqueado.

### BE-Story 1.2 - Autenticacao JWT com refresh
**Como** usuario autenticado  
**Quero** usar access token e refresh token  
**Para** manter sessao segura e controlada.

Criterios de aceite:
- Endpoint de login retorna access e refresh.
- Endpoints protegidos validam token.
- Endpoint de refresh gera novo access token.

### BE-Story 1.3 - RBAC por endpoint (parcial)
**Como** administrador  
**Quero** aplicar permissao por perfil e acao  
**Para** proteger recursos por responsabilidade.

Criterios de aceite:
- Perfis definidos no PRD aplicados no backend.
- Middleware/autorizador valida permissao por rota de API.
- Retorno padrao para acesso negado.

### BE-Story 1.3b - Permissoes fixas de navegacao ✅ (entregue)
**Como** usuario autenticado  
**Quero** saber quais paginas posso acessar  
**Para** o frontend montar menu e guards corretamente.

Criterios de aceite:
- `GET /api/permissions/me` retorna `allowed_pages` e `allowed_routes` por `role_id`.
- Logica em `permission_service.py` (sem tabelas `pages` / `role_permissions`).
- Migracao `20260518_04` remove schema dinamico obsoleto.

### BE-Story 1.3c - Troca de senha e politica ✅ (entregue)
**Como** usuario  
**Quero** trocar senha com requisitos claros  
**Para** acessar o painel com seguranca.

Criterios de aceite:
- Coluna `must_change_password` em `users`.
- `POST /api/auth/change-password` com validacao `password_policy.py`.
- Login/refresh/me expõem flag; novos usuarios forcam troca.

### BE-Story 1.4 - Audit log de seguranca
**Como** time tecnico  
**Quero** registrar eventos criticos  
**Para** rastreabilidade e suporte.

Criterios de aceite:
- Login, troca de permissao e mudanca de credenciais auditados.
- Logs guardam usuario, tenant, acao e timestamp.
- Segredos nao sao persistidos em texto claro.

### BE-Story 1.5 - APIs de usuarios do tenant
**Como** Admin Tenant  
**Quero** CRUD de usuarios internos via API  
**Para** alimentar Configuracoes (J2).

Criterios de aceite:
- `GET/POST/PATCH /api/users` com `USER_MANAGE` e escopo `tenant_id` do token.
- `GET /api/users/roles` retorna definicoes de perfil permitidas ao solicitante.
- Roles criaveis: diretoria, gerencia, operacional (admin_tenant apenas no provisionamento).

### BE-Story 1.6 - Hardening de auth e headers
**Como** equipe tecnica  
**Quero** reforcar auth e superficie HTTP  
**Para** atender baseline de seguranca do piloto.

Criterios de aceite:
- Middleware de security headers em todas as respostas.
- Refresh cookie: `HttpOnly`, `Secure` fora de localhost, `SameSite=strict`, `path=/api/auth/refresh`.
- `login_lockout_service`: 5 falhas → 5 min; 10 falhas → 30 min.
- Documentacao em `SECURITY.md` e changelog em `.github/SECURITY_CHANGELOG.md`.

---

## BE-EPIC 2 - Modelo Canonico e Pipeline iFood

### BE-Story 2.1 - Modelo canonico de pedidos
**Como** plataforma  
**Quero** unificar estrutura de pedidos  
**Para** calcular KPIs consistentes entre conectores.

Criterios de aceite:
- Entidade `order` contem campos minimos do PRD.
- Tabela/evento de historico de status implementada.
- Campos financeiros para bruto, comissao, liquido e descontos suportados.
- Nenhum calculo de regra de negocio implementado em trigger/procedure.

### BE-Story 2.2 - Polling iFood com scheduler
**Como** sistema de integracao  
**Quero** coletar eventos iFood em janela recorrente  
**Para** atualizar dados do tenant dentro da meta de latencia.

Criterios de aceite:
- Job recorrente ativo com APScheduler.
- Fluxo de renovacao de token implementado.
- Reprocessamento idempotente para evitar duplicidade.

### BE-Story 2.3 - Resiliencia para limites e falhas de API
**Como** sistema  
**Quero** tratar 429 e erros temporarios  
**Para** manter sincronizacao estavel.

Criterios de aceite:
- Backoff exponencial em 429.
- Retentativas configuradas para falhas transientes.
- Falhas persistentes atualizam estado da integracao.

### BE-Story 2.4 - Seed de pedidos simulados multi-fonte
**Como** time de desenvolvimento  
**Quero** dados simulados de pedidos por fonte  
**Para** desenvolver e validar frontend sem depender de credenciais externas reais.

Criterios de aceite:
- Script de seed cria pedidos de iFood, Goomer, Food Delivery e ACCO.
- Seed contem itens, valores financeiros e status variados.
- Dados permitem validar KPIs do dashboard e abas analiticas.
- Execucao de seed e idempotente por tenant de teste.

---

## BE-EPIC 3 - APIs de Analytics e KPIs

### BE-Story 3.1 - Endpoint de visao geral
**Como** frontend  
**Quero** endpoint unico para KPIs principais  
**Para** renderizar dashboard geral com boa performance.

Criterios de aceite:
- Retorna bruto, liquido, comissao, ticket, volume e cancelamento.
- Aceita filtros por periodo e canal.
- Tempo de resposta dentro da meta definida.

### BE-Story 3.2 - Endpoints por aba analitica
**Como** frontend  
**Quero** endpoints separados por dominio (pedidos, vendas, cancelamentos, performance)  
**Para** desacoplar consumo e facilitar evolucao.

Criterios de aceite:
- Endpoints implementados para cada aba.
- Filtros consistentes entre endpoints.
- Contrato de resposta versionado/documentado.

### BE-Story 3.3 - Dicionario oficial de KPIs
**Como** produto e engenharia  
**Quero** formulas unificadas  
**Para** evitar divergencia de calculo.

Criterios de aceite:
- Cada KPI possui formula e fonte documentadas.
- Casos de arredondamento e excecao definidos.
- Validacao cruzada com amostra de dados do piloto.
- Formula oficial executada na camada de servico do backend.

### BE-Story 3.5 - Distribuicao de pedidos por dia da semana
**Como** frontend (aba Pedidos)  
**Quero** agregacao de volume por dia da semana no fuso de relatorios  
**Para** exibir grafico semanal.

Criterios de aceite:
- Resposta de analytics de pedidos inclui `weekday_distribution` (ISO 1=seg … 7=dom).
- Agregacao usa `America/Sao_Paulo` na extracao de data do `created_at`.
- Respeita filtros de periodo e canal do endpoint de pedidos.

### BE-Story 3.6 - Crescimento de top produtos vs periodo anterior
**Como** frontend (dashboard)  
**Quero** `growth_pct` por item na receita (e quantidade quando aplicavel)  
**Para** coluna Cresc. na UI.

Criterios de aceite:
- Periodo anterior calculado em calendario BRT com mesma duracao do filtro atual.
- `growth_pct` null ou tratado quando base anterior for zero.

### BE-Story 3.4 - Mapa de calor por mesa (Saipos salão)
**Como** gerencia  
**Quero** agregar pedidos presenciais Saipos por numero de mesa no periodo  
**Para** visualizar intensidade de uso do salão no frontend.

Criterios de aceite:
- Colunas `table_number` e `table_notes` em `orders` (migracao Alembic + SQL de referencia em `backend/migrations/`).
- Ingestao Saipos preenche mesa a partir de `notes` quando o padrao `Referência Mesa: N` existir.
- `GET /api/analytics/table-heatmap` retorna por mesa: contagem, receita liquida somada e ticket medio; filtro por periodo em fuso de relatorios; `tenant_id` inferido do token; apenas `source = saipos` e pedidos nao cancelados.

---

## BE-EPIC 4 - Plataforma de Integracoes (Operacao Global — Fase 1)

### BE-Story 4.1 - Catalogo de conectores
**Como** Dev/Admin Global  
**Quero** manter conectores registrados com metadados  
**Para** permitir ativacao por tenant de forma padronizada.

Criterios de aceite:
- Cadastro de provedores suportados no sistema.
- Estado de ativacao por tenant persistido.
- Rotas `/api/integrations/*` exigem `Permission.SYSTEM_ADMIN`.

### BE-Story 4.2 - Gestao segura de credenciais
**Como** Dev/Admin Global  
**Quero** salvar credenciais de integracao com seguranca  
**Para** operar sem exposicao de segredos.

Criterios de aceite:
- Credenciais criptografadas em repouso.
- Segredos nao retornam completos na API.
- Escopo por tenant na persistencia; apenas global altera via API.

### BE-Story 4.3 - Teste de conexao por conector
**Como** Dev/Admin Global  
**Quero** validar credenciais antes de ativar  
**Para** reduzir erro operacional.

Criterios de aceite:
- Endpoint de teste de conexao por conector.
- Resposta padronizada com sucesso/falha/motivo.
- Estado da integracao atualizado apos teste.

### BE-Story 4.4 - Saude de integracao e observabilidade
**Como** operacao tecnica  
**Quero** monitorar sincronizacao e erros por conector  
**Para** agir rapidamente em incidentes.

Criterios de aceite:
- Ultima sincronizacao registrada por integracao.
- Ultimo erro e severidade registrados.
- API de status consumivel pelo frontend.

---

## BE-EPIC 5 - Integracoes Secundarias

### BE-Story 5.1 - Conector Goomer
**Como** sistema  
**Quero** ingerir pedidos Goomer  
**Para** ampliar cobertura de canais do parceiro.

Criterios de aceite:
- Coleta inicial funcional.
- Mapeamento para modelo canonico.
- Dados disponiveis para KPIs por fonte.

### BE-Story 5.2 - Conector Food Delivery
**Como** sistema  
**Quero** ingerir pedidos Food Delivery  
**Para** ampliar cobertura de canais do parceiro.

Criterios de aceite:
- Coleta inicial funcional.
- Mapeamento para modelo canonico.
- Dados disponiveis para KPIs por fonte.

Nota operacional (2026-05): ingestao Foody em **logistica** (`deliveries`); script `backend/app/scripts/load_historical_data.py` faz carga historica por **mes** com `get_orders`, **1 s entre meses**, retry em **429** apos **60 s** (limite Foody 100 req/min). iFood/Goomer no script: `NotImplemented`; ACCO: aguardando endpoint de listagem por periodo.

### BE-Story 5.3 - Conector ACCO
**Como** sistema  
**Quero** ingerir pedidos ACCO  
**Para** viabilizar comparativo canal proprio vs marketplaces.

Criterios de aceite:
- Ingestao via API/webhook funcionando.
- Mapeamento para modelo canonico.
- Dados disponiveis para comparativos.

### BE-Story 5.4 - API REST de logistica (somente leitura)
**Como** usuario com permissao de visualizacao de dashboard  
**Quero** consultar KPIs, ranking de motoboys e lista de entregas do tenant  
**Para** acompanhar a operacao de entregas sem alterar registros.

Criterios de aceite:
- `GET /api/logistics/overview` e `GET /api/logistics/couriers` aceitam `start_date`, `end_date` e query opcional `origin_source` com valores suportados: `ifood`, `acco`, `goomer`, `none` (entregas sem origem no banco); omitir o parametro equivale a todos os canais.
- `GET /api/logistics/deliveries` aceita os mesmos filtros de data e `origin_source`; aceita `status=in_progress` retornando apenas entregas cujo status esta no conjunto **em andamento** definido no backend; nesse modo a listagem **nao** restringe por janela `created_at` (visao atual de todas as em andamento do tenant).
- Contrato HTTP documentado na secao **6** de `docs/api-contracts.md`; schemas expostos no OpenAPI da API.

### BE-Story 5.5 - Conector Saipos (canais parceiros e mesa)
**Como** sistema  
**Quero** classificar vendas Saipos por parceiro (iFood, Accon, Goomer/Abrahão) e extrair metadados de mesa  
**Para** deduplicar canais e alimentar analytics de salão.

Criterios de aceite:
- Mapeamento flexivel de `desc_store_partner` (incl. variantes Goomer/Abrahão e i-food).
- Funcao `identify_channel` testavel; `resolve_saipos_channel` mantem contrato `SaiposChannel` para ingestao.

---

## BE-EPIC 6 - Hardening, Testes e Deploy

### BE-Story 6.1 - Testes de integracao e regressao
**Como** engenharia  
**Quero** testes para pipeline e KPIs  
**Para** garantir confiabilidade na entrega.

Criterios de aceite:
- Cobertura de cenarios criticos de ingestao.
- Validacao de KPIs contra dataset de referencia.
- Testes executaveis no fluxo de entrega.

### BE-Story 6.2 - Hardening de seguranca
**Como** equipe tecnica  
**Quero** reforcar controles de protecao  
**Para** reduzir risco em producao.

Criterios de aceite:
- HTTPS/TLS ativo no ambiente alvo.
- Rate limiting habilitado com politicas minimas:
  - auth (`/api/auth/login` e `/api/auth/refresh`): 10 req/min por IP;
  - analytics: 60 req/min por token (fallback por IP);
  - integracoes: 30 req/min por token (fallback por IP);
  - limite global: 200 req/min por IP.
- Security headers HTTP (BE-Story 1.6).
- Lockout de login e cookie refresh com SameSite strict em producao.
- CI `security-scan.yml` (pip-audit + npm audit) bloqueia HIGH/CRITICAL.
- CORS restrito por configuracao (`ALLOWED_ORIGINS`) sem wildcard em producao.
- Excecoes nao tratadas retornam payload padrao sem stack trace:
  - `{ "error": "internal_server_error", "correlation_id": "..." }`
  - stack trace completo somente em log interno correlacionado.
- Checklist de arquitetura confirma ausencia de logica de dominio no banco.

### BE-Story 6.3 - Deploy e handoff tecnico
**Como** time do projeto  
**Quero** publicar versao piloto com checklist de operacao  
**Para** iniciar uso real com suporte controlado.

Criterios de aceite:
- Deploy concluido em ambiente de producao.
- Checklist de saude pos-deploy executado.
- Guia operacional tecnico entregue.

---

## Priorizacao Backend

P0:
- BE-1.1, BE-1.2, BE-1.3, BE-1.4, BE-1.5, BE-1.6
- BE-2.1, BE-2.2, BE-2.3, BE-2.4
- BE-3.1, BE-3.2, BE-3.3, BE-3.4, BE-3.5, BE-3.6
- BE-4.1, BE-4.2, BE-4.3, BE-4.4
- BE-5.4, BE-5.5
- BE-6.1, BE-6.2, BE-6.3

P1:
- BE-5.1, BE-5.2, BE-5.3

