import { REPORT_TZ } from "@/utils/reportingDates";

export const WEEKDAY_LABELS_PT = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"] as const;

export type WeekdayDistributionRow = {
  weekday: number;
  label: string;
  orders_count: number;
};

/** ISODOW 1=segunda … 7=domingo no fuso de relatórios. */
function isoDowInBrt(bucketIso: string): number {
  const short = new Date(bucketIso).toLocaleDateString("en-US", {
    timeZone: REPORT_TZ,
    weekday: "short",
  });
  const map: Record<string, number> = { Mon: 1, Tue: 2, Wed: 3, Thu: 4, Fri: 5, Sat: 6, Sun: 7 };
  return map[short] ?? 1;
}

/** Agrupa buckets diários da timeseries por dia da semana (BRT). */
export function buildWeekdayDistributionFromTimeseries(
  timeseries: Array<{ bucket: string; orders_count: number }>,
): WeekdayDistributionRow[] {
  const counts = new Map<number, number>();
  for (let dow = 1; dow <= 7; dow++) counts.set(dow, 0);
  for (const item of timeseries) {
    const dow = isoDowInBrt(item.bucket);
    counts.set(dow, (counts.get(dow) ?? 0) + item.orders_count);
  }
  return Array.from({ length: 7 }, (_, i) => {
    const weekday = i + 1;
    return {
      weekday,
      label: WEEKDAY_LABELS_PT[i],
      orders_count: counts.get(weekday) ?? 0,
    };
  });
}

/** API preferencial; se ausente (deploy só do front), deriva da timeseries. */
export function resolveWeekdayDistribution(
  fromApi: WeekdayDistributionRow[] | undefined,
  timeseries: Array<{ bucket: string; orders_count: number }> | undefined,
): WeekdayDistributionRow[] {
  if (fromApi && fromApi.length > 0) return fromApi;
  return buildWeekdayDistributionFromTimeseries(timeseries ?? []);
}
