# DataChef - Epicos e Historias Frontend (Fase 1)

## Escopo Frontend

Este backlog contem apenas entregas de interface, experiencia do usuario e consumo de APIs para analytics da Fase 1.

Alinhamento: `prd.md` (CS-01 a CS-06, jornadas J1-J5).

Fora deste documento:
- implementacao de conectores,
- persistencia,
- autenticacao no backend,
- hardening de infraestrutura.

---

## FE-EPIC 1 - Fundacao de UI e Navegacao

### FE-Story 1.1 - Estrutura base da aplicacao
**Como** usuario do sistema  
**Quero** uma estrutura de layout consistente  
**Para** navegar com clareza entre modulos analiticos.

Criterios de aceite:
- Layout base padronizado (header, menu, conteudo).
- Tema e identidade visual mantidos conforme mock aprovado.
- Estados de loading e erro globais definidos.

### FE-Story 1.2 - Navegacao por abas do produto
**Como** usuario autenticado  
**Quero** navegar por Dashboard, Pedidos, Analise de Vendas, Cancelamentos, Performance, Logistica e Configuracoes  
**Para** acessar cada dominio funcional rapidamente.

Criterios de aceite:
- Rotas das abas implementadas; **Integracoes** apenas para Dev/Admin Global.
- **Configuracoes** (`/configuracoes`) com abas Usuarios, Perfis e Tenants (Tenants so global).
- Legado `/usuarios` redireciona para Configuracoes.
- Destaque de rota ativa funcionando.
- Controle de acesso por perfil refletido no menu.

---

## FE-EPIC 2 - Dashboard (Visao Geral)

### FE-Story 2.1 - Cards de KPIs principais
**Como** diretoria/gerencia  
**Quero** ver KPIs principais no topo do dashboard  
**Para** ter leitura executiva imediata (CS-01).

Criterios de aceite:
- Exibe faturamento bruto, liquido, comissao, ticket medio, volume e cancelamento.
- Primeira linha de cards com paleta/cores alinhadas a Logistica.
- Formato numerico padronizado (moeda, percentual, inteiros).
- Estado vazio e estado de erro previstos.

### FE-Story 2.2 - Filtros globais
**Como** usuario analitico  
**Quero** filtrar por periodo e canal  
**Para** analisar cenarios especificos da operacao.

Criterios de aceite:
- Filtros: hoje, 7 dias, 30 dias, personalizado.
- Datas enviadas a API em fuso de relatorios (`America/Sao_Paulo` via `reportingDates.ts`).
- Filtro por canal aplicado em todos os widgets da tela.
- Persistencia de filtro durante navegacao entre abas.

### FE-Story 2.3 - Snapshot de status operacional
**Como** gerente operacional  
**Quero** ver contagem atual por status  
**Para** identificar gargalos em tempo quase real.

Criterios de aceite:
- Exibe aguardando_inicio, em_andamento, liberado_entrega, entregue e cancelado.
- Atualiza via polling REST a cada 15 segundos.
- Sem acao transacional de mudar status na Fase 1.

Decisao tecnica:
- Para a Fase 1, usar polling REST (nao WebSocket) para reduzir complexidade operacional.
- Reavaliar WebSocket na Fase 2 caso a frequencia/volume exija push em tempo real.

### FE-Story 2.4 - Top produtos com crescimento
**Como** diretoria/gerencia  
**Quero** ver coluna de crescimento na tabela de top produtos  
**Para** comparar com o periodo anterior equivalente em calendario.

Criterios de aceite:
- Coluna **Cresc.** exibe `growth_pct` de receita (ou quantidade conforme coluna).
- Tratamento de divisao por zero / sem periodo anterior (ex.: `—` ou 0%).

---

## FE-EPIC 3 - Abas Analiticas

### FE-Story 3.1 - Aba Pedidos
**Como** gerencia  
**Quero** visualizar volume e distribuicao de pedidos  
**Para** acompanhar comportamento operacional.

Criterios de aceite:
- Grafico de volume temporal.
- Distribuicao por status.
- Grafico **pedidos por dia da semana** (`weekday_distribution` da API de pedidos).
- Filtros globais aplicados na aba.

### FE-Story 3.2 - Aba Analise de Vendas
**Como** diretoria  
**Quero** analisar receita e ticket por canal  
**Para** orientar decisoes comerciais.

Criterios de aceite:
- Receita por canal.
- Ticket medio por canal.
- Top itens por volume/receita quando disponivel.

### FE-Story 3.3 - Aba Cancelamentos
**Como** gerencia  
**Quero** monitorar taxa e impacto de cancelamentos  
**Para** reduzir perdas.

Criterios de aceite:
- Taxa de cancelamento por canal.
- Evolucao temporal de cancelamentos.
- Impacto financeiro agregado.

### FE-Story 3.4 - Aba Performance
**Como** gerencia operacional  
**Quero** visualizar indicadores de performance da operacao/cozinha  
**Para** identificar gargalos e variacao por horario.

