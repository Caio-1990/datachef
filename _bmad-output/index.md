# DataChef — Indice de documentacao (BMAD)

**Ultima atualizacao:** 2026-08-08

## Contexto para agentes e desenvolvedores

| Documento | Descricao |
|-----------|-----------|
| [project-context.md](./project-context.md) | Visao geral, escopo Fase 1, stack, roles, integracoes |
| [planning-artifacts/access-control-matrix.md](./planning-artifacts/access-control-matrix.md) | Matriz fixa de rotas/paginas por perfil |
| [planning-artifacts/prd.md](./planning-artifacts/prd.md) | PRD completo (requisitos, jornadas, NFRs) |
| [planning-artifacts/epics-and-stories.md](./planning-artifacts/epics-and-stories.md) | Backlog unificado |
| [planning-artifacts/epics-and-stories-frontend.md](./planning-artifacts/epics-and-stories-frontend.md) | Historias frontend |
| [planning-artifacts/epics-and-stories-backend.md](./planning-artifacts/epics-and-stories-backend.md) | Historias backend |
| [implementation-artifacts/sprint-status.yaml](./implementation-artifacts/sprint-status.yaml) | Status de epics/stories |

## Modulo iFood Portal (Fase 0 — **aprovada**, ago/2026)

Planejamento aprovado. Story D.1 **implementada** (2026-08-02). Épico 1 sob ordem explicita.  
Amostras em `local-samples/ifood/` (**gitignore**).

| Documento | Descricao |
|-----------|-----------|
| [planning-artifacts/prd-ifood-portal.md](./planning-artifacts/prd-ifood-portal.md) | PRD do modulo |
| [planning-artifacts/business-rules-ifood-portal.md](./planning-artifacts/business-rules-ifood-portal.md) | Regras de negocio |
| [planning-artifacts/architecture-ifood-portal.md](./planning-artifacts/architecture-ifood-portal.md) | Arquitetura + aprovacao Fase 0 |
| [planning-artifacts/spreadsheet-data-dictionary-ifood-portal.md](./planning-artifacts/spreadsheet-data-dictionary-ifood-portal.md) | Dicionario / layouts v1 |
| [planning-artifacts/deprecation-inventory-ifood-goomer-api.md](./planning-artifacts/deprecation-inventory-ifood-goomer-api.md) | Inventario remocao APIs — **D.1 feita** |
| [planning-artifacts/data-model-ifood-portal.md](./planning-artifacts/data-model-ifood-portal.md) | Modelo conceitual |
| [planning-artifacts/api-contracts-ifood-portal.md](./planning-artifacts/api-contracts-ifood-portal.md) | Contrato `/api/ifood-portal` |
| [planning-artifacts/access-control-matrix-ifood-portal.md](./planning-artifacts/access-control-matrix-ifood-portal.md) | Matriz de permissoes |
| [planning-artifacts/epics-and-stories-ifood-portal.md](./planning-artifacts/epics-and-stories-ifood-portal.md) | Epicos e historias |
| [planning-artifacts/implementation-readiness-ifood-portal.md](./planning-artifacts/implementation-readiness-ifood-portal.md) | Prontidao / riscos |
| [implementation-artifacts/ifood-portal-homologation-readiness.md](./implementation-artifacts/ifood-portal-homologation-readiness.md) | Readiness Story 9.1 + H1 |
| [implementation-artifacts/ifood-portal-homologation-runbook.md](./implementation-artifacts/ifood-portal-homologation-runbook.md) | Runbook homologação controlada |
| [implementation-artifacts/ifood-portal-homologation-checklist.md](./implementation-artifacts/ifood-portal-homologation-checklist.md) | Checklist operacional homologação |
| [implementation-artifacts/ifood-portal-vps-pre-deploy-inspection.md](./implementation-artifacts/ifood-portal-vps-pre-deploy-inspection.md) | Fase A2 — inspeção VPS / comandos manuais |

## Contratos e operacao

| Documento | Descricao |
|-----------|-----------|
| [../docs/api-contracts.md](../docs/api-contracts.md) | Contratos REST (auth, analytics, logistica, tenants, permissoes) |
| [../backend/README.md](../backend/README.md) | Setup backend, env vars, rotas de plataforma |
| [../SECURITY.md](../SECURITY.md) | Headers, cookies, lockout, roadmap de seguranca |

## Entregas recentes (maio/2026)

- Permissoes de UI fixas por `role_id` + `GET /api/permissions/me`
- Remocao de permissoes dinamicas por tenant (`role_permissions`)
- Troca de senha obrigatoria (`must_change_password`) e politica forte
- Redesign da tela de login (layout 2 colunas, identidade laranja)
