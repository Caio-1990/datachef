# iFood Portal — VPS Pre-Deploy Inspection (Fase A2)

**Data:** 2026-08-08  
**Base Git:** `7c49817` (`chore: prepare persistent storage for ifood portal`)  
**Ambiente alvo:** **[VPS DataChef]** — diretório operacional `~/datachef` (host via secret CI `VPS_HOST`; stack Swarm `datachef`; Traefik/`FlowBeeNet`; domínios `datachef.flowbee.com.br` / `api-datachef.flowbee.com.br`)  
**Modo desta story:** **somente documentação**. Nenhum comando abaixo foi executado contra produção nesta etapa.

**Status:** `NOT_DEPLOYED` · `INSPECTION_PENDING` (operador deve executar na VPS)

Artefatos relacionados:
- Runbook: [`ifood-portal-homologation-runbook.md`](./ifood-portal-homologation-runbook.md)
- Checklist: [`ifood-portal-homologation-checklist.md`](./ifood-portal-homologation-checklist.md)

---

## 1. Revisão A1 (repositório)

| Artefato | Conteúdo relevante | Secrets versionados? |
|----------|--------------------|----------------------|
| `docker-compose.prod.yml` | Volume + `IFOOD_PORTAL_*`; `${DATABASE_URL}` / `${JWT_SECRET_KEY}` via interpolação | **Não** (só placeholders) |
| `docker-compose.prod.example.yml` | Alinhado ao prod | **Não** |
| `backend/Dockerfile` | `USER root` + entrypoint; `appuser` uid 1000 | **Não** |
| `backend/docker-entrypoint.sh` | `chown -R` upload root → `runuser -u appuser` | **Não** |
| `backend/.env.example` | Defaults Portal documentados | **Não** (sem credenciais reais) |
| `.gitignore` | `.env.prod`, `*.dump`, `*.backup` | OK |
| Smoke local | `docker-compose.ifood-storage-smoke.yml` | N/A |

---

## 2. Entrypoint — classificação de segurança

| Item | Valor |
|------|--------|
| Usuário inicial da imagem | **root** (`USER root` no Dockerfile) |
| Quando age como root | Só no start: `mkdir -p` + `chown -R appuser:appuser "$UPLOAD_ROOT"` se `id -u == 0` |
| Path do chown | `${IFOOD_PORTAL_UPLOAD_ROOT:-/app/var/ifood_portal_uploads}` |
| Recursivo? | **Sim** (`chown -R`) |
| Escopo | **Somente** o upload root (não `/`, não home, não `/app` inteiro) |
| Usuário final | `appuser` via `runuser -u appuser -- "$@"` |
| Processo FastAPI | uvicorn sob **uid 1000** |
| Classificação | **`SAFE_FOR_HOMOLOGATION`** |

**Notas (não bloqueantes):**
- `chown -R` a cada start pode ficar lento se o volume crescer muito (retenção) — monitorar pós-homolog.
- Janela root no entrypoint é mínima e limitada ao diretório de uploads.

---

## 3. Compose novo vs arquitetura conhecida

### Preservado

- Services: `datachef-backend`, `datachef-frontend`
- Network externa `FlowBeeNet`
- Traefik labels / hosts / TLS / certresolver
- Portas internas 8000 / 80
- `replicas: 1`, `restart_policy: on-failure`
- Imagens `ghcr.io/caio-1990/datachef-*:latest`
- `DATABASE_URL` / `JWT_SECRET_KEY` via env (não inline)
- Sem healthcheck no compose (já era assim)
- Sem placement constraint (já era assim)

### Alterações A1 (relacionadas ao objetivo)

- `IFOOD_PORTAL_UPLOAD_ROOT` / `IFOOD_PORTAL_MAX_UPLOAD_BYTES`
- `volumes:` no backend + `volumes.ifood_portal_uploads`
- Comentários Swarm / known limitation

### Alterações não relacionadas ao volume

