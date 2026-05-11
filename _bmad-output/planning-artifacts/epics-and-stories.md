# DataChef - Epicos e Historias (Fase 1 Piloto)

## Estrutura Atual dos Artefatos

Para organizar a execucao por disciplina, este backlog foi desdobrado em:
- `epics-and-stories-frontend.md`
- `epics-and-stories-backend.md`

Use este documento como visao consolidada e os dois arquivos acima como fonte principal de planejamento detalhado.

---

## Visao de Priorizacao

Ordem de execucao orientada para reduzir risco:
1. Fundacao de plataforma (auth, RBAC, tenant, observabilidade)
2. Integracao iFood e modelo canonico
3. Estrutura de frontend e dashboard geral
4. Abas analiticas e KPIs
5. Plataforma de integracoes self-service por tenant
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
**Quero** criar e provisionar tenants  
**Para** isolar dados por cliente e permitir escala SaaS.

Criterios de aceite:
- Tenant e criado com identificador unico.
- Dados de usuarios e operacao ficam isolados por tenant.
- Acesso cruzado entre tenants e bloqueado.

### Story 1.2 - Autenticacao JWT com refresh token
**Como** usuario autenticado  
**Quero** autenticar com token de acesso e refresh  
**Para** manter sessao segura com expiracao controlada.

Criterios de aceite:
- Login gera access token e refresh token.
- Rotas protegidas exigem access token valido.
- Refresh token emite novo access token sem novo login.

### Story 1.3 - RBAC por perfil e permissao de acao
**Como** administrador  
**Quero** controle de acesso por perfil  
**Para** garantir que cada usuario veja e execute apenas o permitido.

Criterios de aceite:
- Perfis implementados: Dev/Admin Global, Admin Tenant, Diretoria, Gerencia, Operacional.
- Permissoes aplicadas por rota e endpoint.
- Tentativas sem permissao retornam erro de autorizacao.

### Story 1.4 - Auditoria e seguranca de segredos
**Como** responsavel tecnico  
**Quero** registrar eventos criticos e proteger segredos  
**Para** garantir rastreabilidade e conformidade minima.

Criterios de aceite:
- Audit log registra login, alteracao de permissao e alteracao de credenciais.
- Segredos nao ficam hardcoded no codigo.
- Segredos sao carregados por variavel de ambiente/Docker Secrets.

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
**Quero** navegar por Dashboard, Pedidos, Analise de Vendas, Cancelamentos e Performance  
**Para** consumir indicadores por dominio de forma clara.

Criterios de aceite:
- Menu principal contem abas definidas no PRD.
- Estado de aba ativa e consistente.
- Layout respeita identidade visual aprovada.

### Story 3.2 - Dashboard Visao Geral com filtros globais
**Como** diretoria/gerencia  
**Quero** visualizar KPIs resumidos com filtros de periodo e canal  
**Para** ter panorama rapido da operacao.

Criterios de aceite:
- Filtros: hoje, 7 dias, 30 dias e periodo customizado.
- KPIs minimos: faturamento bruto, liquido, comissao, ticket medio, volume, cancelamento.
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

## EPIC 5 - Modulo de Integracoes (Self-service por Tenant)

Objetivo: permitir que cada cliente configure suas proprias chaves por provedor.

### Story 5.1 - Catalogo de conectores no tenant
**Como** Admin Tenant  
**Quero** ver conectores disponiveis  
**Para** ativar apenas os provedores usados pelo meu restaurante.

Criterios de aceite:
- Tela lista conectores suportados.
- Estado de ativacao por conector visivel.
- Apenas Admin Tenant pode alterar configuracao.

### Story 5.2 - Cadastro e atualizacao de credenciais
**Como** Admin Tenant  
**Quero** cadastrar credenciais por conector  
**Para** habilitar a coleta de dados da minha operacao.

Criterios de aceite:
- Suporta tipos de credencial definidos no PRD.
- Campos sensiveis mascarados na UI.
- Credenciais armazenadas de forma segura.

### Story 5.3 - Teste de conexao e status da integracao
**Como** Admin Tenant  
**Quero** validar conexao antes de ativar  
**Para** evitar integracoes quebradas em producao.

Criterios de aceite:
- Acao de "Testar conexao" retorna resultado claro.
- Status padronizados exibidos (ativa, pendente, erro_auth, erro_rate_limit, desconectada).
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
- Rate limiting ativo.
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
- Dias 13-16: EPIC 5
- Dias 7-12 e 14-16: EPIC 6 (conectores secundarios)
- Dias 16-20: EPIC 7

---

## Backlog de Historias Prioritarias (MVP Piloto)

Prioridade P0:
- 1.1, 1.2, 1.3, 1.4
- 2.1, 2.2, 2.3, 2.4
- 3.1, 3.2, 3.3
- 4.1, 4.2, 4.3, 4.4, 4.5
- 5.1
- 5.2, 5.3
- 7.1, 7.2, 7.3

Prioridade P1:
- 5.4
- 6.1, 6.2, 6.3

