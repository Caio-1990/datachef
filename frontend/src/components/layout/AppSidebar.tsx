import { cn } from "@/lib/utils";
import {
  BarChart3,
  LayoutDashboard,
  Link2,
  Settings,
  ShoppingBag,
  Store,
  Truck,
  XCircle,
} from "lucide-react";
import { useMemo } from "react";
import { NavLink, useLocation } from "react-router-dom";

type NavItem = {
  label: string;
  to: string;
  icon: React.ComponentType<{ className?: string }>;
  /** Match por prefixo (ex.: /ifood cobre /ifood/financeiro). */
  matchPrefix?: boolean;
};

const TOP_LEVEL_ITEMS: NavItem[] = [
  { label: "OnePage", to: "/dashboard", icon: LayoutDashboard },
  { label: "Pedidos", to: "/pedidos", icon: ShoppingBag },
  { label: "Analise de Vendas", to: "/analise-vendas", icon: BarChart3 },
  { label: "Cancelamentos", to: "/cancelamentos", icon: XCircle },
  { label: "Logistica", to: "/logistica", icon: Truck },
  { label: "iFood", to: "/ifood", icon: Store, matchPrefix: true },
  { label: "Integracoes", to: "/integracoes", icon: Link2 },
  { label: "Configuracoes", to: "/configuracoes", icon: Settings },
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
  const visibleTopLevel = TOP_LEVEL_ITEMS.filter((item) => {
    if (item.matchPrefix) {
      return allowed.has(item.to) || [...allowed].some((route) => route.startsWith(`${item.to}/`));
    }
    return allowed.has(item.to);
  });

  return (
    <aside className="w-72 bg-slate-950 text-white min-h-screen hidden md:flex flex-col">
      <div className="px-6 py-7 border-b border-slate-800">
        <h1 className="text-xl font-bold">
          Data<span className="text-orange-500">Chef</span>
        </h1>
        <p className="mt-1 text-xs text-slate-400">Painel de Operacoes</p>
      </div>

      <nav className="p-4 space-y-1 flex-1 overflow-y-auto">
        {visibleTopLevel.map((item) => {
          const isActive = item.matchPrefix
            ? location.pathname === item.to || location.pathname.startsWith(`${item.to}/`)
            : undefined;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive: linkActive }) =>
                navLinkClass(item.matchPrefix ? Boolean(isActive) : linkActive)
              }
            >
              <item.icon className="h-4 w-4" />
              {item.label}
            </NavLink>
          );
        })}
      </nav>
    </aside>
  );
}
