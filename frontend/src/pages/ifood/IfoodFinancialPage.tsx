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
  COST_CHART_CATEGORIES,
  IFOOD_FINANCIAL_DISCLAIMER,
} from "@/types/ifoodFinancial";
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

function formatCompetence(value: string | null | undefined): string {
  if (!value) return "—";
  const d = value.slice(0, 7);
  const [y, m] = d.split("-");
  return y && m ? `${m}/${y}` : value;
}

function canViewFinancial(permissions: { allowed_permissions?: string[] | null } | null): boolean {
  const actions = permissions?.allowed_permissions;
  if (Array.isArray(actions) && actions.length > 0) {
    return actions.includes("ifood_portal:financial") || actions.includes("ifood_portal:read");
  }
  return true; // rota já protegida; backend é autoridade
}

export default function IfoodFinancialPage() {
  const { permissions } = useAuth();
  const api = useApiService();
  const allowedRoutes = permissions?.allowed_routes ?? [];
  const allowed = canViewFinancial(permissions);

  const now = new Date();
  const defaultMonth = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`;
  const [competenceFrom, setCompetenceFrom] = useState(defaultMonth);
  const [competenceTo, setCompetenceTo] = useState(defaultMonth);
  const [storeId, setStoreId] = useState<string>("all");
  const [categoryFilter, setCategoryFilter] = useState<string>("all");
  const [offset, setOffset] = useState(0);

  const queryBase = useMemo(
    () => ({
      competence_from: competenceFrom,
      competence_to: competenceTo,
      store_id: storeId === "all" ? null : storeId,
    }),
    [competenceFrom, competenceTo, storeId],
  );

  const storesQuery = useQuery({
    queryKey: ["stores", "financial"],
    queryFn: () => api.fetchStores(null),
    enabled: allowed,
  });

  const summaryQuery = useQuery({
    queryKey: ["ifood-financial-summary", queryBase],
    queryFn: () => api.fetchIfoodPortalFinancialSummary(queryBase),
    enabled: allowed,
  });

  const compositionQuery = useQuery({
    queryKey: ["ifood-financial-composition", queryBase],
    queryFn: () => api.fetchIfoodPortalFinancialComposition(queryBase),
    enabled: allowed,
  });

  const trendQuery = useQuery({
    queryKey: ["ifood-financial-trend", queryBase],
    queryFn: () => api.fetchIfoodPortalFinancialTrend({ ...queryBase, group_by: "competence" }),
    enabled: allowed,
  });

  const unclassifiedQuery = useQuery({
    queryKey: ["ifood-financial-unclassified", queryBase],
    queryFn: () => api.fetchIfoodPortalFinancialUnclassified(queryBase),
    enabled: allowed,
  });

  const entriesQuery = useQuery({
    queryKey: ["ifood-financial-entries", queryBase, categoryFilter, offset],
    queryFn: () =>
      api.fetchIfoodPortalFinancialEntries({
        ...queryBase,
        category: categoryFilter === "all" ? null : categoryFilter,
        limit: PAGE_SIZE,
        offset,
      }),
    enabled: allowed,
  });

  const summary = summaryQuery.data;
  const hasData = summary?.has_data === true;

  const compositionChart = useMemo(
    () =>
      (compositionQuery.data?.items ?? []).map((item) => ({
        name: item.category_label,
        valorAbs: Math.abs(num(item.abs_amount)),
        liquido: num(item.net_amount),
      })),
    [compositionQuery.data],
  );

  const costBars = useMemo(() => {
    const byCat = new Map(
      (compositionQuery.data?.items ?? []).map((i) => [i.category, i]),
    );
    return COST_CHART_CATEGORIES.map((cat) => {
      const item = byCat.get(cat);
      return {
        name: item?.category_label ?? cat,
        custo: item ? Math.abs(num(item.abs_amount)) : 0,
      };
    }).filter((r) => r.custo > 0);
  }, [compositionQuery.data]);

  const trendChart = useMemo(
    () =>
      (trendQuery.data?.points ?? []).map((p) => ({
        periodo: formatCompetence(p.competence),
        entradas: num(p.financial_inflows),
        custos: num(p.channel_costs_abs),
        liquido: num(p.net_result),
      })),
    [trendQuery.data],
  );

  if (!allowed) {
    return (
      <div className="space-y-6">
        <IfoodModuleHeader title="Financeiro" description="Composição financeira do Portal iFood." />
        <IfoodTabNav allowedRoutes={allowedRoutes} />
        <Alert variant="destructive">
          <AlertTitle>Sem permissão</AlertTitle>
          <AlertDescription>Você não tem acesso aos KPIs financeiros do Portal.</AlertDescription>
        </Alert>
      </div>
    );
  }

  const errMsg =
    summaryQuery.isError && isApiHttpError(summaryQuery.error)
      ? summaryQuery.error.status === 403
        ? "Sem permissão para visualizar dados financeiros."
        : summaryQuery.error.message
      : summaryQuery.isError
        ? "Falha ao carregar o resumo financeiro."
        : null;

  return (
    <div className="space-y-6">
      <IfoodModuleHeader
        title="Financeiro"
        description="Composição financeira dos lançamentos importados do Portal iFood."
      />
      <IfoodModuleIntro />
      <IfoodTabNav allowedRoutes={allowedRoutes} />

      <Alert className="border-amber-200 bg-amber-50 text-amber-950">
        <AlertTriangle className="h-4 w-4 text-amber-700" aria-hidden />
        <AlertTitle>Conciliação bancária</AlertTitle>
        <AlertDescription>{IFOOD_FINANCIAL_DISCLAIMER}</AlertDescription>
      </Alert>

      <div className="grid gap-3 rounded-lg border border-slate-200 bg-white p-3 sm:grid-cols-2 lg:grid-cols-4">
        <div className="space-y-1">
          <Label htmlFor="comp-from">Competência de</Label>
          <input
            id="comp-from"
            type="month"
            value={competenceFrom}
            onChange={(e) => {
              setCompetenceFrom(e.target.value);
              setOffset(0);
            }}
            className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
          />
        </div>
        <div className="space-y-1">
          <Label htmlFor="comp-to">Competência até</Label>
          <input
            id="comp-to"
            type="month"
            value={competenceTo}
            onChange={(e) => {
              setCompetenceTo(e.target.value);
              setOffset(0);
            }}
            className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
          />
        </div>
        <div className="space-y-1 sm:col-span-2">
          <Label htmlFor="store-filter">Unidade</Label>
          <Select
            value={storeId}
            onValueChange={(v) => {
              setStoreId(v);
              setOffset(0);
            }}
          >
            <SelectTrigger id="store-filter">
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
            Período por competência mensal (1º dia do mês). Sem série diária inventada.
          </p>
        </div>
      </div>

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
          title="Sem lançamentos financeiros no período"
          message="Importe o relatório de conciliação do iFood para visualizar a composição financeira. Esta tela não exibe dados simulados."
        />
      ) : null}

      {hasData && summary ? (
        <>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <KpiCard title="Entradas financeiras" value={formatBrl(summary.financial_inflows)} />
            <KpiCard
              title="Resultado líquido dos lançamentos"
              value={formatBrl(summary.net_result)}
              hint="Soma de amount com sinal original"
            />
            <KpiCard
              title="Custo total do canal"
              value={formatBrl(summary.channel_costs_abs)}
              hint="Soma absoluta das categorias de custo"
            />
            <KpiCard
              title="Custo percentual do canal"
              value={formatPct(summary.channel_cost_percent)}
              hint="Custos abs / entradas positivas"
            />
            <KpiCard title="Promoções pagas pela loja" value={formatBrl(summary.store_promotions)} />
            <KpiCard title="Subsídios do iFood" value={formatBrl(summary.ifood_subsidies)} />
            <KpiCard title="Anúncios" value={formatBrl(summary.advertising)} />
            <KpiCard title="Ressarcimentos" value={formatBrl(summary.reimbursements)} />
          </div>

          {(unclassifiedQuery.data?.total_entries ?? 0) > 0 ? (
            <Card className="border-amber-200 shadow-sm">
              <CardHeader className="pb-2">
                <CardTitle className="text-base">Lançamentos ainda não classificados</CardTitle>
                <CardDescription>
                  {unclassifiedQuery.data?.total_entries} lançamento(s) ·{" "}
                  {formatBrl(unclassifiedQuery.data?.net_amount)} líquido. Sem classificação automática
                  por IA.
                </CardDescription>
              </CardHeader>
              <CardContent>
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  onClick={() => {
                    setCategoryFilter("unclassified");
                    setOffset(0);
                  }}
                >
                  Ver na tabela
                </Button>
              </CardContent>
            </Card>
          ) : null}

          <div className="grid gap-4 lg:grid-cols-2">
            <Card className="border-none shadow-sm">
              <CardHeader>
                <CardTitle className="text-base">Composição financeira</CardTitle>
                <CardDescription>Valor absoluto por categoria</CardDescription>
              </CardHeader>
              <CardContent className="h-72">
                {compositionChart.length === 0 ? (
                  <p className="text-sm text-slate-500">Sem composição no período.</p>
                ) : (
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={compositionChart} layout="vertical" margin={{ left: 24 }}>
                      <CartesianGrid strokeDasharray="3 3" />
                      <XAxis type="number" tickFormatter={(v) => formatBrl(v)} />
                      <YAxis type="category" dataKey="name" width={120} tick={{ fontSize: 11 }} />
                      <Tooltip formatter={(v: number) => formatBrl(v)} />
                      <Bar dataKey="valorAbs" name="Valor absoluto" fill="#ea580c" radius={4} />
                    </BarChart>
                  </ResponsiveContainer>
                )}
              </CardContent>
            </Card>

            <Card className="border-none shadow-sm">
              <CardHeader>
                <CardTitle className="text-base">Evolução por competência</CardTitle>
                <CardDescription>Entradas, custos e resultado líquido</CardDescription>
              </CardHeader>
              <CardContent className="h-72">
                {trendChart.length === 0 ? (
                  <p className="text-sm text-slate-500">Sem série no período.</p>
                ) : (
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={trendChart}>
                      <CartesianGrid strokeDasharray="3 3" />
                      <XAxis dataKey="periodo" />
                      <YAxis tickFormatter={(v) => formatBrl(v)} width={80} />
                      <Tooltip formatter={(v: number) => formatBrl(v)} />
                      <Legend />
                      <Line type="monotone" dataKey="entradas" name="Entradas" stroke="#16a34a" />
                      <Line type="monotone" dataKey="custos" name="Custos abs." stroke="#dc2626" />
                      <Line type="monotone" dataKey="liquido" name="Resultado líquido" stroke="#2563eb" />
                    </LineChart>
                  </ResponsiveContainer>
                )}
              </CardContent>
            </Card>
          </div>

          <Card className="border-none shadow-sm">
            <CardHeader>
              <CardTitle className="text-base">Custos por categoria</CardTitle>
              <CardDescription>Taxas, promoções, logística, anúncios e retenções</CardDescription>
            </CardHeader>
            <CardContent className="h-64">
              {costBars.length === 0 ? (
                <p className="text-sm text-slate-500">Sem custos de canal no período.</p>
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={costBars} layout="vertical" margin={{ left: 16 }}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis type="number" tickFormatter={(v) => formatBrl(v)} />
                    <YAxis type="category" dataKey="name" width={140} tick={{ fontSize: 11 }} />
                    <Tooltip formatter={(v: number) => formatBrl(v)} />
                    <Bar dataKey="custo" name="Custo absoluto" fill="#c2410c" radius={4} />
                  </BarChart>
                </ResponsiveContainer>
              )}
            </CardContent>
          </Card>

          <section className="space-y-3" aria-labelledby="entries-title">
            <div className="flex flex-wrap items-end justify-between gap-3">
              <h2 id="entries-title" className="text-base font-semibold text-slate-900">
                Lançamentos
              </h2>
              <div className="space-y-1">
                <Label htmlFor="cat-filter">Categoria</Label>
                <Select
                  value={categoryFilter}
                  onValueChange={(v) => {
                    setCategoryFilter(v);
                    setOffset(0);
                  }}
                >
                  <SelectTrigger id="cat-filter" className="w-[220px]">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="all">Todas</SelectItem>
                    {(compositionQuery.data?.items ?? []).map((i) => (
                      <SelectItem key={i.category} value={i.category}>
                        {i.category_label}
                      </SelectItem>
                    ))}
                    <SelectItem value="unclassified">Não classificados</SelectItem>
                  </SelectContent>
                </Select>
              </div>
            </div>

            {entriesQuery.isLoading ? (
              <p className="text-sm text-slate-500">Carregando lançamentos…</p>
            ) : null}
            {entriesQuery.isError ? (
              <p className="text-sm text-red-600" role="alert">
                Não foi possível carregar os lançamentos.
              </p>
            ) : null}
            {!entriesQuery.isLoading && (entriesQuery.data?.entries.length ?? 0) === 0 ? (
              <p className="text-sm text-slate-500">Nenhum lançamento para os filtros.</p>
            ) : null}

            {(entriesQuery.data?.entries.length ?? 0) > 0 ? (
              <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Competência</TableHead>
                      <TableHead>Store</TableHead>
                      <TableHead>Descrição</TableHead>
                      <TableHead>Categoria</TableHead>
                      <TableHead>Pedido</TableHead>
                      <TableHead>Vínculo</TableHead>
                      <TableHead className="text-right">Valor</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {entriesQuery.data?.entries.map((row) => (
                      <TableRow key={row.id}>
                        <TableCell>{formatCompetence(row.competence)}</TableCell>
                        <TableCell>{row.store_name ?? row.store_id.slice(0, 8)}</TableCell>
                        <TableCell className="max-w-[220px] truncate" title={row.entry_description}>
                          {row.entry_description}
                        </TableCell>
                        <TableCell>{row.category_label}</TableCell>
                        <TableCell className="font-mono text-xs">
                          {row.ifood_order_short_id ||
                            (row.ifood_order_uuid
                              ? `${row.ifood_order_uuid.slice(0, 8)}…`
                              : "—")}
                        </TableCell>
                        <TableCell className="text-xs">{row.order_link_status}</TableCell>
                        <TableCell className="text-right">{formatBrl(row.amount)}</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </div>
            ) : null}

            {(entriesQuery.data?.total ?? 0) > PAGE_SIZE ? (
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
                  {entriesQuery.data?.total}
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
            ) : null}
          </section>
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
      <CardHeader className="pb-2">
        <CardTitle className="text-sm font-medium text-slate-600">{title}</CardTitle>
        {hint ? <CardDescription className="text-xs">{hint}</CardDescription> : null}
      </CardHeader>
      <CardContent>
        <p className="text-xl font-bold text-slate-900">{value}</p>
      </CardContent>
    </Card>
  );
}
