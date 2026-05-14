import React from "react";

import type { TableHeatmapRow } from "@/types/api";

interface TableHeatmapProps {
  data: TableHeatmapRow[];
  loading?: boolean;
}
export function TableHeatmap({ data, loading }: TableHeatmapProps) {
  if (loading) {
    return <div className="animate-pulse">Carregando mapa de mesas...</div>;
  }

  if (!data || data.length === 0) {
    return (
      <div className="py-8 text-center text-slate-500">
        Nenhum dado de mesa disponível no período selecionado
      </div>
    );
  }

  const maxOrders = Math.max(...data.map((t) => t.order_count));

  const getColor = (count: number) => {
    const intensity = maxOrders > 0 ? count / maxOrders : 0;
    if (intensity > 0.8) return "bg-red-500 hover:bg-red-600";
    if (intensity > 0.6) return "bg-orange-500 hover:bg-orange-600";
    if (intensity > 0.4) return "bg-yellow-500 hover:bg-yellow-600";
    if (intensity > 0.2) return "bg-green-500 hover:bg-green-600";
    return "bg-gray-300 hover:bg-gray-400";
  };

  return (
    <div className="w-full">
      <h3 className="mb-4 text-lg font-semibold text-slate-900">Mapa de calor — mesas do salão</h3>
      <div className="grid grid-cols-4 gap-3 p-4 md:grid-cols-6 lg:grid-cols-8">
        {data.map((table) => (
          <div
            key={table.table_number}
            className={`${getColor(table.order_count)} cursor-pointer rounded-lg p-3 text-white shadow-md transition-all`}
            title={`Mesa ${table.table_number}: ${table.order_count} pedidos, R$ ${table.total_revenue.toFixed(2)}`}
          >
            <div className="text-center text-xl font-bold">{table.table_number}</div>
            <div className="mt-1 text-center text-xs">{table.order_count} pedidos</div>
            <div className="text-center text-xs">R$ {table.total_revenue.toFixed(2)}</div>
          </div>
        ))}
      </div>
      <div className="mt-4 flex flex-wrap items-center justify-center gap-4 text-sm text-slate-600">
        <span className="flex items-center gap-2">
          <span className="h-4 w-4 rounded bg-gray-300" />
          Baixo
        </span>
        <span className="flex items-center gap-2">
          <span className="h-4 w-4 rounded bg-green-500" />
        </span>
        <span className="flex items-center gap-2">
          <span className="h-4 w-4 rounded bg-yellow-500" />
        </span>
        <span className="flex items-center gap-2">
          <span className="h-4 w-4 rounded bg-orange-500" />
        </span>
        <span className="flex items-center gap-2">
          <span className="h-4 w-4 rounded bg-red-500" />
          Alto
        </span>
      </div>
    </div>
  );
}
