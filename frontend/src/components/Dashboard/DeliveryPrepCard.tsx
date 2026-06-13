import { useEffect, useMemo, useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useFilters } from "@/contexts/FilterContext";
import { useApiService } from "@/services/api";
import type { DashboardOverview } from "@/types/api";
import { Timer } from "lucide-react";

function prepVisualMeta(avg: number): { barColor: string; label: string; barWidthPct: number } {
  const barWidthPct = Math.min(100, Math.round((avg / 25) * 100));
  if (avg <= 15) {
    return { barColor: "#22c55e", label: "Dentro da meta", barWidthPct: Math.max(barWidthPct, 8) };
  }
  if (avg <= 20) {
    return { barColor: "#eab308", label: "Atenção", barWidthPct };
  }
  return { barColor: "#ef4444", label: "Crítico", barWidthPct };
}

function formatReferenceDate(ymd: string): string {
  const [y, m, d] = ymd.split("-");
  if (!y || !m || !d) return ymd;
  return `${d}/${m}/${y}`;
}

export function DeliveryPrepCard() {
  const { dateRange, source } = useFilters("dashboard");
  const api = useApiService();
  const [overview, setOverview] = useState<DashboardOverview | null>(null);

  useEffect(() => {
    let mounted = true;
    const run = async () => {
      try {
        const response = await api.fetchDashboardOverview({
          startDate: dateRange.startDate,
          endDate: dateRange.endDate,
          source,
        });
        if (mounted) setOverview(response);
      } catch {
        if (mounted) setOverview(null);
      }
    };
    void run();
    return () => {
      mounted = false;
    };
  }, [api, dateRange.endDate, dateRange.startDate, source]);

  const prepKpi = useMemo(() => {
    const prep = overview?.delivery_prep;
    const avg = prep?.avg_minutes;
    const n = prep?.sample_count ?? 0;
    if (avg == null || n <= 0) return null;
    return { avg, n, referenceDate: prep?.reference_date ?? "", meta: prepVisualMeta(avg) };
  }, [overview?.delivery_prep]);

  return (
    <Card className="border-none shadow-sm">
      <CardHeader className="flex flex-row items-start gap-3 space-y-0 pb-2">
        <div className="rounded-lg bg-orange-50 p-2">
          <Timer className="h-6 w-6 text-orange-600" aria-hidden />
        </div>
        <div>
          <CardTitle>Tempo médio de preparo</CardTitle>
          <p className="text-sm font-normal text-slate-500">
            Média de ontem (Food Delivery): pronto ou coleta no restaurante menos horário do pedido.
          </p>
        </div>
      </CardHeader>
      <CardContent className="space-y-3">
        {prepKpi ? (
          <>
            <p className="text-3xl font-bold tabular-nums text-slate-900">
              {prepKpi.avg.toLocaleString("pt-BR", { maximumFractionDigits: 1 })} min
            </p>
            <div className="space-y-2">
              <div className="h-3 w-full overflow-hidden rounded-full bg-slate-100">
                <div
                  className="h-full rounded-full transition-all"
                  style={{ width: `${prepKpi.meta.barWidthPct}%`, backgroundColor: prepKpi.meta.barColor }}
                  aria-hidden
                />
              </div>
              <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-600">
                <span>Meta: 15 min</span>
                <span className="font-medium" style={{ color: prepKpi.meta.barColor }}>
                  {prepKpi.meta.label}
                </span>
                <span className="tabular-nums text-slate-500">
                  {prepKpi.n} entregas · {formatReferenceDate(prepKpi.referenceDate)}
                </span>
              </div>
            </div>
          </>
        ) : (
          <p className="text-sm text-slate-500">Sem amostras suficientes para ontem.</p>
        )}
      </CardContent>
    </Card>
  );
}
