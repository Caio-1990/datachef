import { useEffect, useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useFilters } from "@/contexts/FilterContext";
import { useApiService } from "@/services/api";
import type { CancellationsData } from "@/types/api";

export default function CancelamentosPage() {
  const { dateRange, source } = useFilters();
  const api = useApiService();
  const [data, setData] = useState<CancellationsData | null>(null);

  useEffect(() => {
    let mounted = true;
    const run = async () => {
      const response = await api.fetchAnalyticsCancellations({
        startDate: dateRange.startDate,
        endDate: dateRange.endDate,
        source,
      });
      if (mounted) setData(response);
    };
    void run();
    return () => {
      mounted = false;
    };
  }, [api, dateRange.endDate, dateRange.startDate, source]);

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold text-slate-900">Cancelamentos</h1>
      <div className="grid gap-4 md:grid-cols-3">
        <Card className="border-none shadow-sm">
          <CardHeader>
            <CardTitle>Taxa</CardTitle>
          </CardHeader>
          <CardContent>{(data?.summary.cancellation_rate ?? 0).toFixed(2).replace(".", ",")}%</CardContent>
        </Card>
        <Card className="border-none shadow-sm">
          <CardHeader>
            <CardTitle>Impacto financeiro</CardTitle>
          </CardHeader>
          <CardContent>
            {(data?.summary.gross_lost_value ?? 0).toLocaleString("pt-BR", { style: "currency", currency: "BRL" })}
          </CardContent>
        </Card>
        <Card className="border-none shadow-sm">
          <CardHeader>
            <CardTitle>Total cancelados</CardTitle>
          </CardHeader>
          <CardContent>{(data?.summary.cancelled_orders ?? 0).toLocaleString("pt-BR")}</CardContent>
        </Card>
      </div>
    </div>
  );
}
