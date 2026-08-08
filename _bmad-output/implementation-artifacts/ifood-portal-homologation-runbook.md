# iFood Portal — Homologation Runbook (preparação controlada)

**Data:** 2026-08-08  
**Base de código:** `ab6f412` (`fix: support real ifood cancellation types`)  
**Classificação atual:** `READY_FOR_HOMOLOGATION` (não `READY_FOR_PRODUCTION`)  
**Escopo deste artefato:** plano verificável. **Não** executa deploy, push, migration em produção nem alteração de Swarm/DNS/Traefik/`.env.prod`.

Checklist operacional: [`ifood-portal-homologation-checklist.md`](./ifood-portal-homologation-checklist.md)  
Readiness: [`ifood-portal-homologation-readiness.md`](./ifood-portal-homologation-readiness.md)  
**Fase A2 — inspeção VPS (comandos manuais):** [`ifood-portal-vps-pre-deploy-inspection.md`](./ifood-portal-vps-pre-deploy-inspection.md)

---

## VPS PRE-DEPLOY INSPECTION (A2)

**Status:** procedimento preparado · **não executado** nesta story.

Antes de qualquer `stack deploy` / push que atualize storage:

1. Executar checklist **A2** no arquivo de checklist.  
2. Seguir comandos **somente leitura / backup** em [`ifood-portal-vps-pre-deploy-inspection.md`](./ifood-portal-vps-pre-deploy-inspection.md) sob o rótulo **`[VPS DataChef]`**.  
3. Gate crítico: diff do `docker-compose.prod.yml` da VPS vs commit `7c49817` — o CI **não** faz `git pull`; atualiza imagens GHCR e reutiliza o compose **já presente** em `~/datachef`.

### Entrypoint (A1) — classificação

`SAFE_FOR_HOMOLOGATION` — root só para `chown -R` de `/app/var/ifood_portal_uploads`; uvicorn como `appuser` uid 1000.

### Alembic

Head Portal: **`20260802_13`**. H1 + A1 **sem** migration nova.

---

## 1. Pré-requisitos

| Item | Evidência no repositório |
|------|--------------------------|
| Stack Swarm | `docker-compose.prod.yml` — `docker stack deploy -c docker-compose.prod.yml datachef` |
| CI/CD | `.github/workflows/deploy.yml` — build GHCR + SSH na VPS (`~/datachef`) |
| Domínios Traefik | Frontend `datachef.flowbee.com.br`; API `api-datachef.flowbee.com.br` |
| Rede | Overlay externa `FlowBeeNet` |
| PostgreSQL | **Externo** à stack (`DATABASE_URL` obrigatório; compose não sobe PG) |
| Réplicas | Backend e frontend: `replicas: 1` |
| Placement | **Nenhum** constraint no compose atual |
| Secrets Swarm | Comentados; app lê env (tipicamente via `.env.prod` no shell do deploy) |
| Código Portal | HEAD ≥ `ab6f412` (H1 cancelamentos fechado) |

**Ambiente alvo identificado:** VPS de produção FlowBee (host via secret CI `VPS_HOST`; **não** há no repo rótulo “Oracle” ou “Hetzner”). Diretório operacional documentado no workflow: `$HOME/datachef`.

**Risco:** não há staging separado no repositório. Homologação controlada no mesmo stack = **tenant de teste isolado** obrigatório; não misturar PII/cliente além das planilhas já aprovadas.

---

## 2. Arquitetura de deploy (como está hoje)

```text
GitHub Actions (push main)
  → build/push ghcr.io/caio-1990/datachef-backend:latest **e** `:<github.sha>`
  → build/push ghcr.io/caio-1990/datachef-frontend:latest **e** `:<github.sha>`
  → SSH VPS → ~/datachef
      → source .env.prod (se existir)
      → docker pull :latest
      → docker stack deploy … datachef
      → docker service update --force (cada serviço)
      → docker exec <backend> alembic upgrade head
```

> **P1 security (2026-08-08):** o workflow passa a publicar tag imutável `${{ github.sha }}` além de `latest`. O **deploy** na VPS ainda consome `:latest` até story dedicada trocar o compose/stack. Package manager frontend oficial: **npm** (`package-lock.json`).

| Serviço Swarm | Imagem | Porta interna | Traefik Host |
|---------------|--------|---------------|--------------|
| `datachef_datachef-backend` (nome lógico `datachef-backend`) | `ghcr.io/caio-1990/datachef-backend:latest` | 8000 | `api-datachef.flowbee.com.br` |
| `datachef_datachef-frontend` | `ghcr.io/caio-1990/datachef-frontend:latest` | 80 | `datachef.flowbee.com.br` |

