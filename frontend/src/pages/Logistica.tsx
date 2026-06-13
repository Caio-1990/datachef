import { useCallback, useEffect, useMemo, useState } from "react";
import { PageFiltersBar } from "@/components/filters/PageFiltersBar";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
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
import {
  Bike,
  Calendar,
  CheckCircle,
  ChefHat,
  ChevronDown,
  ChevronUp,
  Clock,
  Timer,
  XCircle,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";

type SortKey =
  | "courier_name"
  | "total_entregas"
  | "total_deliveries"
  | "in_progress"
  | "avg_accept_minutes"
  | "avg_delivery_minutes"
  | "avg_total_minutes";

type KpiCardDef = {
  key: string;
  label: string;
  subtitle: string;
  icon: LucideIcon;
  className: string;
  iconClassName: string;
  kind: "count" | "count_pct" | "minutes";
  valueKey:
    | "on_time_count"
    | "off_time_count"
    | "avg_bench_minutes"
    | "avg_delivery_minutes"
    | "avg_total_minutes";
};

const KPI_CARDS: KpiCardDef[] = [
  {
    key: "on_time",
    label: "No prazo",
    subtitle: "Entregas dentro do tempo esperado",
    icon: CheckCircle,
    className: "border-emerald-200 bg-emerald-50",
    iconClassName: "text-emerald-600",
    kind: "count_pct",
    valueKey: "on_time_count",
  },
  {
    key: "off_time",
    label: "Fora do prazo",
    subtitle: "Entregas após o tempo esperado",
    icon: XCircle,
    className: "border-red-200 bg-red-50",
    iconClassName: "text-red-600",
    kind: "count_pct",
    valueKey: "off_time_count",
  },
  {
    key: "bench",
    label: "Tempo médio de bancada",
    subtitle: "Despacho − pronto no restaurante",
    icon: ChefHat,
    className: "border-amber-200 bg-amber-50",
    iconClassName: "text-amber-600",
    kind: "minutes",
    valueKey: "avg_bench_minutes",
  },
  {
    key: "delivery",
    label: "Tempo médio de entrega",
    subtitle: "",
    icon: Bike,
    className: "border-blue-200 bg-blue-50",
    iconClassName: "text-blue-600",
    kind: "minutes",
    valueKey: "avg_delivery_minutes",
  },
  {
    key: "total",
    label: "Tempo médio total",
    subtitle: "",
    icon: Timer,
    className: "border-orange-200 bg-orange-50",
    iconClassName: "text-orange-600",
    kind: "minutes",
    valueKey: "avg_total_minutes",
  },
];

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

function formatRankingMinutes(value: number | null | undefined): string {
  if (value === null || value === undefined) return "—";
  const n = Number(value);
  if (!Number.isFinite(n)) return "—";
  if (n < 1) {
    return `${n.toLocaleString("pt-BR", { minimumFractionDigits: 1, maximumFractionDigits: 1 })} min`;
  }
  return `${Math.round(n)} min`;
}

function formatKpiValue(kind: KpiCardDef["kind"], value: number): string {
  if (kind === "count" || kind === "count_pct") {
    return value.toLocaleString("pt-BR");
  }
  return `${value.toLocaleString("pt-BR", { minimumFractionDigits: 1, maximumFractionDigits: 1 })} min`;
}

function formatKpiPercent(value: number): string {
  return `${value.toLocaleString("pt-BR", { minimumFractionDigits: 1, maximumFractionDigits: 1 })}%`;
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
  const { dateRange } = useFilters("logistica");
  const [logisticsOrigin, setLogisticsOrigin] = useState<LogisticsOriginSource>("all");
  const api = useApiService();
  const [overview, setOverview] = useState<LogisticsOverview | null>(null);
  const [ranking, setRanking] = useState<CourierRanking | null>(null);

  const [sortKey, setSortKey] = useState<SortKey>("total_entregas");
  const [sortDir, setSortDir] = useState<"asc" | "desc">("desc");

  const [inProgressOpen, setInProgressOpen] = useState(false);
  const [inProgressData, setInProgressData] = useState<LogisticsDeliveriesResponse | null>(null);

  const fetchOverviewAndRanking = useCallback(async () => {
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
        const { overviewResponse, rankingResponse } = await fetchOverviewAndRanking();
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
  }, [fetchOverviewAndRanking]);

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
  const inProgressNow = kpis?.in_progress_now ?? 0;

  const timingPercentages = useMemo(() => {
    const onTime = kpis?.on_time_count ?? 0;
    const offTime = kpis?.off_time_count ?? 0;
    const total = onTime + offTime;
    if (total <= 0) {
      return { on_time: 0, off_time: 0 };
    }
    return {
      on_time: (100 * onTime) / total,
      off_time: (100 * offTime) / total,
    };
  }, [kpis?.off_time_count, kpis?.on_time_count]);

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
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-bold text-slate-900">Logística</h1>
        {inProgressNow > 0 ? (
          <button
            type="button"
            className="inline-flex items-center gap-2 rounded-lg border border-blue-200 bg-blue-50 px-3 py-2 text-sm font-medium text-blue-700 transition hover:bg-blue-100"
            onClick={() => setInProgressOpen(true)}
          >
            <Clock className="h-4 w-4" aria-hidden />
            {inProgressNow} em andamento agora
          </button>
        ) : null}
      </div>

      <PageFiltersBar pageKey="logistica" showChannelFilter={false}>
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
      </PageFiltersBar>

      <Card className="border-none shadow-sm">
        <CardHeader>
          <CardTitle>Indicadores de entrega</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="overflow-x-auto pb-1">
            <div className="grid min-w-[960px] grid-cols-5 gap-3">
              {KPI_CARDS.map(({ key, label, subtitle, icon: Icon, className, iconClassName, kind, valueKey }) => (
                <div key={key} className={`flex flex-col gap-2 rounded-xl border p-4 shadow-sm ${className}`}>
                  <Icon className={`h-8 w-8 shrink-0 ${iconClassName}`} aria-hidden />
                  <p className="text-2xl font-bold tabular-nums text-slate-900">
                    {formatKpiValue(kind, kpis?.[valueKey] ?? 0)}
                  </p>
                  {kind === "count_pct" ? (
                    <p className="text-lg font-semibold tabular-nums text-slate-700">
                      {formatKpiPercent(timingPercentages[key as "on_time" | "off_time"] ?? 0)}
                    </p>
                  ) : null}
                  <p className="text-sm font-medium leading-tight text-slate-700">{label}</p>
                  {subtitle ? <p className="text-xs leading-snug text-slate-500">{subtitle}</p> : null}
                </div>
              ))}
            </div>
          </div>
        </CardContent>
      </Card>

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
                  <th className="py-0 pr-0">{thBtn("Total no período", "total_entregas")}</th>
                  <th className="py-0 pr-0">{thBtn("Total finalizadas", "total_deliveries")}</th>
                  <th className="py-0 pr-0">{thBtn("Em andamento", "in_progress")}</th>
                  <th className="py-0 pr-0">{thBtn("Tempo de aceite", "avg_accept_minutes")}</th>
                  <th className="py-0 pr-0">{thBtn("Tempo de entrega", "avg_delivery_minutes")}</th>
                  <th className="py-0 pr-0">{thBtn("Tempo total", "avg_total_minutes")}</th>
                </tr>
              </thead>
              <tbody>
                {sortedCouriers.length === 0 ? (
                  <tr>
                    <td colSpan={7} className="py-6 text-center text-slate-500">
                      Nenhum motoboy no período selecionado.
                    </td>
                  </tr>
                ) : (
                  sortedCouriers.map((courier) => (
                    <tr key={courier.courier_name} className="border-b last:border-b-0">
                      <td className="py-2 pr-4 font-medium text-slate-800">{courier.courier_name}</td>
                      <td className="py-2 pr-4 tabular-nums text-slate-700">{courier.total_entregas}</td>
                      <td className="py-2 pr-4 tabular-nums text-slate-700">{courier.total_deliveries}</td>
                      <td className="py-2 pr-4 tabular-nums text-slate-700">{courier.in_progress}</td>
                      <td className="py-2 pr-4 tabular-nums text-slate-700">
                        {formatRankingMinutes(courier.avg_accept_minutes)}
                      </td>
                      <td className="py-2 pr-4 tabular-nums text-slate-700">
                        {formatRankingMinutes(courier.avg_delivery_minutes)}
                      </td>
                      <td className="py-2 tabular-nums text-slate-700">
                        {formatRankingMinutes(courier.avg_total_minutes)}
                      </td>
                    </tr>
                  ))
                )}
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
                  <th className="py-2 pr-3">Endereço</th>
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
