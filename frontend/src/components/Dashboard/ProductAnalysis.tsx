import React, { useEffect, useMemo, useState } from "react";
import { PieChart, Pie, Cell, ResponsiveContainer, Legend, Tooltip } from "recharts";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { formatOrderSourceLabel } from "@/utils/formatters";
import { useFilters } from "@/contexts/FilterContext";
import { useApiService } from "@/services/api";
import type { SalesData } from "@/types/api";

const CHANNEL_COLORS: Record<string, string> = {
  ifood: "#ea1d2c",
  goomer: "#f97316",
  accon: "#22c55e",
  food_delivery: "#3b82f6",
  outros: "#8b5cf6",
};

const HIDDEN_CHANNEL_SOURCES = new Set(["saipos", "pdv", "acco"]);

export function ProductAnalysis() {
  const { dateRange, source } = useFilters();
  const api = useApiService();
  const [data, setData] = useState<SalesData | null>(null);

  useEffect(() => {
    let mounted = true;
    const run = async () => {
      const response = await api.fetchAnalyticsSales({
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

  const channelData = useMemo(() => {
    const rows = (data?.sales_by_source ?? []).filter((item) => !HIDDEN_CHANNEL_SOURCES.has(item.source.toLowerCase()));
    const total = rows.reduce((acc, item) => acc + item.gross_revenue, 0);
    return rows.map((item) => ({
      name: formatOrderSourceLabel(item.source),
      value: total > 0 ? Number(((item.gross_revenue / total) * 100).toFixed(1)) : 0,
      color: CHANNEL_COLORS[item.source.toLowerCase()] ?? "#94a3b8",
    }));
  }, [data]);

  const topProducts = useMemo(
    () =>
      (data?.top_items_by_revenue ?? []).map((item) => {
        const vol = data?.top_items_by_volume.find((v) => v.item_name === item.item_name);
        const qty = item.quantity ?? vol?.quantity ?? 0;
        const growthPct = item.growth_pct ?? vol?.growth_pct ?? null;
        return {
          name: item.item_name,
          sales: Number(qty).toFixed(0),
          revenue: item.revenue.toLocaleString("pt-BR", { style: "currency", currency: "BRL" }),
          growthPct,
        };
      }),
    [data],
  );

  return (
    <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-7">
      <Card className="col-span-3 border-none shadow-sm">
        <CardHeader>
          <CardTitle className="text-lg font-semibold text-slate-900">Vendas por Canal</CardTitle>
          <CardDescription>Distribuição de pedidos por plataforma</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="h-[300px] w-full">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={channelData}
                  cx="50%"
                  cy="50%"
                  innerRadius={60}
                  outerRadius={80}
                  paddingAngle={5}
                  dataKey="value"
                >
                  {channelData.map((entry) => (
                    <Cell key={entry.name} fill={entry.color} />
                  ))}
                </Pie>
                <Tooltip 
                  contentStyle={{ backgroundColor: '#fff', borderRadius: '8px', border: 'none', boxShadow: '0 4px 12px rgba(0,0,0,0.1)' }}
                />
                <Legend verticalAlign="bottom" height={36}/>
              </PieChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-4 space-y-2">
            {channelData.map((item) => (
              <div key={item.name} className="flex items-center justify-between text-sm">
                <div className="flex items-center gap-2">
                  <div className="w-3 h-3 rounded-full" style={{ backgroundColor: item.color }} />
                  <span className="text-slate-600">{item.name}</span>
                </div>
                <span className="font-semibold text-slate-900">{item.value}%</span>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>

      <Card className="col-span-4 border-none shadow-sm">
        <CardHeader>
          <CardTitle className="text-lg font-semibold text-slate-900">Top Produtos</CardTitle>
          <CardDescription>
            Produtos mais vendidos e performance. Cresc. compara a receita com o período anterior de mesmo tamanho.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Table>
            <TableHeader>
              <TableRow className="hover:bg-transparent border-slate-100">
                <TableHead className="text-slate-500">Produto</TableHead>
                <TableHead className="text-slate-500 text-right">Vendas</TableHead>
                <TableHead className="text-slate-500 text-right">Receita</TableHead>
                <TableHead className="text-slate-500 text-right">Cresc.</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {topProducts.map((product) => {
                const g = product.growthPct;
                const badgeClass =
                  g == null
                    ? "text-slate-500 bg-slate-50 border-slate-200"
                    : g > 0
                      ? "text-emerald-600 bg-emerald-50 border-emerald-100"
                      : g < 0
                        ? "text-rose-600 bg-rose-50 border-rose-100"
                        : "text-slate-600 bg-slate-50 border-slate-200";
                const badgeLabel =
                  g == null ? "—" : `${g >= 0 ? "+" : ""}${g.toFixed(1).replace(".", ",")}%`;
                return (
                  <TableRow key={product.name} className="border-slate-50 hover:bg-slate-50/50 transition-colors">
                    <TableCell className="font-medium text-slate-900">{product.name}</TableCell>
                    <TableCell className="text-right text-slate-600">{product.sales}</TableCell>
                    <TableCell className="text-right text-slate-600">{product.revenue}</TableCell>
                    <TableCell className="text-right">
                      <Badge variant="outline" className={badgeClass}>
                        {badgeLabel}
                      </Badge>
                    </TableCell>
                  </TableRow>
                );
              })}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
    </div>
  );
}
