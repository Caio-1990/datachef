# Story 9.1 — Validação integrada, hardening e readiness de homologação

**Status:** concluída (2026-08-08)  
**Commit alvo:** `chore: prepare ifood portal for homologation`  
**Base:** `8987bec` (Story 8.1)

> Nota: no épico original, 9.1 apontava “Object storage”. Esta story foi executada como **gate de homologação** do MVP; object storage / Redis / worker permanecem no Épico 9 como follow-ups de escala.

## Entregáveis

- Relatório: `_bmad-output/implementation-artifacts/ifood-portal-homologation-readiness.md`
- Classificação: **READY_WITH_KNOWN_LIMITATIONS**
- Correção HIGH: openpyxl `read_only` incompatível com exports reais
- Health/modules readiness objetivos
- Testes migration PG + E2E sintético + scan amostras
- Script local agregados: `backend/scripts/validate_ifood_portal_local_samples.py`

## Fora de escopo (não feitos)

Redis, Celery, object storage, IA, novas métricas, deploy, push, alteração de Dockerfile.
