const STATUS_LABELS: Record<string, string> = {
  pending: "Aguardando",
  preparing: "Preparando",
  dispatched: "Saiu para entrega",
  delivered: "Entregue",
  cancelled: "Cancelado",
};

const ROLE_LABELS: Record<string, string> = {
  dev_admin_global: "Administrador Global",
  admin_tenant: "Administrador",
  diretoria: "Diretoria",
  gerencia: "Gerência",
  operacional: "Operacional",
};

export function formatChartDateTick(value: string) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return value;
  }
  return `${String(date.getUTCDate()).padStart(2, "0")}/${String(date.getUTCMonth() + 1).padStart(2, "0")}`;
}

export function translateOrderStatus(status: string) {
  return STATUS_LABELS[status] ?? status;
}

/** Rótulo exibido para origem/canal (valor canônico do pedido: `accon`). */
const ORDER_SOURCE_LABELS: Record<string, string> = {
  ifood: "iFood",
  goomer: "Goomer",
  food_delivery: "Food Delivery",
  accon: "Accon",
  acco: "Accon",
};

export function formatOrderSourceLabel(source: string): string {
  const key = source.trim().toLowerCase();
  return ORDER_SOURCE_LABELS[key] ?? source;
}

export function formatDateTime(value: string | null) {
  if (!value) {
    return "N/A";
  }
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return value;
  }
  return date.toLocaleString("pt-BR");
}

export function translateRole(role: string) {
  return ROLE_LABELS[role] ?? role;
}