- **Nenhuma** mudança de domínio, rede, Traefik rule, réplicas, ou image repo.
- **Mudança operacional crítica (não de YAML runtime):** `docker-compose.prod.yml` passou de **gitignored** → **versionado**. A VPS **não** recebe esse arquivo automaticamente no CI (ver §4).

**Risco antes de deploy:** sobrescrever o compose da VPS sem diff → perda de customizações locais (se houver).

---

## 4. Como a VPS é atualizada hoje (CRÍTICO)

Do `.github/workflows/deploy.yml` (push `main`):

1. Build/push GHCR `:latest` + `:${{ github.sha }}`
2. SSH → `cd "${HOME}/datachef"`
3. `source .env.prod` (se existir)
4. `docker pull …:latest`
5. `docker stack deploy -c docker-compose.prod.yml datachef`
6. `docker service update --force` em cada serviço
7. `alembic upgrade head` no container backend

**Consequências:**

- `~/datachef` é diretório **operacional**; o workflow **não** faz `git pull` do monorepo.
- O compose usado no deploy é o arquivo **já presente na VPS**, não o do commit Git automaticamente.
- Imagem nova (com entrypoint) pode subir **sem** volume se o compose da VPS ainda for o antigo.
- Antes do próximo deploy de storage: **atualizar manualmente** o compose na VPS após backup + diff.

---

## 5. Procedimento manual — [VPS DataChef]

> Executar **somente** quando o operador estiver na VPS.  
> Todos os blocos abaixo são **read-only** ou **backup local** (não alteram stack/imagens nesta fase A2).

### 5.1 Inspeção da stack e Git local (se houver)

```bash
# [VPS DataChef]
cd ~/datachef
pwd
ls -la
# Se for clone Git (pode não ser):
git rev-parse --is-inside-work-tree 2>/dev/null || echo "NOT_A_GIT_WORKTREE"
git status -sb 2>/dev/null || true
git rev-parse --short HEAD 2>/dev/null || true

docker stack services datachef
docker service ps datachef_datachef-backend --no-trunc
docker service ps datachef_datachef-frontend --no-trunc
```

### 5.2 Réplicas / node / inspect (sanitizado)

```bash
# [VPS DataChef]
docker service inspect datachef_datachef-backend \
  --format 'replicas={{.Spec.Mode.Replicated.Replicas}} image={{.Spec.TaskTemplate.ContainerSpec.Image}} restart={{.Spec.TaskTemplate.RestartPolicy.Condition}}'
docker service ps datachef_datachef-backend --format '{{.Name}} {{.Node}} {{.CurrentState}} {{.Image}}'
docker node ls
```

### 5.3 Imagem real em execução (tag + digest)

```bash
# [VPS DataChef]
BACKEND_CID="$(docker ps -q -f name=datachef_backend | head -n1)"
FRONTEND_CID="$(docker ps -q -f name=datachef_frontend | head -n1)"
echo "BACKEND_CID=${BACKEND_CID:-NONE}"
echo "FRONTEND_CID=${FRONTEND_CID:-NONE}"

# Image ID / RepoDigests (registrar para rollback)
docker inspect "$BACKEND_CID" --format 'Backend Image={{.Config.Image}} ID={{.Image}}'
docker image inspect "$(docker inspect "$BACKEND_CID" --format '{{.Image}}')" \
  --format '{{range .RepoTags}}TAG={{.}}{{println}}{{end}}{{range .RepoDigests}}DIGEST={{.}}{{println}}{{end}}'

docker inspect "$FRONTEND_CID" --format 'Frontend Image={{.Config.Image}} ID={{.Image}}'
docker image inspect "$(docker inspect "$FRONTEND_CID" --format '{{.Image}}')" \
  --format '{{range .RepoTags}}TAG={{.}}{{println}}{{end}}{{range .RepoDigests}}DIGEST={{.}}{{println}}{{end}}'
```

Registrar em local seguro (fora do Git):