Backend runtime: `python:3.12-slim`, usuário `appuser` **uid 1000**, `WORKDIR /app`, uvicorn `app.main:app`.  
Frontend: `nginx:alpine` servindo `dist` (sem volume em `/usr/share/nginx/html`).

**Storage Portal (Fase A1 — preparado no repositório, `NOT_DEPLOYED` na VPS):**
- Named volume lógico `ifood_portal_uploads` → `/app/var/ifood_portal_uploads` **somente** em `datachef-backend`.
- Env `IFOOD_PORTAL_UPLOAD_ROOT=/app/var/ifood_portal_uploads` (default no compose).
- Swarm materializa tipicamente `datachef_ifood_portal_uploads` (stack `datachef`).
- Entrypoint do backend faz `chown` do mount para `appuser` (uid 1000) antes do uvicorn.
- `KNOWN_LIMITATION_LOCAL_VOLUME_SWARM_NODE` — volume local ao node; sem placement constraint; 1 réplica.
- Frontend **sem** mount de uploads; nginx não serve o filesystem de imports.

---

## 3. `IFOOD_PORTAL_UPLOAD_ROOT`

| Aspecto | Valor real |
|---------|------------|
| Setting | `Settings.ifood_portal_upload_root` (`backend/app/core/settings.py`) |
| Default | `var/ifood_portal_uploads` (relativo → resolve para absoluto via `Path.resolve()`, CWD `/app` → **`/app/var/ifood_portal_uploads`**) |
| Env | `IFOOD_PORTAL_UPLOAD_ROOT` |
| Resolução | `resolve_upload_root` em `ifood_portal_path_security.py` (exige path absoluto **após** resolve) |
| Criação | `path.parent.mkdir(parents=True, exist_ok=True)` no upload service |
| Uso | upload, process/orchestrator, retention cleanup |

**Caminho recomendado no container (homologação/prod MVP):**

```text
IFOOD_PORTAL_UPLOAD_ROOT=/app/var/ifood_portal_uploads
```

(alinha ao default + `WORKDIR /app`; explícito e estável)

---

## 4. Volume persistente — configuração preparada (A1)

**Status:** preparado no Git · **`NOT_DEPLOYED`** na VPS.

Named volume (MVP Swarm, 1 réplica) — refletido em `docker-compose.prod.yml`:

```yaml
services:
  datachef-backend:
    environment:
      IFOOD_PORTAL_UPLOAD_ROOT: ${IFOOD_PORTAL_UPLOAD_ROOT:-/app/var/ifood_portal_uploads}
    volumes:
      - ifood_portal_uploads:/app/var/ifood_portal_uploads

volumes:
  ifood_portal_uploads:
```

### Backup futuro do volume (não executar agora)

```bash
# [VPS FlowBee — ~/datachef] — após deploy A1
VOL=datachef_ifood_portal_uploads
OUT="$HOME/datachef/backups/ifood_uploads_$(date -u +%Y%m%dT%H%M%SZ).tar.gz"
mkdir -p "$(dirname "$OUT")"
docker run --rm -v "${VOL}:/data:ro" -v "$(dirname "$OUT"):/backup" alpine \
  tar czf "/backup/$(basename "$OUT")" -C /data .
```

### Alternativa: bind mount

```yaml
volumes:
  - /home/<user>/datachef/data/ifood-imports:/app/var/ifood_portal_uploads
```

| Critério | Named volume | Bind mount |
|----------|--------------|------------|
| Simplicidade Swarm | Alta | Média |
| Backup explícito no host | Mais indireto | Mais direto |
| Migração de node | Risco (volume local ao node) | Risco (path do host) |

**Escolha DataChef A1:** **named volume** `ifood_portal_uploads`.

Smoke local (Docker Desktop, sem Swarm/VPS): `docker-compose.ifood-storage-smoke.yml` — write → novo container → verify no mesmo named volume.

### Risco Swarm / node (explícito)

> Com BackgroundTasks + storage local, **backend e volume precisam permanecer no mesmo node** no modelo atual.  
> `replicas: 1` sem placement constraint: Swarm pode reagendar em outro node → volume named local **não** segue → uploads “somem”.  
> Não há Redis/object storage nesta fase — **não** criar solução distribuída agora.

---

## 5. Variáveis de ambiente (iFood Portal)