Criterios de aceite:
- Distribuicao por status operacional.
- Tempos medios entre etapas quando houver timestamps.
- Recorte por horario e canal.
- Mapa de calor por mesa do salao quando houver `table_number` em pedidos Saipos (via `GET /api/analytics/table-heatmap`).

### FE-Story 3.5 - Aba Logistica
**Como** gerencia  
**Quero** KPIs e entregas em andamento  
**Para** acompanhar delivery sem alterar registros (RF-09).

Criterios de aceite:
- Cards de KPI com estilo visual consistente com Dashboard.
- Ranking de motoboys e lista com filtro `status=in_progress`.
- Contrato conforme `docs/api-contracts.md` secao 6.

---

## FE-EPIC 4 - Modulo Integracoes (UI — Dev/Admin Global)

### FE-Story 4.1 - Catalogo de conectores
**Como** Dev/Admin Global  
**Quero** visualizar provedores, credenciais e saude por tenant  
**Para** operar integracoes do piloto (J1).

Criterios de aceite:
- Pagina Integracoes inacessivel a outros perfis (rota + item de menu).
- Lista de conectores renderiza nome, status e ultima sincronizacao.
- Estado visual padronizado (ativa, pendente, erro_auth, erro_rate_limit, desconectada).

### FE-Story 4.2 - Formulario de credenciais
**Como** Dev/Admin Global  
**Quero** cadastrar/editar credenciais por conector  
**Para** habilitar coleta de dados do tenant.

Criterios de aceite:
- Formulario suporta API key, client id/secret, token e webhook secret (incl. Saipos JWT).
- Campos sensiveis mascarados.
- Feedback de sucesso/erro claro ao salvar.

### FE-Story 4.3 - Teste de conexao
**Como** Dev/Admin Global  
**Quero** testar credenciais antes de ativar  
**Para** evitar integracao quebrada.

Criterios de aceite:
- Botao de teste disponivel por conector.
- Resultado de teste exibido com mensagem acionavel.
- Status atualizado apos resposta do backend.

---

## FE-EPIC 5 - Configuracoes (Tenants, Usuarios e Perfis)

### FE-Story 5.1 - Gestao de usuarios do tenant
**Como** Admin Tenant  
**Quero** cadastrar e editar usuarios internos  
**Para** controlar acesso da equipe (J2).

Criterios de aceite:
- Aba Usuarios em Configuracoes: criacao, edicao e inativacao.
- Perfis permitidos: Diretoria, Gerencia, Operacional (nao criar outro Admin Tenant).
- Lista com busca/filtro simples.

### FE-Story 5.2 - Provisionamento de tenants (global)
**Como** Dev/Admin Global  
**Quero** criar tenant e administrador inicial na mesma acao  
**Para** onboarding de novo restaurante (J1).

Criterios de aceite:
- Aba Tenants com formulario nome, slug, e-mail/senha/nome do admin.
- Chamada `POST /api/tenants` (ou provision) com feedback de sucesso/erro.
- Listagem de tenants existentes.

### FE-Story 5.3 - Experiencia baseada em permissao ✅ (entregue)
**Como** usuario com perfil especifico  
**Quero** ver apenas telas e acoes permitidas  
**Para** operar sem exposicao indevida de dados (J3-J5).

Criterios de aceite:
- Menu filtrado por `allowed_routes` de `GET /api/permissions/me`.
- `RouteGuard` em rotas protegidas; acesso negado redireciona para `/pedidos`.
- Submenu Analises mostra apenas rotas permitidas (Operacional: somente Performance).
- Matriz fixa documentada em `access-control-matrix.md` (sem UI de edicao por tenant).

### FE-Story 5.4 - Login e identidade visual ✅ (entregue)
**Como** usuario  
**Quero** uma tela de login moderna e clara  
**Para** confiar na plataforma ao acessar o painel.

Criterios de aceite:
- Layout 2 colunas (desktop): branding + formulario.
- Cores primarias `#FF6B35`, tipografia Inter, componentes shadcn.
- Toggle mostrar/ocultar senha; opcao "Lembrar de mim" (e-mail local).
- Loading no botao; validacao visual de campos; sem link "Esqueceu a senha?".
- Fluxo de login, redirect e `must_change_password` preservados.

### FE-Story 5.5 - Troca de senha obrigatoria ✅ (entregue)
**Como** usuario com senha inicial ou redefinida  
**Quero** definir uma nova senha antes de usar o sistema  
**Para** cumprir politica de seguranca.

Criterios de aceite:
- Rota `/trocar-senha` bloqueia painel ate concluir troca.
- Lista de requisitos de senha alinhada ao backend.
- `POST /api/auth/change-password` e refresh de sessao apos sucesso.

---

## Priorizacao Frontend

P0:
- FE-1.1, FE-1.2
- FE-2.1, FE-2.2, FE-2.3, FE-2.4
- FE-3.1, FE-3.2, FE-3.3, FE-3.4, FE-3.5
- FE-4.1, FE-4.2, FE-4.3
- FE-5.1, FE-5.2, FE-5.3, FE-5.4, FE-5.5

P1:
- (reservado — evolucoes de Configuracoes)
