import type { MyPermissionsResponse } from "@/types/api";

/** Espelha permission_service.py — fallback se GET /api/permissions/me falhar (ex.: migracao pendente). */
const BY_ROLE: Record<string, MyPermissionsResponse> = {
  dev_admin_global: {
    role: "dev_admin_global",
    role_id: 1,
    allowed_pages: ["dashboard", "pedidos", "entregas", "analises", "configuracoes"],
    allowed_routes: [
      "/dashboard",
      "/pedidos",
      "/logistica",
      "/analise-vendas",
      "/cancelamentos",
      "/performance",
      "/configuracoes",
      "/integracoes",
    ],
  },
  admin_tenant: {
    role: "admin_tenant",
    role_id: 2,
    allowed_pages: ["dashboard", "pedidos", "entregas", "analises", "configuracoes"],
    allowed_routes: [
      "/dashboard",
      "/pedidos",
      "/logistica",
      "/analise-vendas",
      "/cancelamentos",
      "/performance",
      "/configuracoes",
    ],
  },
  diretoria: {
    role: "diretoria",
    role_id: 3,
    allowed_pages: ["dashboard", "pedidos", "entregas", "analises"],
    allowed_routes: [
      "/dashboard",
      "/pedidos",
      "/logistica",
      "/analise-vendas",
      "/cancelamentos",
      "/performance",
    ],
  },
  gerencia: {
    role: "gerencia",
    role_id: 4,
    allowed_pages: ["dashboard", "pedidos", "entregas", "analises"],
    allowed_routes: [
      "/dashboard",
      "/pedidos",
      "/logistica",
      "/analise-vendas",
      "/cancelamentos",
      "/performance",
    ],
  },
  operacional: {
    role: "operacional",
    role_id: 5,
    allowed_pages: ["pedidos", "analises"],
    allowed_routes: ["/pedidos", "/performance"],
  },
};

export function fallbackPermissionsForRole(role: string): MyPermissionsResponse {
  return (
    BY_ROLE[role] ?? {
      role,
      role_id: 0,
      allowed_pages: ["pedidos"],
      allowed_routes: ["/pedidos"],
    }
  );
}
