import type { MyPermissionsResponse } from "@/types/api";

const IFOOD_ROUTES = [
  "/ifood",
  "/ifood/visao-geral",
  "/ifood/financeiro",
  "/ifood/operacao",
  "/ifood/cancelamentos",
  "/ifood/entregas",
  "/ifood/promocoes",
  "/ifood/importacoes",
] as const;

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
      ...IFOOD_ROUTES,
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
      ...IFOOD_ROUTES,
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
      ...IFOOD_ROUTES,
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
      ...IFOOD_ROUTES,
    ],
  },
  operacional: {
    role: "operacional",
    role_id: 5,
    allowed_pages: ["pedidos", "dashboard"],
    allowed_routes: ["/pedidos", "/dashboard"],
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
