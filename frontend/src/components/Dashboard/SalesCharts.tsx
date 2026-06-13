import React, { useEffect, useMemo, useState } from "react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { useFilters } from "@/contexts/FilterContext";
import { useApiService } from "@/services/api";
import type { RevenueByMonthResponse, RevenueByPeriodResponse } from "@/types/api";
import { weekLabelFromBucketIso } from "@/utils/formatters";

function formatCurrencyAxis(value: number) {
  return value.toLocaleString("pt-BR", { style: "currency", currency: "BRL", maximumFractionDigits: 0 });
}

function formatCurrencyTooltip(value: number) {
  return value.toLocaleString("pt-BR", { style: "currency", currency: "BRL", minimumFractionDigits: 2 });
}

export function SalesCharts() {
  const { dateRange, source } = useFilters("dashboard");
  const api = useApiService();
  const [revenuePeriod, setRevenuePeriod] = useState<RevenueByPeriodResponse | null>(null);
  const [revenueMonth, setRevenueMonth] = useState<RevenueByMonthResponse | null>(null);

  useEffect(() => {
    let mounted = true;

    const run = async () => {
      const [byPeriod, byMonth] = await Promise.all([
        api.fetchRevenueByPeriod(
          { startDate: dateRange.startDate, endDate: dateRange.endDate, source },
          "week",
        ),
        api.fetchRevenueByMonth({ source }, 6),
      ]);
      if (mounted) {
        setRevenuePeriod(byPeriod);
        setRevenueMonth(byMonth);
      }
    };

    void run();
    return () => {
      mounted = false;
    };
  }, [api, dateRange.endDate, dateRange.startDate, source]);

  const weeklyData = useMemo(
    () =>
      (revenuePeriod?.series ?? []).map((item) => {
        const { weekLabel, isoYear, week } = weekLabelFromBucketIso(item.bucket);
        return {
          weekLabel,
          isoYear,
          week,
          bucket: item.bucket,
          gross_revenue: item.gross_revenue,
          orders_count: item.orders_count,
        };
      }),
    [revenuePeriod],
  );

  const monthlyData = useMemo(() => revenueMonth?.series ?? [], [revenueMonth]);

  return (
    <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-7">
      <Card className="col-span-4 border-none shadow-sm">
        <CardHeader>
          <CardTitle className="text-lg font-semibold text-slate-900">Faturamento semanal</CardTitle>
          <CardDescription>
            Por semana do ano (S1, S2… — semana ISO, fuso America/Sao_Paulo). Pedidos não cancelados.
          </CardDescription>
        </CardHeader>
        <CardContent className="pl-2">
          <div className="h-[300px] w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={weeklyData} margin={{ top: 10, right: 30, left: 8, bottom: 0 }}>
                <defs>
                  <linearGradient id="colorRevenueWeek" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#f97316" stopOpacity={0.3} />
                    <stop offset="95%" stopColor="#f97316" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f1f5f9" />
                <XAxis
                  dataKey="weekLabel"
                  axisLine={false}
                  tickLine={false}
                  tick={{ fill: "#64748b", fontSize: 12 }}
                  dy={10}
                />
                <YAxis
                  axisLine={false}
                  tickLine={false}
                  tick={{ fill: "#64748b", fontSize: 12 }}
                  tickFormatter={formatCurrencyAxis}
                />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#fff",
                    borderRadius: "8px",
                    border: "none",
                    boxShadow: "0 4px 12px rgba(0,0,0,0.1)",
                  }}
                  formatter={(value: number) => [formatCurrencyTooltip(Number(value)), "Faturamento bruto"]}
                  labelFormatter={(label, payload) => {
                    const p = payload?.[0]?.payload as { isoYear?: number; week?: number } | undefined;
                    if (p?.isoYear != null && p?.week != null) {
                      return `Semana ${p.week} (${p.isoYear})`;
                    }
                    return String(label);
                  }}
                />
                <Area
                  type="monotone"
                  dataKey="gross_revenue"
                  stroke="#f97316"
                  strokeWidth={3}
                  fillOpacity={1}
                  fill="url(#colorRevenueWeek)"
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </CardContent>
      </Card>

      <Card className="col-span-3 border-none shadow-sm">
        <CardHeader>
          <CardTitle className="text-lg font-semibold text-slate-900">Faturamento Mensal</CardTitle>
          <CardDescription>Comparativo dos últimos 6 meses</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="h-[300px] w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={monthlyData}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f1f5f9" />
                <XAxis
                  dataKey="month"
                  axisLine={false}
                  tickLine={false}
                  tick={{ fill: "#64748b", fontSize: 12 }}
                  dy={10}
                />
                <YAxis
                  axisLine={false}
                  tickLine={false}
                  tick={{ fill: "#64748b", fontSize: 12 }}
                  tickFormatter={formatCurrencyAxis}
                />
                <Tooltip
                  cursor={{ fill: "#f8fafc" }}
                  contentStyle={{
                    backgroundColor: "#fff",
                    borderRadius: "8px",
                    border: "none",
                    boxShadow: "0 4px 12px rgba(0,0,0,0.1)",
                  }}
                  formatter={(value: number) => [formatCurrencyTooltip(value), "Faturamento bruto"]}
                />
                <Bar dataKey="gross_revenue" radius={[4, 4, 0, 0]}>
                  {monthlyData.map((entry) => (
                    <Cell key={entry.month} fill={entry.is_current_month ? "#ea580c" : "#f97316"} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
