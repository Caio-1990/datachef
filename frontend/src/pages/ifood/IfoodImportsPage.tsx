import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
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
import { ImportDetailSheet } from "@/components/ifood/imports/ImportDetailSheet";
import { ImportStatusBadge } from "@/components/ifood/imports/ImportStatusBadge";
import { ImportsSummaryCards } from "@/components/ifood/imports/ImportsSummaryCards";
import { ImportUploadDialog } from "@/components/ifood/imports/ImportUploadDialog";
import { useAuth } from "@/contexts/AuthContext";
import { useApiService } from "@/services/api";
import type { IfoodPortalImportType, IfoodPortalImportUploadResponse } from "@/types/ifoodPortal";
import { isApiHttpError } from "@/utils/apiHttpError";
import {
  canImportIfoodPortal,
  formatDateTimePt,
  formatPeriodRange,
  IFOOD_PORTAL_STATUS_OPTIONS,
  IFOOD_PORTAL_TYPE_OPTIONS,
  translateIfoodPortalType,
} from "@/utils/ifoodPortalLabels";
import { Eye, Plus, RefreshCw } from "lucide-react";
import { toast } from "sonner";

const PAGE_SIZE = 20;

export default function IfoodImportsPage() {
  const { permissions, user } = useAuth();
  const api = useApiService();
  const queryClient = useQueryClient();
  const allowedRoutes = permissions?.allowed_routes ?? [];
  const canImport = canImportIfoodPortal(permissions ?? { role: user?.role });

  const [uploadOpen, setUploadOpen] = useState(false);
  const [selectedImportId, setSelectedImportId] = useState<string | null>(null);
  const [detailOpen, setDetailOpen] = useState(false);

  const [filterType, setFilterType] = useState<string>("all");
  const [filterStatus, setFilterStatus] = useState<string>("all");
  const [createdFrom, setCreatedFrom] = useState("");
  const [createdTo, setCreatedTo] = useState("");
  const [offset, setOffset] = useState(0);

  const listParams = useMemo(
    () => ({
      import_type: filterType === "all" ? null : filterType,
      status: filterStatus === "all" ? null : filterStatus,
      created_from: createdFrom ? new Date(`${createdFrom}T00:00:00`).toISOString() : null,
      created_to: createdTo ? new Date(`${createdTo}T23:59:59`).toISOString() : null,
      limit: PAGE_SIZE,
      offset,
    }),
    [filterType, filterStatus, createdFrom, createdTo, offset],
  );

  const summaryQuery = useQuery({
    queryKey: ["ifood-portal-imports-summary"],
    queryFn: () => api.fetchIfoodPortalImportsSummary(),
  });

  const listQuery = useQuery({
    queryKey: ["ifood-portal-imports", listParams],
    queryFn: () => api.fetchIfoodPortalImports(listParams),
  });

  const uploadMutation = useMutation({
    mutationFn: ({ importType, file }: { importType: IfoodPortalImportType; file: File }) =>
      api.uploadIfoodPortalImport(importType, file),
  });

  function openDetail(id: string) {
    setSelectedImportId(id);
    setDetailOpen(true);
  }

  function handleUploadSuccess(result: IfoodPortalImportUploadResponse) {
    toast.success(result.message || "Importação enviada com sucesso.");
    void queryClient.invalidateQueries({ queryKey: ["ifood-portal-imports"] });
    void queryClient.invalidateQueries({ queryKey: ["ifood-portal-imports-summary"] });
    openDetail(result.id);
  }

  const imports = listQuery.data?.imports ?? [];
  const total = listQuery.data?.total ?? 0;
  const listErrorMessage = listQuery.isError
    ? isApiHttpError(listQuery.error) && listQuery.error.status === 403
      ? "Você não tem permissão para listar importações."
      : isApiHttpError(listQuery.error)
        ? listQuery.error.message
        : "Falha ao carregar o histórico."
    : null;

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
        <IfoodModuleHeader
          title="Importações iFood"
          description="Envie planilhas do Portal, acompanhe o processamento e resolva vínculos de lojas."
        />
        {canImport ? (
          <Button
            type="button"
            className="shrink-0 bg-orange-600 hover:bg-orange-700"
            onClick={() => setUploadOpen(true)}
          >
            <Plus className="mr-2 h-4 w-4" aria-hidden />
            Nova importação
          </Button>
        ) : null}
      </div>

      <IfoodModuleIntro />
      <IfoodTabNav allowedRoutes={allowedRoutes} />

      <ImportsSummaryCards
        byStatus={summaryQuery.data?.by_status}
        isLoading={summaryQuery.isLoading}
        isError={summaryQuery.isError}
      />

      <section className="space-y-3" aria-labelledby="history-title">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <h2 id="history-title" className="text-base font-semibold text-slate-900">
            Histórico
          </h2>
          <Button
            type="button"
            size="sm"
            variant="outline"
            onClick={() => {
              void listQuery.refetch();
              void summaryQuery.refetch();
            }}
            disabled={listQuery.isFetching}
          >
            <RefreshCw
              className={`mr-2 h-3.5 w-3.5 ${listQuery.isFetching ? "animate-spin" : ""}`}
              aria-hidden
            />
            Atualizar
          </Button>
        </div>

        <div className="grid gap-3 rounded-lg border border-slate-200 bg-white p-3 sm:grid-cols-2 lg:grid-cols-4">
          <div className="space-y-1">
            <Label htmlFor="filter-type">Tipo</Label>
            <Select
              value={filterType}
              onValueChange={(v) => {
                setFilterType(v);
                setOffset(0);
              }}
            >
              <SelectTrigger id="filter-type">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">Todos</SelectItem>
                {IFOOD_PORTAL_TYPE_OPTIONS.map((opt) => (
                  <SelectItem key={opt.value} value={opt.value}>
                    {opt.label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1">
            <Label htmlFor="filter-status">Status</Label>
            <Select
              value={filterStatus}
              onValueChange={(v) => {
                setFilterStatus(v);
                setOffset(0);
              }}
            >
              <SelectTrigger id="filter-status">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">Todos</SelectItem>
                {IFOOD_PORTAL_STATUS_OPTIONS.map((opt) => (
                  <SelectItem key={opt.value} value={opt.value}>
                    {opt.label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1">
            <Label htmlFor="filter-from">Criado de</Label>
            <input
              id="filter-from"
              type="date"
              value={createdFrom}
              onChange={(e) => {
                setCreatedFrom(e.target.value);
                setOffset(0);
              }}
              className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
            />
          </div>
          <div className="space-y-1">
            <Label htmlFor="filter-to">Criado até</Label>
            <input
              id="filter-to"
              type="date"
              value={createdTo}
              onChange={(e) => {
                setCreatedTo(e.target.value);
                setOffset(0);
              }}
              className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
            />
          </div>
        </div>

        {listQuery.isLoading ? (
          <p className="py-8 text-center text-sm text-slate-500" role="status">
            Carregando importações…
          </p>
        ) : null}

        {listErrorMessage ? (
          <Alert variant="destructive">
            <AlertTitle>Erro</AlertTitle>
            <AlertDescription>{listErrorMessage}</AlertDescription>
          </Alert>
        ) : null}

        {!listQuery.isLoading && !listQuery.isError && imports.length === 0 ? (
          <IfoodEmptyState
            title="Nenhuma importação registrada"
            message={
              canImport
                ? "Envie a primeira planilha com Nova importação. Esta tela não exibe dados simulados."
                : "Ainda não há importações neste tenant. Você tem permissão de leitura; o upload é restrito a Admin."
            }
          />
        ) : null}

        {!listQuery.isLoading && !listQuery.isError && imports.length > 0 ? (
          <>
            <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Data</TableHead>
                    <TableHead>Arquivo</TableHead>
                    <TableHead>Tipo</TableHead>
                    <TableHead>Status</TableHead>
                    <TableHead>Período</TableHead>
                    <TableHead className="text-right">Lojas</TableHead>
                    <TableHead className="text-right">Totais</TableHead>
                    <TableHead className="text-right">Válidas</TableHead>
                    <TableHead className="text-right">Rejeitadas</TableHead>
                    <TableHead className="text-right">Duplicadas</TableHead>
                    {canImport ? <TableHead>Usuário</TableHead> : null}
                    <TableHead className="text-right">Ações</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {imports.map((row) => (
                    <TableRow key={row.id}>
                      <TableCell className="whitespace-nowrap text-sm">
                        {formatDateTimePt(row.created_at)}
                      </TableCell>
                      <TableCell className="max-w-[180px] truncate text-sm" title={row.original_filename ?? undefined}>
                        {row.original_filename ?? "—"}
                      </TableCell>
                      <TableCell className="text-sm">
                        {translateIfoodPortalType(row.import_type)}
                      </TableCell>
                      <TableCell>
                        <ImportStatusBadge status={row.status} />
                      </TableCell>
                      <TableCell className="whitespace-nowrap text-sm">
                        {formatPeriodRange(row.period_start, row.period_end)}
                      </TableCell>
                      <TableCell className="text-right text-sm">{row.detected_store_count}</TableCell>
                      <TableCell className="text-right text-sm">{row.total_rows}</TableCell>
                      <TableCell className="text-right text-sm">{row.valid_rows}</TableCell>
                      <TableCell className="text-right text-sm">{row.rejected_rows}</TableCell>
                      <TableCell className="text-right text-sm">{row.duplicate_rows}</TableCell>
                      {canImport ? (
                        <TableCell className="max-w-[100px] truncate font-mono text-xs text-slate-500">
                          {row.uploaded_by_user_id
                            ? `${row.uploaded_by_user_id.slice(0, 8)}…`
                            : "—"}
                        </TableCell>
                      ) : null}
                      <TableCell className="text-right">
                        <Button
                          type="button"
                          size="sm"
                          variant="outline"
                          onClick={() => openDetail(row.id)}
                        >
                          <Eye className="mr-1.5 h-3.5 w-3.5" aria-hidden />
                          Detalhes
                        </Button>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="text-xs text-slate-500">
                {total === 0
                  ? "0 registros"
                  : `${offset + 1}–${Math.min(offset + PAGE_SIZE, total)} de ${total}`}
              </p>
              <div className="flex gap-2">
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  disabled={offset <= 0}
                  onClick={() => setOffset((o) => Math.max(0, o - PAGE_SIZE))}
                >
                  Anterior
                </Button>
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  disabled={offset + PAGE_SIZE >= total}
                  onClick={() => setOffset((o) => o + PAGE_SIZE)}
                >
                  Próxima
                </Button>
              </div>
            </div>
          </>
        ) : null}
      </section>

      {canImport ? (
        <ImportUploadDialog
          open={uploadOpen}
          onOpenChange={setUploadOpen}
          onUpload={async (importType, file) =>
            uploadMutation.mutateAsync({ importType, file })
          }
          onSuccess={handleUploadSuccess}
        />
      ) : null}

      <ImportDetailSheet
        importId={selectedImportId}
        open={detailOpen}
        onOpenChange={(next) => {
          setDetailOpen(next);
          if (!next) setSelectedImportId(null);
        }}
        canImport={canImport}
      />
    </div>
  );
}
