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

/** Espelha permission_service.py + ROLE_PERMISSIONS — fallback se GET /api/permissions/me falhar. */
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
    allowed_permissions: [
      "tenant:create",
      "user:manage",
      "dashboard:view",
      "operations:view",
      "system:admin",
      "store:read",
      "store:write",
      "store:manage_external_identifiers",
      "ifood_portal:read",
      "ifood_portal:import",
      "ifood_portal:financial",
      "ifood_portal:cancellations",
      "ifood_portal:operations",
      "ifood_portal:overview",
      "ifood_portal:deliveries",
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
    allowed_permissions: [
      "user:manage",
      "dashboard:view",
      "operations:view",
      "store:read",
      "store:write",
      "store:manage_external_identifiers",
      "ifood_portal:read",
      "ifood_portal:import",
      "ifood_portal:financial",
      "ifood_portal:cancellations",
      "ifood_portal:operations",
      "ifood_portal:overview",
      "ifood_portal:deliveries",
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
    allowed_permissions: [
      "dashboard:view",
      "store:read",
      "ifood_portal:read",
      "ifood_portal:financial",
      "ifood_portal:cancellations",
      "ifood_portal:operations",
      "ifood_portal:overview",
      "ifood_portal:deliveries",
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
    allowed_permissions: [
      "dashboard:view",
      "operations:view",
      "store:read",
      "ifood_portal:read",
      "ifood_portal:financial",
      "ifood_portal:cancellations",
      "ifood_portal:operations",
      "ifood_portal:overview",
      "ifood_portal:deliveries",
    ],
  },
  operacional: {
    role: "operacional",
    role_id: 5,
    allowed_pages: ["pedidos", "dashboard"],
    allowed_routes: ["/pedidos", "/dashboard"],
    allowed_permissions: ["dashboard:view", "operations:view"],
  },
};

export function fallbackPermissionsForRole(role: string): MyPermissionsResponse {
  return (
    BY_ROLE[role] ?? {
      role,
      role_id: 0,
      allowed_pages: ["pedidos"],
      allowed_routes: ["/pedidos"],
      allowed_permissions: [],
    }
  );
}