Não alterar `.env.prod` nesta etapa. Valores recomendados para quando a homologação for executada:

| Variável | Existe | Default | Necessária prod | Valor recomendado (homolog) |
|----------|--------|---------|-----------------|------------------------------|
| `IFOOD_PORTAL_UPLOAD_ROOT` | Sim | `var/ifood_portal_uploads` | **Sim** (absoluto + volume) | `/app/var/ifood_portal_uploads` |
| `IFOOD_PORTAL_MAX_UPLOAD_BYTES` | Sim | `52428800` (50 MiB) | Recomendada | `52428800` (amostra financeiro ~3.2 MiB OK) |
| `IFOOD_PORTAL_RETENTION_COMPLETED_DAYS` | Sim | `30` | Opcional | `30` (não reduzir no smoke) |
| `IFOOD_PORTAL_RETENTION_COMPLETED_WITH_ERRORS_DAYS` | Sim | `30` | Opcional | `30` |
| `IFOOD_PORTAL_RETENTION_FAILED_DAYS` | Sim | `30` | Opcional | `30` |
| `IFOOD_PORTAL_RETENTION_CANCELLED_DAYS` | Sim | `7` | Opcional | `7` |
| `IFOOD_PORTAL_ORPHAN_FILE_RETENTION_HOURS` | Sim | `24` | Opcional | `24` |
| `IFOOD_PORTAL_STALE_LOCK_MINUTES` | Sim | `60` | Opcional | `60` |

Também necessárias ao stack (já usadas, **não** específicas do Portal): `DATABASE_URL`, `JWT_SECRET_KEY`, `ALLOWED_ORIGINS`, opcional `INTEGRATION_CREDENTIALS_FERNET_KEY`, `REFRESH_TOKEN_COOKIE_DOMAIN`.

`backend/.env.example` **não** lista ainda as vars `IFOOD_PORTAL_*` (gap documental; settings/código são a fonte).

---

## 6. Dependências de produção (imagens)

| Dependência | Onde |
|-------------|------|
| `python-multipart` | `backend/requirements.txt` |
| `openpyxl` | `backend/requirements.txt` |
| Demais Portal | mesma `requirements.txt` instalada no `backend/Dockerfile` (`pip install -r requirements.txt`) |

Não construir imagem nesta preparação.

---

## 7. Migrations (Alembic)

**Head real:** `20260802_13`  
**H1 (`ab6f412`):** **sem** migration nova (`cancellation_type` string já comporta `unknown`).

Cadeia iFood Portal (ordem):

1. `20260802_01` — stores  
2. `20260802_02` — store_external_identifiers  
3. `20260802_03` — ifood_portal_imports  
4. `20260802_04` — storage_key  
5. `20260802_05` — import_stores  
6. `20260802_06` — orders  
7. `20260802_07` — financial_entries  
8. `20260802_08` — cancellations  
9. `20260802_09` — orchestration lock  
10. `20260802_10` — retention fields  
11. `20260802_11` — financial analytics index  
12. `20260802_12` — cancellations analytics index  
13. `20260802_13` — operations analytics index  

### Procedimento seguro (homologação — NÃO executar agora)

1. Backup PostgreSQL (ver §8).  
2. Confirmar revision atual no container.  
3. `alembic upgrade head`.  
4. Validar `alembic current` = `20260802_13`.  
5. Health backend.  
6. Smoke.

**Falha:** **não** fazer downgrade automático em produção. Restaurar backup se migration corromper dados. Investigar logs; só então decidir.

---

## 8. Backup (antes da migration)

PostgreSQL é **externo** (URL em env). Estratégia conceitual:

```bash
# [VPS FlowBee — ~/datachef] — NÃO executar nesta preparação
# Ajustar host/db/user conforme DATABASE_URL real (não versionar credenciais)
pg_dump "$DATABASE_URL" -Fc -f "backups/datachef_pre_ifood_homolog_$(date -u +%Y%m%dT%H%M%SZ).dump"
```

Se `pg_dump` não estiver no host, usar cliente a partir de um container temporário com a mesma `DATABASE_URL`, ou o procedimento já usado operacionalmente pelo time (não documentado no repo — **confirmar no runbook de ops da VPS**).

---

## 9. Imagens e tags

| Imagem | Tag atual no compose/CI |
|--------|-------------------------|
| `ghcr.io/caio-1990/datachef-backend` | `latest` **e** `<github.sha>` (deploy ainda usa `latest`) |
| `ghcr.io/caio-1990/datachef-frontend` | `latest` **e** `<github.sha>` (deploy ainda usa `latest`) |

