import { useAuth } from "@/contexts/AuthContext";
import { Navigate } from "react-router-dom";

const HOME_PRIORITY = ["/dashboard", "/pedidos", "/performance", "/analise-vendas", "/cancelamentos", "/logistica"];

export function HomeRedirect() {
  const { permissions } = useAuth();
  const allowed = new Set(permissions?.allowed_routes ?? []);

  const target = HOME_PRIORITY.find((route) => allowed.has(route)) ?? "/pedidos";
  return <Navigate to={target} replace />;
}