```text
BACKEND_DIGEST=...
FRONTEND_DIGEST=...
BACKEND_IMAGE_ID=...
CAPTURED_AT_UTC=...
```

### 5.4 Compose atual na VPS (sem dump de secrets)

O compose versionado **não** embute passwords; o da VPS idealmente também não. Ainda assim, evitar `cat` se houver dúvida.

```bash
# [VPS DataChef]
cd ~/datachef
test -f docker-compose.prod.yml && echo COMPOSE_EXISTS || echo COMPOSE_MISSING
sha256sum docker-compose.prod.yml
# Estrutura sem valores de environment:
python3 - <<'PY'
import yaml
from pathlib import Path
p = Path("docker-compose.prod.yml")
data = yaml.safe_load(p.read_text())
for name, svc in (data.get("services") or {}).items():
    print(f"SERVICE={name}")
    print(f"  image={svc.get('image')}")
    print(f"  networks={list((svc.get('networks') or {}).keys()) if isinstance(svc.get('networks'), dict) else svc.get('networks')}")
    print(f"  volumes={svc.get('volumes')}")
    env = svc.get("environment") or {}
    if isinstance(env, dict):
        print(f"  env_keys={sorted(env.keys())}")
    elif isinstance(env, list):
        print(f"  env_keys={[e.split('=',1)[0] for e in env]}")
    print(f"  deploy_replicas={(svc.get('deploy') or {}).get('replicas')}")
print("TOP_VOLUMES=", list((data.get("volumes") or {}).keys()))
print("TOP_NETWORKS=", list((data.get("networks") or {}).keys()))
PY
```

Se `python3`/`yaml` ausentes:

```bash
# [VPS DataChef] — fallback sem secrets tipicamente
grep -E '^(services:|  [a-z].*:|    image:|    volumes:|    networks:|volumes:|networks:)' docker-compose.prod.yml
```

### 5.5 Backup do compose (preparar; executar antes de qualquer edição futura)

```bash
# [VPS DataChef] — NÃO executado na A2; rodar imediatamente antes de alterar o arquivo
cd ~/datachef
TS=$(date -u +%Y%m%d-%H%M%S)
cp -a docker-compose.prod.yml "docker-compose.prod.yml.backup-${TS}"
ls -la "docker-compose.prod.yml.backup-${TS}"
```

### 5.6 Backup de `.env.prod` (sem imprimir)

```bash
# [VPS DataChef]
cd ~/datachef
TS=$(date -u +%Y%m%d-%H%M%S)
mkdir -p ~/backups/datachef
cp -a .env.prod "~/backups/datachef/env.prod.backup-${TS}"
ls -la "~/backups/datachef/env.prod.backup-${TS}"
# Nunca: cat .env.prod | mail | curl | git add
```

`.env.prod` e `*.backup*` / dumps: manter fora do Git (`.gitignore` cobre `.env.prod`, `*.dump`; preferir backups sob `~/backups/` fora do clone se o clone existir).

### 5.7 Variáveis Portal (não-secret)

```bash
# [VPS DataChef]
cd ~/datachef
grep -E '^IFOOD_PORTAL_UPLOAD_ROOT=' .env.prod || echo 'IFOOD_PORTAL_UPLOAD_ROOT unset (compose default OK)'
grep -E '^IFOOD_PORTAL_MAX_UPLOAD_BYTES=' .env.prod || echo 'IFOOD_PORTAL_MAX_UPLOAD_BYTES unset'
grep -E '^IFOOD_PORTAL_RETENTION_|^IFOOD_PORTAL_ORPHAN_|^IFOOD_PORTAL_STALE_' .env.prod || echo 'retention overrides unset'
# NÃO usar: grep DATABASE_URL / JWT / FERNET
```

### 5.8 Volume / disco / redes

```bash
# [VPS DataChef]
docker volume ls | grep -E 'ifood|datachef' || true
docker volume inspect datachef_ifood_portal_uploads 2>/dev/null || echo 'VOLUME_NOT_CREATED_YET'
docker network ls | grep -i FlowBee || true
df -h
docker system df
```

