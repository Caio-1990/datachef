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
import { IFOOD_CANCELLATIONS_DISCLAIMER } from "@/types/ifoodCancellations";
import { isApiHttpError } from "@/utils/apiHttpError";
import { AlertTriangle } from "lucide-react";

const PAGE_SIZE = 20;

function num(value: string | number | null | undefined): number {
  if (value == null) return 0;
  const n = typeof value === "number" ? value : Number(value);
  return Number.isFinite(n) ? n : 0;
}

function formatBrl(value: string | number | null | undefined): string {
  return num(value).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
}

function formatPct(value: string | number | null | undefined): string {
  if (value == null || value === "") return "—";
  return `${num(value).toLocaleString("pt-BR", { maximumFractionDigits: 1 })}%`;
}

function formatDateTime(value: string | null | undefined): string {
  if (!value) return "—";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return value;
  return d.toLocaleString("pt-BR");
}

function formatDate(value: string | null | undefined): string {
  if (!value) return "—";
  const d = new Date(value.length === 10 ? `${value}T12:00:00` : value);
  if (Number.isNaN(d.getTime())) return value;
  return d.toLocaleDateString("pt-BR");
}

function canViewCancellations(
  permissions: { allowed_permissions?: string[] | null } | null,
): boolean {
  const actions = permissions?.allowed_permissions;
  if (Array.isArray(actions) && actions.length > 0) {
    return actions.includes("ifood_portal:cancellations");
  }
  return true;
}

function typeLabel(t: string): string {
  if (t === "total") return "Total";
  if (t === "partial") return "Parcial";
  return "Desconhecido";
}

function contestableLabel(v: boolean | null): string {
  if (v === true) return "Contestável";
  if (v === false) return "Não contestável";
  return "Desconhecido";
}

function deadlineLabel(bucket: string | null | undefined): string {
  if (bucket === "due_soon") return "Prazo próximo";
  if (bucket === "expired") return "Vencido";
  if (bucket === "future") return "Futuro";
  if (bucket === "no_deadline") return "Sem prazo";
  return "—";
}

function defaultDateRange(): { from: string; to: string } {
  const now = new Date();
  const to = now.toISOString().slice(0, 10);
  const fromDate = new Date(now);
  fromDate.setDate(fromDate.getDate() - 29);
  return { from: fromDate.toISOString().slice(0, 10), to };
}

