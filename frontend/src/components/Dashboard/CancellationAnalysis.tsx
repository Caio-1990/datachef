import React, { useEffect, useMemo, useState } from "react";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { useFilters } from "@/contexts/FilterContext";
import { useApiService } from "@/services/api";
import type { CancellationsData } from "@/types/api";
import { formatOrderSourceLabel } from "@/utils/formatters";
import { AlertCircle, Clock, UserX, XCircle } from "lucide-react";

const ICONS = [Clock, XCircle, AlertCircle, UserX];
const COLORS = ["bg-amber-500", "bg-rose-500", "bg-blue-500", "bg-slate-500"];

export function CancellationAnalysis() {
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
      if (mounted) {
        setData(response);
      }
    };
    void run();
    return () => {
      mounted = false;
    };
  }, [api, dateRange.endDate, dateRange.startDate, source]);

  const cancellationReasons = useMemo(() => {
    const total = data?.summary.cancelled_orders ?? 0;
    return (data?.by_source ?? []).map((entry, index) => ({
      reason: formatOrderSourceLabel(entry.source),
      count: entry.cancelled_orders,
      percentage: total > 0 ? Number(((entry.cancelled_orders / total) * 100).toFixed(1)) : 0,
      icon: ICONS[index % ICONS.length],
      color: COLORS[index % COLORS.length],
    }));
  }, [data]);

  return (
    <Card className="border-none shadow-sm">
      <CardHeader>
        <div className="flex items-center justify-between">
          <div>
            <CardTitle className="text-lg font-semibold text-slate-900">Análise de Cancelamentos</CardTitle>
            <CardDescription>Principais motivos e impacto financeiro</CardDescription>
          </div>
          <div className="text-right">
            <div className="text-2xl font-bold text-rose-600">
              {(data?.summary.gross_lost_value ?? 0).toLocaleString("pt-BR", { style: "currency", currency: "BRL" })}
            </div>
            <div className="text-xs text-slate-400">Perda total no período</div>
          </div>
        </div>
      </CardHeader>
      <CardContent>
        <div className="grid gap-6 md:grid-cols-2">
          <div className="space-y-6">
            {cancellationReasons.map((item) => (
              <div key={item.reason} className="space-y-2">
                <div className="flex items-center justify-between text-sm">
                  <div className="flex items-center gap-2">
                    <div className={`p-1.5 rounded-md ${item.color.replace('bg-', 'bg-opacity-10 text-')}`}>
                      <item.icon className="h-4 w-4" />
                    </div>
                    <span className="font-medium text-slate-700">{item.reason}</span>
                  </div>
                  <span className="text-slate-500">{item.count} pedidos ({item.percentage}%)</span>
                </div>
                <Progress value={item.percentage} className="h-2" />
              </div>
            ))}
          </div>
          
          <div className="bg-slate-50 rounded-xl p-6 flex flex-col justify-center items-center text-center">
            <div className="w-16 h-16 bg-rose-100 rounded-full flex items-center justify-center mb-4">
              <XCircle className="h-8 w-8 text-rose-600" />
            </div>
            <h3 className="text-lg font-semibold text-slate-900 mb-2">
              Taxa de Cancelamento: {(data?.summary.cancellation_rate ?? 0).toFixed(1).replace(".", ",")}%
            </h3>
            <p className="text-sm text-slate-500 max-w-[250px]">
              Sua taxa está <span className="text-emerald-600 font-medium">abaixo da média</span> do setor (3.5%). 
              O principal ponto de atenção é o <span className="font-medium">tempo de entrega</span>.
            </p>
            <button className="mt-6 text-sm font-medium text-orange-500 hover:text-orange-600 transition-colors">
              Ver relatório detalhado →
            </button>
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
