import { PasswordRequirementsList } from "@/components/auth/PasswordRequirementsList";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useAuth } from "@/contexts/AuthContext";
import { isPasswordValid } from "@/utils/passwordPolicy";
import { FormEvent, useState } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import { toast } from "sonner";

export default function ChangePasswordPage() {
  const { changePassword, isAuthenticated, login, logout, mustChangePassword, user } = useAuth();
  const navigate = useNavigate();
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const passwordReady = isPasswordValid(newPassword) && newPassword === confirmPassword;

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }

  if (isAuthenticated && !mustChangePassword) {
    return <Navigate to="/dashboard" replace />;
  }

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null);

    if (!isPasswordValid(newPassword)) {
      setError("A nova senha nao atende todos os requisitos.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setError("A confirmacao da nova senha nao confere.");
      return;
    }

    setIsSubmitting(true);
    try {
      await changePassword(currentPassword, newPassword);
      toast.success("Senha alterada com sucesso!");
      navigate("/dashboard", { replace: true });
    } catch (submitError) {
      if (user?.email) {
        try {
          const recoveredUser = await login(user.email, newPassword);
          if (!recoveredUser.must_change_password) {
            toast.success("Senha alterada com sucesso!");
            navigate("/dashboard", { replace: true });
            return;
          }
        } catch {
          // segue para mensagem de erro abaixo
        }
      }

      const message =
        submitError instanceof Error ? submitError.message : "Nao foi possivel alterar a senha.";
      setError(message);
      toast.error(message);
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleLogout = async () => {
    await logout();
    navigate("/login", { replace: true });
  };

  return (
    <div className="min-h-screen bg-slate-100 flex items-center justify-center p-6">
      <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-8 shadow-sm">
        <h1 className="text-2xl font-semibold text-slate-900">Defina sua nova senha</h1>
        <p className="text-sm text-slate-500 mt-1">
          {user?.full_name ? `Ola, ${user.full_name}. ` : ""}
          Por seguranca, troque a senha temporaria antes de continuar.
        </p>
        <form className="mt-6 space-y-4" onSubmit={handleSubmit} autoComplete="off">
          <div className="space-y-2">
            <label htmlFor="current-password" className="text-sm font-medium text-slate-700">
              Senha atual
            </label>
            <Input
              id="current-password"
              value={currentPassword}
              onChange={(event) => setCurrentPassword(event.target.value)}
              type="password"
              required
              autoComplete="new-password"
            />
          </div>
          <div className="space-y-2">
            <label htmlFor="new-password" className="text-sm font-medium text-slate-700">
              Nova senha
            </label>
            <Input
              id="new-password"
              value={newPassword}
              onChange={(event) => setNewPassword(event.target.value)}
              type="password"
              required
              autoComplete="new-password"
            />
            <PasswordRequirementsList password={newPassword} />
          </div>
          <div className="space-y-2">
            <label htmlFor="confirm-password" className="text-sm font-medium text-slate-700">
              Confirmar nova senha
            </label>
            <Input
              id="confirm-password"
              value={confirmPassword}
              onChange={(event) => setConfirmPassword(event.target.value)}
              type="password"
              required
              autoComplete="new-password"
            />
          </div>
          {error ? <p className="text-sm text-red-600">{error}</p> : null}
          <Button
            type="submit"
            className="w-full bg-orange-500 hover:bg-orange-600"
            disabled={isSubmitting || !passwordReady}
          >
            {isSubmitting ? "Salvando..." : "Salvar nova senha"}
          </Button>
          <Button type="button" variant="outline" className="w-full" onClick={() => void handleLogout()}>
            Sair
          </Button>
        </form>
      </div>
    </div>
  );
}
