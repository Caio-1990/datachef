import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useAuth } from "@/contexts/AuthContext";
import { cn } from "@/lib/utils";
import {
  ArrowRight,
  ChefHat,
  Eye,
  EyeOff,
  Loader2,
  Lock,
  Mail,
} from "lucide-react";
import { FormEvent, useEffect, useId, useState } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";

const REMEMBER_EMAIL_KEY = "datachef_remember_email";

function DataChefLogo({ compact = false }: { compact?: boolean }) {
  return (
    <div className={cn("flex items-center gap-3", compact && "gap-2")}>
      <div
        className={cn(
          "flex items-center justify-center rounded-xl bg-white/15 backdrop-blur-sm ring-1 ring-white/25",
          compact ? "h-10 w-10" : "h-12 w-12",
        )}
        aria-hidden
      >
        <ChefHat className={cn("text-white", compact ? "h-5 w-5" : "h-6 w-6")} strokeWidth={2} />
      </div>
      <span className={cn("font-bold tracking-tight text-white", compact ? "text-xl" : "text-2xl")}>
        Data<span className="text-white/90">Chef</span>
      </span>
    </div>
  );
}

function BrandingPanel({ compact = false }: { compact?: boolean }) {
  return (
    <div
      className={cn(
        "relative flex flex-col justify-center overflow-hidden bg-gradient-to-br from-[#FF6B35] via-[#FF7A3D] to-[#FF8C42] text-white",
        compact ? "px-6 py-8 md:px-8" : "p-8 md:p-10 lg:p-12",
      )}
    >
      <div
        className="pointer-events-none absolute -right-16 -top-16 h-64 w-64 rounded-full bg-white/10 blur-3xl"
        aria-hidden
      />
      <div
        className="pointer-events-none absolute -bottom-20 -left-10 h-72 w-72 rounded-full bg-black/10 blur-3xl"
        aria-hidden
      />

      <div className={cn("relative z-10 mx-auto w-full", compact ? "max-w-none" : "max-w-lg")}>
        <DataChefLogo compact={compact} />

        <h1
          className={cn(
            "mt-6 font-bold leading-tight tracking-tight text-white",
            compact ? "mt-4 text-xl md:text-2xl" : "mt-8 text-2xl md:text-3xl lg:text-[2.5rem]",
          )}
        >
          A inteligência que seu{" "}
          <span className="text-[#FFF4ED] underline decoration-white/40 decoration-2 underline-offset-4">
            restaurante
          </span>{" "}
          precisa para crescer mais.
        </h1>

        {!compact ? (
          <p className="mt-5 max-w-md text-base font-normal leading-relaxed text-white/85 md:text-lg">
            Gestão completa, do pedido ao faturamento. Simples, robusto e eficiente.
          </p>
        ) : (
          <p className="mt-3 text-sm leading-relaxed text-white/80">
            Gestão completa, do pedido ao faturamento.
          </p>
        )}
      </div>
    </div>
  );
}

type IconFieldProps = {
  id: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  children: React.ReactNode;
};

function IconField({ id, label, icon: Icon, children }: IconFieldProps) {
  return (
    <div className="space-y-2">
      <Label htmlFor={id} className="text-sm font-medium text-[#1A1A1A]">
        {label}
      </Label>
      <div className="relative">
        <Icon
          className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#6B7280]"
          aria-hidden
        />
        {children}
      </div>
    </div>
  );
}

