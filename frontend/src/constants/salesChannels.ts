import type { ApiSource } from "@/types/api";

/** Canais de venda exibidos no filtro (Food Delivery é sistema de entrega, não canal). */
export const SALES_CHANNEL_FILTER_OPTIONS: ReadonlyArray<{ value: ApiSource; label: string }> = [
  { value: "all", label: "Todos os canais" },
  { value: "ifood", label: "iFood" },
  { value: "goomer", label: "Goomer" },
  { value: "accon", label: "Accon" },
  { value: "saipos", label: "Saipos" },
];

export const SALES_CHANNEL_SOURCES = new Set<ApiSource>(["ifood", "goomer", "accon", "saipos"]);

export function isSalesChannelSource(value: string | null): value is ApiSource {
  return value !== null && (SALES_CHANNEL_SOURCES.has(value as ApiSource) || value === "all");
}
