import { useEffect, useMemo, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { PageFiltersBar } from "@/components/filters/PageFiltersBar";
import { useFilters } from "@/contexts/FilterContext";
import { useApiService } from "@/services/api";
import type { SalesData } from "@/types/api";
import {
  abcBadgeClass,
  abcClassFromCumulativePct,
  salesHeatCellClass,
  salesHeatRatio,
} from "@/utils/salesHeatmap";
import { formatOrderSourceLabel } from "@/utils/formatters";

function minMax(values: number[]): { min: number; max: number } {
  if (values.length === 0) return { min: 0, max: 0 };
  return { min: Math.min(...values), max: Math.max(...values) };
}

export default function AnaliseVendasPage() {
  const { dateRange, source } = useFilters("analise-vendas");
  const api = useApiService();
  const [data, setData] = useState<SalesData | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let mounted = true;
    const run = async () => {
      try {
        setError(null);
        const response = await api.fetchAnalyticsSales({
          startDate: dateRange.startDate,
          endDate: dateRange.endDate,
          source,
        });
        if (mounted) setData(response);
      } catch (fetchError) {
        if (mounted) {
          setData(null);
          setError(fetchError instanceof Error ? fetchError.message : "Falha ao carregar analise de vendas.");
        }
      }
    };
    void run();
    return () => {
      mounted = false;
    };
  }, [api, dateRange.endDate, dateRange.startDate, source]);

  const channelRows = useMemo(() => {
    const rows = [...(data?.sales_by_source ?? [])].sort((a, b) => b.gross_revenue - a.gross_revenue);
    const revBounds = minMax(rows.map((r) => r.gross_revenue));
    const ticketBounds = minMax(rows.map((r) => r.avg_ticket));
    return rows.map((item) => ({
      ...item,
      label: formatOrderSourceLabel(item.source),
      revenueRatio: salesHeatRatio(item.gross_revenue, revBounds.min, revBounds.max),
      ticketRatio: salesHeatRatio(item.avg_ticket, ticketBounds.min, ticketBounds.max),
    }));
  }, [data?.sales_by_source]);

  const topItemRows = useMemo(() => {
    const sorted = [...(data?.top_items_by_revenue ?? [])].sort((a, b) => b.revenue - a.revenue);
    const totalRevenue = sorted.reduce((acc, item) => acc + item.revenue, 0);
    const qtyBounds = minMax(
      sorted.map((item) => {
        const vol = data?.top_items_by_volume.find((v) => v.item_name === item.item_name);
        return item.quantity ?? vol?.quantity ?? 0;
      }),
    );
    const revBounds = minMax(sorted.map((i) => i.revenue));

    let cumulative = 0;
    return sorted.map((item) => {
      const vol = data?.top_items_by_volume.find((v) => v.item_name === item.item_name);
      const quantity = item.quantity ?? vol?.quantity ?? 0;
      cumulative += item.revenue;
      const cumulativePct = totalRevenue > 0 ? (cumulative / totalRevenue) * 100 : 0;
      const abc = abcClassFromCumulativePct(cumulativePct);
      return {
        item_name: item.item_name,
        revenue: item.revenue,
        quantity,
        abc,
        revenueRatio: salesHeatRatio(item.revenue, revBounds.min, revBounds.max),
        quantityRatio: salesHeatRatio(quantity, qtyBounds.min, qtyBounds.max),
      };
    });
  }, [data?.top_items_by_revenue, data?.top_items_by_volume]);

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold text-slate-900">Analise de Vendas</h1>
      <PageFiltersBar pageKey="analise-vendas" />
      {error ? <p className="text-sm text-rose-600">{error}</p> : null}

      <Card className="border-none shadow-sm">
        <CardHeader>
          <CardTitle>Receita e ticket por canal</CardTitle>
          <CardDescription>
            Cores por intensidade: verde = maior receita ou ticket no período; vermelho = menor.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Table>
            <TableHeader>
              <TableRow className="hover:bg-transparent">
                <TableHead>Canal</TableHead>
                <TableHead className="text-right">Receita bruta</TableHead>
                <TableHead className="text-right">Ticket médio</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {channelRows.length === 0 ? (
                <TableRow>
                  <TableCell colSpan={3} className="text-center text-slate-500">
                    Sem dados no período.
                  </TableCell>
                </TableRow>
              ) : (
                channelRows.map((item) => (
                  <TableRow key={item.source} className="border-slate-50">
                    <TableCell className="font-medium text-slate-900">{item.label}</TableCell>
                    <TableCell
                      className={`text-right font-medium tabular-nums ${salesHeatCellClass(item.revenueRatio)}`}
                    >
                      {item.gross_revenue.toLocaleString("pt-BR", { style: "currency", currency: "BRL" })}
                    </TableCell>
                    <TableCell
                      className={`text-right font-medium tabular-nums ${salesHeatCellClass(item.ticketRatio)}`}
                    >
                      {item.avg_ticket.toLocaleString("pt-BR", { style: "currency", currency: "BRL" })}
                    </TableCell>
                  </TableRow>
                ))
              )}
            </TableBody>
          </Table>
        </CardContent>
      </Card>

      <Card className="border-none shadow-sm">
        <CardHeader>
          <CardTitle>Top itens</CardTitle>
          <CardDescription>
            Ordenados por receita. Curva ABC: A até 80% da receita acumulada, B até 95%, C o restante.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Table>
            <TableHeader>
              <TableRow className="hover:bg-transparent">
                <TableHead>Produto</TableHead>
                <TableHead className="text-right">Qtd.</TableHead>
                <TableHead className="text-right">Receita</TableHead>
                <TableHead className="text-center w-16">ABC</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {topItemRows.length === 0 ? (
                <TableRow>
                  <TableCell colSpan={4} className="text-center text-slate-500">
                    Sem dados de produtos no período.
                  </TableCell>
                </TableRow>
              ) : (
                topItemRows.map((item) => (
                  <TableRow key={item.item_name} className="border-slate-50">
                    <TableCell className="max-w-[280px] font-medium text-slate-900">{item.item_name}</TableCell>
                    <TableCell
                      className={`text-right tabular-nums font-medium ${salesHeatCellClass(item.quantityRatio)}`}
                    >
                      {Number(item.quantity).toLocaleString("pt-BR", { maximumFractionDigits: 0 })}
                    </TableCell>
                    <TableCell
                      className={`text-right tabular-nums font-medium ${salesHeatCellClass(item.revenueRatio)}`}
                    >
                      {item.revenue.toLocaleString("pt-BR", { style: "currency", currency: "BRL" })}
                    </TableCell>
                    <TableCell className="text-center">
                      <Badge variant="outline" className={abcBadgeClass(item.abc)}>
                        {item.abc}
                      </Badge>
                    </TableCell>
                  </TableRow>
                ))
              )}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
    </div>
  );
}
