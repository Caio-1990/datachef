import React, { useEffect, useMemo, useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { useFilters } from "@/contexts/FilterContext";
import { useApiService } from "@/services/api";
import type { DashboardOverview, LogisticsOverview } from "@/types/api";
import { Bike, CheckCircle, DollarSign, ShoppingBasket, Ticket, TrendingUp, XCircle } from "lucide-react";

type CardTheme = {
  accent: string;
  iconBg: string;
  iconClass: string;
  valueClass?: string;
};

interface StatCardProps {
  title: string;
  value: string;
  description: string;
  icon: React.ElementType;
  theme: CardTheme;
}

function formatCurrency(value: number) {
  return value.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
}

function formatOneDecimalPt(value: number) {
  return value.toFixed(1).replace(".", ",");
}

function StatCard({ title, value, description, icon: Icon, theme }: StatCardProps) {
  return (
    <Card className="border-none shadow-sm bg-white overflow-hidden relative">
      <div className={`absolute top-0 left-0 w-1 h-full ${theme.accent}`} />
      <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
        <CardTitle className="text-sm font-medium text-slate-500">{title}</CardTitle>
        <div className={`p-2 rounded-lg ${theme.iconBg}`}>
          <Icon className={`h-4 w-4 ${theme.iconClass}`} />
        </div>
      </CardHeader>
      <CardContent>
        <div className={`text-2xl font-bold ${theme.valueClass ?? "text-slate-900"}`}>{value}</div>
        <p className="mt-1 text-xs text-slate-500">{description}</p>
      </CardContent>
    </Card>
  );
}

const THEMES = {
  revenue: {
    accent: "bg-orange-500",
    iconBg: "bg-orange-50",
    iconClass: "text-orange-600",
    valueClass: "text-orange-600",
  },
  orders: {
    accent: "bg-blue-500",
    iconBg: "bg-blue-50",
    iconClass: "text-blue-600",
  },
  ticket: {
    accent: "bg-violet-500",
    iconBg: "bg-violet-50",
    iconClass: "text-violet-600",
  },
  cancellationLow: {
    accent: "bg-emerald-500",
    iconBg: "bg-emerald-50",
    iconClass: "text-emerald-600",
    valueClass: "text-emerald-600",
  },
  cancellationHigh: {
    accent: "bg-red-500",
    iconBg: "bg-red-50",
    iconClass: "text-red-600",
    valueClass: "text-red-600",
  },
} satisfies Record<string, CardTheme>;

export function StatsCards() {
  const { dateRange, source } = useFilters("dashboard");
  const api = useApiService();
  const [data, setData] = useState<DashboardOverview | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [logistics, setLogistics] = useState<LogisticsOverview | null>(null);
  const [logisticsLoading, setLogisticsLoading] = useState(true);

  useEffect(() => {
    let mounted = true;

    const run = async () => {
      setIsLoading(true);
      try {
        const response = await api.fetchDashboardOverview({
          startDate: dateRange.startDate,
          endDate: dateRange.endDate,
          source,
        });
        if (mounted) {
          setData(response);
        }
      } finally {
        if (mounted) {
          setIsLoading(false);
        }
      }
    };

    void run();
    return () => {
      mounted = false;
    };
  }, [api, dateRange.endDate, dateRange.startDate, source]);

  useEffect(() => {
    let mounted = true;
    const run = async () => {
      setLogisticsLoading(true);
      try {
        const response = await api.fetchLogisticsOverview({
          startDate: dateRange.startDate,
          endDate: dateRange.endDate,
        });
        if (mounted) setLogistics(response);
      } catch {
        if (mounted) setLogistics(null);
      } finally {
        if (mounted) setLogisticsLoading(false);
      }
    };
    void run();
    return () => {
      mounted = false;
    };
  }, [api, dateRange.endDate, dateRange.startDate]);

  const cancellationRate = data?.kpis.cancellation_rate ?? 0;
  const cancellationTheme = cancellationRate <= 2 ? THEMES.cancellationLow : THEMES.cancellationHigh;

  const cards = useMemo(
    () => [
      {
        title: "Faturamento Total",
        value: data ? formatCurrency(data.kpis.gross_revenue) : "R$ 0,00",
        description: "no período",
        icon: DollarSign,
        theme: THEMES.revenue,
      },
      {
        title: "Total de Pedidos",
        value: data ? data.kpis.orders_count.toLocaleString("pt-BR") : "0",
        description: "no período",
        icon: ShoppingBasket,
        theme: THEMES.orders,
      },
      {
        title: "Ticket Médio",
        value: data ? formatCurrency(data.kpis.avg_ticket) : "R$ 0,00",
        description: "valor médio",
        icon: Ticket,
        theme: THEMES.ticket,
      },
      {
        title: "Taxa de Cancelamento",
        value: data ? `${cancellationRate.toFixed(1).replace(".", ",")}%` : "0,0%",
        description: "dos pedidos",
        icon: TrendingUp,
        theme: cancellationTheme,
      },
    ],
    [cancellationRate, cancellationTheme, data],
  );

  const logisticsKpis = logistics?.kpis;
  const timingTotal = (logisticsKpis?.on_time_count ?? 0) + (logisticsKpis?.off_time_count ?? 0);
  const onTimePct = timingTotal > 0 ? (100 * (logisticsKpis?.on_time_count ?? 0)) / timingTotal : 0;
  const offTimePct = timingTotal > 0 ? (100 * (logisticsKpis?.off_time_count ?? 0)) / timingTotal : 0;
  const avgDeliverySincePickup = logisticsKpis?.avg_delivery_minutes ?? 0;

  return (
    <div className="space-y-8">
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
        {cards.map((card) =>
          isLoading ? (
            <Card key={card.title} className="border-none shadow-sm bg-white overflow-hidden relative">
              <CardHeader className="pb-2">
                <Skeleton className="h-4 w-32" />
              </CardHeader>
              <CardContent>
                <Skeleton className="h-8 w-28 mb-2" />
                <Skeleton className="h-3 w-36" />
              </CardContent>
            </Card>
          ) : (
            <StatCard key={card.title} {...card} />
          ),
        )}
      </div>

      <div>
        <h2 className="text-lg font-semibold text-slate-900 mb-3">Logística — Tempo de Entrega</h2>
        <div className="grid gap-4 md:grid-cols-3">
          {logisticsLoading ? (
            <>
              {[1, 2, 3].map((i) => (
                <Card key={i} className="border-none shadow-sm bg-white">
                  <CardHeader className="pb-2">
                    <Skeleton className="h-4 w-40" />
                  </CardHeader>
                  <CardContent>
                    <Skeleton className="h-9 w-24 mb-2" />
                    <Skeleton className="h-3 w-32" />
                  </CardContent>
                </Card>
              ))}
            </>
          ) : logisticsKpis ? (
            <>
              <Card className="border-none shadow-sm bg-white overflow-hidden relative">
                <div className="absolute top-0 left-0 w-1 h-full bg-emerald-500" />
                <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                  <CardTitle className="text-sm font-medium text-slate-500">No prazo</CardTitle>
                  <div className="p-2 bg-emerald-50 rounded-lg">
                    <CheckCircle className="h-4 w-4 text-emerald-600" />
                  </div>
                </CardHeader>
                <CardContent>
                  <div className="text-2xl font-bold text-slate-900">
                    {(logisticsKpis.on_time_count ?? 0).toLocaleString("pt-BR")}
                  </div>
                  <p className="mt-1 text-sm font-medium text-emerald-600">
                    {formatOneDecimalPt(onTimePct)}%
                  </p>
                  <p className="mt-1 text-xs text-slate-500">Entregas dentro do tempo esperado</p>
                </CardContent>
              </Card>

              <Card className="border-none shadow-sm bg-white overflow-hidden relative">
                <div
                  className={`absolute top-0 left-0 w-1 h-full ${
                    logisticsKpis.off_time_count > 0 ? "bg-red-500" : "bg-slate-300"
                  }`}
                />
                <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                  <CardTitle className="text-sm font-medium text-slate-500">Fora do prazo</CardTitle>
                  <div
                    className={`p-2 rounded-lg ${logisticsKpis.off_time_count > 0 ? "bg-red-50" : "bg-slate-50"}`}
                  >
                    <XCircle
                      className={`h-4 w-4 ${logisticsKpis.off_time_count > 0 ? "text-red-600" : "text-slate-400"}`}
                    />
                  </div>
                </CardHeader>
                <CardContent>
                  <div className="text-2xl font-bold text-slate-900">
                    {(logisticsKpis.off_time_count ?? 0).toLocaleString("pt-BR")}
                  </div>
                  <p
                    className={`mt-1 text-sm font-medium ${
                      logisticsKpis.off_time_count > 0 ? "text-red-600" : "text-slate-500"
                    }`}
                  >
                    {formatOneDecimalPt(offTimePct)}%
                  </p>
                  <p className="mt-1 text-xs text-slate-500">Entregas após o tempo esperado</p>
                </CardContent>
              </Card>

              <Card className="border-none shadow-sm bg-white overflow-hidden relative">
                <div className="absolute top-0 left-0 w-1 h-full bg-blue-500" />
                <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                  <CardTitle className="text-sm font-medium text-slate-500">Tempo médio de entrega</CardTitle>
                  <div className="p-2 bg-blue-50 rounded-lg">
                    <Bike className="h-4 w-4 text-blue-600" />
                  </div>
                </CardHeader>
                <CardContent>
                  <div className="text-2xl font-bold text-slate-900">
                    {formatOneDecimalPt(avgDeliverySincePickup)} min
                  </div>
                  <p className="mt-1 text-xs text-slate-500">Desde a coleta até a entrega (Food Delivery)</p>
                </CardContent>
              </Card>
            </>
          ) : null}
        </div>
      </div>
    </div>
  );
}
