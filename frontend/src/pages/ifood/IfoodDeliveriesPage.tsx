import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { IfoodEmptyState } from "@/components/ifood/IfoodEmptyState";
import { IfoodModuleHeader, IfoodModuleIntro } from "@/components/ifood/IfoodModuleHeader";
import { IfoodTabNav } from "@/components/ifood/IfoodTabNav";
import { useAuth } from "@/contexts/AuthContext";
import { useApiService } from "@/services/api";
import {
  IFOOD_DELIVERIES_DISCLAIMER,
  type OptionalMetric,
} from "@/types/ifoodDeliveries";
import { isApiHttpError } from "@/utils/apiHttpError";
import { AlertTriangle } from "lucide-react";

const PAGE_SIZE = 20;

function num(value: string | number | null | undefined): number {
  if (value == null) return 0;
  const n = typeof value === "number" ? value : Number(value);
  return Number.isFinite(n) ? n : 0;
}

function formatBrl(value: string | number | null | undefined): string {
  if (value == null || value === "") return "Sem dados";
  return num(value).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
}

function formatPct(value: string | number | null | undefined): string {
  if (value == null || value === "") return "Sem dados";
  return `${num(value).toLocaleString("pt-BR", { maximumFractionDigits: 1 })}%`;
}

function formatSeconds(value: string | number | null | undefined): string {
  if (value == null || value === "") return "Sem dados";
  const s = num(value);
  if (s < 60) return `${Math.round(s)}s`;
  return `${(s / 60).toLocaleString("pt-BR", { maximumFractionDigits: 1 })} min`;
}

function formatKm(value: string | number | null | undefined): string {
  if (value == null || value === "") return "Sem dados";
  return `${num(value).toLocaleString("pt-BR", { maximumFractionDigits: 2 })} km`;
}

function metricValue(
  metric: OptionalMetric | null | undefined,
  formatter: (v: string | number) => string,
): string {
  if (!metric?.available || metric.value == null) return "Sem dados";
  return formatter(metric.value);
}

function coverageHint(metric: OptionalMetric | null | undefined): string | null {
  const pct = metric?.coverage?.coverage_percentage;
  if (pct == null) return null;
  return `Cobertura: ${formatPct(pct)}`;
}

function canViewDeliveries(
  permissions: { allowed_permissions?: string[] | null } | null,
): boolean {
  const actions = permissions?.allowed_permissions;
  if (Array.isArray(actions) && actions.length > 0) {
    return actions.includes("ifood_portal:deliveries");
  }
  return true;
}

function canImport(permissions: { allowed_permissions?: string[] | null } | null): boolean {
  const actions = permissions?.allowed_permissions;
  if (Array.isArray(actions) && actions.length > 0) {
    return actions.includes("ifood_portal:import");
  }
  return false;
}

function defaultDateRange(): { from: string; to: string } {
  const now = new Date();
  const to = now.toISOString().slice(0, 10);
  const fromDate = new Date(now);
  fromDate.setDate(fromDate.getDate() - 29);
  return { from: fromDate.toISOString().slice(0, 10), to };
}

