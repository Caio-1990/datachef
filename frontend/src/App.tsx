import { Toaster } from "@/components/ui/toaster";
import { Toaster as Sonner } from "@/components/ui/sonner";
import { TooltipProvider } from "@/components/ui/tooltip";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppError } from "./components/app/AppError";
import { AppLoading } from "./components/app/AppLoading";
import { HomeRedirect } from "./components/app/HomeRedirect";
import { AuthProvider, useAuth } from "./contexts/AuthContext";
import { FilterProvider } from "./contexts/FilterContext";
import { RouteGuard } from "./guards/RouteGuard";
import { AppShell } from "./layouts/AppShell";
import AnaliseVendasPage from "./pages/AnaliseVendas";
import CancelamentosPage from "./pages/Cancelamentos";
import ConfiguracoesPage from "./pages/Configuracoes";
import IntegracoesPage from "./pages/Integracoes";
import Index from "./pages/Index";
import ChangePasswordPage from "./pages/ChangePassword";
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
      <Route path="/trocar-senha" element={<ChangePasswordPage />} />
      <Route
        element={
          <FilterProvider>
            <AppShell />
          </FilterProvider>
        }
      >
        <Route path="/" element={<HomeRedirect />} />
        <Route
          path="/dashboard"
          element={
            <RouteGuard requiredRoute="/dashboard">
              <Index />
            </RouteGuard>
          }
        />
        <Route
          path="/pedidos"
          element={
            <RouteGuard requiredRoute="/pedidos">
              <PedidosPage />
            </RouteGuard>
          }
        />
        <Route
          path="/analise-vendas"
          element={
            <RouteGuard requiredRoute="/analise-vendas">
              <AnaliseVendasPage />
            </RouteGuard>
          }
        />
        <Route
          path="/cancelamentos"
          element={
            <RouteGuard requiredRoute="/cancelamentos">
              <CancelamentosPage />
            </RouteGuard>
          }
        />
        <Route
          path="/performance"
          element={
            <RouteGuard requiredRoute="/performance">
              <PerformancePage />
            </RouteGuard>
          }
        />
        <Route
          path="/logistica"
          element={
            <RouteGuard requiredRoute="/logistica">
              <LogisticaPage />
            </RouteGuard>
          }
        />
        <Route
          path="/integracoes"
          element={
            <RouteGuard requiredRoute="/integracoes">
              <IntegracoesPage />
            </RouteGuard>
          }
        />
        <Route
          path="/configuracoes"
          element={
            <RouteGuard requiredRoute="/configuracoes">
              <ConfiguracoesPage />
            </RouteGuard>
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
