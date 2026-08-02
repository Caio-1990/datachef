import { IFOOD_TABS, type IfoodTabDefinition } from "@/components/ifood/ifoodTabs";
import { cn } from "@/lib/utils";
import { useMemo } from "react";
import { NavLink } from "react-router-dom";

type IfoodTabNavProps = {
  allowedRoutes: string[];
};

export function IfoodTabNav({ allowedRoutes }: IfoodTabNavProps) {
  const allowed = useMemo(() => new Set(allowedRoutes), [allowedRoutes]);
  const visibleTabs = useMemo(
    () => IFOOD_TABS.filter((tab: IfoodTabDefinition) => allowed.has(tab.path)),
    [allowed],
  );

  if (visibleTabs.length === 0) {
    return null;
  }

  return (
    <nav
      className="flex h-auto flex-wrap gap-1 rounded-lg bg-slate-100 p-1"
      aria-label="Áreas do módulo iFood"
    >
      {visibleTabs.map((tab) => (
        <NavLink
          key={tab.path}
          to={tab.path}
          className={({ isActive }) =>
            cn(
              "rounded-md px-3 py-1.5 text-sm font-medium text-slate-600 transition-colors",
              isActive ? "bg-white text-slate-900 shadow-sm" : "hover:text-slate-900",
            )
          }
        >
          {tab.label}
        </NavLink>
      ))}
    </nav>
  );
}
