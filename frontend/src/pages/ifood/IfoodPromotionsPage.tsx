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
import { IFOOD_PROMOTIONS_DISCLAIMER } from "@/types/ifoodPromotions";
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

function formatInt(value: number | null | undefined): string {
  if (value == null) return "Sem dados";
  return value.toLocaleString("pt-BR");
}

function formatSeconds(value: string | number | null | undefined): string {
  if (value == null || value === "") return "Sem dados";
  const s = num(value);
  if (s < 60) return `${Math.round(s)}s`;
  return `${(s / 60).toLocaleString("pt-BR", { maximumFractionDigits: 1 })} min`;
}

function currentMonth(): string {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`;
}

function canViewPromotions(
  permissions: { allowed_permissions?: string[] | null } | null,
): boolean {
  const actions = permissions?.allowed_permissions;
  if (Array.isArray(actions) && actions.length > 0) {
    return actions.includes("ifood_portal:promotions");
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

export default function IfoodPromotionsPage() {
  const { permissions } = useAuth();
  const api = useApiService();
  const allowedRoutes = permissions?.allowed_routes ?? [];
  const allowed = canViewPromotions(permissions);
  const showImportCta = canImport(permissions);

  const [monthFrom, setMonthFrom] = useState(currentMonth);
  const [monthTo, setMonthTo] = useState(currentMonth);
  const [storeId, setStoreId] = useState("all");
  const [promoFilter, setPromoFilter] = useState("all");
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [offset, setOffset] = useState(0);

  const queryBase = useMemo(
    () => ({
      month_from: monthFrom,
      month_to: monthTo,
      store_id: storeId === "all" ? null : storeId,
      is_promoted:
        promoFilter === "true" ? true : promoFilter === "false" ? false : null,
    }),
    [monthFrom, monthTo, storeId, promoFilter],
  );

  const storesQuery = useQuery({
    queryKey: ["stores", "promotions"],
    queryFn: () => api.fetchStores(null),
    enabled: allowed,
  });

  const availabilityQuery = useQuery({
    queryKey: ["ifood-promotions-availability", queryBase],
    queryFn: () => api.fetchIfoodPortalPromotionsAvailability(queryBase),
    enabled: allowed,
  });

  const summaryQuery = useQuery({
    queryKey: ["ifood-promotions-summary", queryBase],
    queryFn: () => api.fetchIfoodPortalPromotionsSummary(queryBase),
    enabled: allowed,
  });

  const trendQuery = useQuery({
    queryKey: ["ifood-promotions-trend", queryBase],
    queryFn: () => api.fetchIfoodPortalPromotionsTrend(queryBase),
    enabled: allowed,
  });

  const byStoreQuery = useQuery({
    queryKey: ["ifood-promotions-by-store", queryBase],
    queryFn: () => api.fetchIfoodPortalPromotionsByStore(queryBase),
    enabled: allowed,
  });

  const hourQuery = useQuery({
    queryKey: ["ifood-promotions-hour", queryBase],
    queryFn: () => api.fetchIfoodPortalPromotionsByHour(queryBase),
    enabled: allowed,
  });

  const weekdayQuery = useQuery({
    queryKey: ["ifood-promotions-weekday", queryBase],
    queryFn: () => api.fetchIfoodPortalPromotionsByWeekday(queryBase),
    enabled: allowed,
  });

  const comparisonQuery = useQuery({
    queryKey: ["ifood-promotions-comparison", queryBase],
    queryFn: () => api.fetchIfoodPortalPromotionsComparison(queryBase),
    enabled: allowed,
  });

  const financialQuery = useQuery({
    queryKey: ["ifood-promotions-financial", queryBase],
    queryFn: () => api.fetchIfoodPortalPromotionsFinancialComposition(queryBase),
    enabled: allowed,
  });

  const ordersQuery = useQuery({
    queryKey: ["ifood-promotions-orders", queryBase, offset],
    queryFn: () =>
      api.fetchIfoodPortalPromotionsOrders({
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
  const orders = summary?.orders;
  const financial = summary?.financial;

  const volumeTrend = useMemo(
    () =>
      (trendQuery.data?.points ?? []).map((p) => ({
        periodo: p.label,
        promocionados: p.promoted_orders,
        totais: p.total_orders,
        pct: p.promoted_share_percent == null ? null : num(p.promoted_share_percent),
      })),
    [trendQuery.data],
  );

  const valueTrend = useMemo(
    () =>
      (trendQuery.data?.points ?? []).map((p) => ({
        periodo: p.label,
        loja: p.store_promotion_value_total == null ? null : num(p.store_promotion_value_total),
        ifood: p.ifood_promotion_value_total == null ? null : num(p.ifood_promotion_value_total),
        finLoja:
          p.financial_store_promotion_net == null
            ? null
            : num(p.financial_store_promotion_net),
        finIfood:
          p.financial_ifood_subsidy_net == null ? null : num(p.financial_ifood_subsidy_net),
      })),
    [trendQuery.data],
  );

  const ticketTrend = useMemo(
    () =>
      (trendQuery.data?.points ?? []).map((p) => ({
        periodo: p.label,
        com: p.ticket_medio_promoted == null ? null : num(p.ticket_medio_promoted),
        sem: p.ticket_medio_non_promoted == null ? null : num(p.ticket_medio_non_promoted),
      })),
    [trendQuery.data],
  );

  const hourChart = useMemo(
    () =>
      (hourQuery.data?.items ?? [])
        .filter((i) => i.orders_count > 0)
        .map((i) => ({
          hora: `${String(i.hour).padStart(2, "0")}h`,
          totais: i.orders_count,
          promocionados: i.promoted_orders,
        })),
    [hourQuery.data],
  );

  const weekdayChart = useMemo(
    () =>
      (weekdayQuery.data?.items ?? []).map((i) => ({
        dia: i.label,
        totais: i.orders_count,
        promocionados: i.promoted_orders,
      })),
    [weekdayQuery.data],
  );

  const comparisonChart = useMemo(() => {
    const withP = comparisonQuery.data?.with_promotion;
    const without = comparisonQuery.data?.without_promotion;
    if (!withP || !without) return [];
    return [
      {
        metrica: "Pedidos",
        com: withP.orders_count,
        sem: without.orders_count,
      },
      {
        metrica: "Ticket",
        com: withP.ticket_medio == null ? 0 : num(withP.ticket_medio),
        sem: without.ticket_medio == null ? 0 : num(without.ticket_medio),
      },
      {
        metrica: "Cancel. %",
        com:
          withP.cancellation_rate_percent == null
            ? 0
            : num(withP.cancellation_rate_percent),
        sem:
          without.cancellation_rate_percent == null
            ? 0
            : num(without.cancellation_rate_percent),
      },
    ];
  }, [comparisonQuery.data]);

  const coverageFields = (availability?.fields ?? []).filter((f) =>
    [
      "promotional_indicator",
      "store_promotion_value",
      "ifood_promotion_value",
      "promotion_type",
      "campaign",
      "coupon",
      "mechanism",
    ].includes(f.field),
  );

  const forbidden = !allowed;
  const loading =
    summaryQuery.isLoading || availabilityQuery.isLoading || storesQuery.isLoading;
  const error =
    summaryQuery.error ||
    availabilityQuery.error ||
    byStoreQuery.error ||
    ordersQuery.error;

  return (
    <div className="space-y-6">
      <IfoodModuleHeader
        title="Promoções"
        description="Indicadores promocionais observados nos pedidos e impactos classificados na conciliação financeira."
      />
      <IfoodModuleIntro />
      <IfoodTabNav allowedRoutes={allowedRoutes} />

      {forbidden ? (
        <Alert variant="destructive">
          <AlertTriangle className="h-4 w-4" />
          <AlertTitle>Sem permissão</AlertTitle>
          <AlertDescription>
            Seu perfil não possui a permissão <code>ifood_portal:promotions</code>.
          </AlertDescription>
        </Alert>
      ) : (
        <>
          <Alert>
            <AlertTriangle className="h-4 w-4" />
            <AlertTitle>Comparação descritiva</AlertTitle>
            <AlertDescription>{IFOOD_PROMOTIONS_DISCLAIMER}</AlertDescription>
          </Alert>

          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="text-base">Filtros</CardTitle>
              <CardDescription>
                Pedidos usam <code>ordered_at</code>; lançamentos financeiros usam{" "}
                <code>competence</code> do mês. Não há comparação diária entre os
                domínios.
              </CardDescription>
            </CardHeader>
            <CardContent className="flex flex-wrap items-end gap-4">
              <div className="space-y-1">
                <Label htmlFor="promo-month-from">Mês inicial</Label>
                <input
                  id="promo-month-from"
                  type="month"
                  className="flex h-10 rounded-md border border-input bg-background px-3 py-2 text-sm"
                  value={monthFrom}
                  onChange={(e) => {
                    setMonthFrom(e.target.value);
                    setOffset(0);
                  }}
                />
              </div>
              <div className="space-y-1">
                <Label htmlFor="promo-month-to">Mês final</Label>
                <input
                  id="promo-month-to"
                  type="month"
                  className="flex h-10 rounded-md border border-input bg-background px-3 py-2 text-sm"
                  value={monthTo}
                  onChange={(e) => {
                    setMonthTo(e.target.value);
                    setOffset(0);
                  }}
                />
              </div>
              <div className="space-y-1 min-w-[180px]">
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
                    <SelectItem value="all">Todas as lojas</SelectItem>
                    {(storesQuery.data?.items ?? []).map((s) => (
                      <SelectItem key={s.id} value={s.id}>
                        {s.name}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
              <Button
                type="button"
                variant="outline"
                onClick={() => setShowAdvanced((v) => !v)}
              >
                {showAdvanced ? "Ocultar avançados" : "Filtros avançados"}
              </Button>
              {showAdvanced ? (
                <div className="space-y-1 min-w-[180px]">
                  <Label>Promocionado</Label>
                  <Select
                    value={promoFilter}
                    onValueChange={(v) => {
                      setPromoFilter(v);
                      setOffset(0);
                    }}
                  >
                    <SelectTrigger>
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="all">Todos</SelectItem>
                      <SelectItem value="true">Com promoção</SelectItem>
                      <SelectItem value="false">Sem promoção (conhecido)</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
              ) : null}
            </CardContent>
          </Card>

          {loading ? (
            <p className="text-sm text-muted-foreground">Carregando indicadores…</p>
          ) : null}

          {error ? (
            <Alert variant="destructive">
              <AlertTriangle className="h-4 w-4" />
              <AlertTitle>Erro ao carregar</AlertTitle>
              <AlertDescription>
                {isApiHttpError(error) && error.status === 403
                  ? "Acesso negado (403)."
                  : "Não foi possível carregar os indicadores de promoções."}
              </AlertDescription>
            </Alert>
          ) : null}

          {!loading && !error && !hasData && !hasOrdersOnly ? (
            <div className="space-y-3">
              <IfoodEmptyState />
              <p className="text-sm text-muted-foreground">
                Importe o relatório de pedidos do iFood para visualizar os indicadores
                promocionais.
                {showImportCta ? (
                  <>
                    {" "}
                    <Link className="underline" to="/ifood/importacoes">
                      Ir para Importações
                    </Link>
                  </>
                ) : null}
              </p>
            </div>
          ) : null}

          {!loading && !error && hasOrdersOnly ? (
            <Alert>
              <AlertTitle>Sem campos promocionais suficientes</AlertTitle>
              <AlertDescription>
                Os pedidos importados não possuem informações promocionais suficientes
                para o período selecionado.
                {!financial?.available
                  ? " Importe a conciliação financeira para visualizar lançamentos relacionados a promoções."
                  : null}
              </AlertDescription>
            </Alert>
          ) : null}

          {hasData && orders ? (
            <>
              <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
                <Card>
                  <CardHeader className="pb-2">
                    <CardDescription>Pedidos (origem)</CardDescription>
                    <CardTitle className="text-2xl">
                      {formatInt(orders.promoted_orders)}
                    </CardTitle>
                  </CardHeader>
                  <CardContent className="text-xs text-muted-foreground">
                    Pedidos promocionados
                  </CardContent>
                </Card>
                <Card>
                  <CardHeader className="pb-2">
                    <CardDescription>Pedidos (origem)</CardDescription>
                    <CardTitle className="text-2xl">
                      {formatPct(orders.promoted_share_percent)}
                    </CardTitle>
                  </CardHeader>
                  <CardContent className="text-xs text-muted-foreground">
                    % sobre conhecidos ({formatInt(orders.promo_known_orders)})
                  </CardContent>
                </Card>
                <Card>
                  <CardHeader className="pb-2">
                    <CardDescription>Pedidos (origem)</CardDescription>
                    <CardTitle className="text-2xl">
                      {formatBrl(orders.store_promotion_value_total)}
                    </CardTitle>
                  </CardHeader>
                  <CardContent className="text-xs text-muted-foreground">
                    Promoção atribuída à loja nos pedidos
                  </CardContent>
                </Card>
                <Card>
                  <CardHeader className="pb-2">
                    <CardDescription>Pedidos (origem)</CardDescription>
                    <CardTitle className="text-2xl">
                      {formatBrl(orders.ifood_promotion_value_total)}
                    </CardTitle>
                  </CardHeader>
                  <CardContent className="text-xs text-muted-foreground">
                    Promoção atribuída ao iFood nos pedidos
                  </CardContent>
                </Card>
                <Card>
                  <CardHeader className="pb-2">
                    <CardDescription>Pedidos (origem)</CardDescription>
                    <CardTitle className="text-2xl">
                      {formatBrl(orders.ticket_medio_promoted)}
                    </CardTitle>
                  </CardHeader>
                  <CardContent className="text-xs text-muted-foreground">
                    Ticket com promoção
                  </CardContent>
                </Card>
                <Card>
                  <CardHeader className="pb-2">
                    <CardDescription>Pedidos (origem)</CardDescription>
                    <CardTitle className="text-2xl">
                      {formatBrl(orders.ticket_medio_non_promoted)}
                    </CardTitle>
                  </CardHeader>
                  <CardContent className="text-xs text-muted-foreground">
                    Ticket sem promoção
                  </CardContent>
                </Card>
                <Card>
                  <CardHeader className="pb-2">
                    <CardDescription>Financeiro (conciliação)</CardDescription>
                    <CardTitle className="text-2xl">
                      {formatBrl(financial?.store_promotion_net)}
                    </CardTitle>
                  </CardHeader>
                  <CardContent className="text-xs text-muted-foreground">
                    Lançamentos store_promotion
                  </CardContent>
                </Card>
                <Card>
                  <CardHeader className="pb-2">
                    <CardDescription>Financeiro (conciliação)</CardDescription>
                    <CardTitle className="text-2xl">
                      {formatBrl(financial?.ifood_subsidy_net)}
                    </CardTitle>
                  </CardHeader>
                  <CardContent className="text-xs text-muted-foreground">
                    Subsídios ifood_subsidy
                  </CardContent>
                </Card>
              </div>

              {orders.ticket_delta_absolute != null ? (
                <p className="text-sm text-muted-foreground">
                  Diferença descritiva de ticket: {formatBrl(orders.ticket_delta_absolute)}{" "}
                  ({formatPct(orders.ticket_delta_percent)}). Não representa impacto
                  causal.
                </p>
              ) : null}

              <div className="grid gap-4 lg:grid-cols-2">
                <Card>
                  <CardHeader>
                    <CardTitle className="text-base">Evolução do volume promocionado</CardTitle>
                  </CardHeader>
                  <CardContent className="h-64">
                    <ResponsiveContainer width="100%" height="100%">
                      <LineChart data={volumeTrend}>
                        <CartesianGrid strokeDasharray="3 3" />
                        <XAxis dataKey="periodo" />
                        <YAxis />
                        <Tooltip />
                        <Legend />
                        <Line type="monotone" dataKey="promocionados" name="Promocionados" stroke="#ea580c" />
                        <Line type="monotone" dataKey="totais" name="Totais" stroke="#64748b" />
                      </LineChart>
                    </ResponsiveContainer>
                  </CardContent>
                </Card>
                <Card>
                  <CardHeader>
                    <CardTitle className="text-base">Valores promocionais (pedidos) vs financeiro</CardTitle>
                    <CardDescription>Séries separadas por origem — não somar.</CardDescription>
                  </CardHeader>
                  <CardContent className="h-64">
                    <ResponsiveContainer width="100%" height="100%">
                      <LineChart data={valueTrend}>
                        <CartesianGrid strokeDasharray="3 3" />
                        <XAxis dataKey="periodo" />
                        <YAxis />
                        <Tooltip />
                        <Legend />
                        <Line type="monotone" dataKey="loja" name="Pedido loja" stroke="#ea580c" />
                        <Line type="monotone" dataKey="ifood" name="Pedido iFood" stroke="#0284c7" />
                        <Line type="monotone" dataKey="finLoja" name="Fin. loja" stroke="#9a3412" strokeDasharray="4 4" />
                        <Line type="monotone" dataKey="finIfood" name="Fin. iFood" stroke="#0369a1" strokeDasharray="4 4" />
                      </LineChart>
                    </ResponsiveContainer>
                  </CardContent>
                </Card>
                <Card>
                  <CardHeader>
                    <CardTitle className="text-base">Ticket com e sem promoção</CardTitle>
                    <CardDescription>Comparação descritiva.</CardDescription>
                  </CardHeader>
                  <CardContent className="h-64">
                    <ResponsiveContainer width="100%" height="100%">
                      <LineChart data={ticketTrend}>
                        <CartesianGrid strokeDasharray="3 3" />
                        <XAxis dataKey="periodo" />
                        <YAxis />
                        <Tooltip />
                        <Legend />
                        <Line type="monotone" dataKey="com" name="Com promoção" stroke="#ea580c" />
                        <Line type="monotone" dataKey="sem" name="Sem promoção" stroke="#64748b" />
                      </LineChart>
                    </ResponsiveContainer>
                  </CardContent>
                </Card>
                <Card>
                  <CardHeader>
                    <CardTitle className="text-base">Comparação com / sem promoção</CardTitle>
                    <CardDescription>
                      causal_inference = false — não interpreta como efeito da promoção.
                    </CardDescription>
                  </CardHeader>
                  <CardContent className="h-64">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={comparisonChart}>
                        <CartesianGrid strokeDasharray="3 3" />
                        <XAxis dataKey="metrica" />
                        <YAxis />
                        <Tooltip />
                        <Legend />
                        <Bar dataKey="com" name="Com promoção" fill="#ea580c" />
                        <Bar dataKey="sem" name="Sem promoção" fill="#94a3b8" />
                      </BarChart>
                    </ResponsiveContainer>
                  </CardContent>
                </Card>
              </div>

              <Card>
                <CardHeader>
                  <CardTitle className="text-base">Por store</CardTitle>
                </CardHeader>
                <CardContent className="overflow-x-auto">
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>Store</TableHead>
                        <TableHead>Pedidos</TableHead>
                        <TableHead>Promocionados</TableHead>
                        <TableHead>%</TableHead>
                        <TableHead>Promo loja</TableHead>
                        <TableHead>Promo iFood</TableHead>
                        <TableHead>Ticket c/</TableHead>
                        <TableHead>Ticket s/</TableHead>
                        <TableHead>Fin. loja</TableHead>
                        <TableHead>Fin. iFood</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {(byStoreQuery.data?.items ?? []).map((row) => (
                        <TableRow key={row.store_id}>
                          <TableCell>
                            {row.store_name ?? row.store_id}
                            {row.store_is_active === false ? (
                              <Badge variant="secondary" className="ml-2">
                                Inativa
                              </Badge>
                            ) : null}
                          </TableCell>
                          <TableCell>{formatInt(row.orders_count)}</TableCell>
                          <TableCell>{formatInt(row.promoted_orders)}</TableCell>
                          <TableCell>{formatPct(row.promoted_share_percent)}</TableCell>
                          <TableCell>{formatBrl(row.store_promotion_value_total)}</TableCell>
                          <TableCell>{formatBrl(row.ifood_promotion_value_total)}</TableCell>
                          <TableCell>{formatBrl(row.ticket_medio_promoted)}</TableCell>
                          <TableCell>{formatBrl(row.ticket_medio_non_promoted)}</TableCell>
                          <TableCell>{formatBrl(row.financial_store_promotion_net)}</TableCell>
                          <TableCell>{formatBrl(row.financial_ifood_subsidy_net)}</TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </CardContent>
              </Card>

              <div className="grid gap-4 lg:grid-cols-2">
                <Card>
                  <CardHeader>
                    <CardTitle className="text-base">Distribuição por hora</CardTitle>
                    <CardDescription>Descritiva — sem inferir melhor horário por causa da promoção.</CardDescription>
                  </CardHeader>
                  <CardContent className="h-64">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={hourChart}>
                        <CartesianGrid strokeDasharray="3 3" />
                        <XAxis dataKey="hora" />
                        <YAxis />
                        <Tooltip />
                        <Legend />
                        <Bar dataKey="totais" name="Totais" fill="#94a3b8" />
                        <Bar dataKey="promocionados" name="Promocionados" fill="#ea580c" />
                      </BarChart>
                    </ResponsiveContainer>
                  </CardContent>
                </Card>
                <Card>
                  <CardHeader>
                    <CardTitle className="text-base">Distribuição por dia da semana</CardTitle>
                  </CardHeader>
                  <CardContent className="h-64">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={weekdayChart}>
                        <CartesianGrid strokeDasharray="3 3" />
                        <XAxis dataKey="dia" />
                        <YAxis />
                        <Tooltip />
                        <Legend />
                        <Bar dataKey="totais" name="Totais" fill="#94a3b8" />
                        <Bar dataKey="promocionados" name="Promocionados" fill="#ea580c" />
                      </BarChart>
                    </ResponsiveContainer>
                  </CardContent>
                </Card>
              </div>

              {comparisonQuery.data?.has_data ? (
                <Card>
                  <CardHeader>
                    <CardTitle className="text-base">Detalhe da comparação descritiva</CardTitle>
                    <CardDescription>
                      {comparisonQuery.data.notes ?? "Não representa impacto causal."}
                    </CardDescription>
                  </CardHeader>
                  <CardContent className="grid gap-4 sm:grid-cols-2">
                    {(
                      [
                        ["Com promoção", comparisonQuery.data.with_promotion],
                        ["Sem promoção", comparisonQuery.data.without_promotion],
                      ] as const
                    ).map(([label, g]) => (
                      <div key={label} className="space-y-1 text-sm">
                        <p className="font-medium">{label}</p>
                        <p>Pedidos: {formatInt(g.orders_count)}</p>
                        <p>Participação: {formatPct(g.share_percent)}</p>
                        <p>Total pago: {formatBrl(g.customer_paid_total)}</p>
                        <p>Itens: {formatBrl(g.items_value_total)}</p>
                        <p>Ticket: {formatBrl(g.ticket_medio)}</p>
                        <p>Cancelamentos: {formatInt(g.cancelled_orders)} ({formatPct(g.cancellation_rate_percent)})</p>
                        <p>Preparo médio: {formatSeconds(g.avg_prep_time_seconds)}</p>
                        <p>Atraso: {formatInt(g.delayed_orders)} ({formatPct(g.delay_rate_percent)})</p>
                      </div>
                    ))}
                  </CardContent>
                </Card>
              ) : null}

              <Card>
                <CardHeader>
                  <CardTitle className="text-base">Impactos registrados na conciliação</CardTitle>
                  <CardDescription>
                    Não é ROI. Detalhe dos lançamentos em{" "}
                    <Link className="underline" to="/ifood/financeiro">
                      Financeiro
                    </Link>
                    .
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  {!financialQuery.data?.has_data ? (
                    <p className="text-sm text-muted-foreground">
                      Importe a conciliação financeira para visualizar os lançamentos
                      financeiros relacionados a promoções.
                    </p>
                  ) : (
                    <Table>
                      <TableHeader>
                        <TableRow>
                          <TableHead>Categoria</TableHead>
                          <TableHead>Líquido</TableHead>
                          <TableHead>Absoluto</TableHead>
                          <TableHead>Qtd.</TableHead>
                          <TableHead>Stores</TableHead>
                        </TableRow>
                      </TableHeader>
                      <TableBody>
                        {(financialQuery.data?.items ?? []).map((i) => (
                          <TableRow key={i.category}>
                            <TableCell>{i.category_label}</TableCell>
                            <TableCell>{formatBrl(i.net_amount)}</TableCell>
                            <TableCell>{formatBrl(i.abs_amount)}</TableCell>
                            <TableCell>{formatInt(i.entries_count)}</TableCell>
                            <TableCell>{formatInt(i.stores_count)}</TableCell>
                          </TableRow>
                        ))}
                      </TableBody>
                    </Table>
                  )}
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle className="text-base">Cobertura dos dados promocionais</CardTitle>
                  <CardDescription>Sem score geral artificial.</CardDescription>
                </CardHeader>
                <CardContent className="flex flex-wrap gap-2">
                  {coverageFields.map((f) => (
                    <Badge key={f.field} variant={f.available ? "default" : "secondary"}>
                      {f.field}:{" "}
                      {f.available
                        ? `${formatInt(f.filled_count)}/${formatInt(f.total_count)}`
                        : "indisponível"}
                    </Badge>
                  ))}
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle className="text-base">Pedidos</CardTitle>
                  <CardDescription>Sem PII. Tipo/campanha/cupom não persistidos.</CardDescription>
                </CardHeader>
                <CardContent className="space-y-3 overflow-x-auto">
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>Data</TableHead>
                        <TableHead>Store</TableHead>
                        <TableHead>Pedido</TableHead>
                        <TableHead>Status</TableHead>
                        <TableHead>Total pago</TableHead>
                        <TableHead>Itens</TableHead>
                        <TableHead>Promo loja</TableHead>
                        <TableHead>Promo iFood</TableHead>
                        <TableHead>Pagamento</TableHead>
                        <TableHead>Entrega</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {(ordersQuery.data?.items ?? []).map((row) => (
                        <TableRow key={row.id}>
                          <TableCell>
                            {new Date(row.ordered_at).toLocaleString("pt-BR")}
                          </TableCell>
                          <TableCell>{row.store_name ?? row.store_id}</TableCell>
                          <TableCell>
                            {row.ifood_order_short_id}
                            {row.is_promoted ? (
                              <Badge className="ml-2" variant="outline">
                                Promo
                              </Badge>
                            ) : null}
                          </TableCell>
                          <TableCell>{row.status}</TableCell>
                          <TableCell>{formatBrl(row.customer_paid_total)}</TableCell>
                          <TableCell>{formatBrl(row.items_value)}</TableCell>
                          <TableCell>{formatBrl(row.store_promotion_value)}</TableCell>
                          <TableCell>{formatBrl(row.ifood_promotion_value)}</TableCell>
                          <TableCell>{row.payment_method ?? "—"}</TableCell>
                          <TableCell>{row.delivery_type ?? "—"}</TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                  <div className="flex items-center justify-between">
                    <p className="text-sm text-muted-foreground">
                      {formatInt(ordersQuery.data?.total ?? 0)} pedidos
                    </p>
                    <div className="flex gap-2">
                      <Button
                        type="button"
                        variant="outline"
                        disabled={offset <= 0}
                        onClick={() => setOffset((o) => Math.max(0, o - PAGE_SIZE))}
                      >
                        Anterior
                      </Button>
                      <Button
                        type="button"
                        variant="outline"
                        disabled={
                          offset + PAGE_SIZE >= (ordersQuery.data?.total ?? 0)
                        }
                        onClick={() => setOffset((o) => o + PAGE_SIZE)}
                      >
                        Próxima
                      </Button>
                    </div>
                  </div>
                </CardContent>
              </Card>
            </>
          ) : null}
        </>
      )}
    </div>
  );
}
