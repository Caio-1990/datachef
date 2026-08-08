# iFood Portal — Checklist de homologação controlada

**Uso:** marcar durante a execução real (Fases A–F).  
**Base:** `7c49817` (A1 storage) · Runbook: [`ifood-portal-homologation-runbook.md`](./ifood-portal-homologation-runbook.md) · Pré-deploy VPS: [`ifood-portal-vps-pre-deploy-inspection.md`](./ifood-portal-vps-pre-deploy-inspection.md)  
**Ambiente:** **[VPS DataChef]** (`~/datachef`) · API `api-datachef.flowbee.com.br` · Web `datachef.flowbee.com.br`

Não versionar planilhas, secrets, dumps ou PII.

---

## Fase A — Pré-deploy

### A2 — VPS PRE-DEPLOY INSPECTION (manual; NOT executed in repo story)

Procedimento completo: [`ifood-portal-vps-pre-deploy-inspection.md`](./ifood-portal-vps-pre-deploy-inspection.md)

- [ ] Estado da stack capturado (`docker stack services` / `service ps`)
- [ ] Digest backend capturado (para rollback)
- [ ] Digest frontend capturado
- [ ] Compose atual da VPS salvo (`docker-compose.prod.yml.backup-YYYYMMDD-HHMMSS`)
- [ ] `.env.prod` salvo em `~/backups/datachef/` (sem cat / sem Git)
- [ ] Backup PostgreSQL feito (`pg_dump -Fc` — ver procedimento)
- [ ] Alembic `current` conhecido
- [ ] Alembic head conhecido (`20260802_13`)
- [ ] Espaço em disco validado (`df -h`, `docker system df`)
- [ ] Nodes Swarm conhecidos (`docker node ls` + node do backend)
- [ ] Volume `datachef_ifood_portal_uploads` ainda não criado **ou** estado conhecido
- [ ] Diff compose VPS × Git `7c49817` revisado (gate crítico)
- [ ] Rollback definido (digest + backup compose)
- [ ] Confirmado: CI **não** faz `git pull`; compose na VPS é arquivo operacional

### A1 — Storage (repo preparado; VPS ainda NOT_DEPLOYED)

- [x] Compose no Git com named volume `ifood_portal_uploads` → `/app/var/ifood_portal_uploads` (backend only)
- [x] `IFOOD_PORTAL_UPLOAD_ROOT` no compose / `.env.example`
- [x] Entrypoint backend garante ownership uid **1000** no mount
- [x] Smoke local named volume (write → recreate → verify) — ver `docker-compose.ifood-storage-smoke.yml`
- [ ] **VPS:** volume existe (`datachef_ifood_portal_uploads` ou equivalente)
- [ ] **VPS:** backend monta o volume
- [ ] **VPS:** path gravável (`IFOOD_PORTAL_UPLOAD_ROOT`)
- [ ] **VPS:** env aponta para `/app/var/ifood_portal_uploads`
- [ ] **VPS:** restart/redeploy preserva arquivo
- [ ] **VPS:** cleanup dry-run funciona

### Demais pré-deploy

- [ ] HEAD/código-alvo confirmado (≥ commit A1 storage)
- [ ] Backup PostgreSQL criado e caminho/local anotado (fora do Git)
- [ ] `.env.prod` na VPS inclui `IFOOD_PORTAL_UPLOAD_ROOT` se override necessário (sem commit)
- [ ] Demais `IFOOD_PORTAL_*` revisadas (defaults OK se omitidas)
- [ ] Tenant de teste isolado definido (se stack = produção compartilhada)
- [ ] Usuários smoke disponíveis: Dev Global, Admin Tenant, Diretoria/Gerência, Operacional
- [ ] Amostras locais prontas **fora do Git** (`pedidos`, `consiliacao`, `cancelamento`)
- [ ] Janela sem deploy concorrente acordada
- [ ] Tag imutável desejável anotada (pipeline publica `:${{ github.sha }}`; deploy ainda puxa `latest`)
- [ ] Package manager frontend: **npm** + `package-lock.json`