export default function IfoodDeliveriesPage() {
  const { permissions } = useAuth();
  const api = useApiService();
  const allowedRoutes = permissions?.allowed_routes ?? [];
  const allowed = canViewDeliveries(permissions);
  const showImportCta = canImport(permissions);

  const defaults = defaultDateRange();
  const [orderedFrom, setOrderedFrom] = useState(defaults.from);
  const [orderedTo, setOrderedTo] = useState(defaults.to);
  const [storeId, setStoreId] = useState("all");
  const [responsibility, setResponsibility] = useState("all");
  const [delayFilter, setDelayFilter] = useState("all");
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [offset, setOffset] = useState(0);

  const queryBase = useMemo(
    () => ({
      ordered_from: orderedFrom,
      ordered_to: orderedTo,
      store_id: storeId === "all" ? null : storeId,
      delivery_responsibility:
        responsibility === "all"
          ? null
          : (responsibility as "own" | "ifood" | "unknown"),
      is_delayed:
        delayFilter === "true" ? true : delayFilter === "false" ? false : null,
      delay_known: delayFilter === "unknown" ? false : null,
    }),
    [orderedFrom, orderedTo, storeId, responsibility, delayFilter],
  );

  const storesQuery = useQuery({
    queryKey: ["stores", "deliveries"],
    queryFn: () => api.fetchStores(null),
    enabled: allowed,
  });

  const availabilityQuery = useQuery({
    queryKey: ["ifood-deliveries-availability", queryBase],
    queryFn: () => api.fetchIfoodPortalDeliveriesAvailability(queryBase),
    enabled: allowed,
  });

  const summaryQuery = useQuery({
    queryKey: ["ifood-deliveries-summary", queryBase],
    queryFn: () => api.fetchIfoodPortalDeliveriesSummary(queryBase),
    enabled: allowed,
  });

  const trendQuery = useQuery({
    queryKey: ["ifood-deliveries-trend", queryBase],
    queryFn: () => api.fetchIfoodPortalDeliveriesTrend(queryBase),
    enabled: allowed,
  });

  const productsQuery = useQuery({
    queryKey: ["ifood-deliveries-products", queryBase],
    queryFn: () => api.fetchIfoodPortalDeliveriesLogisticProducts(queryBase),
    enabled: allowed,
  });

  const hourQuery = useQuery({
    queryKey: ["ifood-deliveries-hour", queryBase],
    queryFn: () => api.fetchIfoodPortalDeliveriesByHour(queryBase),
    enabled: allowed,
  });

  const weekdayQuery = useQuery({
    queryKey: ["ifood-deliveries-weekday", queryBase],
    queryFn: () => api.fetchIfoodPortalDeliveriesByWeekday(queryBase),
    enabled: allowed,
  });

  const byStoreQuery = useQuery({
    queryKey: ["ifood-deliveries-by-store", queryBase],
    queryFn: () => api.fetchIfoodPortalDeliveriesByStore(queryBase),
    enabled: allowed,
  });

  const distanceQuery = useQuery({
    queryKey: ["ifood-deliveries-distance", queryBase],
    queryFn: () => api.fetchIfoodPortalDeliveriesDistanceBands(queryBase),
    enabled: allowed,
  });

  const delaysQuery = useQuery({
    queryKey: ["ifood-deliveries-delays", queryBase],
    queryFn: () => api.fetchIfoodPortalDeliveriesDelays(queryBase),
    enabled: allowed,
  });

  const feesQuery = useQuery({
    queryKey: ["ifood-deliveries-fees", queryBase],
    queryFn: () => api.fetchIfoodPortalDeliveriesFees(queryBase),
    enabled: allowed,
  });

  const ordersQuery = useQuery({
    queryKey: ["ifood-deliveries-orders", queryBase, offset],
    queryFn: () =>
      api.fetchIfoodPortalDeliveriesOrders({
        ...queryBase,
        limit: PAGE_SIZE,
        offset,
      }),
    enabled: allowed,
  });

  const summary = summaryQuery.data;
  const availability = availabilityQuery.data;
  const hasData = summary?.has_data === true;
  const hasOrdersOnly = summary?.has_orders === true && !hasData;

  const volumeTrend = useMemo(
    () =>
      (trendQuery.data?.points ?? []).map((p) => ({
        periodo: p.period_label,
        entregas: p.delivery_orders,
        propria: p.own_delivery_orders,
        ifood: p.ifood_logistics_orders,
      })),
    [trendQuery.data],
  );

  const timeTrend = useMemo(
    () =>
      (trendQuery.data?.points ?? []).map((p) => ({
        periodo: p.period_label,
        tempo: p.avg_actual_delivery_seconds == null ? null : num(p.avg_actual_delivery_seconds) / 60,
        atrasoPct: p.delay_rate_percent == null ? null : num(p.delay_rate_percent),
      })),
    [trendQuery.data],
  );

  if (!allowed) {
    return (
      <div className="space-y-6">
        <IfoodModuleHeader
          title="Entregas"
          description="Indicadores de entrega do relatório de pedidos do Portal iFood."
        />
        <IfoodTabNav allowedRoutes={allowedRoutes} />
        <Alert variant="destructive">
          <AlertTitle>Sem permissão</AlertTitle>
          <AlertDescription>
            Você não tem acesso aos KPIs de entregas (`ifood_portal:deliveries`).
          </AlertDescription>
        </Alert>
      </div>
    );
  }

  const loading = summaryQuery.isLoading;
  const error = summaryQuery.isError
    ? isApiHttpError(summaryQuery.error)
      ? summaryQuery.error.message
      : "Falha ao carregar entregas."
    : null;

  return (
    <div className="space-y-6">
      <IfoodModuleHeader
        title="Entregas iFood"
        description="Análise da etapa de entrega disponível no relatório de pedidos importado — sem rastreamento em tempo real."
      />
      <IfoodModuleIntro />
      <IfoodTabNav allowedRoutes={allowedRoutes} />

      <Alert>
        <AlertTitle>Cobertura dos campos</AlertTitle>
        <AlertDescription>{summary?.disclaimer ?? IFOOD_DELIVERIES_DISCLAIMER}</AlertDescription>
      </Alert>

      <Card className="border-none shadow-sm">
        <CardHeader className="pb-3">
          <CardTitle className="text-base">Filtros</CardTitle>
          <CardDescription>Dimensão: data do pedido (`ordered_at`).</CardDescription>
        </CardHeader>
        <CardContent className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div className="space-y-1.5">
            <Label htmlFor="del-from">Data inicial</Label>
            <input
              id="del-from"
              type="date"
              className="flex h-10 w-full rounded-md border border-input bg-background px-3 text-sm"
              value={orderedFrom}
              onChange={(e) => {
                setOrderedFrom(e.target.value);
                setOffset(0);
              }}
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="del-to">Data final</Label>
            <input
              id="del-to"
              type="date"
              className="flex h-10 w-full rounded-md border border-input bg-background px-3 text-sm"
              value={orderedTo}
              onChange={(e) => {
                setOrderedTo(e.target.value);
                setOffset(0);
              }}
            />
          </div>
          <div className="space-y-1.5">
            <Label>Store</Label>
            <Select
              value={storeId}
              onValueChange={(v) => {
                setStoreId(v);
                setOffset(0);
              }}
            >
              <SelectTrigger>
                <SelectValue placeholder="Todas" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">Todas as stores</SelectItem>
                {(storesQuery.data?.stores ?? []).map((s) => (
                  <SelectItem key={s.id} value={s.id}>
                    {s.name}
                    {s.is_active === false ? " (inativa)" : ""}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div className="flex items-end">
            <Button type="button" variant="outline" size="sm" onClick={() => setShowAdvanced((v) => !v)}>
              {showAdvanced ? "Ocultar avançados" : "Filtros avançados"}
            </Button>
          </div>
          {showAdvanced && (
            <>
              <div className="space-y-1.5">
                <Label>Responsabilidade</Label>
                <Select value={responsibility} onValueChange={setResponsibility}>
                  <SelectTrigger>
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="all">Todas</SelectItem>
                    <SelectItem value="own">Entrega própria</SelectItem>
                    <SelectItem value="ifood">Logística iFood</SelectItem>
                    <SelectItem value="unknown">Não informado</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              <div className="space-y-1.5">
                <Label>Atraso</Label>
                <Select value={delayFilter} onValueChange={setDelayFilter}>
                  <SelectTrigger>
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="all">Todos</SelectItem>
                    <SelectItem value="true">Atrasados</SelectItem>
                    <SelectItem value="false">No prazo (zero)</SelectItem>
                    <SelectItem value="unknown">Atraso desconhecido</SelectItem>
                  </SelectContent>
                </Select>
              </div>
            </>
          )}
        </CardContent>
      </Card>

      {loading && <p className="text-sm text-slate-500">Carregando indicadores de entrega…</p>}
      {error && (
        <Alert variant="destructive">
          <AlertTriangle className="h-4 w-4" />
          <AlertTitle>Erro</AlertTitle>
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      )}

      {!loading && !error && !summary?.has_orders && (
        <div className="space-y-4">
          <IfoodEmptyState
            title="Sem pedidos importados"
            message="Importe o relatório de pedidos do iFood para visualizar os indicadores de entrega."
          />
          {showImportCta ? (
            <Button asChild>
              <Link to="/ifood/importacoes">Ir para Importações</Link>
            </Button>
          ) : (
            <p className="text-sm text-slate-500">
              Peça a um administrador para importar o relatório de pedidos.
            </p>
          )}
        </div>
      )}

      {!loading && !error && hasOrdersOnly && (
        <IfoodEmptyState
          title="Pedidos sem dados de entrega"
          message="Os pedidos importados não possuem informações suficientes de entrega para o período selecionado."
        />
      )}

      {!loading && !error && hasData && summary && (
        <>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <Card className="border-none shadow-sm">
              <CardHeader className="pb-2">
                <CardDescription>Pedidos com entrega</CardDescription>
                <CardTitle className="text-2xl">
                  {summary.delivery_orders.toLocaleString("pt-BR")}
                </CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-slate-500">
                Modalidade conhecida: {formatPct(summary.delivery_share_percent)} · Desconhecidos:{" "}
                {summary.modality_unknown_orders}
              </CardContent>
            </Card>
            <Card className="border-none shadow-sm">
              <CardHeader className="pb-2">
                <CardDescription>Entregas próprias</CardDescription>
                <CardTitle className="text-2xl">
                  {summary.own_delivery_orders.toLocaleString("pt-BR")}
                </CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-slate-500">
                Derivado de produto logístico com “PROPRIA”
              </CardContent>
            </Card>
            <Card className="border-none shadow-sm">
              <CardHeader className="pb-2">
                <CardDescription>Logística iFood</CardDescription>
                <CardTitle className="text-2xl">
                  {summary.ifood_logistics_orders.toLocaleString("pt-BR")}
                </CardTitle>
              </CardHeader>
            </Card>
            <Card className="border-none shadow-sm">
              <CardHeader className="pb-2">
                <CardDescription>Tempo médio realizado</CardDescription>
                <CardTitle className="text-2xl">
                  {metricValue(summary.avg_actual_delivery_seconds, formatSeconds)}
                </CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-slate-500">
                {coverageHint(summary.avg_actual_delivery_seconds)}
              </CardContent>
            </Card>
            <Card className="border-none shadow-sm">
              <CardHeader className="pb-2">
                <CardDescription>Percentual de atraso</CardDescription>
                <CardTitle className="text-2xl">
                  {summary.delay_rate_percent != null
                    ? formatPct(summary.delay_rate_percent)
                    : "Sem dados"}
                </CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-slate-500">
                Sobre {summary.delay_known_orders} pedidos com atraso conhecido
              </CardContent>
            </Card>
            <Card className="border-none shadow-sm">
              <CardHeader className="pb-2">
                <CardDescription>Atraso médio</CardDescription>
                <CardTitle className="text-2xl">
                  {metricValue(summary.avg_delay_seconds, formatSeconds)}
                </CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-slate-500">
                Somente pedidos com atraso &gt; 0
              </CardContent>
            </Card>
            <Card className="border-none shadow-sm">
              <CardHeader className="pb-2">
                <CardDescription>Distância média</CardDescription>
                <CardTitle className="text-2xl">
                  {metricValue(summary.avg_distance_km, formatKm)}
                </CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-slate-500">
                Unidade: {summary.distance_unit} · {coverageHint(summary.avg_distance_km)}
              </CardContent>
            </Card>
            <Card className="border-none shadow-sm">
              <CardHeader className="pb-2">
                <CardDescription>Taxa média de entrega</CardDescription>
                <CardTitle className="text-2xl">
                  {metricValue(summary.avg_delivery_fee, formatBrl)}
                </CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-slate-500">
                Cobrada do cliente · {coverageHint(summary.avg_delivery_fee)}
              </CardContent>
            </Card>
          </div>

          <Card className="border-none shadow-sm">
            <CardHeader>
              <CardTitle className="text-base">Cobertura dos dados de entrega</CardTitle>
            </CardHeader>
            <CardContent className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3 text-sm">
              {(availability?.fields ?? []).map((f) => (
                <div key={f.field} className="rounded-md border border-slate-100 p-2">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-medium">{f.field}</span>
                    <Badge variant={f.available ? "default" : "secondary"}>
                      {f.available ? "Disponível" : "Indisponível"}
                    </Badge>
                  </div>
                  <p className="text-xs text-slate-500">
                    {f.filled_count}/{f.total_count}
                    {f.coverage_percentage != null ? ` · ${formatPct(f.coverage_percentage)}` : ""}
                    {f.unit ? ` · ${f.unit}` : ""}
                  </p>
                </div>
              ))}
            </CardContent>
          </Card>

          <div className="grid gap-4 lg:grid-cols-2">
            <Card className="border-none shadow-sm">
              <CardHeader>
                <CardTitle className="text-base">Evolução — volume</CardTitle>
              </CardHeader>
              <CardContent className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={volumeTrend}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="periodo" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Legend />
                    <Line type="monotone" dataKey="entregas" name="Entregas" stroke="#0f766e" />
                    <Line type="monotone" dataKey="propria" name="Própria" stroke="#0369a1" />
                    <Line type="monotone" dataKey="ifood" name="iFood" stroke="#b45309" />
                  </LineChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>
            <Card className="border-none shadow-sm">
              <CardHeader>
                <CardTitle className="text-base">Evolução — tempo e atraso</CardTitle>
              </CardHeader>
              <CardContent className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={timeTrend}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="periodo" tick={{ fontSize: 11 }} />
                    <YAxis yAxisId="left" tick={{ fontSize: 11 }} />
                    <YAxis yAxisId="right" orientation="right" tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Legend />
                    <Line yAxisId="left" type="monotone" dataKey="tempo" name="Tempo médio (min)" stroke="#166534" connectNulls={false} />
                    <Line yAxisId="right" type="monotone" dataKey="atrasoPct" name="% atraso" stroke="#9f1239" connectNulls={false} />
                  </LineChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>
          </div>

          <div className="grid gap-4 lg:grid-cols-2">
            <Card className="border-none shadow-sm">
              <CardHeader>
                <CardTitle className="text-base">Produto logístico</CardTitle>
              </CardHeader>
              <CardContent className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    layout="vertical"
                    data={(productsQuery.data?.items ?? []).slice(0, 8).map((i) => ({
                      name: i.label.slice(0, 24),
                      pedidos: i.orders_count,
                    }))}
                  >
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis type="number" tick={{ fontSize: 11 }} />
                    <YAxis type="category" dataKey="name" width={110} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="pedidos" fill="#0f766e" />
                  </BarChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>
            <Card className="border-none shadow-sm">
              <CardHeader>
                <CardTitle className="text-base">Por hora (local)</CardTitle>
              </CardHeader>
              <CardContent className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={(hourQuery.data?.items ?? []).map((h) => ({
                    hora: `${h.hour}h`,
                    entregas: h.delivery_orders,
                  }))}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="hora" tick={{ fontSize: 10 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="entregas" fill="#0369a1" />
                  </BarChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>
          </div>

          <Card className="border-none shadow-sm">
            <CardHeader>
              <CardTitle className="text-base">Dias da semana</CardTitle>
            </CardHeader>
            <CardContent className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={(weekdayQuery.data?.items ?? []).map((w) => ({
                  dia: w.label.slice(0, 3),
                  entregas: w.delivery_orders,
                }))}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis dataKey="dia" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="entregas" fill="#0f766e" />
                </BarChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>

          {distanceQuery.data?.available && (
            <Card className="border-none shadow-sm">
              <CardHeader>
                <CardTitle className="text-base">Faixas de distância ({distanceQuery.data.unit})</CardTitle>
                <CardDescription>Sem afirmar causalidade com atraso.</CardDescription>
              </CardHeader>
              <CardContent className="overflow-x-auto">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Faixa</TableHead>
                      <TableHead>Pedidos</TableHead>
                      <TableHead>Tempo médio</TableHead>
                      <TableHead>% atraso</TableHead>
                      <TableHead>Taxa média</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {(distanceQuery.data.items ?? []).map((b) => (
                      <TableRow key={b.band}>
                        <TableCell>{b.label}</TableCell>
                        <TableCell>{b.orders_count}</TableCell>
                        <TableCell>{formatSeconds(b.avg_actual_delivery_seconds)}</TableCell>
                        <TableCell>{formatPct(b.delay_rate_percent)}</TableCell>
                        <TableCell>{formatBrl(b.avg_delivery_fee)}</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </CardContent>
            </Card>
          )}

          {delaysQuery.data?.available && (
            <Card className="border-none shadow-sm">
              <CardHeader>
                <CardTitle className="text-base">Atrasos</CardTitle>
                <CardDescription>{delaysQuery.data.notes}</CardDescription>
              </CardHeader>
              <CardContent className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3 text-sm">
                {(delaysQuery.data.bands ?? []).map((b) => (
                  <div key={b.band} className="rounded-md border border-slate-100 p-2">
                    <div className="font-medium">{b.label}</div>
                    <div className="text-slate-500">
                      {b.orders_count} · {formatPct(b.share_percent)}
                    </div>
                  </div>
                ))}
              </CardContent>
            </Card>
          )}

          {feesQuery.data?.available && (
            <Alert>
              <AlertTitle>{feesQuery.data.label}</AlertTitle>
              <AlertDescription>
                Total {formatBrl(feesQuery.data.total)} · Média {formatBrl(feesQuery.data.average)} ·
                Com taxa: {feesQuery.data.orders_with_fee} · Sem taxa:{" "}
                {feesQuery.data.orders_without_fee}
              </AlertDescription>
            </Alert>
          )}

          <Card className="border-none shadow-sm">
            <CardHeader>
              <CardTitle className="text-base">Comparativo por store</CardTitle>
            </CardHeader>
            <CardContent className="overflow-x-auto">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Store</TableHead>
                    <TableHead>Entregas</TableHead>
                    <TableHead>Própria</TableHead>
                    <TableHead>iFood</TableHead>
                    <TableHead>Tempo</TableHead>
                    <TableHead>% atraso</TableHead>
                    <TableHead>Distância</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {(byStoreQuery.data?.items ?? []).map((row) => (
                    <TableRow key={row.store_id}>
                      <TableCell>
                        {row.store_name ?? row.store_id}
                        {row.store_is_active === false ? " (inativa)" : ""}
                      </TableCell>
                      <TableCell>{row.delivery_orders}</TableCell>
                      <TableCell>{row.own_delivery_orders}</TableCell>
                      <TableCell>{row.ifood_logistics_orders}</TableCell>
                      <TableCell>{formatSeconds(row.avg_actual_delivery_seconds)}</TableCell>
                      <TableCell>{formatPct(row.delay_rate_percent)}</TableCell>
                      <TableCell>{formatKm(row.avg_distance_km)}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </CardContent>
          </Card>

          <Card className="border-none shadow-sm">
            <CardHeader>
              <CardTitle className="text-base">Pedidos</CardTitle>
            </CardHeader>
            <CardContent className="overflow-x-auto space-y-3">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Data</TableHead>
                    <TableHead>Pedido</TableHead>
                    <TableHead>Store</TableHead>
                    <TableHead>Produto</TableHead>
                    <TableHead>Modalidade</TableHead>
                    <TableHead>Distância</TableHead>
                    <TableHead>Tempo</TableHead>
                    <TableHead>Atraso</TableHead>
                    <TableHead>Taxa</TableHead>
                    <TableHead>Pago</TableHead>
                    <TableHead>Status</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {(ordersQuery.data?.items ?? []).map((o) => (
                    <TableRow key={o.id}>
                      <TableCell className="whitespace-nowrap">
                        {new Date(o.ordered_at).toLocaleString("pt-BR")}
                      </TableCell>
                      <TableCell>{o.ifood_order_short_id}</TableCell>
                      <TableCell>{o.store_name ?? "—"}</TableCell>
                      <TableCell>{o.logistics_product}</TableCell>
                      <TableCell>{o.delivery_type}</TableCell>
                      <TableCell>{formatKm(o.distance_km)}</TableCell>
                      <TableCell>{formatSeconds(o.actual_delivery_seconds)}</TableCell>
                      <TableCell>
                        {o.is_delayed == null
                          ? "—"
                          : o.is_delayed
                            ? formatSeconds(o.delivery_delay_seconds)
                            : "No prazo"}
                      </TableCell>
                      <TableCell>{formatBrl(o.delivery_fee)}</TableCell>
                      <TableCell>{formatBrl(o.customer_paid_total)}</TableCell>
                      <TableCell>
                        <Badge variant="secondary">{o.status}</Badge>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
              <div className="flex items-center justify-between gap-2">
                <p className="text-xs text-slate-500">
                  {ordersQuery.data?.total ?? 0} registro(s)
                </p>
                <div className="flex gap-2">
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    disabled={offset <= 0}
                    onClick={() => setOffset((o) => Math.max(0, o - PAGE_SIZE))}
                  >
                    Anterior
                  </Button>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    disabled={offset + PAGE_SIZE >= (ordersQuery.data?.total ?? 0)}
                    onClick={() => setOffset((o) => o + PAGE_SIZE)}
                  >
                    Próxima
                  </Button>
                </div>
              </div>
            </CardContent>
          </Card>
        </>
      )}
    </div>
  );
}
