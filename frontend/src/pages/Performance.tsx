import { useEffect, useMemo, useState } from "react";
import { TableHeatmap } from "@/components/analytics/TableHeatmap";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { useAuth } from "@/contexts/AuthContext";
import { useFilters } from "@/contexts/FilterContext";
import { useApiService } from "@/services/api";
import type { PerformanceData, TableHeatmapRow } from "@/types/api";
import { Bike, CheckCircle, ChefHat, Clock, XCircle } from "lucide-react";
import type { LucideIcon } from "lucide-react";

const STATUS_CARDS: Array<{
  key: string;
  label: string;
  icon: LucideIcon;
  className: string;
  iconClassName: string;
}> = [
  {
    key: "aguardando",
    label: "Aguardando",
    icon: Clock,
    className: "border-slate-200 bg-slate-50",
    iconClassName: "text-slate-500",
  },
  {
    key: "preparando",
    label: "Preparando",
    icon: ChefHat,
    className: "border-amber-200 bg-amber-50",
    iconClassName: "text-amber-600",
  },
  {
    key: "saiu",
    label: "Saiu para entrega",
    icon: Bike,
    className: "border-blue-200 bg-blue-50",
    iconClassName: "text-blue-600",
  },
  {
    key: "entregue",
    label: "Entregue",
    icon: CheckCircle,
    className: "border-emerald-200 bg-emerald-50",
    iconClassName: "text-emerald-600",
  },
  {
    key: "cancelado",
    label: "Cancelado",
    icon: XCircle,
    className: "border-red-200 bg-red-50",
    iconClassName: "text-red-600",
  },
];

function buildStatusCounts(snapshot: PerformanceData["status_snapshot"]): Record<string, number> {
  const raw: Record<string, number> = {};
  for (const item of snapshot ?? []) {
    const k = String(item.status).toLowerCase();
    raw[k] = (raw[k] ?? 0) + item.orders_count;
  }
  return {
    aguardando: (raw.pending ?? 0) + (raw.confirmed ?? 0),
    preparando: raw.preparing ?? 0,
    saiu: raw.dispatched ?? 0,
    entregue: raw.delivered ?? 0,
    cancelado: raw.cancelled ?? 0,
  };
}

function intensityColor(ratio: number): string {
  if (ratio <= 0) return "transparent";
  if (ratio <= 0.25) return "#FFF3E0";
  if (ratio <= 0.5) return "#FFB74D";
  if (ratio <= 0.75) return "#FF9800";
  return "#E65100";
}

export default function PerformancePage() {
  const { dateRange, source } = useFilters();
  const { accessToken } = useAuth();
  const api = useApiService();
  const [data, setData] = useState<PerformanceData | null>(null);
  const [tableHeatmapData, setTableHeatmapData] = useState<TableHeatmapRow[]>([]);
  const [tableHeatmapLoading, setTableHeatmapLoading] = useState(true);

  useEffect(() => {
    if (!accessToken) {
      return;
    }
    let mounted = true;
    const run = async () => {
      const response = await api.fetchAnalyticsPerformance({ startDate: dateRange.startDate, endDate: dateRange.endDate, source });
      if (mounted) setData(response);
    };
    void run();
    return () => {
      mounted = false;
    };
  }, [accessToken, api, dateRange.endDate, dateRange.startDate, source]);

  useEffect(() => {
    if (!accessToken) {
      setTableHeatmapLoading(false);
      return;
    }
    let mounted = true;
    const run = async () => {
      setTableHeatmapLoading(true);
      try {
        const rows = await api.fetchAnalyticsTableHeatmap({
          startDate: dateRange.startDate,
          endDate: dateRange.endDate,
        });
        if (mounted) setTableHeatmapData(rows);
      } catch {
        if (mounted) setTableHeatmapData([]);
      } finally {
        if (mounted) setTableHeatmapLoading(false);
      }
    };
    void run();
    return () => {
      mounted = false;
    };
  }, [accessToken, api, dateRange.endDate, dateRange.startDate]);

  const statusCounts = useMemo(() => buildStatusCounts(data?.status_snapshot ?? []), [data?.status_snapshot]);
  const hours = useMemo(() => {
    const rows = [...(data?.hourly_distribution ?? [])];
    rows.sort((a, b) => Number(a.hour) - Number(b.hour));
    return rows;
  }, [data?.hourly_distribution]);
  const maxHourly = useMemo(() => Math.max(0, ...hours.map((h) => h.orders_count)), [hours]);

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold text-slate-900">Performance</h1>
      <Card className="border-none shadow-sm">
        <CardHeader>
          <CardTitle>Distribuição por status</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="overflow-x-auto pb-1">
            <div className="grid min-w-[640px] grid-cols-5 gap-3">
              {STATUS_CARDS.map(({ key, label, icon: Icon, className, iconClassName }) => (
                <div
                  key={key}
                  className={`flex flex-col gap-2 rounded-xl border p-4 shadow-sm ${className}`}
                >
                  <Icon className={`h-8 w-8 shrink-0 ${iconClassName}`} aria-hidden />
                  <p className="text-2xl font-bold tabular-nums text-slate-900">{statusCounts[key] ?? 0}</p>
                  <p className="text-sm font-medium leading-tight text-slate-700">{label}</p>
                </div>
              ))}
            </div>
          </div>
        </CardContent>
      </Card>
      <Card className="border-none shadow-sm">
        <CardHeader>
          <CardTitle>Pedidos por hora</CardTitle>
        </CardHeader>
        <CardContent className="space-y-2">
          {hours.map((item) => {
            const hourLabel = `${String(item.hour).padStart(2, "0")}:00`;
            const ratio = maxHourly > 0 ? item.orders_count / maxHourly : 0;
            const isPeak = maxHourly > 0 && item.orders_count === maxHourly;
            const bg = intensityColor(ratio);
            return (
              <div key={item.hour} className="flex items-center gap-3 text-sm">
                <div className="w-14 shrink-0 tabular-nums text-slate-600">{hourLabel}</div>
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
          })}
        </CardContent>
      </Card>
      <Card className="border-none shadow-sm">
        <CardHeader>
          <CardTitle>Salão — ocupação por mesa</CardTitle>
        </CardHeader>
        <CardContent>
          <TableHeatmap data={tableHeatmapData} loading={tableHeatmapLoading} />
        </CardContent>
      </Card>
    </div>
  );
}