**Risco `latest` no deploy:** permanece até story de deploy/homologação; rollback pode usar a tag SHA já publicada no GHCR.

---

## 10. Rollback

| Camada | Estratégia |
|--------|------------|
| **Código** | Repin imagens para SHA/`latest` do commit estável anterior (`0445511` ou tag conhecida). Redeploy stack. Preferir tag imutável quando existir. |
| **Database** | Priorizar **restore do backup** pré-migration. Não assumir `alembic downgrade` em produção. |
| **Uploads** | Volume novo é independente do backup PG; rollback de código não apaga o volume (pode sobrar lixo de smoke — limpar via retention dry-run depois). |

---

## 11. Health checks (paths reais)

Base API: `https://api-datachef.flowbee.com.br`

| Check | Método | Path | Auth |
|-------|--------|------|------|
| Health geral | GET | `/api/health` | Não |
| Health Portal | GET | `/api/ifood-portal/health` | Sim (`ifood_portal:read`) |
| Modules | GET | `/api/ifood-portal/modules` | Sim (`ifood_portal:read`) |
| Auth smoke | GET | `/api/auth/me` | Sim (Bearer) |
| Overview | GET | `/api/ifood-portal/overview/summary?month_from=YYYY-MM&month_to=YYYY-MM` | Sim |

Frontend: `https://datachef.flowbee.com.br` (HTML/nginx 80).

---

## 12. Smoke técnico (pós-subida)

1. Backend `/api/health` → `{"status":"ok"}`  
2. Frontend abre  
3. Login funciona  
4. Banco acessível (login + modules)  
5. `alembic current` = `20260802_13`  
6. Menu iFood conforme perfil  
7. `/ifood/importacoes`  
8. `/ifood/visao-geral`  
9. Demais abas  
10. Upload root gravável (primeiro upload bem-sucedido ou `mkdir` no volume)

---

## 13. Smoke funcional (amostras locais — via UI)

**Não** versionar planilhas; **não** copiar para imagem/Git; enviar só pela UI após ambiente pronto. Sanidade da amostra conhecida (jul/2026):

### Pedidos (`pedidos.xlsx`)
- ~5043 válidas, `completed`, store mapeada  
- Validar: Operação, Entregas, Promoções, Visão Geral  

### Financeiro (`consiliacao.xlsx`)
- ~26531 processadas; maioria `linked`; status `completed` esperado  
- Validar: Financeiro, Visão Geral, Promoções financeiras  

### Cancelamentos (`cancelamento.xlsx`) — pós-H1
- 84 válidas; 0 rejeitadas por tipo; 48 total; 36 parcial; 84 exact  
- Validar: Cancelamentos, Visão Geral  

**Durante jobs:** não redeploy enquanto status = `processing` (BackgroundTasks).

---

## 14. Mapping de store

1. Preferir identificador existente (`store_external_identifiers`, provider `ifood`, mesmo `external_id`).  
2. Se import cair em `awaiting_store_mapping` → UI Admin/Dev: mapear para store interna **existente** (sem duplicar).  
3. Evitar SQL manual; só documentar emergência se UI falhar.

---

## 15. Persistência (obrigatório antes de production-ready)

1. Upload pequeno  
2. Confirmar arquivo/processamento  
3. Restart controlado do serviço backend (`docker service update --force …`) **após** terminal state  
4. Confirmar arquivo ainda no volume  
5. Importação ainda consultável na UI/API  

---

## 16. BackgroundTasks

Jobs de parse rodam in-process. Reinício do container durante `processing` → risco de perda/lock stale.  
Homologação: aguardar `completed` / `completed_with_errors` / `failed`.  
Release lock: `POST /api/ifood-portal/maintenance/imports/{import_id}/release-stale-lock` (somente `system:admin`).

---

## 17. Retention

Defaults §5. Não reduzir retenção só para testar. Não limpar smoke imediatamente.

Contrato real (body JSON, **não** query):

```http
POST /api/ifood-portal/maintenance/cleanup
Authorization: Bearer <Dev Global>
Content-Type: application/json

{"dry_run": true, "limit": 100}
```

Permissão: `Permission.SYSTEM_ADMIN` (Dev Global).

---

## 18. RBAC (smoke por perfil)

