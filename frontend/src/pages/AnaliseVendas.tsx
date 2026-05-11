import { useEffect, useState } from "react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useFilters } from "@/contexts/FilterContext";
import { useApiService } from "@/services/api";
import type { SalesData } from "@/types/api";
import { formatOrderSourceLabel } from "@/utils/formatters";

export default function AnaliseVendasPage() {
  const { dateRange, source } = useFilters();
  const api = useApiService();
  const [data, setData] = useState<SalesData | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let mounted = true;
    const run = async () => {
      try {
        setError(null);
        const response = await api.fetchAnalyticsSales({ startDate: dateRange.startDate, endDate: dateRange.endDate, source });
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

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold text-slate-900">Analise de Vendas</h1>
      {error ? <p className="text-sm text-rose-600">{error}</p> : null}
      <Card className="border-none shadow-sm">
        <CardHeader>
          <CardTitle>Receita e ticket por canal</CardTitle>
          <CardDescription>Dados reais por origem</CardDescription>
        </CardHeader>
        <CardContent>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Canal</TableHead>
                <TableHead className="text-right">Receita Bruta</TableHead>
                <TableHead className="text-right">Ticket Médio</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {(data?.sales_by_source ?? []).map((item) => (
                <TableRow key={item.source}>
                  <TableCell>{formatOrderSourceLabel(item.source)}</TableCell>
                  <TableCell className="text-right">
                    {item.gross_revenue.toLocaleString("pt-BR", { style: "currency", currency: "BRL" })}
                  </TableCell>
                  <TableCell className="text-right">
                    {item.avg_ticket.toLocaleString("pt-BR", { style: "currency", currency: "BRL" })}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
      <Card className="border-none shadow-sm">
        <CardHeader>
          <CardTitle>Top itens</CardTitle>
        </CardHeader>
        <CardContent>
          <ul className="space-y-2 text-sm text-slate-700">
            {(data?.top_items_by_revenue ?? []).map((item) => (
              <li key={item.item_name} className="flex justify-between">
                <span>{item.item_name}</span>
                <span>{item.revenue.toLocaleString("pt-BR", { style: "currency", currency: "BRL" })}</span>
              </li>
            ))}
          </ul>
        </CardContent>
      </Card>
    </div>
  );
}
