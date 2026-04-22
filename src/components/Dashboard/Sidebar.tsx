import React from 'react';
import { 
  LayoutDashboard, 
  ShoppingBag, 
  TrendingUp, 
  XCircle, 
  Settings, 
  LogOut,
  UtensilsCrossed,
  BarChart3
} from 'lucide-react';
import { cn } from '@/lib/utils';

interface SidebarProps {
  className?: string;
}

const menuItems = [
  { icon: LayoutDashboard, label: 'Dashboard', active: true },
  { icon: ShoppingBag, label: 'Pedidos', active: false },
  { icon: BarChart3, label: 'Análise de Vendas', active: false },
  { icon: XCircle, label: 'Cancelamentos', active: false },
  { icon: TrendingUp, label: 'Performance', active: false },
  { icon: Settings, label: 'Configurações', active: false },
];

export function Sidebar({ className }: SidebarProps) {
  return (
    <div className={cn("pb-12 min-h-screen bg-slate-950 text-white w-64 hidden md:flex flex-col", className)}>
      <div className="px-6 py-8 flex items-center gap-3">
        <div className="bg-orange-500 p-2 rounded-xl">
          <UtensilsCrossed className="h-6 w-6 text-white" />
        </div>
        <span className="text-xl font-bold tracking-tight">Gourmet<span className="text-orange-500">BI</span></span>
      </div>
      
      <div className="flex-1 px-4 space-y-2">
        <div className="py-2">
          <h2 className="mb-2 px-4 text-xs font-semibold uppercase tracking-wider text-slate-500">
            Menu Principal
          </h2>
          <div className="space-y-1">
            {menuItems.map((item) => (
              <button
                key={item.label}
                className={cn(
                  "w-full flex items-center gap-3 px-4 py-3 text-sm font-medium rounded-lg transition-colors",
                  item.active 
                    ? "bg-orange-500/10 text-orange-500" 
                    : "text-slate-400 hover:text-white hover:bg-slate-900"
                )}
              >
                <item.icon className="h-5 w-5" />
                {item.label}
              </button>
            ))}
          </div>
        </div>
      </div>

      <div className="px-4 mt-auto">
        <button className="w-full flex items-center gap-3 px-4 py-3 text-sm font-medium text-slate-400 rounded-lg hover:text-white hover:bg-slate-900 transition-colors">
          <LogOut className="h-5 w-5" />
          Sair
        </button>
      </div>
    </div>
  );
}
