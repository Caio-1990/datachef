import { cn } from "@/lib/utils";
import {
  BarChart3,
  ChevronDown,
  LayoutDashboard,
  Link2,
  Settings,
  ShoppingBag,
  TrendingUp,
  Truck,
  XCircle,
} from "lucide-react";
import { useMemo, useState } from "react";
import { NavLink, useLocation } from "react-router-dom";

type NavItem = {
  label: string;
  to: string;
  icon: React.ComponentType<{ className?: string }>;
};

const TOP_LEVEL_ITEMS: NavItem[] = [
  { label: "Dashboard", to: "/dashboard", icon: LayoutDashboard },
  { label: "Pedidos", to: "/pedidos", icon: ShoppingBag },
  { label: "Logistica", to: "/logistica", icon: Truck },
  { label: "Integracoes", to: "/integracoes", icon: Link2 },
  { label: "Configuracoes", to: "/configuracoes", icon: Settings },
];

const ANALYTICS_ITEMS: NavItem[] = [
  { label: "Analise de Vendas", to: "/analise-vendas", icon: BarChart3 },
  { label: "Cancelamentos", to: "/cancelamentos", icon: XCircle },
  { label: "Performance", to: "/performance", icon: TrendingUp },
];

function navLinkClass(isActive: boolean) {
  return cn(
    "flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm transition-colors",
    isActive
      ? "bg-orange-500/15 text-orange-400"
      : "text-slate-300 hover:bg-slate-900 hover:text-white",
  );
}

export function AppSidebar({ allowedRoutes }: { allowedRoutes: string[] }) {
  const location = useLocation();
  const allowed = useMemo(() => new Set(allowedRoutes), [allowedRoutes]);

  const visibleTopLevel = TOP_LEVEL_ITEMS.filter((item) => allowed.has(item.to));
  const visibleAnalytics = ANALYTICS_ITEMS.filter((item) => allowed.has(item.to));
  const analyticsActive = visibleAnalytics.some((item) => location.pathname === item.to);
  const [analyticsOpen, setAnalyticsOpen] = useState(analyticsActive);

  return (
    <aside className="w-72 bg-slate-950 text-white min-h-screen hidden md:flex flex-col">
      <div className="px-6 py-7 border-b border-slate-800">
        <h1 className="text-xl font-bold">
          Data<span className="text-orange-500">Chef</span>
        </h1>
        <p className="mt-1 text-xs text-slate-400">Painel de Operacoes</p>
      </div>

      <nav className="p-4 space-y-1 flex-1 overflow-y-auto">
        {visibleTopLevel.map((item) => (
          <NavLink key={item.to} to={item.to} className={({ isActive }) => navLinkClass(isActive)}>
            <item.icon className="h-4 w-4" />
            {item.label}
          </NavLink>
        ))}

        {visibleAnalytics.length > 0 ? (
          <div className="pt-1">
            <button
              type="button"
              onClick={() => setAnalyticsOpen((open) => !open)}
              className={cn(
                "flex w-full items-center justify-between rounded-lg px-3 py-2.5 text-sm transition-colors",
                analyticsActive
                  ? "bg-orange-500/10 text-orange-300"
                  : "text-slate-300 hover:bg-slate-900 hover:text-white",
              )}
            >
              <span className="flex items-center gap-3">
                <BarChart3 className="h-4 w-4" />
                Analises
              </span>
              <ChevronDown className={cn("h-4 w-4 transition-transform", analyticsOpen ? "rotate-180" : "")} />
            </button>
            {analyticsOpen ? (
              <div className="mt-1 space-y-1 pl-4">
                {visibleAnalytics.map((item) => (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    className={({ isActive }) => navLinkClass(isActive)}
                  >
                    <item.icon className="h-4 w-4" />
                    {item.label}
                  </NavLink>
                ))}
              </div>
            ) : null}
          </div>
        ) : null}
      </nav>
    </aside>
  );
}