---

## Fase B — Deploy técnico

- [ ] Compose/vars/volume aplicados na VPS (fora desta preparação documental)
- [ ] Imagens pulladas / stack atualizado
- [ ] `alembic current` registrado **antes** do upgrade
- [ ] `alembic upgrade head` executado
- [ ] `alembic current` = `20260802_13`
- [ ] Serviço backend 1/1 running no node esperado (volume local)
- [ ] Serviço frontend 1/1 running
- [ ] `GET /api/health` → ok
- [ ] Login + `GET /api/auth/me` ok
- [ ] `GET /api/ifood-portal/health` (auth) ok · `imports_enabled` true
- [ ] `GET /api/ifood-portal/modules` ok

---

## Fase C — Smoke funcional (imports)

### Mapping

- [ ] Store interna existente identificada
- [ ] Provider `ifood` + external ID reutilizado (sem store duplicada)
- [ ] Mapping via UI se `awaiting_store_mapping`

### Pedidos

- [ ] Upload via UI (`/ifood/importacoes`)
- [ ] Aguardar estado terminal (**sem** redeploy durante `processing`)
- [ ] ~5043 válidas / `completed` (sanity amostra)
- [ ] Store mapeada corretamente

### Financeiro

- [ ] Upload via UI
- [ ] Estado terminal
- [ ] ~26531 processadas; maioria linked (sanity)
- [ ] Sem erro estrutural inesperado

### Cancelamentos

- [ ] Upload via UI
- [ ] Estado terminal
- [ ] 84 válidas · 0 rejeições por tipo · 48 total · 36 parcial · 84 exact (sanity pós-H1)

---

## Fase D — Analytics

- [ ] `/ifood/visao-geral` — coerente com imports
- [ ] `/ifood/operacao`
- [ ] `/ifood/financeiro`
- [ ] `/ifood/cancelamentos` (total/parcial; matching)
- [ ] `/ifood/entregas`
- [ ] `/ifood/promocoes`
- [ ] Filtros de período/loja funcionam
- [ ] Sem 5xx inesperados

---

## Fase E — Persistência e retenção

- [ ] Upload pequeno de teste (ou reusar import) concluído
- [ ] Restart/redeploy controlado do **backend** após terminal state
- [ ] Arquivo ainda presente no volume
- [ ] Importação ainda consultável na UI/API
- [ ] `POST /api/ifood-portal/maintenance/cleanup` com `{"dry_run":true}` (Dev Global)
- [ ] Nenhum cleanup destrutivo no smoke imediato

---

## Fase F — RBAC, segurança e aceite

### RBAC

- [ ] Dev Global: importa + lê + maintenance
- [ ] Admin Tenant: importa + lê; sem maintenance
- [ ] Diretoria/Gerência: lê analytics; **não** importa
- [ ] Operacional: **sem** acesso ao módulo iFood

### Segurança

- [ ] Tenant isolation ok (sem vazamento cross-tenant)
- [ ] Sem PII em logs/screenshots do smoke
- [ ] Planilhas não entraram no Git/imagem/dirs públicos

### Aceite

- [ ] Critérios técnicos do runbook atendidos
- [ ] Critérios de import/analytics atendidos
- [ ] Issues abertos documentados (se houver)
- [ ] Homologação **aprovada** / **reprovada** (assinatura humana)
- [ ] Classificação permanece `READY_FOR_HOMOLOGATION` até gaps de produção (worker, object storage, tags imutáveis, restore testado) — **não** promover a production-ready só com este smoke

---

## Registro rápido (preencher na execução)

| Campo | Valor |
|-------|-------|
| Data/hora início (UTC) | |
| Executor | |
| Commit/imagem | |
| Alembic antes → depois | |
| Node id backend | |
| Resultado Pedidos | |
| Resultado Financeiro | |
| Resultado Cancelamentos | |
| Persistência OK? | |
| Decisão final | Aprovado / Reprovado |
| Observações | |
