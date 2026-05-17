/** Escala verde (mais vende) → vermelho (menos vende) para células de tabela. */
export function salesHeatRatio(value: number, min: number, max: number): number {
  if (!Number.isFinite(value) || max <= min) return 1;
  return Math.min(1, Math.max(0, (value - min) / (max - min)));
}

export function salesHeatCellClass(ratio: number): string {
  if (ratio >= 0.8) return "bg-emerald-600 text-white";
  if (ratio >= 0.6) return "bg-emerald-100 text-emerald-900";
  if (ratio >= 0.4) return "bg-yellow-100 text-yellow-900";
  if (ratio >= 0.2) return "bg-orange-100 text-orange-900";
  return "bg-red-50 text-red-900";
}

export type AbcClass = "A" | "B" | "C";

/** Curva ABC por receita acumulada (A ≤80%, B ≤95%, C restante). */
export function abcClassFromCumulativePct(cumulativePct: number): AbcClass {
  if (cumulativePct <= 80) return "A";
  if (cumulativePct <= 95) return "B";
  return "C";
}

export function abcBadgeClass(abc: AbcClass): string {
  if (abc === "A") return "bg-emerald-100 text-emerald-800 border-emerald-200";
  if (abc === "B") return "bg-amber-100 text-amber-900 border-amber-200";
  return "bg-slate-100 text-slate-700 border-slate-200";
}