### 5.9 PostgreSQL — descoberta sem password

`Settings.database_url` ← env `DATABASE_URL` (Pydantic). Compose exige a variável; valor vem de `.env.prod` no deploy CI.

```bash
# [VPS DataChef] — host/db/user apenas (password omitida)
cd ~/datachef
# shell: carrega env sem ecoar
set -a
# shellcheck disable=SC1091
. ./.env.prod
set +a
python3 - <<'PY'
import os
from urllib.parse import urlparse
u = os.environ.get("DATABASE_URL", "")
# Aceita postgresql:// ou postgresql+asyncpg://
raw = u.replace("postgresql+asyncpg://", "postgresql://", 1)
p = urlparse(raw)
print(f"scheme={p.scheme}")
print(f"host={p.hostname}")
print(f"port={p.port}")
print(f"database={(p.path or '').lstrip('/')}")
print(f"user={p.username}")
print(f"password_present={'yes' if p.password else 'no'}")
PY
```

### 5.10 `pg_dump` — disponibilidade e estratégia (não executar dump na A2)

```bash
# [VPS DataChef] — somente versão
pg_dump --version 2>/dev/null || echo 'pg_dump_NOT_INSTALLED_ON_HOST'
```

**Backup futuro (custom format, password fora do argv):**

```bash
# [VPS DataChef] — executar só na janela pré-migration/deploy
set -a
. ~/datachef/.env.prod
set +a
mkdir -p ~/backups/datachef
TS=$(date -u +%Y%m%d-%H%M%S)
OUT=~/backups/datachef/datachef-pre-ifood-${TS}.dump

# Converte URL asyncpg → libpq URI sem imprimir
DUMP_URL=$(python3 - <<'PY'
import os
from urllib.parse import urlparse, urlunparse
u = os.environ["DATABASE_URL"].replace("postgresql+asyncpg://", "postgresql://", 1)
print(u)
PY
)

# PGPASSWORD só no ambiente do processo (não no histórico se evitar set -x)
export PGPASSWORD="$(python3 - <<'PY'
import os
from urllib.parse import urlparse
u = os.environ["DATABASE_URL"].replace("postgresql+asyncpg://", "postgresql://", 1)
print(urlparse(u).password or "")
PY
)"

# Preferir host tools:
pg_dump --dbname="$DUMP_URL" -Fc -f "$OUT"
# Alternativa se pg_dump ausente: container oficial postgres com rede adequada
# docker run --rm -e PGPASSWORD -v "$HOME/backups/datachef:/b" postgres:16 \
#   pg_dump --dbname="..." -Fc -f /b/datachef-pre-ifood-${TS}.dump

unset PGPASSWORD DUMP_URL
ls -la "$OUT"
```

### 5.11 Alembic current (read-only — sem upgrade)

```bash
# [VPS DataChef]
BACKEND_CID="$(docker ps -q -f name=datachef_backend | head -n1)"
docker exec "$BACKEND_CID" alembic current
# Head esperado no código ≥ 7c49817 / Portal: 20260802_13
# (A1 storage + H1 não adicionaram migration)
```

### 5.12 Diff seguro compose VPS × Git `7c49817`

**Na VPS**, após copiar o compose versionado para um arquivo temporário (scp/manual), **sem** substituir o ativo:

