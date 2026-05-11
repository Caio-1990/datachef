import { Button } from "@/components/ui/button";
import { useAuth, type UserRole } from "@/contexts/AuthContext";
import { useNavigate } from "react-router-dom";

type PermissionGuardProps = {
  allowedRoles: UserRole[];
  children: React.ReactNode;
};

export function PermissionGuard({ allowedRoles, children }: PermissionGuardProps) {
  const { user } = useAuth();
  const navigate = useNavigate();

  if (!user || !allowedRoles.includes(user.role)) {
    return (
      <div className="rounded-xl border border-rose-200 bg-rose-50 p-6 space-y-4">
        <h2 className="text-lg font-semibold text-rose-700">Acesso negado</h2>
        <p className="text-sm text-rose-700">
          Você não possui permissão para acessar este módulo com o perfil atual.
        </p>
        <Button className="bg-orange-500 hover:bg-orange-600 text-white" onClick={() => navigate("/dashboard")}>
          Voltar ao Dashboard
        </Button>
      </div>
    );
  }

  return <>{children}</>;
}
