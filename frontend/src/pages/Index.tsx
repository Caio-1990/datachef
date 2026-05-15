import React from "react";
import { CancellationAnalysis } from "@/components/Dashboard/CancellationAnalysis";
import { ProductAnalysis } from "@/components/Dashboard/ProductAnalysis";
import { SalesCharts } from "@/components/Dashboard/SalesCharts";
import { StatsCards } from "@/components/Dashboard/StatsCards";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { useFilters } from "@/contexts/FilterContext";
import type { ApiSource } from "@/types/api";
import { Calendar, Download, Search } from "lucide-react";

const Index = () => {
  const { period, source, dateRange, setCustomRange, setPeriod, setSource } = useFilters();

  return (
    <div className="space-y-8">
      <div className="flex items-center gap-4 flex-1">
        <div className="relative w-full max-w-xl">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-400" />
          <Input
            placeholder="Buscar pedidos, produtos ou clientes..."
            className="pl-10 bg-white border-slate-200 focus-visible:ring-orange-500"
          />
        </div>
      </div>

      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Dashboard de Performance</h1>
          <p className="text-slate-500">Bem-vindo de volta! Aqui esta o que esta acontecendo hoje.</p>
        </div>

        <div className="flex items-center gap-3">
          <Button className="bg-orange-500 hover:bg-orange-600 text-white">
            <Download className="mr-2 h-4 w-4" />
            Exportar Relatorio
          </Button>
        </div>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-4">
        <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant={period === "today" ? "default" : "outline"}
              className={period === "today" ? "bg-orange-500 hover:bg-orange-600 text-white" : "bg-white border-slate-200"}
              onClick={() => setPeriod("today")}
            >
              Hoje
            </Button>
            <Button
              variant={period === "7d" ? "default" : "outline"}
              className={period === "7d" ? "bg-orange-500 hover:bg-orange-600 text-white" : "bg-white border-slate-200"}
              onClick={() => setPeriod("7d")}
            >
              7 dias
            </Button>
            <Button
              variant={period === "30d" ? "default" : "outline"}
              className={period === "30d" ? "bg-orange-500 hover:bg-orange-600 text-white" : "bg-white border-slate-200"}
              onClick={() => setPeriod("30d")}
            >
              30 dias
            </Button>
            <Button
              variant={period === "custom" ? "default" : "outline"}
              className={period === "custom" ? "bg-orange-500 hover:bg-orange-600 text-white" : "bg-white border-slate-200"}
              onClick={() => setPeriod("custom")}
            >
              Personalizado
            </Button>
          </div>
          <div className="flex items-center gap-3">
            <Select value={source} onValueChange={(value) => setSource(value as ApiSource)}>
              <SelectTrigger className="w-[220px] bg-white border-slate-200">
                <Calendar className="mr-2 h-4 w-4 text-slate-400" />
                <SelectValue placeholder="Canal" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">Todos os canais</SelectItem>
                <SelectItem value="ifood">iFood</SelectItem>
                <SelectItem value="goomer">Goomer</SelectItem>
                <SelectItem value="food_delivery">Food Delivery</SelectItem>
                <SelectItem value="accon">Accon</SelectItem>
                <SelectItem value="outros">Outros</SelectItem>
                <SelectItem value="saipos">Saipos (legado)</SelectItem>
              </SelectContent>
            </Select>
          </div>
        </div>
        {period === "custom" ? (
          <div className="mt-4 grid gap-3 sm:grid-cols-2">
            <Input
              type="date"
              value={dateRange.startDate}
              onChange={(event) => setCustomRange({ startDate: event.target.value, endDate: dateRange.endDate })}
              className="bg-white border-slate-200"
            />
            <Input
              type="date"
              value={dateRange.endDate}
              onChange={(event) => setCustomRange({ startDate: dateRange.startDate, endDate: event.target.value })}
              className="bg-white border-slate-200"
            />
          </div>
        ) : null}
      </div>

      <StatsCards />
      <SalesCharts />
      <ProductAnalysis />
      <CancellationAnalysis />

      <div className="pt-8 border-t border-slate-200 text-center">
        <p className="text-sm text-slate-400">
          Dados atualizados em tempo real via API iFood • Ultima sincronizacao: Hoje, 14:30
        </p>
      </div>
    </div>
  );
};

export default Index;
