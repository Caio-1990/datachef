import { useAuth } from "@/contexts/AuthContext";
import { Navigate } from "react-router-dom";

type RouteGuardProps = {
  children: React.ReactNode;
  requiredRoute: string;
};

export function RouteGuard({ children, requiredRoute }: RouteGuardProps) {
  const { user, permissions } = useAuth();

  if (!user) {
    return <Navigate to="/login" replace />;
  }

  const allowedRoutes = permissions?.allowed_routes ?? [];
  if (!allowedRoutes.includes(requiredRoute)) {
    return <Navigate to="/pedidos" replace />;
  }

  return <>{children}</>;
}
