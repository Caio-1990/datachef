import { CancellationAnalysis } from "@/components/Dashboard/CancellationAnalysis";
import { DeliveryPrepCard } from "@/components/Dashboard/DeliveryPrepCard";
import { ProductAnalysis } from "@/components/Dashboard/ProductAnalysis";
import { SalesCharts } from "@/components/Dashboard/SalesCharts";
import { StatsCards } from "@/components/Dashboard/StatsCards";
import { PageFiltersBar } from "@/components/filters/PageFiltersBar";

const Index = () => {
  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">OnePage</h1>
        <p className="text-slate-500">
          Visão executiva do período. Detalhes em Pedidos, Análise de Vendas e Cancelamentos.
        </p>
      </div>

      <PageFiltersBar pageKey="dashboard" />

      <StatsCards />
      <DeliveryPrepCard />
      <SalesCharts />
      <ProductAnalysis />
      <CancellationAnalysis />
    </div>
  );
};

export default Index;
