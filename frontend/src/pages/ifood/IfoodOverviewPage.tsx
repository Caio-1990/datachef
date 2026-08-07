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
  IFOOD_OVERVIEW_DISCLAIMER,
  IFOOD_OVERVIEW_RATE_NOTE,
  type ComparisonMetric,
} from "@/types/ifoodOverview";
import { isApiHttpError } from "@/utils/apiHttpError";
import { AlertTriangle, ArrowDownRight, ArrowRight, ArrowUpRight } from "lucide-react";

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

function formatInt(value: number | null | undefined): string {
  if (value == null) return "Sem dados";
  return value.toLocaleString("pt-BR");
}

function currentMonth(): string {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`;
}

function shiftMonth(yyyyMm: string, delta: number): string {
  const [y, m] = yyyyMm.split("-").map(Number);
  const d = new Date(y, m - 1 + delta, 1);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
}

function canViewOverview(
  permissions: { allowed_permissions?: string[] | null } | null,
): boolean {
  const actions = permissions?.allowed_permissions;
  if (Array.isArray(actions) && actions.length > 0) {
    return actions.includes("ifood_portal:overview");
  }
  return true;
}

function canImport(
  permissions: { allowed_permissions?: string[] | null } | null,
): boolean {
  const actions = permissions?.allowed_permissions;
  if (Array.isArray(actions) && actions.length > 0) {
    return actions.includes("ifood_portal:import");
  }
  return false;
}

function canRoute(
  permissions: { allowed_routes?: string[] | null } | null,
  path: string,
): boolean {
  return (permissions?.allowed_routes ?? []).includes(path);
}

type Sentiment = "positive" | "negative" | "neutral";

function ComparisonHint({
  comparison,
  sentiment,
  label,
}: {
  comparison: ComparisonMetric | null | undefined;
  sentiment: Sentiment;
  label: string;
}) {
  if (!comparison || comparison.previous == null || comparison.direction == null) {
    return <p className="mt-1 text-xs text-slate-400">Sem período anterior comparável</p>;
  }
  const pct =
    comparison.percent_change == null
      ? "variação %"
      : `${num(comparison.percent_change) > 0 ? "+" : ""}${formatPct(comparison.percent_change)}`;
  const Icon =
    comparison.direction === "up"
      ? ArrowUpRight
      : comparison.direction === "down"
        ? ArrowDownRight
        : ArrowRight;
  const tone =
    sentiment === "neutral"
      ? "text-slate-500"
      : (sentiment === "positive" && comparison.direction === "up") ||
          (sentiment === "negative" && comparison.direction === "down")
        ? "text-emerald-700"
        : (sentiment === "positive" && comparison.direction === "down") ||
            (sentiment === "negative" && comparison.direction === "up")
          ? "text-amber-700"
          : "text-slate-500";
  return (
    <p className={`mt-1 flex items-center gap-1 text-xs ${tone}`} aria-label={`${label}: ${pct}`}>
      <Icon className="h-3.5 w-3.5" aria-hidden />
      {pct} vs período anterior
    </p>
  );
}

function levelBadge(level: string) {
  if (level === "critical") return <Badge variant="destructive">Crítico</Badge>;
  if (level === "warning") return <Badge className="bg-amber-100 text-amber-900 hover:bg-amber-100">Atenção</Badge>;
  return <Badge variant="secondary">Info</Badge>;
}

export default function IfoodOverviewPage() {
  const { permissions } = useAuth();
  const api = useApiService();
  const allowedRoutes = permissions?.allowed_routes ?? [];
  const allowed = canViewOverview(permissions);
  const showImportCta = canImport(permissions);

  const [monthFrom, setMonthFrom] = useState(currentMonth);
  const [monthTo, setMonthTo] = useState(currentMonth);
  const [storeId, setStoreId] = useState("all");

  const queryBase = useMemo(
    () => ({
      month_from: monthFrom,
      month_to: monthTo,
      store_id: storeId === "all" ? null : storeId,
    }),
    [monthFrom, monthTo, storeId],
  );

  const storesQuery = useQuery({
    queryKey: ["stores", "overview"],
    queryFn: () => api.fetchStores(null),
    enabled: allowed,
  });

  const summaryQuery = useQuery({
    queryKey: ["ifood-overview-summary", queryBase],
    queryFn: () => api.fetchIfoodPortalOverviewSummary(queryBase),
    enabled: allowed,
  });

  const trendQuery = useQuery({
    queryKey: ["ifood-overview-trend", queryBase],
    queryFn: () => api.fetchIfoodPortalOverviewTrend(queryBase),
    enabled: allowed,
  });

  const byStoreQuery = useQuery({
    queryKey: ["ifood-overview-by-store", queryBase],
    queryFn: () => api.fetchIfoodPortalOverviewByStore(queryBase),
    enabled: allowed,
  });

  const attentionQuery = useQuery({
    queryKey: ["ifood-overview-attention", queryBase],
    queryFn: () => api.fetchIfoodPortalOverviewAttention(queryBase),
    enabled: allowed,
  });

  const summary = summaryQuery.data;
  const hasData = summary?.has_data === true;
  const ops = summary?.operations;
  const fin = summary?.financial;
  const canc = summary?.cancellations;
  const cmp = summary?.comparisons;
  const avail = summary?.availability;
  const quality = summary?.data_quality;

  const applyPreset = (preset: "current" | "prev" | "3" | "6" | "12") => {
    const cur = currentMonth();
    if (preset === "current") {
      setMonthFrom(cur);
      setMonthTo(cur);
      return;
    }
    if (preset === "prev") {
      const p = shiftMonth(cur, -1);
      setMonthFrom(p);
      setMonthTo(p);
      return;
    }
    const n = preset === "3" ? 2 : preset === "6" ? 5 : 11;
    setMonthFrom(shiftMonth(cur, -n));
    setMonthTo(cur);
  };

  const opsTrend = useMemo(
    () =>
      (trendQuery.data?.points ?? []).map((p) => ({
        periodo: p.label,
        pedidos: p.has_orders ? p.orders_count : null,
        pago: p.customer_paid_total == null ? null : num(p.customer_paid_total),
      })),
    [trendQuery.data],
  );

  const finTrend = useMemo(
    () =>
      (trendQuery.data?.points ?? []).map((p) => ({
        periodo: p.label,
        liquido: p.net_result == null ? null : num(p.net_result),
        custos: p.channel_costs_abs == null ? null : num(p.channel_costs_abs),
      })),
    [trendQuery.data],
  );

  const cancTrend = useMemo(
    () =>
      (trendQuery.data?.points ?? []).map((p) => ({
        periodo: p.label,
        taxa: p.analytical_cancellation_rate == null ? null : num(p.analytical_cancellation_rate),
        valor: p.cancelled_value_total == null ? null : num(p.cancelled_value_total),
      })),
    [trendQuery.data],
  );

  if (!allowed) {
    return (
      <div className="space-y-6">
        <IfoodModuleHeader
          title="Visão Geral iFood"
          description="Indicadores executivos consolidados do Portal iFood."
        />
        <IfoodTabNav allowedRoutes={allowedRoutes} />
        <Alert variant="destructive">
          <AlertTitle>Sem permissão</AlertTitle>
          <AlertDescription>
            Você não tem acesso à Visão Geral consolidada do Portal (`ifood_portal:overview`).
          </AlertDescription>
        </Alert>
      </div>
    );
  }

  const loading = summaryQuery.isLoading;
  const error = summaryQuery.isError
    ? isApiHttpError(summaryQuery.error)
      ? summaryQuery.error.message
      : "Falha ao carregar a Visão Geral."
    : null;

  return (
    <div className="space-y-6">
      <IfoodModuleHeader
        title="Visão Geral iFood"
        description="Painel executivo: operação, financeiro e cancelamentos no mesmo filtro mensal — sem repetir as páginas especializadas."
      />
      <IfoodModuleIntro />
      <IfoodTabNav allowedRoutes={allowedRoutes} />

      <Alert>
        <AlertTitle>Dimensão temporal</AlertTitle>
        <AlertDescription>{summary?.disclaimer ?? IFOOD_OVERVIEW_DISCLAIMER}</AlertDescription>
      </Alert>

      <Card className="border-none shadow-sm">
        <CardHeader className="pb-3">
          <CardTitle className="text-base">Filtros</CardTitle>
          <CardDescription>
            Período selecionado: {monthFrom} → {monthTo}
            {summary?.compare_month_from
              ? ` · comparação: ${summary.compare_month_from} → ${summary.compare_month_to}`
              : ""}
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-4">
          <div className="flex flex-wrap gap-2">
            <Button type="button" variant="outline" size="sm" onClick={() => applyPreset("current")}>
              Mês atual
            </Button>
            <Button type="button" variant="outline" size="sm" onClick={() => applyPreset("prev")}>
              Mês anterior
            </Button>
            <Button type="button" variant="outline" size="sm" onClick={() => applyPreset("3")}>
              Últimos 3 meses
            </Button>
            <Button type="button" variant="outline" size="sm" onClick={() => applyPreset("6")}>
              Últimos 6 meses
            </Button>
            <Button type="button" variant="outline" size="sm" onClick={() => applyPreset("12")}>
              Últimos 12 meses
            </Button>
          </div>
          <div className="grid gap-4 sm:grid-cols-3">
            <div className="space-y-1.5">
              <Label htmlFor="ov-month-from">Mês inicial</Label>
              <input
                id="ov-month-from"
                type="month"
                className="flex h-10 w-full rounded-md border border-input bg-background px-3 text-sm"
                value={monthFrom}
                onChange={(e) => setMonthFrom(e.target.value)}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="ov-month-to">Mês final</Label>
              <input
                id="ov-month-to"
                type="month"
                className="flex h-10 w-full rounded-md border border-input bg-background px-3 text-sm"
                value={monthTo}
                onChange={(e) => setMonthTo(e.target.value)}
              />
            </div>
            <div className="space-y-1.5">
              <Label>Store</Label>
              <Select value={storeId} onValueChange={setStoreId}>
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
          </div>
        </CardContent>
      </Card>

      {loading && <p className="text-sm text-slate-500">Carregando visão consolidada…</p>}
      {error && (
        <Alert variant="destructive">
          <AlertTriangle className="h-4 w-4" />
          <AlertTitle>Erro</AlertTitle>
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      )}

      {!loading && !error && !hasData && (
        <div className="space-y-4">
          <IfoodEmptyState
            title="Sem dados consolidados"
            message="Importe os relatórios do iFood para visualizar os indicadores consolidados."
          />
          {showImportCta ? (
            <Button asChild>
              <Link to="/ifood/importacoes">Ir para Importações</Link>
            </Button>
          ) : (
            <p className="text-sm text-slate-500">
              Peça a um administrador para importar as planilhas do Portal.
            </p>
          )}
        </div>
      )}

      {!loading && !error && hasData && summary && (
        <>
          <div className="flex flex-wrap gap-2 text-xs">
            <Badge variant={avail?.has_orders ? "default" : "secondary"}>
              Pedidos {avail?.has_orders ? "disponível" : "indisponível"}
            </Badge>
            <Badge variant={avail?.has_financial ? "default" : "secondary"}>
              Financeiro {avail?.has_financial ? "disponível" : "indisponível"}
            </Badge>
            <Badge variant={avail?.has_cancellations ? "default" : "secondary"}>
              Cancelamentos {avail?.has_cancellations ? "disponível" : "indisponível"}
            </Badge>
          </div>

          {!avail?.has_orders && (
            <Alert>
              <AlertDescription>
                Ainda não há base operacional de pedidos no período. Taxas ligadas a pedidos ficam
                indisponíveis.
              </AlertDescription>
            </Alert>
          )}
          {!avail?.has_financial && (
            <Alert>
              <AlertDescription>
                Ainda não há conciliação financeira importada para a competência selecionada.
              </AlertDescription>
            </Alert>
          )}
          {!avail?.has_cancellations && (
            <Alert>
              <AlertDescription>
                Ainda não há relatório de cancelamentos importado no período.
              </AlertDescription>
            </Alert>
          )}

          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <Card className="border-none shadow-sm">
              <CardHeader className="pb-2">
                <CardDescription>Pedidos</CardDescription>
                <CardTitle className="text-2xl">
                  {ops?.available ? formatInt(ops.total_orders) : "Sem dados"}
                </CardTitle>
              </CardHeader>
              <CardContent>
                <ComparisonHint comparison={cmp?.orders} sentiment="positive" label="Pedidos" />
              </CardContent>
            </Card>
            <Card className="border-none shadow-sm">
              <CardHeader className="pb-2">
                <CardDescription>Total pago pelos clientes</CardDescription>
                <CardTitle className="text-2xl">
                  {ops?.available ? formatBrl(ops.customer_paid_total) : "Sem dados"}
                </CardTitle>
              </CardHeader>
              <CardContent>
                <ComparisonHint
                  comparison={cmp?.customer_paid_total}
                  sentiment="positive"
                  label="Total pago"
                />
              </CardContent>
            </Card>
            <Card className="border-none shadow-sm">
              <CardHeader className="pb-2">
                <CardDescription>Ticket médio</CardDescription>
                <CardTitle className="text-2xl">
                  {ops?.ticket_medio != null ? formatBrl(ops.ticket_medio) : "Sem dados"}
                </CardTitle>
              </CardHeader>
              <CardContent>
                <ComparisonHint comparison={cmp?.ticket_medio} sentiment="neutral" label="Ticket" />
              </CardContent>
            </Card>
            <Card className="border-none shadow-sm">
              <CardHeader className="pb-2">
                <CardDescription>Resultado líquido dos lançamentos</CardDescription>
                <CardTitle className="text-2xl">
                  {fin?.available ? formatBrl(fin.net_result) : "Sem dados"}
                </CardTitle>
              </CardHeader>
              <CardContent>
                <ComparisonHint comparison={cmp?.net_result} sentiment="positive" label="Líquido" />
              </CardContent>
            </Card>
            <Card className="border-none shadow-sm">
              <CardHeader className="pb-2">
                <CardDescription>Custo do canal</CardDescription>
                <CardTitle className="text-2xl">
                  {fin?.available ? formatBrl(fin.channel_costs_abs) : "Sem dados"}
                </CardTitle>
              </CardHeader>
              <CardContent>
                <ComparisonHint
                  comparison={cmp?.channel_costs_abs}
                  sentiment="negative"
                  label="Custos"
                />
                {fin?.channel_cost_percent != null && (
                  <p className="mt-1 text-xs text-slate-500">
                    {formatPct(fin.channel_cost_percent)} sobre entradas positivas
                  </p>
                )}
              </CardContent>
            </Card>
            <Card className="border-none shadow-sm">
              <CardHeader className="pb-2">
                <CardDescription>Taxa analítica de cancelamento</CardDescription>
                <CardTitle className="text-2xl">
                  {canc?.cancellation_rate_percent != null
                    ? formatPct(canc.cancellation_rate_percent)
                    : "Sem dados"}
                </CardTitle>
              </CardHeader>
              <CardContent>
                <ComparisonHint
                  comparison={cmp?.analytical_cancellation_rate}
                  sentiment="negative"
                  label="Taxa analítica"
                />
                <p className="mt-1 text-xs text-slate-500" title={IFOOD_OVERVIEW_RATE_NOTE}>
                  Operacional:{" "}
                  {ops?.cancellation_rate_percent != null
                    ? formatPct(ops.cancellation_rate_percent)
                    : "Sem dados"}
                </p>
              </CardContent>
            </Card>
            <Card className="border-none shadow-sm">
              <CardHeader className="pb-2">
                <CardDescription>Valor cancelado</CardDescription>
                <CardTitle className="text-2xl">
                  {canc?.available ? formatBrl(canc.cancelled_value_total) : "Sem dados"}
                </CardTitle>
              </CardHeader>
              <CardContent>
                <ComparisonHint
                  comparison={cmp?.cancelled_value_total}
                  sentiment="negative"
                  label="Valor cancelado"
                />
              </CardContent>
            </Card>
            <Card className="border-none shadow-sm">
              <CardHeader className="pb-2">
                <CardDescription>Contestações com atenção</CardDescription>
                <CardTitle className="text-2xl">
                  {canc?.available
                    ? formatInt((canc.due_soon_count ?? 0) + (canc.expired_count ?? 0))
                    : "Sem dados"}
                </CardTitle>
              </CardHeader>
              <CardContent>
                <p className="text-xs text-slate-500">
                  Próximas: {canc?.due_soon_count ?? 0} · Vencidas: {canc?.expired_count ?? 0}
                </p>
              </CardContent>
            </Card>
          </div>

          <p className="text-xs text-slate-500">{summary.notes ?? IFOOD_OVERVIEW_RATE_NOTE}</p>

          <div className="grid gap-4 lg:grid-cols-3">
            <Card className="border-none shadow-sm">
              <CardHeader>
                <CardTitle className="text-base">Evolução — pedidos e total pago</CardTitle>
              </CardHeader>
              <CardContent className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={opsTrend}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="periodo" tick={{ fontSize: 11 }} />
                    <YAxis yAxisId="left" tick={{ fontSize: 11 }} />
                    <YAxis yAxisId="right" orientation="right" tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Legend />
                    <Line yAxisId="left" type="monotone" dataKey="pedidos" name="Pedidos" stroke="#0f766e" connectNulls={false} />
                    <Line yAxisId="right" type="monotone" dataKey="pago" name="Total pago" stroke="#0369a1" connectNulls={false} />
                  </LineChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>
            <Card className="border-none shadow-sm">
              <CardHeader>
                <CardTitle className="text-base">Evolução — líquido e custos</CardTitle>
              </CardHeader>
              <CardContent className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={finTrend}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="periodo" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Legend />
                    <Line type="monotone" dataKey="liquido" name="Líquido" stroke="#166534" connectNulls={false} />
                    <Line type="monotone" dataKey="custos" name="Custos" stroke="#b45309" connectNulls={false} />
                  </LineChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>
            <Card className="border-none shadow-sm">
              <CardHeader>
                <CardTitle className="text-base">Evolução — taxa e valor cancelados</CardTitle>
              </CardHeader>
              <CardContent className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={cancTrend}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="periodo" tick={{ fontSize: 11 }} />
                    <YAxis yAxisId="left" tick={{ fontSize: 11 }} />
                    <YAxis yAxisId="right" orientation="right" tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Legend />
                    <Line yAxisId="left" type="monotone" dataKey="taxa" name="Taxa analítica %" stroke="#9f1239" connectNulls={false} />
                    <Line yAxisId="right" type="monotone" dataKey="valor" name="Valor cancelado" stroke="#7c2d12" connectNulls={false} />
                  </LineChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>
          </div>

          <Card className="border-none shadow-sm">
            <CardHeader>
              <CardTitle className="text-base">Comparativo por store</CardTitle>
              <CardDescription>Disponibilidade parcial por domínio; stores sem um domínio não são ocultadas.</CardDescription>
            </CardHeader>
            <CardContent className="overflow-x-auto">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Store</TableHead>
                    <TableHead>Pedidos</TableHead>
                    <TableHead>Total pago</TableHead>
                    <TableHead>Líquido</TableHead>
                    <TableHead>% custo</TableHead>
                    <TableHead>Taxa analítica</TableHead>
                    <TableHead>Domínios</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {(byStoreQuery.data?.items ?? []).map((row) => (
                    <TableRow key={row.store_id}>
                      <TableCell>
                        {row.store_name ?? row.store_id}
                        {row.store_is_active === false ? " (inativa)" : ""}
                      </TableCell>
                      <TableCell>{row.has_orders ? formatInt(row.orders_count) : "—"}</TableCell>
                      <TableCell>
                        {row.has_orders ? formatBrl(row.customer_paid_total) : "—"}
                      </TableCell>
                      <TableCell>
                        {row.has_financial ? formatBrl(row.net_result) : "—"}
                      </TableCell>
                      <TableCell>
                        {row.channel_cost_percent != null
                          ? formatPct(row.channel_cost_percent)
                          : "—"}
                      </TableCell>
                      <TableCell>
                        {row.analytical_cancellation_rate != null
                          ? formatPct(row.analytical_cancellation_rate)
                          : "—"}
                      </TableCell>
                      <TableCell className="text-xs text-slate-500">
                        {[
                          row.has_orders ? "Ops" : null,
                          row.has_financial ? "Fin" : null,
                          row.has_cancellations ? "Canc" : null,
                        ]
                          .filter(Boolean)
                          .join(" · ") || "—"}
                      </TableCell>
                    </TableRow>
                  ))}
                  {(byStoreQuery.data?.items ?? []).length === 0 && (
                    <TableRow>
                      <TableCell colSpan={7} className="text-sm text-slate-500">
                        Nenhuma store com dados no período.
                      </TableCell>
                    </TableRow>
                  )}
                </TableBody>
              </Table>
              {(byStoreQuery.data?.items ?? []).length > 0 && (
                <div className="mt-4 h-56">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={(byStoreQuery.data?.items ?? []).slice(0, 8).map((r) => ({
                      name: (r.store_name ?? r.store_id).slice(0, 16),
                      pedidos: r.has_orders ? r.orders_count : 0,
                    }))}>
                      <CartesianGrid strokeDasharray="3 3" />
                      <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                      <YAxis tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Bar dataKey="pedidos" name="Pedidos" fill="#0f766e" />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </CardContent>
          </Card>

          <Card className="border-none shadow-sm">
            <CardHeader>
              <CardTitle className="text-base">Atenção</CardTitle>
              <CardDescription>
                Indicadores determinísticos (sem IA). Níveis: info / warning / critical.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              {(attentionQuery.data?.items ?? []).length === 0 && (
                <p className="text-sm text-slate-500">Nenhum item de atenção no período.</p>
              )}
              {(attentionQuery.data?.items ?? []).map((item) => (
                <div
                  key={item.code}
                  className="flex flex-col gap-2 rounded-md border border-slate-100 p-3 sm:flex-row sm:items-center sm:justify-between"
                >
                  <div>
                    <div className="mb-1 flex items-center gap-2">
                      {levelBadge(item.level)}
                      <span className="font-medium text-slate-800">{item.title}</span>
                      <span className="text-sm text-slate-500">({item.count})</span>
                    </div>
                    <p className="text-sm text-slate-500">{item.description}</p>
                  </div>
                  {item.link_path && canRoute(permissions, item.link_path) && (
                    <Button asChild variant="outline" size="sm">
                      <Link to={item.link_path}>Ver detalhe</Link>
                    </Button>
                  )}
                </div>
              ))}
            </CardContent>
          </Card>

          <Card className="border-none shadow-sm">
            <CardHeader>
              <CardTitle className="text-base">Qualidade e disponibilidade</CardTitle>
              <CardDescription>Sem score agregado — apenas coberturas e contagens.</CardDescription>
            </CardHeader>
            <CardContent className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 text-sm">
              <div>
                Cobertura ticket:{" "}
                {quality?.ticket_coverage?.coverage_percentage != null
                  ? formatPct(quality.ticket_coverage.coverage_percentage)
                  : "—"}
              </div>
              <div>
                Cobertura preparo:{" "}
                {quality?.prep_time_coverage?.coverage_percentage != null
                  ? formatPct(quality.prep_time_coverage.coverage_percentage)
                  : "—"}
              </div>
              <div>
                Cobertura atraso:{" "}
                {quality?.delay_coverage?.coverage_percentage != null
                  ? formatPct(quality.delay_coverage.coverage_percentage)
                  : "—"}
              </div>
              <div>
                % cancelamentos vinculados:{" "}
                {quality?.linked_cancellations_percent != null
                  ? formatPct(quality.linked_cancellations_percent)
                  : "—"}
              </div>
              <div>Não classificados: {quality?.unclassified_entries_count ?? 0}</div>
              <div>Imports com erros: {quality?.imports_completed_with_errors ?? 0}</div>
              <div>Stores com pedidos: {avail?.stores_with_orders ?? 0}</div>
              <div>Stores com financeiro: {avail?.stores_with_financial ?? 0}</div>
              <div>Stores com cancelamentos: {avail?.stores_with_cancellations ?? 0}</div>
            </CardContent>
          </Card>

          <div className="flex flex-wrap gap-2">
            {canRoute(permissions, "/ifood/operacao") && (
              <Button asChild variant="outline" size="sm">
                <Link to="/ifood/operacao">Abrir Operação</Link>
              </Button>
            )}
            {canRoute(permissions, "/ifood/financeiro") && (
              <Button asChild variant="outline" size="sm">
                <Link to="/ifood/financeiro">Abrir Financeiro</Link>
              </Button>
            )}
            {canRoute(permissions, "/ifood/cancelamentos") && (
              <Button asChild variant="outline" size="sm">
                <Link to="/ifood/cancelamentos">Abrir Cancelamentos</Link>
              </Button>
            )}
            {canRoute(permissions, "/ifood/importacoes") && (
              <Button asChild variant="outline" size="sm">
                <Link to="/ifood/importacoes">Abrir Importações</Link>
              </Button>
            )}
          </div>
        </>
      )}
    </div>
  );
}
