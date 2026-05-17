import { Toaster } from "@/components/ui/toaster";
import { Toaster as Sonner } from "@/components/ui/sonner";
import { TooltipProvider } from "@/components/ui/tooltip";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppError } from "./components/app/AppError";
import { AppLoading } from "./components/app/AppLoading";
import { PermissionGuard } from "./components/app/PermissionGuard";
import { AuthProvider, useAuth } from "./contexts/AuthContext";
import { FilterProvider } from "./contexts/FilterContext";
import { AppShell } from "./layouts/AppShell";
import AnaliseVendasPage from "./pages/AnaliseVendas";
import CancelamentosPage from "./pages/Cancelamentos";
import ConfiguracoesPage from "./pages/Configuracoes";
import IntegracoesPage from "./pages/Integracoes";
import Index from "./pages/Index";
import LoginPage from "./pages/Login";
import LogisticaPage from "./pages/Logistica";
import NotFound from "./pages/NotFound";
import PedidosPage from "./pages/Pedidos";
import PerformancePage from "./pages/Performance";
const queryClient = new QueryClient();

function AppRouter() {
  const { globalError, isAppLoading, setGlobalError } = useAuth();

  if (isAppLoading) {
    return <AppLoading message="Inicializando sessao..." />;
  }
  if (globalError) {
    return <AppError message={globalError} onRetry={() => setGlobalError(null)} />;
  }

  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route
        element={
          <FilterProvider>
            <AppShell />
          </FilterProvider>
        }
      >
        <Route path="/" element={<Navigate to="/dashboard" replace />} />
        <Route path="/dashboard" element={<Index />} />
        <Route path="/pedidos" element={<PedidosPage />} />
        <Route path="/analise-vendas" element={<AnaliseVendasPage />} />
        <Route path="/cancelamentos" element={<CancelamentosPage />} />
        <Route path="/performance" element={<PerformancePage />} />
        <Route
          path="/logistica"
          element={
            <PermissionGuard allowedRoles={["dev_admin_global", "admin_tenant", "diretoria", "gerencia"]}>
              <LogisticaPage />
            </PermissionGuard>
          }
        />
        <Route
          path="/integracoes"
          element={
            <PermissionGuard allowedRoles={["dev_admin_global"]}>
              <IntegracoesPage />
            </PermissionGuard>
          }
        />
        <Route
          path="/configuracoes"
          element={
            <PermissionGuard allowedRoles={["dev_admin_global", "admin_tenant"]}>
              <ConfiguracoesPage />
            </PermissionGuard>
          }
        />
        <Route path="/usuarios" element={<Navigate to="/configuracoes" replace />} />
      </Route>
      <Route path="*" element={<NotFound />} />
    </Routes>
  );
}

const App = () => (
  <QueryClientProvider client={queryClient}>
    <TooltipProvider>
      <Toaster />
      <Sonner />
      <AuthProvider>
        <BrowserRouter>
          <AppRouter />
        </BrowserRouter>
      </AuthProvider>
    </TooltipProvider>
  </QueryClientProvider>
);

export default App;
