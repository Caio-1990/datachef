import { IfoodEmptyState } from "@/components/ifood/IfoodEmptyState";
import { IfoodModuleHeader, IfoodModuleIntro } from "@/components/ifood/IfoodModuleHeader";
import { IfoodTabNav } from "@/components/ifood/IfoodTabNav";
import { getIfoodTabByPath } from "@/components/ifood/ifoodTabs";
import { PageFiltersBar } from "@/components/filters/PageFiltersBar";
import { useAuth } from "@/contexts/AuthContext";
import IfoodCancellationsPage from "@/pages/ifood/IfoodCancellationsPage";
import IfoodFinancialPage from "@/pages/ifood/IfoodFinancialPage";
import IfoodImportsPage from "@/pages/ifood/IfoodImportsPage";
import { Navigate, useLocation } from "react-router-dom";

/**
 * Shell das áreas do módulo iFood.
 * Importações (3.6), Financeiro (5.2) e Cancelamentos (6.2) funcionais; demais: empty.
 */
export default function IfoodModulePage() {
  const { permissions } = useAuth();
  const location = useLocation();
  const allowedRoutes = permissions?.allowed_routes ?? [];
  const tab = getIfoodTabByPath(location.pathname);

  if (!tab) {
    return <Navigate to="/ifood/visao-geral" replace />;
  }

  if (!allowedRoutes.includes(tab.path)) {
    const fallback = [
      "/ifood/visao-geral",
      "/ifood/financeiro",
      "/ifood/operacao",
      "/ifood/cancelamentos",
      "/ifood/entregas",
      "/ifood/promocoes",
      "/ifood/importacoes",
    ].find((path) => allowedRoutes.includes(path));
    return <Navigate to={fallback ?? "/pedidos"} replace />;
  }

  if (tab.id === "importacoes") {
    return <IfoodImportsPage />;
  }

  if (tab.id === "financeiro") {
    return <IfoodFinancialPage />;
  }

  if (tab.id === "cancelamentos") {
    return <IfoodCancellationsPage />;
  }

  return (
    <div className="space-y-6">
      <IfoodModuleHeader title={tab.title} description={tab.description} />
      <IfoodModuleIntro />
      <IfoodTabNav allowedRoutes={allowedRoutes} />
      <PageFiltersBar pageKey="ifood" showChannelFilter={false} />
      <IfoodEmptyState />
    </div>
  );
}
