import { useEffect, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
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
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Badge } from "@/components/ui/badge";
import { ImportStatusBadge } from "@/components/ifood/imports/ImportStatusBadge";
import { useApiService } from "@/services/api";
import {
  IFOOD_PORTAL_ACTIVE_POLL_STATUSES,
  type IfoodPortalDetectedStoreItem,
  type IfoodPortalImportDetail,
} from "@/types/ifoodPortal";
import { isApiHttpError } from "@/utils/apiHttpError";
import {
  formatDateTimePt,
  formatFileSizeBytes,
  formatPeriodRange,
  maskFileSha256,
  describeStorageAvailability,
  translateIfoodPortalType,
  translateMappingStatus,
} from "@/utils/ifoodPortalLabels";
import { Copy, Loader2, Play, Link2 } from "lucide-react";
import { toast } from "sonner";

type ImportDetailSheetProps = {
  importId: string | null;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  canImport: boolean;
};

function DetailField({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="space-y-0.5">
      <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</dt>
      <dd className="text-sm text-slate-900">{value ?? "—"}</dd>
    </div>
  );
}

export function ImportDetailSheet({
  importId,
  open,
  onOpenChange,
  canImport,
}: ImportDetailSheetProps) {
  const api = useApiService();
  const queryClient = useQueryClient();
  const [errorsOffset, setErrorsOffset] = useState(0);
  const errorsPageSize = 50;
  const [mapSelection, setMapSelection] = useState<Record<string, string>>({});
  const [reactivateTarget, setReactivateTarget] = useState<{
    store: IfoodPortalDetectedStoreItem;
    storeId: string;
  } | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  useEffect(() => {
    setErrorsOffset(0);
    setMapSelection({});
    setActionError(null);
  }, [importId]);

  const detailQuery = useQuery({
    queryKey: ["ifood-portal-import", importId],
    queryFn: () => api.fetchIfoodPortalImport(importId!),
    enabled: open && Boolean(importId),
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      if (!status) return false;
      if (IFOOD_PORTAL_ACTIVE_POLL_STATUSES.has(status)) return 4000;
      return false;
    },
    refetchIntervalInBackground: false,
  });

  const detail = detailQuery.data;
  const awaiting = detail?.status === "awaiting_store_mapping";
  const uploadedStuck = detail?.status === "uploaded" && !detail.job_active;

  const storesQuery = useQuery({
    queryKey: ["ifood-portal-import-stores", importId],
    queryFn: () => api.fetchIfoodPortalImportStores(importId!),
    enabled: open && Boolean(importId) && awaiting,
  });

  const errorsQuery = useQuery({
    queryKey: ["ifood-portal-import-errors", importId, errorsOffset],
    queryFn: () => api.fetchIfoodPortalImportErrors(importId!, errorsPageSize, errorsOffset),
    enabled: open && Boolean(importId),
  });

  const activeStoresQuery = useQuery({
    queryKey: ["stores", "active"],
    queryFn: () => api.fetchStores(true),
    enabled: open && canImport && awaiting,
  });

  async function invalidateAll() {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: ["ifood-portal-import", importId] }),
      queryClient.invalidateQueries({ queryKey: ["ifood-portal-import-stores", importId] }),
      queryClient.invalidateQueries({ queryKey: ["ifood-portal-import-errors", importId] }),
      queryClient.invalidateQueries({ queryKey: ["ifood-portal-imports"] }),
      queryClient.invalidateQueries({ queryKey: ["ifood-portal-imports-summary"] }),
    ]);
  }

  function actionMessage(err: unknown, fallback: string): string {
    if (isApiHttpError(err)) {
      if (err.status === 403) return "Você não tem permissão para esta ação.";
      if (err.status === 404) return "Importação não encontrada.";
      if (err.status === 409) return err.message || "Conflito ao processar a ação.";
      if (err.status === 422 || err.status === 400) return err.message;
      return err.message || fallback;
    }
    if (err instanceof Error && err.message) return err.message;
    return fallback;
  }

  const startMutation = useMutation({
    mutationFn: () => api.startIfoodPortalImport(importId!),
    onSuccess: async () => {
      setActionError(null);
      toast.success("Processamento iniciado.");
      await invalidateAll();
    },
    onError: (err) => setActionError(actionMessage(err, "Falha ao iniciar.")),
  });

  const continueMutation = useMutation({
    mutationFn: () => api.continueIfoodPortalImport(importId!),
    onSuccess: async () => {
      setActionError(null);
      toast.success("Processamento retomado.");
      await invalidateAll();
    },
    onError: (err) => setActionError(actionMessage(err, "Falha ao continuar.")),
  });

  const mapMutation = useMutation({
    mutationFn: (args: {
      detectedStoreId: string;
      storeId: string;
      reactivateExisting?: boolean;
    }) =>
      api.mapIfoodPortalDetectedStore(importId!, args.detectedStoreId, {
        store_id: args.storeId,
        reactivate_existing: args.reactivateExisting ?? false,
      }),
    onSuccess: async () => {
      setActionError(null);
      setReactivateTarget(null);
      toast.success("Loja vinculada.");
      await invalidateAll();
    },
    onError: (err) => setActionError(actionMessage(err, "Falha ao vincular loja.")),
  });

  const unmapMutation = useMutation({
    mutationFn: (detectedStoreId: string) =>
      api.unmapIfoodPortalDetectedStore(importId!, detectedStoreId),
    onSuccess: async () => {
      setActionError(null);
      toast.success("Vínculo desta importação removido.");
      await invalidateAll();
    },
    onError: (err) => setActionError(actionMessage(err, "Falha ao desfazer vínculo.")),
  });

  const activeStores = useMemo(
    () => (activeStoresQuery.data?.stores ?? []).filter((s) => s.is_active),
    [activeStoresQuery.data],
  );

  function handleMapClick(store: IfoodPortalDetectedStoreItem) {
    const storeId = mapSelection[store.id];
    if (!storeId) {
      setActionError("Selecione uma loja ativa para vincular.");
      return;
    }
    if (store.allowed_actions.includes("reactivate_and_map")) {
      setReactivateTarget({ store, storeId });
      return;
    }
    mapMutation.mutate({ detectedStoreId: store.id, storeId });
  }

  async function copyMessage(message: string) {
    try {
      await navigator.clipboard.writeText(message);
      toast.success("Mensagem copiada.");
    } catch {
      toast.error("Não foi possível copiar.");
    }
  }

  return (
    <>
      <Sheet open={open} onOpenChange={onOpenChange}>
        <SheetContent
          side="right"
          className="w-full overflow-y-auto sm:max-w-xl lg:max-w-2xl"
          aria-describedby="import-detail-desc"
        >
          <SheetHeader>
            <SheetTitle>Detalhes da importação</SheetTitle>
            <SheetDescription id="import-detail-desc">
              Status, contadores, erros e vínculo de lojas. Sem dados simulados.
            </SheetDescription>
          </SheetHeader>

          <div className="mt-6 space-y-6">
            {detailQuery.isLoading ? (
              <div className="flex items-center gap-2 text-sm text-slate-500">
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
                Carregando…
              </div>
            ) : null}

            {detailQuery.isError ? (
              <Alert variant="destructive">
                <AlertTitle>Erro ao carregar</AlertTitle>
                <AlertDescription>
                  {isApiHttpError(detailQuery.error) && detailQuery.error.status === 404
                    ? "Importação não encontrada."
                    : isApiHttpError(detailQuery.error) && detailQuery.error.status === 403
                      ? "Sem permissão para visualizar."
                      : actionMessage(detailQuery.error, "Falha ao carregar detalhes.")}
                </AlertDescription>
              </Alert>
            ) : null}

            {detail ? <ImportDetailBody detail={detail} /> : null}

            {actionError ? (
              <p className="text-sm text-red-600" role="alert">
                {actionError}
              </p>
            ) : null}

            {canImport && uploadedStuck ? (
              <Button
                type="button"
                onClick={() => startMutation.mutate()}
                disabled={startMutation.isPending}
                className="bg-orange-600 hover:bg-orange-700"
              >
                {startMutation.isPending ? (
                  <Loader2 className="mr-2 h-4 w-4 animate-spin" aria-hidden />
                ) : (
                  <Play className="mr-2 h-4 w-4" aria-hidden />
                )}
                Iniciar processamento
              </Button>
            ) : null}

            {awaiting ? (
              <section className="space-y-3" aria-labelledby="stores-section-title">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 id="stores-section-title" className="text-sm font-semibold text-slate-900">
                    Lojas encontradas no arquivo
                  </h3>
                  {storesQuery.data ? (
                    <p className="text-xs text-slate-500">
                      {storesQuery.data.pending_count} pendente(s)
                    </p>
                  ) : null}
                </div>

                {storesQuery.isLoading ? (
                  <p className="text-sm text-slate-500">Carregando lojas…</p>
                ) : null}
                {storesQuery.isError ? (
                  <p className="text-sm text-red-600" role="alert">
                    Não foi possível carregar as lojas detectadas.
                  </p>
                ) : null}

                <div className="space-y-3">
                  {(storesQuery.data?.stores ?? []).map((store) => (
                    <div
                      key={store.id}
                      className="space-y-3 rounded-lg border border-slate-200 bg-slate-50/60 p-3"
                    >
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <div>
                          <p className="text-sm font-medium text-slate-900">
                            {store.external_store_name || "Loja sem nome"}
                          </p>
                          <p className="text-xs text-slate-500">
                            ID externo: {store.external_store_id} · {store.source_row_count} linha(s)
                          </p>
                        </div>
                        <Badge variant="outline">{translateMappingStatus(store.mapping_status)}</Badge>
                      </div>

                      {store.store_name ? (
                        <p className="text-xs text-slate-600">
                          Store interna: {store.store_name}
                          {store.store_is_active === false ? " (inativa)" : ""}
                          {store.is_mapping_active === false
                            ? " · identificador global inativo"
                            : ""}
                        </p>
                      ) : (
                        <p className="text-xs text-slate-500">Sem store interna vinculada.</p>
                      )}

                      {store.mapping_status === "inactive_mapping" ? (
                        <Alert>
                          <AlertTitle>Vínculo inativo</AlertTitle>
                          <AlertDescription>
                            Existe identificador externo inativo. A reativação exige confirmação
                            explícita e não ocorre automaticamente.
                          </AlertDescription>
                        </Alert>
                      ) : null}

                          {store.store_is_active === false ? (
                        <Alert>
                          <AlertTitle>Store inativa</AlertTitle>
                          <AlertDescription>
                            Reative a loja na administração de lojas (API de stores) antes de
                            usá-la nesta importação. Stores inativas não aparecem na seleção.
                          </AlertDescription>
                        </Alert>
                      ) : null}

                      {canImport && store.allowed_actions.includes("map") ? (
                        <div className="flex flex-col gap-2 sm:flex-row sm:items-end">
                          <div className="flex-1 space-y-1">
                            <Label htmlFor={`map-store-${store.id}`}>Loja ativa</Label>
                            <Select
                              value={mapSelection[store.id] ?? undefined}
                              onValueChange={(v) =>
                                setMapSelection((prev) => ({ ...prev, [store.id]: v }))
                              }
                              disabled={mapMutation.isPending || activeStores.length === 0}
                            >
                              <SelectTrigger id={`map-store-${store.id}`}>
                                <SelectValue
                                  placeholder={
                                    activeStores.length === 0
                                      ? "Nenhuma store ativa"
                                      : "Selecionar store"
                                  }
                                />
                              </SelectTrigger>
                              <SelectContent>
                                {activeStores.map((s) => (
                                  <SelectItem key={s.id} value={s.id}>
                                    {s.name}
                                  </SelectItem>
                                ))}
                              </SelectContent>
                            </Select>
                            <p className="text-xs text-slate-500">
                              Não encontrou? Cadastre uma store ativa via administração de lojas
                              (`POST /api/stores`) e volte a vincular aqui.
                            </p>
                          </div>
                          <Button
                            type="button"
                            size="sm"
                            onClick={() => handleMapClick(store)}
                            disabled={mapMutation.isPending || unmapMutation.isPending}
                          >
                            {mapMutation.isPending ? (
                              <Loader2 className="mr-2 h-3.5 w-3.5 animate-spin" aria-hidden />
                            ) : (
                              <Link2 className="mr-2 h-3.5 w-3.5" aria-hidden />
                            )}
                            Vincular
                          </Button>
                        </div>
                      ) : null}

                      {canImport && store.allowed_actions.includes("unmap") ? (
                        <Button
                          type="button"
                          size="sm"
                          variant="outline"
                          onClick={() => unmapMutation.mutate(store.id)}
                          disabled={unmapMutation.isPending || mapMutation.isPending}
                        >
                          Desfazer vínculo desta importação
                        </Button>
                      ) : null}
                      {canImport && store.allowed_actions.includes("unmap") ? (
                        <p className="text-xs text-slate-500">
                          Remove apenas o vínculo nesta importação; não desativa o identificador
                          externo global.
                        </p>
                      ) : null}
                    </div>
                  ))}
                </div>

                {canImport ? (
                  <div className="space-y-2 border-t border-slate-200 pt-3">
                    <Button
                      type="button"
                      className="bg-orange-600 hover:bg-orange-700"
                      disabled={
                        !storesQuery.data?.can_continue ||
                        continueMutation.isPending ||
                        (storesQuery.data?.pending_count ?? 0) > 0
                      }
                      onClick={() => continueMutation.mutate()}
                    >
                      {continueMutation.isPending ? (
                        <Loader2 className="mr-2 h-4 w-4 animate-spin" aria-hidden />
                      ) : null}
                      Continuar processamento
                    </Button>
                    {(storesQuery.data?.pending_count ?? 0) > 0 ? (
                      <p className="text-xs text-slate-500">
                        Ainda há {storesQuery.data?.pending_count} loja(s) pendente(s) de vínculo.
                      </p>
                    ) : null}
                  </div>
                ) : null}
              </section>
            ) : null}

            <section className="space-y-3" aria-labelledby="errors-section-title">
              <h3 id="errors-section-title" className="text-sm font-semibold text-slate-900">
                Erros e avisos
              </h3>
              {errorsQuery.isLoading ? (
                <p className="text-sm text-slate-500">Carregando erros…</p>
              ) : null}
              {errorsQuery.isError ? (
                <p className="text-sm text-red-600" role="alert">
                  Não foi possível carregar os erros.
                </p>
              ) : null}
              {!errorsQuery.isLoading && (errorsQuery.data?.total ?? 0) === 0 ? (
                <p className="text-sm text-slate-500">Nenhum erro registrado para esta importação.</p>
              ) : null}
              {(errorsQuery.data?.errors.length ?? 0) > 0 ? (
                <div className="overflow-x-auto rounded-md border border-slate-200">
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>Severidade</TableHead>
                        <TableHead>Código</TableHead>
                        <TableHead>Linha</TableHead>
                        <TableHead>Campo</TableHead>
                        <TableHead>Mensagem</TableHead>
                        <TableHead className="w-10" />
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {errorsQuery.data?.errors.map((err) => (
                        <TableRow key={err.id}>
                          <TableCell>
                            <Badge
                              variant="outline"
                              className={
                                err.severity === "warning"
                                  ? "border-amber-300 bg-amber-50 text-amber-900"
                                  : "border-red-300 bg-red-50 text-red-900"
                              }
                            >
                              {err.severity === "warning" ? "Aviso" : "Erro"}
                            </Badge>
                          </TableCell>
                          <TableCell className="font-mono text-xs">{err.error_code}</TableCell>
                          <TableCell>{err.source_row_number ?? "—"}</TableCell>
                          <TableCell>{err.field_name ?? "—"}</TableCell>
                          <TableCell className="max-w-[220px]">
                            <p className="text-sm">{err.message}</p>
                            {err.raw_value_preview ? (
                              <p className="mt-1 truncate font-mono text-xs text-slate-500">
                                Preview: {err.raw_value_preview}
                              </p>
                            ) : null}
                          </TableCell>
                          <TableCell>
                            <Button
                              type="button"
                              size="icon"
                              variant="ghost"
                              aria-label="Copiar mensagem"
                              onClick={() => copyMessage(err.message)}
                            >
                              <Copy className="h-3.5 w-3.5" />
                            </Button>
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </div>
              ) : null}
              {(errorsQuery.data?.total ?? 0) > errorsPageSize ? (
                <div className="flex items-center justify-between gap-2">
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    disabled={errorsOffset <= 0}
                    onClick={() => setErrorsOffset((o) => Math.max(0, o - errorsPageSize))}
                  >
                    Anterior
                  </Button>
                  <span className="text-xs text-slate-500">
                    {errorsOffset + 1}–
                    {Math.min(errorsOffset + errorsPageSize, errorsQuery.data?.total ?? 0)} de{" "}
                    {errorsQuery.data?.total}
                  </span>
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    disabled={
                      errorsOffset + errorsPageSize >= (errorsQuery.data?.total ?? 0)
                    }
                    onClick={() => setErrorsOffset((o) => o + errorsPageSize)}
                  >
                    Próxima
                  </Button>
                </div>
              ) : null}
            </section>
          </div>
        </SheetContent>
      </Sheet>

      <AlertDialog
        open={Boolean(reactivateTarget)}
        onOpenChange={(next) => {
          if (!next) setReactivateTarget(null);
        }}
      >
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Reativar identificador externo?</AlertDialogTitle>
            <AlertDialogDescription>
              Confirma a reativação do identificador inativo e o vínculo com a store selecionada?
              Esta ação não ocorre automaticamente.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Cancelar</AlertDialogCancel>
            <AlertDialogAction
              onClick={() => {
                if (!reactivateTarget) return;
                mapMutation.mutate({
                  detectedStoreId: reactivateTarget.store.id,
                  storeId: reactivateTarget.storeId,
                  reactivateExisting: true,
                });
              }}
            >
              Confirmar reativação
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </>
  );
}

function ImportDetailBody({ detail }: { detail: IfoodPortalImportDetail }) {
  return (
    <dl className="grid gap-3 sm:grid-cols-2">
      <DetailField label="Arquivo" value={detail.original_filename ?? "—"} />
      <DetailField label="Tipo" value={translateIfoodPortalType(detail.import_type)} />
      <DetailField label="Status" value={<ImportStatusBadge status={detail.status} />} />
      <DetailField label="Layout" value={detail.layout_version ?? "—"} />
      <DetailField
        label="Período"
        value={formatPeriodRange(detail.period_start, detail.period_end)}
      />
      <DetailField label="Hash" value={maskFileSha256(detail.file_sha256) ?? "—"} />
      <DetailField label="Tamanho" value={formatFileSizeBytes(detail.file_size_bytes)} />
      <DetailField label="Criação" value={formatDateTimePt(detail.created_at)} />
      <DetailField label="Início" value={formatDateTimePt(detail.started_at)} />
      <DetailField label="Conclusão" value={formatDateTimePt(detail.completed_at)} />
      <DetailField label="Tentativas" value={String(detail.attempt_count ?? 0)} />
      <DetailField
        label="Disponibilidade do arquivo"
        value={describeStorageAvailability({
          storage_status: detail.storage_status,
          retention_until: detail.retention_until,
          file_deleted_at: detail.file_deleted_at,
        })}
      />
      <DetailField label="Linhas totais" value={String(detail.counters.total_rows)} />
      <DetailField label="Válidas" value={String(detail.counters.valid_rows)} />
      <DetailField label="Rejeitadas" value={String(detail.counters.rejected_rows)} />
      <DetailField
        label="Possíveis duplicidades"
        value={String(detail.counters.duplicate_rows)}
      />
      <DetailField
        label="Lojas detectadas"
        value={String(detail.counters.detected_store_count)}
      />
      {detail.error_message ? (
        <div className="sm:col-span-2">
          <DetailField label="Mensagem de erro" value={detail.error_message} />
        </div>
      ) : null}
    </dl>
  );
}
