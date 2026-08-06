# Story 3.7 — Notas de retenção / volume

## Settings (defaults)

| Env | Default |
|-----|---------|
| `IFOOD_PORTAL_RETENTION_COMPLETED_DAYS` | 30 |
| `IFOOD_PORTAL_RETENTION_COMPLETED_WITH_ERRORS_DAYS` | 30 |
| `IFOOD_PORTAL_RETENTION_FAILED_DAYS` | 30 |
| `IFOOD_PORTAL_RETENTION_CANCELLED_DAYS` | 7 |
| `IFOOD_PORTAL_ORPHAN_FILE_RETENTION_HOURS` | 24 |
| `IFOOD_PORTAL_STALE_LOCK_MINUTES` | 60 |
| `IFOOD_PORTAL_UPLOAD_ROOT` | `var/ifood_portal_uploads` |

## Produção

Montar **volume persistente** em `IFOOD_PORTAL_UPLOAD_ROOT`. Sem volume, arquivos somem em restart e a limpeza opera sobre FS efêmero.

## Execução

- Manual: `POST /api/ifood-portal/maintenance/cleanup` (`system:admin` / Dev Global)
- Futuro: worker/scheduler diário chamando `IfoodPortalRetentionService.run_cleanup` (sem BackgroundTasks longos sem acompanhamento)

## Não faz nesta story

Redis, Celery, object storage, exclusão de fatos analíticos, download de arquivo, exclusão de import pelo usuário.
