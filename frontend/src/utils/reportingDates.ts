/**
 * Datas de filtro alinhadas ao backend (`America/Sao_Paulo` em `resolve_analytics_period`).
 * Evita `toISOString().split("T")[0])` (calendário UTC) e `setDate` no fuso local do navegador.
 */
export const REPORT_TZ = "America/Sao_Paulo";

/** YYYY-MM-DD do instante `d` no calendário de São Paulo. */
export function formatYmdInBrt(d: Date): string {
  return d.toLocaleDateString("en-CA", { timeZone: REPORT_TZ });
}

export function todayYmdInBrt(): string {
  return formatYmdInBrt(new Date());
}

/** Ontem (D-1) no calendário de São Paulo — limite para pedidos Saipos/Accon. */
export function yesterdayYmdInBrt(): string {
  return addBrtCalendarDays(todayYmdInBrt(), -1);
}

/**
 * Meio-dia em BRT como instante UTC estável (BRT = UTC−3, sem horário de verão).
 * Usado só para aritmética de dias corridos no calendário de SP.
 */
export function parseBrtYmdToUtcNoon(ymd: string): Date {
  const [y, m, day] = ymd.split("-").map((x) => Number(x));
  if (!Number.isFinite(y) || !Number.isFinite(m) || !Number.isFinite(day)) {
    return new Date(NaN);
  }
  return new Date(Date.UTC(y, m - 1, day, 15, 0, 0));
}

/** Soma dias corridos no calendário de São Paulo. */
export function addBrtCalendarDays(ymd: string, deltaDays: number): string {
  const t = parseBrtYmdToUtcNoon(ymd).getTime() + deltaDays * 86400000;
  return formatYmdInBrt(new Date(t));
}
