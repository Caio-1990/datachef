import { useMemo, useState } from "react";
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
import { IFOOD_OPERATIONS_DISCLAIMER } from "@/types/ifoodOperations";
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

function formatDateTime(value: string | null | undefined): string {
  if (!value) return "—";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return value;
  return d.toLocaleString("pt-BR");
}

function canViewOperations(
  permissions: { allowed_permissions?: string[] | null } | null,
): boolean {
  const actions = permissions?.allowed_permissions;
  if (Array.isArray(actions) && actions.length > 0) {
    return actions.includes("ifood_portal:operations");
  }
  return true;
}

function statusLabel(status: string): string {
  if (status === "CONCLUIDO") return "Concluído";
  if (status === "CANCELADO") return "Cancelado";
  if (status === "CANCELAMENTO PARCIAL") return "Cancelamento parcial";
  return status;
}

function defaultDateRange(): { from: string; to: string } {
  const now = new Date();
  const to = now.toISOString().slice(0, 10);
  const fromDate = new Date(now);
  fromDate.setDate(fromDate.getDate() - 29);
  return { from: fromDate.toISOString().slice(0, 10), to };
}

export default function IfoodOperationsPage() {
  const { permissions } = useAuth();
  const api = useApiService();
  const allowedRoutes = permissions?.allowed_routes ?? [];
  const allowed = canViewOperations(permissions);

  const defaults = defaultDateRange();
  const [orderedFrom, setOrderedFrom] = useState(defaults.from);
  const [orderedTo, setOrderedTo] = useState(defaults.to);
  const [storeId, setStoreId] = useState("all");
  const [statusFilter, setStatusFilter] = useState("all");
  const [cancelledFilter, setCancelledFilter] = useState("all");
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [offset, setOffset] = useState(0);

  const queryBase = useMemo(
    () => ({
      ordered_from: orderedFrom,
      ordered_to: orderedTo,
      store_id: storeId === "all" ? null : storeId,
      status: statusFilter === "all" ? null : statusFilter,
      is_cancelled:
        cancelledFilter === "all" ? null : cancelledFilter === "true" ? true : false,
    }),
    [orderedFrom, orderedTo, storeId, statusFilter, cancelledFilter],
  );

  const storesQuery = useQuery({
    queryKey: ["stores", "operations"],
    queryFn: () => api.fetchStores(null),
    enabled: allowed,
  });

  const summaryQuery = useQuery({
    queryKey: ["ifood-operations-summary", queryBase],
    queryFn: () => api.fetchIfoodPortalOperationsSummary(queryBase),
    enabled: allowed,
  });

  const trendQuery = useQuery({
    queryKey: ["ifood-operations-trend", queryBase],
    queryFn: () => api.fetchIfoodPortalOperationsTrend(queryBase),
    enabled: allowed,
  });

  const statusesQuery = useQuery({
    queryKey: ["ifood-operations-statuses", queryBase],
    queryFn: () => api.fetchIfoodPortalOperationsStatuses(queryBase),
    enabled: allowed,
  });

  const hourQuery = useQuery({
    queryKey: ["ifood-operations-hour", queryBase],
    queryFn: () => api.fetchIfoodPortalOperationsByHour(queryBase),
    enabled: allowed,
  });

  const weekdayQuery = useQuery({
    queryKey: ["ifood-operations-weekday", queryBase],
    queryFn: () => api.fetchIfoodPortalOperationsByWeekday(queryBase),
    enabled: allowed,
  });

  const byStoreQuery = useQuery({
    queryKey: ["ifood-operations-by-store", queryBase],
    queryFn: () => api.fetchIfoodPortalOperationsByStore(queryBase),
    enabled: allowed,
  });

  const promotionsQuery = useQuery({
    queryKey: ["ifood-operations-promotions", queryBase],
    queryFn: () => api.fetchIfoodPortalOperationsPromotions(queryBase),
    enabled: allowed,
  });

  const deliveryQuery = useQuery({
    queryKey: ["ifood-operations-delivery", queryBase],
    queryFn: () => api.fetchIfoodPortalOperationsDelivery(queryBase),
    enabled: allowed,
  });

  const ordersQuery = useQuery({
    queryKey: ["ifood-operations-orders", queryBase, offset],
    queryFn: () =>
      api.fetchIfoodPortalOperationsOrders({
        ...queryBase,
        limit: PAGE_SIZE,
        offset,
      }),
    enabled: allowed,
  });

  const summary = summaryQuery.data;
  const hasData = summary?.has_data === true;

  const trendChart = useMemo(
    () =>
      (trendQuery.data?.points ?? []).map((p) => ({
        periodo: p.period_label,
        pedidos: p.orders_count,
        pago: num(p.customer_paid_total),
        ticket: p.ticket_medio == null ? null : num(p.ticket_medio),
      })),
    [trendQuery.data],
  );

  const hourChart = useMemo(
    () =>
      (hourQuery.data?.items ?? []).map((h) => ({
        hora: h.label,
        pedidos: h.orders_count,
      })),
    [hourQuery.data],
  );

  const weekdayChart = useMemo(
    () =>
      (weekdayQuery.data?.items ?? []).map((w) => ({
        dia: w.label.replace("-feira", "").slice(0, 3),
        pedidos: w.orders_count,
      })),
    [weekdayQuery.data],
  );

  const statusChart = useMemo(
    () =>
      (statusesQuery.data?.items ?? []).map((s) => ({
        name: statusLabel(s.status),
        pedidos: s.orders_count,
      })),
    [statusesQuery.data],
  );

  if (!allowed) {
    return (
      <div className="space-y-6">
        <IfoodModuleHeader title="Operação" description="Pedidos e operação do Portal iFood." />
        <IfoodTabNav allowedRoutes={allowedRoutes} />
        <Alert variant="destructive">
          <AlertTitle>Sem permissão</AlertTitle>
          <AlertDescription>Você não tem acesso aos KPIs operacionais do Portal.</AlertDescription>
        </Alert>
      </div>
    );
  }

  const errMsg =
    summaryQuery.isError && isApiHttpError(summaryQuery.error)
      ? summaryQuery.error.status === 403
        ? "Sem permissão para visualizar operação."
        : summaryQuery.error.message
      : summaryQuery.isError
        ? "Falha ao carregar o resumo operacional."
        : null;

  return (
    <div className="space-y-6">
      <IfoodModuleHeader
        title="Operação"
        description="Volume, ticket e tempos dos pedidos importados do Portal iFood."
      />
      <IfoodModuleIntro />
      <IfoodTabNav allowedRoutes={allowedRoutes} />

      <Alert className="border-amber-200 bg-amber-50 text-amber-950">
        <AlertTriangle className="h-4 w-4 text-amber-700" aria-hidden />
        <AlertTitle>Indicadores operacionais</AlertTitle>
        <AlertDescription>{IFOOD_OPERATIONS_DISCLAIMER}</AlertDescription>
      </Alert>

      <div className="grid gap-3 rounded-lg border border-slate-200 bg-white p-3 sm:grid-cols-2 lg:grid-cols-4">
        <div className="space-y-1">
          <Label htmlFor="ops-from">Pedido de</Label>
          <input
            id="ops-from"
            type="date"
            value={orderedFrom}
            onChange={(e) => {
              setOrderedFrom(e.target.value);
              setOffset(0);
            }}
            className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
          />
        </div>
        <div className="space-y-1">
          <Label htmlFor="ops-to">Pedido até</Label>
          <input
            id="ops-to"
            type="date"
            value={orderedTo}
            onChange={(e) => {
              setOrderedTo(e.target.value);
              setOffset(0);
            }}
            className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
          />
        </div>
        <div className="space-y-1 sm:col-span-2">
          <Label htmlFor="ops-store">Unidade</Label>
          <Select
            value={storeId}
            onValueChange={(v) => {
              setStoreId(v);
              setOffset(0);
            }}
          >
            <SelectTrigger id="ops-store">
              <SelectValue placeholder="Todas as unidades" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">Todas as unidades</SelectItem>
              {(storesQuery.data?.stores ?? []).map((s) => (
                <SelectItem key={s.id} value={s.id}>
                  {s.name}
                  {!s.is_active ? " (inativa)" : ""}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          <p className="text-xs text-slate-500">Dimensão: ordered_at (sem competência financeira).</p>
        </div>
      </div>

      <Button type="button" size="sm" variant="outline" onClick={() => setShowAdvanced((v) => !v)}>
        {showAdvanced ? "Ocultar filtros avançados" : "Filtros avançados"}
      </Button>

      {showAdvanced ? (
        <div className="grid gap-3 rounded-lg border border-dashed border-slate-200 bg-slate-50 p-3 sm:grid-cols-2">
          <div className="space-y-1">
            <Label>Status</Label>
            <Select
              value={statusFilter}
              onValueChange={(v) => {
                setStatusFilter(v);
                setOffset(0);
              }}
            >
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">Todos</SelectItem>
                <SelectItem value="CONCLUIDO">Concluído</SelectItem>
                <SelectItem value="CANCELADO">Cancelado</SelectItem>
                <SelectItem value="CANCELAMENTO PARCIAL">Cancelamento parcial</SelectItem>
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1">
            <Label>Cancelado</Label>
            <Select
              value={cancelledFilter}
              onValueChange={(v) => {
                setCancelledFilter(v);
                setOffset(0);
              }}
            >
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">Todos</SelectItem>
                <SelectItem value="true">Somente cancelados</SelectItem>
                <SelectItem value="false">Não cancelados</SelectItem>
              </SelectContent>
            </Select>
          </div>
        </div>
      ) : null}

      {summaryQuery.isLoading ? (
        <p className="text-sm text-slate-500" role="status">
          Carregando indicadores…
        </p>
      ) : null}

      {errMsg ? (
        <Alert variant="destructive">
          <AlertTitle>Erro</AlertTitle>
          <AlertDescription>{errMsg}</AlertDescription>
        </Alert>
      ) : null}

      {!summaryQuery.isLoading && !summaryQuery.isError && !hasData ? (
        <IfoodEmptyState
          title="Sem pedidos importados no período"
          message="Importe o relatório de pedidos do iFood para visualizar os indicadores operacionais."
        />
      ) : null}

      {hasData && summary ? (
        <>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <KpiCard title="Pedidos" value={String(summary.total_orders)} />
            <KpiCard title="Total pago pelos clientes" value={formatBrl(summary.customer_paid_total)} />
            <KpiCard title="Ticket médio" value={formatBrl(summary.ticket_medio)} />
            <KpiCard
              title="Taxa de cancelamento"
              value={formatPct(summary.cancellation_rate_percent)}
              hint={`${summary.cancelled_orders} cancelado(s) · status do arquivo de pedidos`}
            />
            <KpiCard
              title="Tempo médio de preparo"
              value={formatSeconds(summary.avg_prep_time_seconds)}
              hint={
                summary.prep_time_coverage
                  ? `Cobertura ${formatPct(summary.prep_time_coverage.coverage_percentage)}`
                  : undefined
              }
            />
            <KpiCard
              title="Pedidos atrasados"
              value={String(summary.delayed_orders)}
              hint={`${summary.delay_unknown_orders} sem informação de atraso`}
            />
            <KpiCard title="Percentual de atraso" value={formatPct(summary.delay_rate_percent)} />
            <KpiCard title="Pedidos com promoção" value={String(summary.promoted_orders)} />
          </div>

          <div className="grid gap-4 lg:grid-cols-2">
            <Card className="border-none shadow-sm">
              <CardHeader>
                <CardTitle className="text-base">Evolução</CardTitle>
                <CardDescription>
                  Granularidade: {trendQuery.data?.granularity ?? "—"}
                </CardDescription>
              </CardHeader>
              <CardContent className="h-72">
                {trendChart.length === 0 ? (
                  <p className="text-sm text-slate-500">Sem série no período.</p>
                ) : (
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={trendChart}>
                      <CartesianGrid strokeDasharray="3 3" />
                      <XAxis dataKey="periodo" tick={{ fontSize: 10 }} />
                      <YAxis yAxisId="left" width={40} />
                      <YAxis
                        yAxisId="right"
                        orientation="right"
                        width={70}
                        tickFormatter={(v) => formatBrl(v)}
                      />
                      <Tooltip />
                      <Legend />
                      <Line yAxisId="left" type="monotone" dataKey="pedidos" name="Pedidos" stroke="#ea580c" />
                      <Line yAxisId="right" type="monotone" dataKey="pago" name="Total pago" stroke="#2563eb" />
                    </LineChart>
                  </ResponsiveContainer>
                )}
              </CardContent>
            </Card>

            <Card className="border-none shadow-sm">
              <CardHeader>
                <CardTitle className="text-base">Por horário</CardTitle>
                <CardDescription>{hourQuery.data?.timezone_note}</CardDescription>
              </CardHeader>
              <CardContent className="h-72">
                {hourChart.length === 0 ? (
                  <p className="text-sm text-slate-500">Sem dados horários.</p>
                ) : (
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={hourChart}>
                      <CartesianGrid strokeDasharray="3 3" />
                      <XAxis dataKey="hora" tick={{ fontSize: 10 }} />
                      <YAxis />
                      <Tooltip />
                      <Bar dataKey="pedidos" name="Pedidos" fill="#0f766e" radius={4} />
                    </BarChart>
                  </ResponsiveContainer>
                )}
              </CardContent>
            </Card>
          </div>

          <div className="grid gap-4 lg:grid-cols-2">
            <Card className="border-none shadow-sm">
              <CardHeader>
                <CardTitle className="text-base">Dia da semana</CardTitle>
                <CardDescription>Segunda a domingo</CardDescription>
              </CardHeader>
              <CardContent className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={weekdayChart}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="dia" />
                    <YAxis />
                    <Tooltip />
                    <Bar dataKey="pedidos" name="Pedidos" fill="#ea580c" radius={4} />
                  </BarChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>

            <Card className="border-none shadow-sm">
              <CardHeader>
                <CardTitle className="text-base">Status</CardTitle>
                <CardDescription>Status desconhecido permanece como grupo próprio</CardDescription>
              </CardHeader>
              <CardContent className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={statusChart} layout="vertical" margin={{ left: 16 }}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis type="number" />
                    <YAxis type="category" dataKey="name" width={120} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="pedidos" name="Pedidos" fill="#2563eb" radius={4} />
                  </BarChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>
          </div>

          <div className="grid gap-4 lg:grid-cols-2">
            <Card className="border-none shadow-sm">
              <CardHeader>
                <CardTitle className="text-base">Promoções</CardTitle>
                <CardDescription>Sem ROI nem causalidade</CardDescription>
              </CardHeader>
              <CardContent className="grid gap-2 sm:grid-cols-2 text-sm">
                <StatLine label="Com promoção" value={promotionsQuery.data?.promoted_orders ?? 0} />
                <StatLine label="Sem promoção" value={promotionsQuery.data?.non_promoted_orders ?? 0} />
                <StatLine
                  label="Promo loja"
                  value={formatBrl(promotionsQuery.data?.store_promotion_total)}
                />
                <StatLine
                  label="Promo iFood"
                  value={formatBrl(promotionsQuery.data?.ifood_promotion_total)}
                />
              </CardContent>
            </Card>

            <Card className="border-none shadow-sm">
              <CardHeader>
                <CardTitle className="text-base">Entrega (resumo)</CardTitle>
                <CardDescription>Visão operacional — épico de entregas é separado</CardDescription>
              </CardHeader>
              <CardContent className="space-y-2 text-sm">
                {(deliveryQuery.data?.by_logistics_product ?? []).slice(0, 5).map((d) => (
                  <div key={d.key} className="flex justify-between border-b border-slate-100 py-1">
                    <span>{d.label}</span>
                    <span className="tabular-nums">{d.orders_count}</span>
                  </div>
                ))}
              </CardContent>
            </Card>
          </div>

          <Card className="border-none shadow-sm">
            <CardHeader>
              <CardTitle className="text-base">Por unidade</CardTitle>
            </CardHeader>
            <CardContent className="overflow-x-auto">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Unidade</TableHead>
                    <TableHead>Pedidos</TableHead>
                    <TableHead>Ticket</TableHead>
                    <TableHead>Cancel.</TableHead>
                    <TableHead>Atraso</TableHead>
                    <TableHead>Preparo</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {(byStoreQuery.data?.items ?? []).map((row) => (
                    <TableRow key={row.store_id}>
                      <TableCell>
                        {row.store_name ?? row.store_id}
                        {row.store_is_active === false ? " (inativa)" : ""}
                      </TableCell>
                      <TableCell>{row.orders_count}</TableCell>
                      <TableCell>{formatBrl(row.ticket_medio)}</TableCell>
                      <TableCell>{formatPct(row.cancellation_rate_percent)}</TableCell>
                      <TableCell>{formatPct(row.delay_rate_percent)}</TableCell>
                      <TableCell>{formatSeconds(row.avg_prep_time_seconds)}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </CardContent>
          </Card>

          <Card className="border-none shadow-sm">
            <CardHeader>
              <CardTitle className="text-base">Pedidos</CardTitle>
              <CardDescription>
                {ordersQuery.data?.total ?? 0} registro(s) · sem PII
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3 overflow-x-auto">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Data</TableHead>
                    <TableHead>Unidade</TableHead>
                    <TableHead>Short ID</TableHead>
                    <TableHead>Status</TableHead>
                    <TableHead>Pago</TableHead>
                    <TableHead>Pagamento</TableHead>
                    <TableHead>Entrega</TableHead>
                    <TableHead>Preparo</TableHead>
                    <TableHead>Atraso</TableHead>
                    <TableHead>Promo</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {(ordersQuery.data?.orders ?? []).map((row) => (
                    <TableRow key={row.id}>
                      <TableCell className="whitespace-nowrap">
                        {formatDateTime(row.ordered_at)}
                      </TableCell>
                      <TableCell>{row.store_name ?? "—"}</TableCell>
                      <TableCell className="font-mono text-xs">{row.ifood_order_short_id}</TableCell>
                      <TableCell>
                        <Badge variant="outline">{statusLabel(row.status)}</Badge>
                      </TableCell>
                      <TableCell>{formatBrl(row.customer_paid_total)}</TableCell>
                      <TableCell>{row.payment_method ?? "—"}</TableCell>
                      <TableCell>{row.delivery_type ?? "—"}</TableCell>
                      <TableCell>{formatSeconds(row.prep_time_seconds)}</TableCell>
                      <TableCell>
                        {row.is_delayed == null
                          ? "—"
                          : row.is_delayed
                            ? "Atrasado"
                            : "No prazo"}
                      </TableCell>
                      <TableCell>{row.is_promoted ? "Sim" : "Não"}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
              <div className="flex items-center justify-between gap-2">
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  disabled={offset <= 0}
                  onClick={() => setOffset((o) => Math.max(0, o - PAGE_SIZE))}
                >
                  Anterior
                </Button>
                <span className="text-xs text-slate-500">
                  {offset + 1}–{Math.min(offset + PAGE_SIZE, ordersQuery.data?.total ?? 0)} de{" "}
                  {ordersQuery.data?.total ?? 0}
                </span>
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  disabled={offset + PAGE_SIZE >= (ordersQuery.data?.total ?? 0)}
                  onClick={() => setOffset((o) => o + PAGE_SIZE)}
                >
                  Próxima
                </Button>
              </div>
            </CardContent>
          </Card>
        </>
      ) : null}
    </div>
  );
}

function KpiCard({
  title,
  value,
  hint,
}: {
  title: string;
  value: string;
  hint?: string;
}) {
  return (
    <Card className="border-none shadow-sm">
      <CardHeader className="pb-1">
        <CardDescription>{title}</CardDescription>
        <CardTitle className="text-xl tabular-nums">{value}</CardTitle>
      </CardHeader>
      {hint ? <CardContent className="pt-0 text-xs text-slate-500">{hint}</CardContent> : null}
    </Card>
  );
}

function StatLine({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="flex items-center justify-between rounded-md border border-slate-100 bg-white px-3 py-2">
      <span className="text-slate-600">{label}</span>
      <span className="font-medium tabular-nums">{value}</span>
    </div>
  );
}