```bash
# [VPS DataChef]
cd ~/datachef
# Supondo que o operador colocou o compose do repo em:
#   docker-compose.prod.yml.from-git-7c49817
# (via scp a partir da máquina local — ver bloco Windows)

# Diff estrutural (se ambos sem secrets inline):
diff -u docker-compose.prod.yml docker-compose.prod.yml.from-git-7c49817 | sed '/DATABASE_URL\|JWT_SECRET\|PASSWORD\|FERNET/Id' || true

# Ou diff só de chaves/volumes:
python3 - <<'PY'
import yaml
from pathlib import Path

def summary(path):
    d = yaml.safe_load(Path(path).read_text())
    out = {}
    for n, s in (d.get("services") or {}).items():
        env = s.get("environment") or {}
        keys = sorted(env.keys()) if isinstance(env, dict) else sorted(e.split("=",1)[0] for e in env)
        out[n] = {"image": s.get("image"), "volumes": s.get("volumes"), "env_keys": keys}
    out["_volumes"] = list((d.get("volumes") or {}).keys())
    out["_networks"] = list((d.get("networks") or {}).keys())
    return out

a = summary("docker-compose.prod.yml")
b = summary("docker-compose.prod.yml.from-git-7c49817")
print("VPS_ONLY_SERVICES", set(a)-set(b)-{"_volumes","_networks"})
print("GIT_ONLY_SERVICES", set(b)-set(a)-{"_volumes","_networks"})
for svc in sorted(set(a)&set(b)-{"_volumes","_networks"}):
    if a[svc] != b[svc]:
        print("DIFF_SERVICE", svc)
        print("  VPS", a[svc])
        print("  GIT", b[svc])
print("VOLUMES VPS", a["_volumes"], "GIT", b["_volumes"])
PY
```

### 5.13 Checks pós-deploy do entrypoint (FUTURO — não executar na A2)

```bash
# [VPS DataChef] — somente após deploy com volume
BACKEND_CID="$(docker ps -q -f name=datachef_backend | head -n1)"
docker exec "$BACKEND_CID" id
docker exec "$BACKEND_CID" stat /app/var/ifood_portal_uploads
docker exec -u appuser "$BACKEND_CID" sh -c 'f=/app/var/ifood_portal_uploads/.write_test; echo ok >"$f" && cat "$f" && rm "$f"'
```

Esperado: `uid=1000(appuser)` no processo da app; escrita OK no volume.

### 5.14 Health futuro (não chamar na A2)

Base: `https://api-datachef.flowbee.com.br`

| Check | Path |
|-------|------|
| Health geral | `GET /api/health` |
| Portal health | `GET /api/ifood-portal/health` (auth) |
| Modules | `GET /api/ifood-portal/modules` (auth) |
| Auth | `GET /api/auth/me` |
| Overview | `GET /api/ifood-portal/overview/summary` |

---

## 6. [PowerShell Windows] — só se precisar enviar o compose versionado

Não obrigatório na inspeção. Usar apenas para **copiar** o arquivo do repo para a VPS (scp), **sem** sobrescrever o compose ativo até o diff estar OK:

```powershell
# [PowerShell Windows] — exemplo; ajustar user/host
# scp C:\Users\<you>\dyad-apps\DataChef\docker-compose.prod.yml USER@HOST:~/datachef/docker-compose.prod.yml.from-git-7c49817
```

Não fazer `git push` nem deploy a partir daqui nesta fase.

---

## 7. Rollback de imagem (registrar agora, agir depois)

1. Capturar digests (§5.3) **antes** do próximo deploy.  
2. Em rollback futuro (conceitual): `docker service update --image ghcr.io/caio-1990/datachef-backend@sha256:…` (digest capturado) — **não executar na A2**.  
3. Compose: restaurar `docker-compose.prod.yml.backup-*` e `stack deploy` — só em procedimento de emergência futuro.

---

## 8. Gate: não deployar storage até

1. Diff VPS × `7c49817` revisado  
2. Backups compose + `.env.prod` + PostgreSQL feitos  
3. Digests atuais anotados  
4. Alembic `current` conhecido; head = `20260802_13`  
5. Plano: atualizar compose VPS → então permitir CI/deploy com imagem que inclui entrypoint  

---

## 9. Confirmações desta story A2

- Nenhum comando de produção executado pelo agente  
- Nenhuma migration aplicada  
- Nenhum backup real criado  
- Nenhum secret lido/exposto  
- Sem push / sem deploy
