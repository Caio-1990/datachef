/** Labels e helpers puros — importações iFood Portal (Story 3.6). */

import type { IfoodPortalImportStatus, IfoodPortalImportType } from "@/types/ifoodPortal";

export const IFOOD_PORTAL_STATUS_LABELS: Record<string, string> = {
  pending: "Pendente",
  uploaded: "Arquivo recebido",
  validating: "Validando",
  awaiting_store_mapping: "Aguardando vínculo de lojas",
  processing: "Processando",
  completed: "Concluído",
  completed_with_errors: "Concluído com erros",
  failed: "Falhou",
  cancelled: "Cancelado",
};

export const IFOOD_PORTAL_TYPE_LABELS: Record<string, string> = {
  orders: "Pedidos",
  financial_reconciliation: "Conciliação financeira",
  cancellations: "Cancelamentos",
};

export const IFOOD_PORTAL_TYPE_OPTIONS: { value: IfoodPortalImportType; label: string }[] = [
  { value: "orders", label: "Pedidos" },
  { value: "financial_reconciliation", label: "Conciliação financeira" },
  { value: "cancellations", label: "Cancelamentos" },
];

export const IFOOD_PORTAL_STATUS_OPTIONS: { value: IfoodPortalImportStatus; label: string }[] =
  (Object.keys(IFOOD_PORTAL_STATUS_LABELS) as IfoodPortalImportStatus[]).map((value) => ({
    value,
    label: IFOOD_PORTAL_STATUS_LABELS[value],
  }));

/** Espelha `ifood_portal:import` (ROLE_PERMISSIONS) até a API expor actions. */
export function canImportIfoodPortal(role: string | undefined | null): boolean {
  return role === "dev_admin_global" || role === "admin_tenant";
}

export function translateIfoodPortalStatus(status: string | null | undefined): string {
  if (!status) return "—";
  return IFOOD_PORTAL_STATUS_LABELS[status] ?? status;
}

export function translateIfoodPortalType(importType: string | null | undefined): string {
  if (!importType) return "—";
  return IFOOD_PORTAL_TYPE_LABELS[importType] ?? importType;
}

/** Mascara SHA-256: primeiros 8 + … + últimos 6. */
export function maskFileSha256(hash: string | null | undefined): string | null {
  if (!hash) return null;
  const cleaned = hash.trim();
  if (cleaned.length <= 16) return cleaned;
  return `${cleaned.slice(0, 8)}…${cleaned.slice(-6)}`;
}

export function formatFileSizeBytes(bytes: number | null | undefined): string {
  if (bytes == null || Number.isNaN(bytes)) return "—";
  if (bytes < 1024) return `${bytes} B`;
  const kb = bytes / 1024;
  if (kb < 1024) return `${kb.toFixed(1)} KB`;
  return `${(kb / 1024).toFixed(1)} MB`;
}

export function formatPeriodRange(
  start: string | null | undefined,
  end: string | null | undefined,
): string {
  if (!start && !end) return "—";
  const a = start ? formatDateOnly(start) : "?";
  const b = end ? formatDateOnly(end) : "?";
  return `${a} – ${b}`;
}

export function formatDateOnly(value: string): string {
  const d = value.slice(0, 10);
  const [y, m, day] = d.split("-");
  if (y && m && day) return `${day}/${m}/${y}`;
  return value;
}

export function formatDateTimePt(value: string | null | undefined): string {
  if (!value) return "—";
  try {
    return new Intl.DateTimeFormat("pt-BR", {
      dateStyle: "short",
      timeStyle: "short",
    }).format(new Date(value));
  } catch {
    return value;
  }
}

export function isXlsxFileName(name: string): boolean {
  return name.toLowerCase().endsWith(".xlsx");
}

export function translateMappingStatus(status: string | null | undefined): string {
  switch (status) {
    case "mapped":
      return "Vinculada";
    case "unmapped":
      return "Sem vínculo";
    case "inactive_mapping":
      return "Vínculo inativo";
    case "ambiguous":
      return "Ambíguo";
    default:
      return status ?? "—";
  }
}
