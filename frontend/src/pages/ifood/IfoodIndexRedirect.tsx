import { useAuth } from "@/contexts/AuthContext";
import { Navigate } from "react-router-dom";

const IFOOD_TAB_PRIORITY = [
  "/ifood/visao-geral",
  "/ifood/financeiro",
  "/ifood/operacao",
  "/ifood/cancelamentos",
  "/ifood/entregas",
  "/ifood/promocoes",
  "/ifood/importacoes",
];

/** `/ifood` → primeira aba permitida. */
export default function IfoodIndexRedirect() {
  const { permissions } = useAuth();
  const allowed = new Set(permissions?.allowed_routes ?? []);
  const target = IFOOD_TAB_PRIORITY.find((path) => allowed.has(path)) ?? "/pedidos";
  return <Navigate to={target} replace />;
}