export default function LoginPage() {
  const { login, isAuthenticated, isAppLoading, mustChangePassword } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [rememberMe, setRememberMe] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<{ email?: boolean; password?: boolean }>({});
  const [isSubmitting, setIsSubmitting] = useState(false);
  const rememberId = useId();
  const navigate = useNavigate();
  const location = useLocation();
  const redirectTo = (location.state as { from?: string } | null)?.from ?? "/dashboard";

  useEffect(() => {
    const savedEmail = localStorage.getItem(REMEMBER_EMAIL_KEY);
    if (savedEmail) {
      setEmail(savedEmail);
      setRememberMe(true);
    }
  }, []);

  if (isAuthenticated) {
    if (mustChangePassword) {
      return <Navigate to="/trocar-senha" replace />;
    }
    return <Navigate to={redirectTo} replace />;
  }

  const inputErrorClass = (hasError: boolean) =>
    cn(
      "h-12 rounded-xl border-[#E5E7EB] bg-white pl-10 pr-10 text-[#1A1A1A] transition-all duration-200 ease-out",
      "placeholder:text-[#6B7280]",
      "focus-visible:border-[#FF6B35] focus-visible:ring-2 focus-visible:ring-[#FF6B35]/20 focus-visible:ring-offset-0",
      hasError && "border-red-500 focus-visible:border-red-500 focus-visible:ring-red-500/20",
    );

  const validateFields = () => {
    const next: { email?: boolean; password?: boolean } = {};
    const trimmedEmail = email.trim();
    if (!trimmedEmail || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(trimmedEmail)) {
      next.email = true;
    }
    if (!password.trim()) {
      next.password = true;
    }
    setFieldErrors(next);
    return Object.keys(next).length === 0;
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null);

    if (!validateFields()) {
      setError("Preencha e-mail e senha válidos para continuar.");
      return;
    }

    setIsSubmitting(true);
    try {
      const trimmedEmail = email.trim();
      if (rememberMe) {
        localStorage.setItem(REMEMBER_EMAIL_KEY, trimmedEmail);
      } else {
        localStorage.removeItem(REMEMBER_EMAIL_KEY);
      }

      const currentUser = await login(trimmedEmail, password);
      navigate(currentUser.must_change_password ? "/trocar-senha" : redirectTo, { replace: true });
    } catch (submitError) {
      setFieldErrors({ email: true, password: true });
      setError(submitError instanceof Error ? submitError.message : "Falha no login.");
    } finally {
      setIsSubmitting(false);
    }
  };

  const busy = isSubmitting || isAppLoading;

  return (
    <div className="flex min-h-screen flex-col bg-white font-sans lg:flex-row">
      {/* Mobile / tablet: branding compacto no topo */}
      <div className="lg:hidden">
        <BrandingPanel compact />
      </div>

      {/* Desktop: coluna esquerda */}
      <div className="hidden min-h-screen lg:flex lg:w-1/2">
        <BrandingPanel />
      </div>

      {/* Coluna direita — formulário */}
      <div className="flex flex-1 flex-col items-center justify-center bg-white px-6 py-10 md:px-10 lg:min-h-screen lg:w-1/2 lg:py-12">
        <div className="w-full max-w-md">
          <div
            className="rounded-xl border border-[#E5E7EB]/80 bg-white p-8 shadow-[0_8px_30px_rgb(0,0,0,0.06)] md:p-12"
            role="region"
            aria-labelledby="login-heading"
          >
            <header className="mb-8 text-center lg:text-left">
              <h2 id="login-heading" className="text-2xl font-bold tracking-tight text-[#1A1A1A]">
                Bem-vindo
              </h2>
              <p className="mt-2 text-sm text-[#6B7280]">
                Entre com suas credenciais para acessar o painel.
              </p>
            </header>

            <form className="space-y-6" onSubmit={handleSubmit} autoComplete="off" noValidate>
              <IconField id="email" label="E-mail" icon={Mail}>
                <Input
                  id="email"
                  name="email"
                  type="email"
                  inputMode="email"
                  autoComplete="off"
                  placeholder="seu@email.com"
                  value={email}
                  onChange={(event) => {
                    setEmail(event.target.value);
                    if (fieldErrors.email) {
                      setFieldErrors((prev) => ({ ...prev, email: false }));
                    }
                  }}
                  required
                  aria-invalid={fieldErrors.email}
                  aria-describedby={error ? "login-error" : undefined}
                  className={inputErrorClass(!!fieldErrors.email)}
                />
              </IconField>

              <IconField id="password" label="Senha" icon={Lock}>
                <Input
                  id="password"
                  name="password"
                  type={showPassword ? "text" : "password"}
                  autoComplete="off"
                  placeholder="••••••••"
                  value={password}
                  onChange={(event) => {
                    setPassword(event.target.value);
                    if (fieldErrors.password) {
                      setFieldErrors((prev) => ({ ...prev, password: false }));
                    }
                  }}
                  required
                  aria-invalid={fieldErrors.password}
                  className={cn(inputErrorClass(!!fieldErrors.password), "pr-12")}
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((visible) => !visible)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 rounded-md p-1 text-[#6B7280] transition-colors duration-200 hover:text-[#1A1A1A] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#FF6B35]/40"
                  aria-label={showPassword ? "Ocultar senha" : "Mostrar senha"}
                >
                  {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </IconField>

              <div className="flex items-center gap-2">
                <Checkbox
                  id={rememberId}
                  checked={rememberMe}
                  onCheckedChange={(checked) => setRememberMe(checked === true)}
                  className="border-[#E5E7EB] data-[state=checked]:border-[#FF6B35] data-[state=checked]:bg-[#FF6B35]"
                />
                <Label
                  htmlFor={rememberId}
                  className="cursor-pointer text-sm font-normal text-[#6B7280]"
                >
                  Lembrar de mim
                </Label>
              </div>

              {error ? (
                <p
                  id="login-error"
                  role="alert"
                  className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700"
                >
                  {error}
                </p>
              ) : null}

              <Button
                type="submit"
                disabled={busy}
                className="h-12 w-full gap-2 rounded-xl bg-[#FF6B35] text-base font-semibold text-white shadow-sm transition-all duration-200 ease-out hover:bg-[#E55A28] hover:shadow-md focus-visible:ring-2 focus-visible:ring-[#FF6B35]/40 focus-visible:ring-offset-2 disabled:opacity-70"
              >
                {busy ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
                    Entrando…
                  </>
                ) : (
                  <>
                    Acessar Sistema
                    <ArrowRight className="h-4 w-4" aria-hidden />
                  </>
                )}
              </Button>
            </form>
          </div>

          <p className="mt-6 text-center text-xs text-[#6B7280] lg:text-left">
            © {new Date().getFullYear()} DataChef — Painel de operações
          </p>
        </div>
      </div>
    </div>
  );
}
