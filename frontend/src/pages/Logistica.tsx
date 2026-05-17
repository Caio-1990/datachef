import { useCallback, useEffect, useMemo, useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { useFilters } from "@/contexts/FilterContext";
import { useApiService } from "@/services/api";
import type {
  CourierRanking,
  LogisticsDeliveriesResponse,
  LogisticsDeliveryListItem,
  LogisticsOriginSource,
  LogisticsOverview,
} from "@/types/api";
import { showError } from "@/utils/toast";
import { Calendar, ChevronDown, ChevronUp } from "lucide-react";

type SortKey =
  | "courier_name"
  | "total_entregas"
  | "total_deliveries"
  | "in_progress"
  | "avg_accept_minutes"
  | "avg_delivery_minutes"
  | "avg_total_minutes";

const DELIVERY_STATUS_PT: Record<string, string> = {
  open: "Aberto",
  ready: "Pronto",
  dispatched: "Despachado",
  accepted: "Aceito",
  ongoing: "Em rota",
  collected: "Coletado",
  delivered: "Entregue",
  cancelled: "Cancelado",
};

function statusPt(status: string): string {
  const k = status.toLowerCase();
  return DELIVERY_STATUS_PT[k] ?? status;
}

function formatOriginLabel(origin: string | null | undefined): string {
  if (origin == null || String(origin).trim() === "") {
    return "Sem origem";
  }
  const o = String(origin).toLowerCase();
  if (o === "ifood") return "iFood";
  if (o === "accon" || o === "acco") return "Accon";
  if (o === "goomer") return "Goomer";
  return origin;
}

function formatDeliveryAddress(address: Record<string, unknown>): string {
  if (!address || typeof address !== "object") return "—";
  const formatted =
    typeof address.formattedAddress === "string" && address.formattedAddress.trim()
      ? address.formattedAddress.trim()
      : "";
  if (formatted) return formatted;
  const street = [address.streetName, address.streetNumber].filter(Boolean).join(", ");
  const parts = [street, address.neighborhood, [address.city, address.state].filter(Boolean).join(" — ")].filter(
    (p) => p && String(p).trim(),
  );
  return parts.length ? parts.join(" · ") : "—";
}

/** Nulos sempre por ultimo; numeros ordenados por direcao. Sub-minuto: 1 casa decimal. */
function formatRankingMinutes(value: number | null | undefined): string {
  if (value === null || value === undefined) return "—";
  const n = Number(value);
  if (!Number.isFinite(n)) return "—";
  if (n < 1) {
    return `${n.toLocaleString("pt-BR", { minimumFractionDigits: 1, maximumFractionDigits: 1 })} min`;
  }
  return `${Math.round(n)} min`;
}

function cmpNullableNum(a: number | null, b: number | null, dir: "asc" | "desc"): number {
  const aN = a === null || a === undefined;
  const bN = b === null || b === undefined;
  if (aN && bN) return 0;
  if (aN) return 1;
  if (bN) return -1;
  const diff = (a as number) - (b as number);
  return dir === "asc" ? diff : -diff;
}

export default function LogisticaPage() {
  const { period, setPeriod, dateRange, setCustomRange } = useFilters();
  const [logisticsOrigin, setLogisticsOrigin] = useState<LogisticsOriginSource>("all");
  const api = useApiService();
  const [overview, setOverview] = useState<LogisticsOverview | null>(null);
  const [ranking, setRanking] = useState<CourierRanking | null>(null);

  const [sortKey, setSortKey] = useState<SortKey>("total_entregas");
  const [sortDir, setSortDir] = useState<"asc" | "desc">("desc");

  const [inProgressOpen, setInProgressOpen] = useState(false);
  const [inProgressData, setInProgressData] = useState<LogisticsDeliveriesResponse | null>(null);

  const fetchMain = useCallback(async () => {
    const origin = logisticsOrigin;
    const [overviewResponse, rankingResponse] = await Promise.all([
      api.fetchLogisticsOverview({
        startDate: dateRange.startDate,
        endDate: dateRange.endDate,
        originSource: origin,
      }),
      api.fetchCourierRanking({
        startDate: dateRange.startDate,
        endDate: dateRange.endDate,
        originSource: origin,
      }),
    ]);
    return { overviewResponse, rankingResponse };
  }, [api, dateRange.endDate, dateRange.startDate, logisticsOrigin]);

  useEffect(() => {
    let cancelled = false;

    const run = async () => {
      try {
        const { overviewResponse, rankingResponse } = await fetchMain();
        if (!cancelled) {
          setOverview(overviewResponse);
          setRanking(rankingResponse);
        }
      } catch (error) {
        if (!cancelled) {
          showError(error instanceof Error ? error.message : "Falha ao carregar dados de logística.");
        }
      }
    };

    void run();
    const interval = window.setInterval(() => {
      void run();
    }, 30000);

    return () => {
      cancelled = true;
      window.clearInterval(interval);
    };
  }, [fetchMain]);

  const loadInProgress = useCallback(async () => {
    try {
      const data = await api.fetchLogisticsDeliveries({
        startDate: dateRange.startDate,
        endDate: dateRange.endDate,
        status: "in_progress",
        originSource: logisticsOrigin,
        page: 1,
        pageSize: 200,
      });
      setInProgressData(data);
    } catch (error) {
      showError(error instanceof Error ? error.message : "Falha ao carregar entregas em andamento.");
    }
  }, [api, dateRange.endDate, dateRange.startDate, logisticsOrigin]);

  useEffect(() => {
    if (!inProgressOpen) return;
    void loadInProgress();
    const interval = window.setInterval(() => {
      void loadInProgress();
    }, 30000);
    return () => window.clearInterval(interval);
  }, [inProgressOpen, loadInProgress]);

  const onSortClick = (key: SortKey) => {
    if (sortKey === key) {
      setSortDir((d) => (d === "asc" ? "desc" : "asc"));
    } else {
      setSortKey(key);
      setSortDir("asc");
    }
  };

  const sortedCouriers = useMemo(() => {
    const rows = [...(ranking?.couriers ?? [])];
    rows.sort((a, b) => {
      let cmp = 0;
      if (sortKey === "courier_name") {
        cmp = a.courier_name.localeCompare(b.courier_name, "pt-BR", { sensitivity: "base" });
      } else if (sortKey === "total_entregas" || sortKey === "total_deliveries" || sortKey === "in_progress") {
        cmp = (a[sortKey] as number) - (b[sortKey] as number);
      } else if (
        sortKey === "avg_accept_minutes" ||
        sortKey === "avg_delivery_minutes" ||
        sortKey === "avg_total_minutes"
      ) {
        cmp = cmpNullableNum(a[sortKey] as number | null, b[sortKey] as number | null, sortDir);
        return cmp;
      }
      return sortDir === "asc" ? cmp : -cmp;
    });
    return rows;
  }, [ranking?.couriers, sortDir, sortKey]);

  const SortArrow = ({ column }: { column: SortKey }) => {
    if (sortKey !== column) {
      return <span className="inline-block w-4 shrink-0" aria-hidden />;
    }
    return sortDir === "asc" ? (
      <ChevronUp className="h-4 w-4 shrink-0 text-orange-600" aria-hidden />
    ) : (
      <ChevronDown className="h-4 w-4 shrink-0 text-orange-600" aria-hidden />
    );
  };

  const thBtn = (label: string, column: SortKey) => (
    <button
      type="button"
      className="inline-flex items-center gap-1 py-2 pr-4 text-left font-medium text-slate-500 hover:text-slate-800"
      onClick={() => onSortClick(column)}
    >
      {label}
      <SortArrow column={column} />
    </button>
  );

  const kpis = overview?.kpis;

  const renderDeliveryRow = (d: LogisticsDeliveryListItem) => (
    <tr key={d.id} className="border-b last:border-b-0 text-slate-700">
      <td className="py-2 pr-3 align-top">{formatOriginLabel(d.origin_source)}</td>
      <td className="py-2 pr-3 align-top">{statusPt(d.status)}</td>
      <td className="py-2 pr-3 align-top">{d.courier_name?.trim() ? d.courier_name : "—"}</td>
      <td className="py-2 pr-3 align-top text-xs max-w-[220px]">{formatDeliveryAddress(d.delivery_address)}</td>
      <td className="py-2 align-top whitespace-nowrap text-xs">
        {new Date(d.created_at).toLocaleString("pt-BR", {
          day: "2-digit",
          month: "2-digit",
          hour: "2-digit",
          minute: "2-digit",
        })}
      </td>
    </tr>
  );

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold text-slate-900">Logistica</h1>

      <div className="rounded-xl border border-slate-200 bg-white p-4">
        <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant={period === "today" ? "default" : "outline"}
              className={period === "today" ? "bg-orange-500 hover:bg-orange-600 text-white" : "bg-white border-slate-200"}
              onClick={() => setPeriod("today")}
            >
              Hoje
            </Button>
            <Button
              variant={period === "7d" ? "default" : "outline"}
              className={period === "7d" ? "bg-orange-500 hover:bg-orange-600 text-white" : "bg-white border-slate-200"}
              onClick={() => setPeriod("7d")}
            >
              7 dias
            </Button>
            <Button
              variant={period === "30d" ? "default" : "outline"}
              className={period === "30d" ? "bg-orange-500 hover:bg-orange-600 text-white" : "bg-white border-slate-200"}
              onClick={() => setPeriod("30d")}
            >
              30 dias
            </Button>
            <Button
              variant={period === "custom" ? "default" : "outline"}
              className={period === "custom" ? "bg-orange-500 hover:bg-orange-600 text-white" : "bg-white border-slate-200"}
              onClick={() => setPeriod("custom")}
            >
              Personalizado
            </Button>
          </div>
          <div className="flex items-center gap-3">
            <Select
              value={logisticsOrigin}
              onValueChange={(value) => setLogisticsOrigin(value as LogisticsOriginSource)}
            >
              <SelectTrigger className="w-[220px] bg-white border-slate-200">
                <Calendar className="mr-2 h-4 w-4 text-slate-400" />
                <SelectValue placeholder="Canal de origem" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">Todos</SelectItem>
                <SelectItem value="ifood">iFood</SelectItem>
                <SelectItem value="accon">Accon</SelectItem>
                <SelectItem value="goomer">Goomer</SelectItem>
                <SelectItem value="none">Sem origem</SelectItem>
              </SelectContent>
            </Select>
          </div>
        </div>
        {period === "custom" ? (
          <div className="mt-4 grid gap-3 sm:grid-cols-2">
            <Input
              type="date"
              value={dateRange.startDate}
              onChange={(event) => setCustomRange({ startDate: event.target.value, endDate: dateRange.endDate })}
              className="bg-white border-slate-200"
            />
            <Input
              type="date"
              value={dateRange.endDate}
              onChange={(event) => setCustomRange({ startDate: dateRange.startDate, endDate: event.target.value })}
              className="bg-white border-slate-200"
            />
          </div>
        ) : null}
      </div>

      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        <Card className="border-none shadow-sm">
          <CardHeader className="pb-2">
            <CardTitle className="text-sm text-slate-500">Entregas hoje</CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-2xl font-bold text-slate-900">{kpis?.deliveries_today ?? 0}</p>
          </CardContent>
        </Card>
        <Card className="border-none shadow-sm">
          <CardHeader className="pb-2">
            <CardTitle className="text-sm text-slate-500">Tempo medio total</CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-2xl font-bold text-slate-900">{(kpis?.avg_total_minutes ?? 0).toFixed(1)} min</p>
          </CardContent>
        </Card>
        <Card className="border-none shadow-sm">
          <CardHeader className="pb-2">
            <CardTitle className="text-sm text-slate-500">Tempo medio desde despacho</CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-2xl font-bold text-slate-900">
              {(kpis?.avg_dispatch_to_delivered_minutes ?? 0).toFixed(1)} min
            </p>
          </CardContent>
        </Card>
        <Card
          role="button"
          tabIndex={0}
          className="border-none shadow-sm cursor-pointer transition hover:ring-2 hover:ring-orange-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orange-500"
          onClick={() => setInProgressOpen(true)}
          onKeyDown={(e) => {
            if (e.key === "Enter" || e.key === " ") {
              e.preventDefault();
              setInProgressOpen(true);
            }
          }}
        >
          <CardHeader className="pb-2">
            <CardTitle className="text-sm text-slate-500">Em andamento agora</CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-2xl font-bold text-slate-900">{kpis?.in_progress_now ?? 0}</p>
            <p className="mt-1 text-xs text-slate-400">Clique para ver a lista</p>
          </CardContent>
        </Card>
      </div>

      <Card className="border-none shadow-sm">
        <CardHeader>
          <CardTitle>Ranking de motoboys</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b text-left text-slate-500">
                  <th className="py-0 pr-0">{thBtn("Nome", "courier_name")}</th>
                  <th className="py-0 pr-0">{thBtn("Total no periodo", "total_entregas")}</th>
                  <th className="py-0 pr-0">{thBtn("Total finalizadas", "total_deliveries")}</th>
                  <th className="py-0 pr-0">{thBtn("Em andamento", "in_progress")}</th>
                  <th className="py-0 pr-0">{thBtn("Tempo aceite", "avg_accept_minutes")}</th>
                  <th className="py-0 pr-0">
                    <button
                      type="button"
                      className="inline-flex flex-wrap items-center gap-2 py-2 pr-4 text-left font-medium text-slate-500 hover:text-slate-800"
                      onClick={() => onSortClick("avg_delivery_minutes")}
                    >
                      <span className="inline-flex flex-wrap items-center gap-2">
                        Tempo entrega
                        <Badge variant="outline" className="border-slate-300 font-normal text-slate-600">
                          Meta: 15min
                        </Badge>
                      </span>
                      <SortArrow column="avg_delivery_minutes" />
                    </button>
                  </th>
                  <th className="py-0 pr-0">{thBtn("Tempo total", "avg_total_minutes")}</th>
                </tr>
              </thead>
              <tbody>
                {sortedCouriers.map((courier) => {
                  const delivery = courier.avg_delivery_minutes;
                  return (
                  <tr key={courier.courier_name} className="border-b last:border-b-0">
                    <td className="py-2 pr-4 text-slate-800">{courier.courier_name}</td>
                    <td className="py-2 pr-4 text-slate-700">{courier.total_entregas}</td>
                    <td className="py-2 pr-4 text-slate-700">{courier.total_deliveries}</td>
                    <td className="py-2 pr-4 text-slate-700">{courier.in_progress}</td>
                    <td className="py-2 pr-4 text-slate-700">{formatRankingMinutes(courier.avg_accept_minutes)}</td>
                    <td className="py-2 pr-4 text-slate-700">
                      {delivery === null || delivery === undefined ? (
                        "—"
                      ) : (
                        <span
                          className={
                            delivery <= 15 ? "font-medium text-emerald-600" : "font-medium text-red-600"
                          }
                        >
                          {formatRankingMinutes(delivery)}
                        </span>
                      )}
                    </td>
                    <td className="py-2 text-slate-700">{formatRankingMinutes(courier.avg_total_minutes)}</td>
                  </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </CardContent>
      </Card>

      <Dialog open={inProgressOpen} onOpenChange={setInProgressOpen}>
        <DialogContent className="max-w-5xl w-[95vw] max-h-[85vh] overflow-y-auto">
          <DialogHeader>
            <DialogTitle>Entregas em andamento</DialogTitle>
            <DialogDescription>
              Atualizado automaticamente a cada 30 segundos.
              {inProgressData && inProgressData.pagination.total > inProgressData.deliveries.length
                ? ` Mostrando ${inProgressData.deliveries.length} de ${inProgressData.pagination.total}.`
                : null}
            </DialogDescription>
          </DialogHeader>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b text-left text-slate-500">
                  <th className="py-2 pr-3">Canal</th>
                  <th className="py-2 pr-3">Status</th>
                  <th className="py-2 pr-3">Motoboy</th>
                  <th className="py-2 pr-3">Endereco</th>
                  <th className="py-2">Pedido</th>
                </tr>
              </thead>
              <tbody>
                {(inProgressData?.deliveries ?? []).length === 0 ? (
                  <tr>
                    <td colSpan={5} className="py-6 text-center text-slate-500">
                      Nenhuma entrega em andamento no momento.
                    </td>
                  </tr>
                ) : (
                  (inProgressData?.deliveries ?? []).map((d) => renderDeliveryRow(d))
                )}
              </tbody>
            </table>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}
