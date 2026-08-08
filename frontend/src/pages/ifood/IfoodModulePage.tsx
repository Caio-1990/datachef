import { IfoodEmptyState } from "@/components/ifood/IfoodEmptyState";
import { IfoodModuleHeader, IfoodModuleIntro } from "@/components/ifood/IfoodModuleHeader";
import { IfoodTabNav } from "@/components/ifood/IfoodTabNav";
import { getIfoodTabByPath } from "@/components/ifood/ifoodTabs";
import { PageFiltersBar } from "@/components/filters/PageFiltersBar";
import { useAuth } from "@/contexts/AuthContext";
import IfoodCancellationsPage from "@/pages/ifood/IfoodCancellationsPage";
import IfoodDeliveriesPage from "@/pages/ifood/IfoodDeliveriesPage";
import IfoodFinancialPage from "@/pages/ifood/IfoodFinancialPage";
import IfoodImportsPage from "@/pages/ifood/IfoodImportsPage";
import IfoodOperationsPage from "@/pages/ifood/IfoodOperationsPage";
import IfoodOverviewPage from "@/pages/ifood/IfoodOverviewPage";
import IfoodPromotionsPage from "@/pages/ifood/IfoodPromotionsPage";
import { Navigate, useLocation } from "react-router-dom";

/**
 * Shell das áreas do módulo iFood.
 * Visão Geral, Operação, Entregas, Promoções, Financeiro, Cancelamentos e Importações funcionais; demais: empty.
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

  if (tab.id === "visao-geral") {
    return <IfoodOverviewPage />;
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

  if (tab.id === "operacao") {
    return <IfoodOperationsPage />;
  }

  if (tab.id === "entregas") {
    return <IfoodDeliveriesPage />;
  }

  if (tab.id === "promocoes") {
    return <IfoodPromotionsPage />;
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
