import { useEffect, useMemo, useState } from "react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useFilters } from "@/contexts/FilterContext";
import { useApiService } from "@/services/api";
import type { OrdersSummary } from "@/types/api";
import { formatChartDateTick, translateOrderStatus } from "@/utils/formatters";
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

export default function PedidosPage() {
  const { dateRange, source } = useFilters();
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

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold text-slate-900">Pedidos</h1>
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
    </div>
  );
}
