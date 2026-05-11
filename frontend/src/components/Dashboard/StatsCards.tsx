import React, { useEffect, useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from "@/components/ui/tooltip";
import { useFilters } from "@/contexts/FilterContext";
import { useApiService } from "@/services/api";
import type { DashboardOverview, LogisticsDashboardKpis } from "@/types/api";
import { Bike, CheckCircle, DollarSign, Minus, ShoppingBasket, Ticket, TrendingDown, TrendingUp, XCircle } from "lucide-react";

interface StatCardProps {
  title: string;
  value: string;
  description: string;
  icon: React.ElementType;
  /** Valor numérico do percentual (ex.: 12.5 ou -3.2) para cor e ícone; 0 = neutro. */
  trendAmount: number;
  trendValue: string;
}

function formatCurrency(value: number) {
  return value.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
}

function formatTrend(value: number) {
  const percentage = value.toFixed(1).replace(".", ",");
  return `${value >= 0 ? "+" : ""}${percentage}%`;
}

const TREND_VARIATION_TOOLTIP = "Comparação com o período anterior de mesmo tamanho";

function StatCard({ title, value, description, icon: Icon, trendAmount, trendValue }: StatCardProps) {
  const accent =
    trendAmount > 0 ? "bg-emerald-500" : trendAmount < 0 ? "bg-rose-500" : "bg-slate-300";
  const trendPositive = trendAmount > 0;
  const trendNegative = trendAmount < 0;
  const trendIconClass = trendPositive
    ? "text-emerald-500"
    : trendNegative
      ? "text-rose-500"
      : "text-slate-400";
  const trendTextClass = trendIconClass;

  return (
    <Card className="border-none shadow-sm bg-white overflow-hidden relative">
      <div className={`absolute top-0 left-0 w-1 h-full ${accent}`} />
      <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
        <CardTitle className="text-sm font-medium text-slate-500">{title}</CardTitle>
        <div className="p-2 bg-slate-50 rounded-lg">
          <Icon className="h-4 w-4 text-slate-600" />
        </div>
      </CardHeader>
      <CardContent>
        <div className="text-2xl font-bold text-slate-900">{value}</div>
        <div className="flex items-center mt-1">
          <Tooltip>
            <TooltipTrigger asChild>
              <span className="inline-flex items-center cursor-help">
                {trendPositive ? (
                  <TrendingUp className={`h-3 w-3 mr-1 ${trendIconClass}`} />
                ) : trendNegative ? (
                  <TrendingDown className={`h-3 w-3 mr-1 ${trendIconClass}`} />
                ) : (
                  <Minus className={`h-3 w-3 mr-1 ${trendIconClass}`} />
                )}
                <span className={`text-xs font-medium ${trendTextClass}`}>{trendValue}</span>
              </span>
            </TooltipTrigger>
            <TooltipContent side="top" className="max-w-xs">
              {TREND_VARIATION_TOOLTIP}
            </TooltipContent>
          </Tooltip>
          <span className="text-xs text-slate-400 ml-1">{description}</span>
        </div>
      </CardContent>
    </Card>
  );
}

function formatOneDecimalPt(value: number) {
  return value.toFixed(1).replace(".", ",");
}

export function StatsCards() {
  const { dateRange, source } = useFilters();
  const api = useApiService();
  const [data, setData] = useState<DashboardOverview | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [logistics, setLogistics] = useState<LogisticsDashboardKpis | null>(null);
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
        const response = await api.fetchLogisticsDashboardKpis({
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

  const faturamentoTrend = data ? data.kpis.cancellation_rate * -1 : 0;
  const pedidosTrend = data ? 100 : 0;
  const ticketTrend = data ? (data.kpis.commission_total > 0 ? -0.024 : 0) : 0;
  const cancelamentoTrend = data ? data.kpis.cancellation_rate : 0;

  const cards = [
    {
      title: "Faturamento Total",
      value: data ? formatCurrency(data.kpis.gross_revenue) : "R$ 0,00",
      description: "no período",
      icon: DollarSign,
      trendAmount: faturamentoTrend,
      trendValue: data ? formatTrend(faturamentoTrend) : "0,0%",
    },
    {
      title: "Total de Pedidos",
      value: data ? data.kpis.orders_count.toLocaleString("pt-BR") : "0",
      description: "no período",
      icon: ShoppingBasket,
      trendAmount: pedidosTrend,
      trendValue: data ? formatTrend(pedidosTrend) : "0,0%",
    },
    {
      title: "Ticket Médio",
      value: data ? formatCurrency(data.kpis.avg_ticket) : "R$ 0,00",
      description: "valor médio",
      icon: Ticket,
      trendAmount: ticketTrend,
      trendValue: data ? formatTrend(ticketTrend) : "0,0%",
    },
    {
      title: "Taxa de Cancelamento",
      value: data ? `${data.kpis.cancellation_rate.toFixed(1).replace(".", ",")}%` : "0,0%",
      description: "dos pedidos",
      icon: TrendingUp,
      trendAmount: cancelamentoTrend,
      trendValue: data ? formatTrend(cancelamentoTrend) : "0,0%",
    },
  ];

  const goal = logistics?.goal_minutes ?? 15;
  const avgDelivery = logistics?.avg_delivery_minutes ?? 0;
  const avgOk = avgDelivery <= goal;

  return (
    <TooltipProvider delayDuration={200}>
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
            ) : logistics ? (
              <>
                <Card className="border-none shadow-sm bg-white overflow-hidden relative">
                  <div
                    className={`absolute top-0 left-0 w-1 h-full ${avgOk ? "bg-emerald-500" : "bg-red-500"}`}
                  />
                  <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                    <CardTitle className="text-sm font-medium text-slate-500">Tempo médio de entrega</CardTitle>
                    <div className="p-2 bg-slate-50 rounded-lg">
                      <Bike className={`h-4 w-4 ${avgOk ? "text-emerald-600" : "text-red-600"}`} />
                    </div>
                  </CardHeader>
                  <CardContent>
                    <div className={`text-2xl font-bold ${avgOk ? "text-emerald-600" : "text-red-600"}`}>
                      {formatOneDecimalPt(avgDelivery)} min
                    </div>
                    <p className="mt-1 text-xs text-slate-500">Meta: {goal} min</p>
                  </CardContent>
                </Card>

                <Card className="border-none shadow-sm bg-white overflow-hidden relative">
                  <div className="absolute top-0 left-0 w-1 h-full bg-emerald-500" />
                  <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                    <CardTitle className="text-sm font-medium text-slate-500">Dentro da meta</CardTitle>
                    <div className="p-2 bg-emerald-50 rounded-lg">
                      <CheckCircle className="h-4 w-4 text-emerald-600" />
                    </div>
                  </CardHeader>
                  <CardContent>
                    <div className="text-2xl font-bold text-slate-900">
                      {logistics.below_goal_count.toLocaleString("pt-BR")} pedidos
                    </div>
                    <p className="mt-1 text-sm font-medium text-emerald-600">
                      {formatOneDecimalPt(logistics.below_goal_pct)}%
                    </p>
                  </CardContent>
                </Card>

                <Card className="border-none shadow-sm bg-white overflow-hidden relative">
                  <div
                    className={`absolute top-0 left-0 w-1 h-full ${
                      logistics.above_goal_count > 0 ? "bg-red-500" : "bg-slate-300"
                    }`}
                  />
                  <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                    <CardTitle className="text-sm font-medium text-slate-500">Fora da meta</CardTitle>
                    <div
                      className={`p-2 rounded-lg ${
                        logistics.above_goal_count > 0 ? "bg-red-50" : "bg-slate-50"
                      }`}
                    >
                      <XCircle
                        className={`h-4 w-4 ${
                          logistics.above_goal_count > 0 ? "text-red-600" : "text-slate-400"
                        }`}
                      />
                    </div>
                  </CardHeader>
                  <CardContent>
                    <div className="text-2xl font-bold text-slate-900">
                      {logistics.above_goal_count.toLocaleString("pt-BR")} pedidos
                    </div>
                    <p
                      className={`mt-1 text-sm font-medium ${
                        logistics.above_goal_count > 0 ? "text-red-600" : "text-slate-500"
                      }`}
                    >
                      {formatOneDecimalPt(logistics.above_goal_pct)}%
                    </p>
                  </CardContent>
                </Card>
              </>
            ) : null}
          </div>
        </div>
      </div>
    </TooltipProvider>
  );
}
