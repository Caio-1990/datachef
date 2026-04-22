import React from 'react';
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { 
  DollarSign, 
  ShoppingBasket, 
  Ticket, 
  TrendingUp, 
  TrendingDown 
} from 'lucide-react';

interface StatCardProps {
  title: string;
  value: string;
  description: string;
  icon: React.ElementType;
  trend: 'up' | 'down';
  trendValue: string;
}

function StatCard({ title, value, description, icon: Icon, trend, trendValue }: StatCardProps) {
  return (
    <Card className="border-none shadow-sm bg-white overflow-hidden relative">
      <div className={`absolute top-0 left-0 w-1 h-full ${trend === 'up' ? 'bg-emerald-500' : 'bg-rose-500'}`} />
      <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
        <CardTitle className="text-sm font-medium text-slate-500">{title}</CardTitle>
        <div className="p-2 bg-slate-50 rounded-lg">
          <Icon className="h-4 w-4 text-slate-600" />
        </div>
      </CardHeader>
      <CardContent>
        <div className="text-2xl font-bold text-slate-900">{value}</div>
        <div className="flex items-center mt-1">
          {trend === 'up' ? (
            <TrendingUp className="h-3 w-3 text-emerald-500 mr-1" />
          ) : (
            <TrendingDown className="h-3 w-3 text-rose-500 mr-1" />
          )}
          <span className={`text-xs font-medium ${trend === 'up' ? 'text-emerald-500' : 'text-rose-500'}`}>
            {trendValue}
          </span>
          <span className="text-xs text-slate-400 ml-1">{description}</span>
        </div>
      </CardContent>
    </Card>
  );
}

export function StatsCards() {
  return (
    <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
      <StatCard
        title="Faturamento Total"
        value="R$ 45.231,89"
        description="vs. mês anterior"
        icon={DollarSign}
        trend="up"
        trendValue="+12.5%"
      />
      <StatCard
        title="Total de Pedidos"
        value="1.284"
        description="vs. mês anterior"
        icon={ShoppingBasket}
        trend="up"
        trendValue="+8.2%"
      />
      <StatCard
        title="Ticket Médio"
        value="R$ 35,22"
        description="vs. mês anterior"
        icon={Ticket}
        trend="down"
        trendValue="-2.4%"
      />
      <StatCard
        title="Taxa de Conversão"
        value="18.5%"
        description="vs. mês anterior"
        icon={TrendingUp}
        trend="up"
        trendValue="+4.1%"
      />
    </div>
  );
}
