import { useEffect, useMemo, useState } from "react";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { PageFiltersBar } from "@/components/filters/PageFiltersBar";
import { useFilters } from "@/contexts/FilterContext";
import { useApiService } from "@/services/api";
import type { CancellationsData } from "@/types/api";
import { weekLabelFromBucketIso } from "@/utils/formatters";
import { DollarSign, Percent, XCircle } from "lucide-react";
import type { LucideIcon } from "lucide-react";

function formatCurrency(value: number) {
  return value.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
}

function formatCurrencyAxis(value: number) {
  return value.toLocaleString("pt-BR", { style: "currency", currency: "BRL", maximumFractionDigits: 0 });
}

type KpiCardProps = {
  title: string;
  value: string;
  description: string;
  icon: LucideIcon;
  accentClass: string;
  iconWrapClass: string;
  iconClass: string;
};

function KpiCard({ title, value, description, icon: Icon, accentClass, iconWrapClass, iconClass }: KpiCardProps) {
  return (
    <Card className="border-none shadow-sm bg-white overflow-hidden relative">
      <div className={`absolute top-0 left-0 w-1 h-full ${accentClass}`} />
      <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
        <CardTitle className="text-sm font-medium text-slate-500">{title}</CardTitle>
        <div className={`rounded-lg p-2.5 ${iconWrapClass}`}>
          <Icon className={`h-5 w-5 ${iconClass}`} aria-hidden />
        </div>
      </CardHeader>
      <CardContent>
        <p className="text-2xl font-bold text-slate-900 tabular-nums">{value}</p>
        <p className="mt-1 text-xs text-slate-400">{description}</p>
      </CardContent>
    </Card>
  );
}

