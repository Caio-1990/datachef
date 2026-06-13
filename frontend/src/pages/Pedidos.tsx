import { useEffect, useMemo, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { PageFiltersBar } from "@/components/filters/PageFiltersBar";
import { OrdersHourlyChart } from "@/components/pedidos/OrdersHourlyChart";
import { useFilters } from "@/contexts/FilterContext";
import { useApiService } from "@/services/api";
import type { OrdersSummary } from "@/types/api";
import { intensityColor } from "@/utils/chartIntensity";
import { formatChartDateTick, translateOrderStatus } from "@/utils/formatters";
import { resolveWeekdayDistribution } from "@/utils/weekdayDistribution";
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

export default function PedidosPage() {
  const { dateRange, source } = useFilters("pedidos");
  const api = useApiService();
  const [data, setData] = useState<OrdersSummary | null>(null);

  useEffect(() => {
    let mounted = true;
    const run = async () => {
      const response = await api.fetchOrdersSummary({ startDate: dateRange.startDate, endDate: dateRange.endDate, source });
      if (mounted) setData(response);
    };
    void run();
    return () => {
      mounted = false;
    };
  }, [api, dateRange.endDate, dateRange.startDate, source]);

  const timeseries = useMemo(
    () => (data?.timeseries ?? []).map((item) => ({ bucket: item.bucket, total: item.orders_count })),
    [data],
  );

  const status = useMemo(
    () =>
      (data?.status_distribution ?? []).map((item) => ({
        ...item,
        status_label: translateOrderStatus(item.status),
      })),
    [data],
  );

  const weekdays = useMemo(() => {
    if (!data) return [];
    return resolveWeekdayDistribution(data.weekday_distribution, data.timeseries);
  }, [data]);

  const maxWeekday = useMemo(() => Math.max(0, ...weekdays.map((d) => d.orders_count)), [weekdays]);

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold text-slate-900">Pedidos</h1>
      <PageFiltersBar pageKey="pedidos" />
      <div className="grid gap-4 lg:grid-cols-2">
        <Card className="border-none shadow-sm">
          <CardHeader>
            <CardTitle>Volume temporal</CardTitle>
            <CardDescription>Total de pedidos por dia</CardDescription>
          </CardHeader>
          <CardContent className="h-[320px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={timeseries}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f1f5f9" />
                <XAxis dataKey="bucket" axisLine={false} tickLine={false} tickFormatter={formatChartDateTick} />
                <YAxis axisLine={false} tickLine={false} />
                <Tooltip labelFormatter={(label) => formatChartDateTick(String(label))} />
                <Bar dataKey="total" fill="#f97316" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>
        <Card className="border-none shadow-sm">
          <CardHeader>
            <CardTitle>Distribuição por status</CardTitle>
            <CardDescription>Cores preservadas do tema</CardDescription>
          </CardHeader>
          <CardContent className="h-[320px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={status}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f1f5f9" />
                <XAxis dataKey="status_label" axisLine={false} tickLine={false} />
                <YAxis axisLine={false} tickLine={false} />
                <Tooltip />
                <Bar dataKey="orders_count" radius={[4, 4, 0, 0]}>
                  {status.map((item, index) => (
                    <Cell key={item.status} fill={index === 0 ? "#f97316" : "#cbd5e1"} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>
      </div>

      <OrdersHourlyChart data={data?.hourly_distribution} loading={!data} />

      <Card className="border-none shadow-sm">
        <CardHeader>
          <CardTitle>Pedidos por dia da semana</CardTitle>
          <CardDescription>
            Total no período agrupado por dia (segunda a domingo, fuso America/Sao_Paulo).
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-2">
          {!data ? (
            <p className="py-8 text-center text-sm text-slate-500">Carregando…</p>
          ) : weekdays.length === 0 ? (
            <p className="py-8 text-center text-sm text-slate-500">Sem dados no período selecionado.</p>
          ) : (
            weekdays.map((item) => {
              const ratio = maxWeekday > 0 ? item.orders_count / maxWeekday : 0;
              const isPeak = maxWeekday > 0 && item.orders_count === maxWeekday;
              const bg = intensityColor(ratio);
              return (
                <div key={item.weekday} className="flex items-center gap-3 text-sm">
                  <div className="w-10 shrink-0 font-medium tabular-nums text-slate-600">{item.label}</div>
                  <div className="relative h-8 flex-1 overflow-hidden rounded-md bg-transparent">
                    {item.orders_count > 0 ? (
                      <div
                        className="h-full rounded-md"
                        style={{
                          width: `${Math.max(2, Math.round(ratio * 100))}%`,
                          backgroundColor: bg,
                        }}
                        aria-hidden
                      />
                    ) : null}
                    {isPeak ? (
                      <div className="absolute inset-y-0 left-2 flex items-center">
                        <Badge variant="outline" className="border-slate-300 bg-white/70 text-slate-700">
                          Pico
                        </Badge>
                      </div>
                    ) : null}
                  </div>
                  <div className="w-10 shrink-0 text-right tabular-nums text-slate-700">{item.orders_count}</div>
                </div>
              );
            })
          )}
        </CardContent>
      </Card>
    </div>
  );
}
