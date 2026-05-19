# DataChef — Indice de documentacao (BMAD)

**Ultima atualizacao:** 2026-05-18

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
