import React from 'react';
import { Sidebar } from '@/components/Dashboard/Sidebar';
import { StatsCards } from '@/components/Dashboard/StatsCards';
import { SalesCharts } from '@/components/Dashboard/SalesCharts';
import { ProductAnalysis } from '@/components/Dashboard/ProductAnalysis';
import { CancellationAnalysis } from '@/components/Dashboard/CancellationAnalysis';
import { 
  Calendar, 
  Download, 
  Filter, 
  Search,
  Bell,
  User
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { 
  Select, 
  SelectContent, 
  SelectItem, 
  SelectTrigger, 
  SelectValue 
} from '@/components/ui/select';

const Index = () => {
  return (
    <div className="flex min-h-screen bg-slate-50">
      {/* Sidebar */}
      <Sidebar />

      {/* Main Content */}
      <main className="flex-1 flex flex-col min-w-0 overflow-hidden">
        {/* Header */}
        <header className="h-16 bg-white border-b border-slate-200 flex items-center justify-between px-8 sticky top-0 z-10">
          <div className="flex items-center gap-4 flex-1">
            <div className="relative w-96 hidden lg:block">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-400" />
              <Input 
                placeholder="Buscar pedidos, produtos ou clientes..." 
                className="pl-10 bg-slate-50 border-none focus-visible:ring-orange-500"
              />
            </div>
          </div>

          <div className="flex items-center gap-4">
            <Button variant="ghost" size="icon" className="relative text-slate-500">
              <Bell className="h-5 w-5" />
              <span className="absolute top-2 right-2 w-2 h-2 bg-orange-500 rounded-full border-2 border-white" />
            </Button>
            <div className="h-8 w-px bg-slate-200 mx-2" />
            <div className="flex items-center gap-3">
              <div className="text-right hidden sm:block">
                <p className="text-sm font-medium text-slate-900">Restaurante Gourmet</p>
                <p className="text-xs text-slate-500">Administrador</p>
              </div>
              <div className="h-10 w-10 rounded-full bg-orange-100 flex items-center justify-center text-orange-600 font-bold">
                RG
              </div>
            </div>
          </div>
        </header>

        {/* Dashboard Content */}
        <div className="flex-1 overflow-y-auto p-8 space-y-8">
          {/* Page Title & Actions */}
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
            <div>
              <h1 className="text-2xl font-bold text-slate-900">Dashboard de Performance</h1>
              <p className="text-slate-500">Bem-vindo de volta! Aqui está o que está acontecendo hoje.</p>
            </div>
            
            <div className="flex items-center gap-3">
              <Select defaultValue="30days">
                <SelectTrigger className="w-[180px] bg-white border-slate-200">
                  <Calendar className="mr-2 h-4 w-4 text-slate-400" />
                  <SelectValue placeholder="Período" />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="7days">Últimos 7 dias</SelectItem>
                  <SelectItem value="30days">Últimos 30 dias</SelectItem>
                  <SelectItem value="90days">Últimos 90 dias</SelectItem>
                  <SelectItem value="year">Este ano</SelectItem>
                </SelectContent>
              </Select>
              
              <Button variant="outline" className="bg-white border-slate-200 text-slate-600">
                <Filter className="mr-2 h-4 w-4" />
                Filtros
              </Button>
              
              <Button className="bg-orange-500 hover:bg-orange-600 text-white">
                <Download className="mr-2 h-4 w-4" />
                Exportar Relatório
              </Button>
            </div>
          </div>

          {/* KPI Cards */}
          <StatsCards />

          {/* Main Charts */}
          <SalesCharts />

          {/* Product & Channel Analysis */}
          <ProductAnalysis />

          {/* Cancellation Analysis */}
          <CancellationAnalysis />

          {/* Footer Info */}
          <div className="pt-8 border-t border-slate-200 text-center">
            <p className="text-sm text-slate-400">
              Dados atualizados em tempo real via API iFood • Última sincronização: Hoje, 14:30
            </p>
          </div>
        </div>
      </main>
    </div>
  );
};

export default Index;
