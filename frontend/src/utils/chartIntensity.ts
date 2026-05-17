/** Gradiente laranja para barras de intensidade (ex.: pedidos por hora / dia da semana). */
export function intensityColor(ratio: number): string {
  if (ratio <= 0) return "transparent";
  if (ratio <= 0.25) return "#FFF3E0";
  if (ratio <= 0.5) return "#FFB74D";
  if (ratio <= 0.75) return "#FF9800";
  return "#E65100";
}