| Perfil | Importar | Analytics Portal | Maintenance cleanup |
|--------|----------|------------------|---------------------|
| Dev Global | Sim | Sim | Sim |
| Admin Tenant | Sim | Sim | Não |
| Diretoria / Gerência | Não | Sim | Não |
| Operacional | Não (fora do módulo) | Não | Não |

---

## 19. Segurança do smoke

- Tenant de teste isolado se ambiente = produção compartilhada  
- Sem screenshots/logs com PII  
- Sem dumps no Git  
- Amostras só via UI; permanecem fora de Git/imagem/dirs públicos  

---

## 20. Fases da homologação

| Fase | Conteúdo |
|------|----------|
| **A — Pré-deploy** | Backup; vars; volume (diff); imagem SHA; checklist |
| **B — Deploy técnico** | Aplicar compose/vars; migration; services; health |
| **C — Smoke funcional** | Pedidos → Financeiro → Cancelamentos |
| **D — Analytics** | Visão Geral, Operação, Financeiro, Cancelamentos, Entregas, Promoções |
| **E — Persistência** | Restart + volume |
| **F — Aceite** | Checklist; issues; aprovação humana |

---

## 21. Critérios de aceite (homologação)

### Técnico
- Alembic head `20260802_13`  
- Backend/frontend healthy  
- Volume persistente montado e gravável (uid 1000)  
- Sem 5xx inesperados no smoke  

### Imports
- Três tipos processados; sem erro estrutural inesperado  

### Analytics
- Páginas carregam; filtros OK; métricas principais coerentes com amostra  

### Segurança
- RBAC conforme matriz; isolamento de tenant; sem path/PII em erros  

### Operacional
- Restart preserva uploads; retention `dry_run=true` OK; jobs sem reinício no meio  

---

## 22. `READY_FOR_HOMOLOGATION` vs `READY_FOR_PRODUCTION`

| | Homologation-ready (atual) | Production-ready (futuro) |
|--|----------------------------|---------------------------|
| Significado | Pode validar com volume + smoke controlado | Operar com confiança sob falha/reinício |
| Jobs | BackgroundTasks aceitável com disciplina | Durabilidade (worker/fila) **recomendado → obrigatório** para escala |
| Storage | Volume local MVP | Object storage **recomendado** (S3/compat) |
| Redis/worker | Ausente OK na homolog | **Recomendado** para locks/fila |
| Backup/restore | Plano + dump pré-migration | Restore **testado** |
| Observabilidade | Logs básicos | Métricas/alertas de import |
| Tags imagem | `latest` (risco) | Tags imutáveis |
| Rollback | Documentado | Ensaiado |

Homologação bem-sucedida **não** promove automaticamente a `READY_FOR_PRODUCTION`.

---

## 23. Comandos de referência (NÃO executar nesta preparação)

### Conferir stack / serviços

```bash
# [VPS FlowBee — ~/datachef]
docker stack services datachef
docker service ps datachef_datachef-backend --no-trunc
```

### Migration (após backup)

```bash
# [VPS FlowBee]
BACKEND_CID="$(docker ps -q -f name=datachef_backend | head -n1)"
docker exec "$BACKEND_CID" alembic current
docker exec "$BACKEND_CID" alembic upgrade head
docker exec "$BACKEND_CID" alembic current
```

### Health

```bash
# [PowerShell Windows] ou qualquer cliente HTTP
curl -sS https://api-datachef.flowbee.com.br/api/health
# autenticado:
curl -sS -H "Authorization: Bearer <TOKEN>" https://api-datachef.flowbee.com.br/api/ifood-portal/health
curl -sS -H "Authorization: Bearer <TOKEN>" https://api-datachef.flowbee.com.br/api/ifood-portal/modules
```

### Retention dry-run

```bash
# [PowerShell Windows / cliente HTTP]
curl -sS -X POST https://api-datachef.flowbee.com.br/api/ifood-portal/maintenance/cleanup \
  -H "Authorization: Bearer <DEV_GLOBAL_TOKEN>" \
  -H "Content-Type: application/json" \
  -d "{\"dry_run\":true,\"limit\":100}"
```

### Deploy local de referência (não é o alvo)

```bash
# [Docker Desktop Local] — fora do escopo de homologação VPS
docker compose -f docker-compose.dev.yml up
```

---

## 24. Próximos passos (fora desta execução)

1. Aplicar diff de volume + env no compose da VPS (janela controlada).  
2. Backup PG → migration se necessário → redeploy com código ≥ `ab6f412`.  
3. Executar checklist completo.  
4. Só então discutir gaps de production-ready (worker, object storage, tags imutáveis).