export default function IfoodCancellationsPage() {
  const { permissions } = useAuth();
  const api = useApiService();
  const allowedRoutes = permissions?.allowed_routes ?? [];
  const allowed = canViewCancellations(permissions);

  const defaults = defaultDateRange();
  const [orderedFrom, setOrderedFrom] = useState(defaults.from);
  const [orderedTo, setOrderedTo] = useState(defaults.to);
  const [storeId, setStoreId] = useState<string>("all");
  const [cancellationType, setCancellationType] = useState<string>("all");
  const [matchMethod, setMatchMethod] = useState<string>("all");
  const [contestableFilter, setContestableFilter] = useState<string>("all");
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [offset, setOffset] = useState(0);
  const [reasonMetric, setReasonMetric] = useState<"qty" | "value">("qty");

  const queryBase = useMemo(
    () => ({
      ordered_from: orderedFrom,
      ordered_to: orderedTo,
      store_id: storeId === "all" ? null : storeId,
      cancellation_type: cancellationType === "all" ? null : cancellationType,
      match_method: matchMethod === "all" ? null : matchMethod,
      is_contestable:
        contestableFilter === "all"
          ? null
          : contestableFilter === "true"
            ? true
            : false,
    }),
    [orderedFrom, orderedTo, storeId, cancellationType, matchMethod, contestableFilter],
  );

  const storesQuery = useQuery({
    queryKey: ["stores", "cancellations"],
    queryFn: () => api.fetchStores(null),
    enabled: allowed,
  });

  const summaryQuery = useQuery({
    queryKey: ["ifood-cancellations-summary", queryBase],
    queryFn: () => api.fetchIfoodPortalCancellationSummary(queryBase),
    enabled: allowed,
  });

  const trendQuery = useQuery({
    queryKey: ["ifood-cancellations-trend", queryBase],
    queryFn: () => api.fetchIfoodPortalCancellationTrend(queryBase),
    enabled: allowed,
  });

  const reasonsQuery = useQuery({
    queryKey: ["ifood-cancellations-reasons", queryBase],
    queryFn: () => api.fetchIfoodPortalCancellationReasons(queryBase),
    enabled: allowed,
  });

  const matchingQuery = useQuery({
    queryKey: ["ifood-cancellations-matching", queryBase],
    queryFn: () => api.fetchIfoodPortalCancellationMatching(queryBase),
    enabled: allowed,
  });

  const contestQuery = useQuery({
    queryKey: ["ifood-cancellations-contestability", queryBase],
    queryFn: () => api.fetchIfoodPortalCancellationContestability(queryBase),
    enabled: allowed,
  });

  const byStoreQuery = useQuery({
    queryKey: ["ifood-cancellations-by-store", queryBase],
    queryFn: () => api.fetchIfoodPortalCancellationByStore(queryBase),
    enabled: allowed,
  });

  const entriesQuery = useQuery({
    queryKey: ["ifood-cancellations-entries", queryBase, offset],
    queryFn: () =>
      api.fetchIfoodPortalCancellationEntries({
        ...queryBase,
        limit: PAGE_SIZE,
        offset,
      }),
    enabled: allowed,
  });

  const summary = summaryQuery.data;
  const hasData = summary?.has_data === true;
  const hasOrdersOnly = !hasData && (summary?.total_orders ?? 0) > 0;

  const trendChart = useMemo(
    () =>
      (trendQuery.data?.points ?? []).map((p) => ({
        periodo: p.period_label,
        ocorrencias: p.occurrences_count,
        valor: num(p.cancelled_value_total),
        taxa: p.cancellation_rate_percent == null ? null : num(p.cancellation_rate_percent),
      })),
    [trendQuery.data],
  );

  const reasonsChart = useMemo(
    () =>
      (reasonsQuery.data?.items ?? []).slice(0, 12).map((r) => ({
        name: r.reason.length > 40 ? `${r.reason.slice(0, 37)}…` : r.reason,
        quantidade: r.occurrences_count,
        valor: num(r.cancelled_value_total),
      })),
    [reasonsQuery.data],
  );

  const matchingChart = useMemo(
    () =>
      (matchingQuery.data?.groups ?? []).map((g) => ({
        name: g.label,
        quantidade: g.occurrences_count,
        valor: num(g.cancelled_value_total),
      })),
    [matchingQuery.data],
  );

  if (!allowed) {
    return (
      <div className="space-y-6">
        <IfoodModuleHeader
          title="Cancelamentos"
          description="Cancelamentos importados do Portal iFood."
        />
        <IfoodTabNav allowedRoutes={allowedRoutes} />
        <Alert variant="destructive">
          <AlertTitle>Sem permissão</AlertTitle>
          <AlertDescription>
            Você não tem acesso aos KPIs de cancelamentos do Portal.
          </AlertDescription>
        </Alert>
      </div>
    );
  }

  const errMsg =
    summaryQuery.isError && isApiHttpError(summaryQuery.error)
      ? summaryQuery.error.status === 403
        ? "Sem permissão para visualizar cancelamentos."
        : summaryQuery.error.message
      : summaryQuery.isError
        ? "Falha ao carregar o resumo de cancelamentos."
        : null;

  return (
    <div className="space-y-6">
      <IfoodModuleHeader
        title="Cancelamentos"
        description="Ocorrências de cancelamento importadas do Portal iFood (distinto da visão global)."
      />
      <IfoodModuleIntro />
      <IfoodTabNav allowedRoutes={allowedRoutes} />

      <Alert className="border-amber-200 bg-amber-50 text-amber-950">
        <AlertTriangle className="h-4 w-4 text-amber-700" aria-hidden />
        <AlertTitle>Valor cancelado ≠ perda líquida</AlertTitle>
        <AlertDescription>{IFOOD_CANCELLATIONS_DISCLAIMER}</AlertDescription>
      </Alert>

      <div className="grid gap-3 rounded-lg border border-slate-200 bg-white p-3 sm:grid-cols-2 lg:grid-cols-4">
        <div className="space-y-1">
          <Label htmlFor="ord-from">Pedido de</Label>
          <input
            id="ord-from"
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
          <Label htmlFor="ord-to">Pedido até</Label>
          <input
            id="ord-to"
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
          <Label htmlFor="store-filter-canc">Unidade</Label>
          <Select
            value={storeId}
            onValueChange={(v) => {
              setStoreId(v);
              setOffset(0);
            }}
          >
            <SelectTrigger id="store-filter-canc">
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
          <p className="text-xs text-slate-500">
            Dimensão: data/hora do pedido (ordered_at). Sem competência financeira.
          </p>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <Button
          type="button"
          size="sm"
          variant="outline"
          onClick={() => setShowAdvanced((v) => !v)}
        >
          {showAdvanced ? "Ocultar filtros avançados" : "Filtros avançados"}
        </Button>
      </div>

      {showAdvanced ? (
        <div className="grid gap-3 rounded-lg border border-dashed border-slate-200 bg-slate-50 p-3 sm:grid-cols-3">
          <div className="space-y-1">
            <Label>Tipo</Label>
            <Select
              value={cancellationType}
              onValueChange={(v) => {
                setCancellationType(v);
                setOffset(0);
              }}
            >
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">Todos</SelectItem>
                <SelectItem value="total">Total</SelectItem>
                <SelectItem value="partial">Parcial</SelectItem>
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1">
            <Label>Matching</Label>
            <Select
              value={matchMethod}
              onValueChange={(v) => {
                setMatchMethod(v);
                setOffset(0);
              }}
            >
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">Todos</SelectItem>
                <SelectItem value="exact">Exato</SelectItem>
                <SelectItem value="time_window">Janela temporal</SelectItem>
                <SelectItem value="unresolved">Não resolvido</SelectItem>
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1">
            <Label>Contestável</Label>
            <Select
              value={contestableFilter}
              onValueChange={(v) => {
                setContestableFilter(v);
                setOffset(0);
              }}
            >
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">Todos</SelectItem>
                <SelectItem value="true">Contestável</SelectItem>
                <SelectItem value="false">Não contestável</SelectItem>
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

      {!summaryQuery.isLoading && !summaryQuery.isError && !hasData && !hasOrdersOnly ? (
        <IfoodEmptyState
          title="Sem cancelamentos importados"
          message="Importe o relatório de cancelamentos do iFood para visualizar os indicadores e motivos."
        />
      ) : null}

      {!summaryQuery.isLoading && !summaryQuery.isError && hasOrdersOnly ? (
        <IfoodEmptyState
          title="Nenhum cancelamento no período"
          message="Nenhum cancelamento foi identificado no período selecionado."
        />
      ) : null}

      {hasData && summary ? (
        <>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <KpiCard
              title="Taxa de cancelamento"
              value={formatPct(summary.cancellation_rate_percent)}
              hint="Pedidos distintos vinculados / pedidos totais"
            />
            <KpiCard
              title="Pedidos afetados"
              value={String(summary.distinct_linked_affected_orders)}
              hint="Pedidos distintos com vínculo (exact/time_window)"
            />
            <KpiCard
              title="Valor cancelado"
              value={formatBrl(summary.cancelled_value_total)}
              hint="Soma de cancellation_value_with_delivery"
            />
            <KpiCard
              title="Ocorrências"
              value={String(summary.occurrences_count)}
              hint="Linhas de cancelamento (não pedidos)"
            />
            <KpiCard title="Cancelamentos totais" value={String(summary.total_cancellations)} />
            <KpiCard title="Cancelamentos parciais" value={String(summary.partial_cancellations)} />
            {summary.unknown_type_cancellations > 0 ? (
              <KpiCard
                title="Tipo desconhecido"
                value={String(summary.unknown_type_cancellations)}
                hint="Status textual não mapeado para total/parcial"
              />
            ) : null}
            <KpiCard
              title="Contestáveis"
              value={String(summary.contestable_count)}
              hint={
                summary.due_soon_count > 0 || summary.expired_count > 0
                  ? `${summary.due_soon_count} prazo próximo · ${summary.expired_count} vencido(s)`
                  : undefined
              }
            />
            <KpiCard
              title="Não resolvidos"
              value={String(summary.unresolved_count)}
              hint="Matching unresolved — qualidade do dado"
            />
          </div>

          <div className="grid gap-4 lg:grid-cols-2">
            <Card className="border-none shadow-sm">
              <CardHeader>
                <CardTitle className="text-base">Evolução diária</CardTitle>
                <CardDescription>Ocorrências e valor cancelado (sem série inventada)</CardDescription>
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
                      <YAxis yAxisId="right" orientation="right" width={70} tickFormatter={(v) => formatBrl(v)} />
                      <Tooltip />
                      <Legend />
                      <Line
                        yAxisId="left"
                        type="monotone"
                        dataKey="ocorrencias"
                        name="Ocorrências"
                        stroke="#ea580c"
                      />
                      <Line
                        yAxisId="right"
                        type="monotone"
                        dataKey="valor"
                        name="Valor"
                        stroke="#2563eb"
                      />
                    </LineChart>
                  </ResponsiveContainer>
                )}
              </CardContent>
            </Card>

            <Card className="border-none shadow-sm">
              <CardHeader className="flex flex-row items-center justify-between gap-2">
                <div>
                  <CardTitle className="text-base">Motivos</CardTitle>
                  <CardDescription>Texto normalizado — sem agrupamento por IA</CardDescription>
                </div>
                <Select
                  value={reasonMetric}
                  onValueChange={(v) => setReasonMetric(v as "qty" | "value")}
                >
                  <SelectTrigger className="w-36">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="qty">Quantidade</SelectItem>
                    <SelectItem value="value">Valor</SelectItem>
                  </SelectContent>
                </Select>
              </CardHeader>
              <CardContent className="h-72">
                {reasonsChart.length === 0 ? (
                  <p className="text-sm text-slate-500">Sem motivos no período.</p>
                ) : (
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={reasonsChart} layout="vertical" margin={{ left: 8 }}>
                      <CartesianGrid strokeDasharray="3 3" />
                      <XAxis type="number" tickFormatter={reasonMetric === "value" ? (v) => formatBrl(v) : undefined} />
                      <YAxis type="category" dataKey="name" width={140} tick={{ fontSize: 10 }} />
                      <Tooltip
                        formatter={(v: number) =>
                          reasonMetric === "value" ? formatBrl(v) : String(v)
                        }
                      />
                      <Bar
                        dataKey={reasonMetric === "value" ? "valor" : "quantidade"}
                        name={reasonMetric === "value" ? "Valor" : "Ocorrências"}
                        fill="#ea580c"
                        radius={4}
                      />
                    </BarChart>
                  </ResponsiveContainer>
                )}
              </CardContent>
            </Card>
          </div>

          <div className="grid gap-4 lg:grid-cols-2">
            <Card className="border-none shadow-sm">
              <CardHeader>
                <CardTitle className="text-base">Matching</CardTitle>
                <CardDescription>
                  Vinculado = Exato + Janela temporal · Não resolvido separado
                </CardDescription>
              </CardHeader>
              <CardContent className="h-64">
                {matchingChart.length === 0 ? (
                  <p className="text-sm text-slate-500">Sem dados de matching.</p>
                ) : (
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={matchingChart}>
                      <CartesianGrid strokeDasharray="3 3" />
                      <XAxis dataKey="name" />
                      <YAxis />
                      <Tooltip />
                      <Bar dataKey="quantidade" name="Ocorrências" fill="#0f766e" radius={4} />
                    </BarChart>
                  </ResponsiveContainer>
                )}
              </CardContent>
            </Card>

            <Card className="border-none shadow-sm">
              <CardHeader>
                <CardTitle className="text-base">Contestabilidade e prazos</CardTitle>
                <CardDescription>
                  Prazo próximo = até {contestQuery.data?.due_soon_days ?? 3} dias corridos. Vencido ≠
                  perda confirmada.
                </CardDescription>
              </CardHeader>
              <CardContent className="grid gap-2 sm:grid-cols-2">
                <StatLine label="Contestáveis" value={contestQuery.data?.contestable_count ?? 0} />
                <StatLine
                  label="Não contestáveis"
                  value={contestQuery.data?.non_contestable_count ?? 0}
                />
                <StatLine label="Desconhecidos" value={contestQuery.data?.unknown_count ?? 0} />
                <StatLine label="Prazo próximo" value={contestQuery.data?.due_soon_count ?? 0} />
                <StatLine label="Vencidos" value={contestQuery.data?.expired_count ?? 0} />
                <StatLine label="Futuros" value={contestQuery.data?.future_count ?? 0} />
              </CardContent>
            </Card>
          </div>

          <Card className="border-none shadow-sm">
            <CardHeader>
              <CardTitle className="text-base">Por unidade</CardTitle>
              <CardDescription>Inclui lojas inativas com histórico</CardDescription>
            </CardHeader>
            <CardContent className="overflow-x-auto">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Unidade</TableHead>
                    <TableHead>Taxa</TableHead>
                    <TableHead>Pedidos afetados</TableHead>
                    <TableHead>Ocorrências</TableHead>
                    <TableHead>Valor</TableHead>
                    <TableHead>Não resolvidos</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {(byStoreQuery.data?.items ?? []).map((row) => (
                    <TableRow key={row.store_id}>
                      <TableCell>
                        {row.store_name ?? row.store_id}
                        {row.store_is_active === false ? " (inativa)" : ""}
                      </TableCell>
                      <TableCell>{formatPct(row.cancellation_rate_percent)}</TableCell>
                      <TableCell>{row.distinct_linked_affected_orders}</TableCell>
                      <TableCell>{row.occurrences_count}</TableCell>
                      <TableCell>{formatBrl(row.cancelled_value_total)}</TableCell>
                      <TableCell>{row.unresolved_count}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </CardContent>
          </Card>

          <Card className="border-none shadow-sm">
            <CardHeader>
              <CardTitle className="text-base">Ocorrências</CardTitle>
              <CardDescription>
                {entriesQuery.data?.total ?? 0} registro(s) · paginação de {PAGE_SIZE}
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3 overflow-x-auto">
              {entriesQuery.isLoading ? (
                <p className="text-sm text-slate-500">Carregando listagem…</p>
              ) : null}
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Pedido em</TableHead>
                    <TableHead>Unidade</TableHead>
                    <TableHead>Short ID</TableHead>
                    <TableHead>Tipo</TableHead>
                    <TableHead>Motivo</TableHead>
                    <TableHead>Valor</TableHead>
                    <TableHead>Matching</TableHead>
                    <TableHead>Contestação</TableHead>
                    <TableHead>Prazo</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {(entriesQuery.data?.entries ?? []).map((row) => (
                    <TableRow key={row.id}>
                      <TableCell className="whitespace-nowrap">
                        {formatDateTime(row.ordered_at)}
                      </TableCell>
                      <TableCell>{row.store_name ?? "—"}</TableCell>
                      <TableCell>
                        <div className="font-mono text-xs">{row.ifood_order_short_id}</div>
                        {row.ifood_order_uuid ? (
                          <div className="max-w-[120px] truncate font-mono text-[10px] text-slate-500">
                            {row.ifood_order_uuid}
                          </div>
                        ) : null}
                      </TableCell>
                      <TableCell>
                        <Badge variant="outline">{typeLabel(row.cancellation_type)}</Badge>
                      </TableCell>
                      <TableCell className="max-w-[200px] truncate" title={row.cancellation_reason}>
                        {row.cancellation_reason}
                      </TableCell>
                      <TableCell>{formatBrl(row.cancelled_value)}</TableCell>
                      <TableCell>
                        <Badge variant="secondary">{row.match_method_label}</Badge>
                      </TableCell>
                      <TableCell>{contestableLabel(row.is_contestable)}</TableCell>
                      <TableCell>
                        <div>{deadlineLabel(row.contest_deadline_bucket)}</div>
                        <div className="text-xs text-slate-500">
                          {formatDate(row.contest_deadline)}
                        </div>
                      </TableCell>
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
                  {offset + 1}–{Math.min(offset + PAGE_SIZE, entriesQuery.data?.total ?? 0)} de{" "}
                  {entriesQuery.data?.total ?? 0}
                </span>
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  disabled={offset + PAGE_SIZE >= (entriesQuery.data?.total ?? 0)}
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

function StatLine({ label, value }: { label: string; value: number }) {
  return (
    <div className="flex items-center justify-between rounded-md border border-slate-100 bg-white px-3 py-2 text-sm">
      <span className="text-slate-600">{label}</span>
      <span className="font-medium tabular-nums">{value}</span>
    </div>
  );
}
