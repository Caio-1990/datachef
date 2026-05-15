const STATUS_LABELS: Record<string, string> = {
  pending: "Aguardando",
  rate_limit_error: "Limite de requisições",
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

const SP_TZ = "America/Sao_Paulo";

/** Data civil (Y-M-D) no fuso de São Paulo para um instante ISO. */
function wallClockYmdInSaoPaulo(iso: string): { y: number; m: number; d: number } {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) {
    return { y: 1970, m: 1, d: 1 };
  }
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: SP_TZ,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).formatToParts(date);
  const map: Record<string, string> = {};
  for (const p of parts) {
    if (p.type !== "literal") {
      map[p.type] = p.value;
    }
  }
  return { y: Number(map.year), m: Number(map.month), d: Number(map.day) };
}

/** Semana ISO (1–53) e ano ISO a partir de data civil gregoriana (Y, M, D). */
function isoWeekAndIsoYearFromYmd(y: number, m: number, d: number): { week: number; isoYear: number } {
  const target = Date.UTC(y, m - 1, d);
  const date = new Date(target);
  const day = (date.getUTCDay() + 6) % 7;
  date.setUTCDate(date.getUTCDate() - day + 3);
  const isoYear = date.getUTCFullYear();
  const week1Thursday = new Date(Date.UTC(isoYear, 0, 4));
  const week1Monday = new Date(week1Thursday);
  week1Monday.setUTCDate(week1Thursday.getUTCDate() - ((week1Thursday.getUTCDay() + 6) % 7));
  const week = 1 + Math.floor((target - week1Monday.getTime()) / 604800000);
  return { week, isoYear };
}

/** Rótulo tipo S1, S2… alinhado à semana ISO da data em Brasília (instante do bucket da API). */
export function weekLabelFromBucketIso(iso: string): { weekLabel: string; week: number; isoYear: number } {
  const { y, m, d } = wallClockYmdInSaoPaulo(iso);
  const { week, isoYear } = isoWeekAndIsoYearFromYmd(y, m, d);
  return { weekLabel: `S${week}`, week, isoYear };
}

export function translateOrderStatus(status: string) {
  return STATUS_LABELS[status] ?? status;
}

/** Rótulo exibido para origem/canal (valor canônico do pedido: `accon`). */
const ORDER_SOURCE_LABELS: Record<string, string> = {
  ifood: "iFood",
  goomer: "Goomer",
  food_delivery: "Food Delivery",
  saipos: "Saipos (legado)",
  outros: "Outros",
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