export default function CancelamentosPage() {
  const { dateRange, source } = useFilters("cancelamentos");
  const api = useApiService();
  const [data, setData] = useState<CancellationsData | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let mounted = true;
    const run = async () => {
      setLoading(true);
      try {
        const response = await api.fetchAnalyticsCancellations(
          { startDate: dateRange.startDate, endDate: dateRange.endDate, source },
          "week",
        );
        if (mounted) setData(response);
      } catch {
        if (mounted) setData(null);
      } finally {
        if (mounted) setLoading(false);
      }
    };
    void run();
    return () => {
      mounted = false;
    };
  }, [api, dateRange.endDate, dateRange.startDate, source]);

  const weeklyChartData = useMemo(() => {
    const rows = (data?.timeseries ?? []).map((item) => {
      const { weekLabel, isoYear, week } = weekLabelFromBucketIso(item.bucket);
      return {
        bucket: item.bucket,
        weekLabel,
        isoYear,
        week,
        cancelled_orders: item.cancelled_orders,
        gross_lost_value: item.gross_lost_value,
      };
    });
    rows.sort((a, b) => (a.isoYear !== b.isoYear ? a.isoYear - b.isoYear : a.week - b.week));
    const years = new Set(rows.map((r) => r.isoYear));
    const multiYear = years.size > 1;
    return rows.map((r) => ({
      ...r,
      axisLabel: multiYear ? `S${r.week} '${String(r.isoYear).slice(-2)}` : r.weekLabel,
    }));
  }, [data?.timeseries]);

  const rate = data?.summary.cancellation_rate ?? 0;
  const lost = data?.summary.gross_lost_value ?? 0;
  const cancelled = data?.summary.cancelled_orders ?? 0;
  const totalOrders = data?.summary.total_orders ?? 0;

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-slate-900">Cancelamentos</h1>
      <PageFiltersBar pageKey="cancelamentos" />

      <div className="grid gap-4 md:grid-cols-3">
        {loading ? (
          [1, 2, 3].map((i) => (
            <Card key={i} className="border-none shadow-sm">
              <CardHeader className="pb-2">
                <Skeleton className="h-4 w-24" />
              </CardHeader>
              <CardContent>
                <Skeleton className="h-8 w-28 mb-2" />
                <Skeleton className="h-3 w-36" />
              </CardContent>
            </Card>
          ))
        ) : (
          <>
            <KpiCard
              title="Taxa de cancelamento"
              value={`${rate.toFixed(1).replace(".", ",")}%`}
              description={`${cancelled.toLocaleString("pt-BR")} de ${totalOrders.toLocaleString("pt-BR")} pedidos no período`}
              icon={Percent}
              accentClass="bg-rose-500"
              iconWrapClass="bg-rose-50"
              iconClass="text-rose-600"
            />
            <KpiCard
              title="Impacto financeiro"
              value={formatCurrency(lost)}
              description="Receita bruta perdida (pedidos cancelados)"
              icon={DollarSign}
              accentClass="bg-amber-500"
              iconWrapClass="bg-amber-50"
              iconClass="text-amber-600"
            />
            <KpiCard
              title="Total cancelados"
              value={cancelled.toLocaleString("pt-BR")}
              description="Pedidos com status cancelado no período"
              icon={XCircle}
              accentClass="bg-slate-400"
              iconWrapClass="bg-slate-100"
              iconClass="text-slate-600"
            />
          </>
        )}
      </div>

      <Card className="border-none shadow-sm">
        <CardHeader>
          <CardTitle className="text-lg font-semibold text-slate-900">Evolução semanal</CardTitle>
          <CardDescription>
            Impacto financeiro e volume de cancelamentos por semana do ano (S1, S2… — semana ISO, America/Sao_Paulo).
          </CardDescription>
        </CardHeader>
        <CardContent className="pl-2">
          {loading ? (
            <Skeleton className="h-[320px] w-full rounded-lg" />
          ) : weeklyChartData.length === 0 ? (
            <p className="py-12 text-center text-sm text-slate-500">Sem dados de cancelamento no período selecionado.</p>
          ) : (
            <div className="h-[320px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={weeklyChartData} margin={{ top: 10, right: 12, left: 8, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f1f5f9" />
                  <XAxis
                    dataKey="axisLabel"
                    axisLine={false}
                    tickLine={false}
                    tick={{ fill: "#64748b", fontSize: 12 }}
                    dy={10}
                  />
                  <YAxis
                    yAxisId="finance"
                    axisLine={false}
                    tickLine={false}
                    tick={{ fill: "#d97706", fontSize: 12 }}
                    tickFormatter={formatCurrencyAxis}
                    width={72}
                  />
                  <YAxis
                    yAxisId="count"
                    orientation="right"
                    axisLine={false}
                    tickLine={false}
                    tick={{ fill: "#e11d48", fontSize: 12 }}
                    allowDecimals={false}
                    width={40}
                  />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#fff",
                      borderRadius: "8px",
                      border: "none",
                      boxShadow: "0 4px 12px rgba(0,0,0,0.1)",
                    }}
                    labelFormatter={(_label, payload) => {
                      const p = payload?.[0]?.payload as { isoYear?: number; week?: number } | undefined;
                      if (p?.isoYear != null && p?.week != null) {
                        return `Semana ${p.week} (${p.isoYear})`;
                      }
                      return String(_label);
                    }}
                    formatter={(value: number, name: string) => {
                      if (name === "gross_lost_value") {
                        return [formatCurrency(Number(value)), "Impacto financeiro"];
                      }
                      return [Number(value).toLocaleString("pt-BR"), "Pedidos cancelados"];
                    }}
                  />
                  <Legend
                    verticalAlign="top"
                    height={36}
                    formatter={(value) =>
                      value === "gross_lost_value" ? "Impacto financeiro" : "Pedidos cancelados"
                    }
                  />
                  <Line
                    yAxisId="finance"
                    type="monotone"
                    dataKey="gross_lost_value"
                    name="gross_lost_value"
                    stroke="#d97706"
                    strokeWidth={2.5}
                    dot={{ r: 3, fill: "#d97706" }}
                    activeDot={{ r: 5 }}
                  />
                  <Line
                    yAxisId="count"
                    type="monotone"
                    dataKey="cancelled_orders"
                    name="cancelled_orders"
                    stroke="#e11d48"
                    strokeWidth={2.5}
                    dot={{ r: 3, fill: "#e11d48" }}
                    activeDot={{ r: 5 }}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
