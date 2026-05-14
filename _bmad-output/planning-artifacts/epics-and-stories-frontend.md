# DataChef - Epicos e Historias Frontend (Fase 1)

## Escopo Frontend

Este backlog contem apenas entregas de interface, experiencia do usuario e consumo de APIs para analytics da Fase 1.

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
**Quero** navegar por Dashboard, Pedidos, Analise de Vendas, Cancelamentos, Performance, Integracoes e Usuarios  
**Para** acessar cada dominio funcional rapidamente.

Criterios de aceite:
- Rotas das abas implementadas.
- Destaque de rota ativa funcionando.
- Controle de acesso por perfil refletido na exibicao de menu.

---

## FE-EPIC 2 - Dashboard (Visao Geral)

### FE-Story 2.1 - Cards de KPIs principais
**Como** diretoria/gerencia  
**Quero** ver KPIs principais no topo do dashboard  
**Para** ter leitura executiva imediata.

Criterios de aceite:
- Exibe faturamento bruto, liquido, comissao, ticket medio, volume e cancelamento.
- Formato numerico padronizado (moeda, percentual, inteiros).
- Estado vazio e estado de erro previstos.

### FE-Story 2.2 - Filtros globais
**Como** usuario analitico  
**Quero** filtrar por periodo e canal  
**Para** analisar cenarios especificos da operacao.

Criterios de aceite:
- Filtros: hoje, 7 dias, 30 dias, personalizado.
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

---

## FE-EPIC 3 - Abas Analiticas

### FE-Story 3.1 - Aba Pedidos
**Como** gerencia  
**Quero** visualizar volume e distribuicao de pedidos  
**Para** acompanhar comportamento operacional.

Criterios de aceite:
- Grafico de volume temporal.
- Distribuicao por status.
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
- Mapa de calor por mesa do salão quando houver `table_number` em pedidos Saipos (via `GET /api/analytics/table-heatmap`).

---

## FE-EPIC 4 - Modulo Integracoes (UI Self-service)

### FE-Story 4.1 - Catalogo de conectores
**Como** Admin Tenant  
**Quero** visualizar provedores disponiveis e seus estados  
**Para** administrar integracoes do meu restaurante.

Criterios de aceite:
- Lista de conectores renderiza nome, status e ultima sincronizacao.
- Estado visual padronizado (ativa, pendente, erro_auth, erro_rate_limit, desconectada).
- Acao de visualizar detalhes por conector.

### FE-Story 4.2 - Formulario de credenciais
**Como** Admin Tenant  
**Quero** cadastrar/editar credenciais por conector  
**Para** habilitar coleta de dados de forma autonoma.

Criterios de aceite:
- Formulario suporta API key, client id/secret, token e webhook secret.
- Campos sensiveis mascarados.
- Feedback de sucesso/erro claro ao salvar.

### FE-Story 4.3 - Teste de conexao
**Como** Admin Tenant  
**Quero** testar credenciais antes de ativar  
**Para** evitar integracao quebrada.

Criterios de aceite:
- Botao de teste disponivel por conector.
- Resultado de teste exibido com mensagem acionavel.
- Status atualizado apos resposta do backend.

---

## FE-EPIC 5 - Usuarios e Permissoes (UI)

### FE-Story 5.1 - Gestao de usuarios do tenant
**Como** Admin Tenant  
**Quero** cadastrar e editar usuarios  
**Para** controlar acesso da equipe.

Criterios de aceite:
- Criacao, edicao e inativacao de usuario pela interface.
- Associacao de perfil no cadastro.
- Lista de usuarios com busca/filtro simples.

### FE-Story 5.2 - Experiencia baseada em permissao
**Como** usuario com perfil especifico  
**Quero** ver apenas telas e acoes permitidas  
**Para** operar sem exposicao indevida de dados.

Criterios de aceite:
- Itens de menu bloqueados nao aparecem (ou ficam desabilitados conforme padrao definido).
- Rotas sem permissao redirecionam com mensagem apropriada.
- Dados sensiveis respeitam perfil ao renderizar.

---

## Priorizacao Frontend

P0:
- FE-1.1, FE-1.2
- FE-2.1, FE-2.2, FE-2.3
- FE-3.1, FE-3.2, FE-3.3, FE-3.4
- FE-4.2, FE-4.3
- FE-5.2

P1:
- FE-4.1
- FE-5.1

