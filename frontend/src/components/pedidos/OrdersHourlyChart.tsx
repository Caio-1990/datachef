import { useMemo } from "react";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { intensityColor } from "@/utils/chartIntensity";

type HourlyItem = {
  hour: number;
  orders_count: number;
};

type OrdersHourlyChartProps = {
  data: HourlyItem[] | undefined;
  loading?: boolean;
};

export function OrdersHourlyChart({ data, loading }: OrdersHourlyChartProps) {
  const hours = useMemo(() => {
    const rows = [...(data ?? [])];
    rows.sort((a, b) => Number(a.hour) - Number(b.hour));
    return rows;
  }, [data]);

  const maxHourly = useMemo(() => Math.max(0, ...hours.map((h) => h.orders_count)), [hours]);

  return (
    <Card className="border-none shadow-sm">
      <CardHeader>
        <CardTitle>Pedidos por hora</CardTitle>
      </CardHeader>
      <CardContent className="space-y-2">
        {loading ? (
          <p className="py-8 text-center text-sm text-slate-500">Carregando…</p>
        ) : hours.length === 0 ? (
          <p className="py-8 text-center text-sm text-slate-500">Sem dados no período selecionado.</p>
        ) : (
          hours.map((item) => {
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
          })
        )}
      </CardContent>
    </Card>
  );
}
