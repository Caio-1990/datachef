import { AppHeader } from "@/components/layout/AppHeader";
import { AppSidebar } from "@/components/layout/AppSidebar";
import { useAuth } from "@/contexts/AuthContext";
import { Navigate, Outlet, useLocation, useNavigate } from "react-router-dom";

export function AppShell() {
  const { user, isAuthenticated, logout, mustChangePassword, permissions } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  if (!isAuthenticated || !user) {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  }

  if (mustChangePassword) {
    return <Navigate to="/trocar-senha" replace />;
  }

  const handleLogout = async () => {
    await logout();
    navigate("/login", { replace: true });
  };

  return (
    <div className="flex min-h-screen bg-slate-50">
      <AppSidebar allowedRoutes={permissions?.allowed_routes ?? []} />
      <div className="flex-1 min-w-0">
        <AppHeader fullName={user.full_name} role={user.role} onLogout={handleLogout} />
        <main className="p-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
