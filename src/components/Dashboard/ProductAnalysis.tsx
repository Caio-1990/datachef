import React from 'react';
import { 
  PieChart, 
  Pie, 
  Cell, 
  ResponsiveContainer, 
  Legend, 
  Tooltip 
} from 'recharts';
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Badge } from "@/components/ui/badge";

const channelData = [
  { name: 'iFood App', value: 65, color: '#ea1d2c' },
  { name: 'Site Próprio', value: 20, color: '#f97316' },
  { name: 'WhatsApp', value: 15, color: '#22c55e' },
];

const topProducts = [
  { name: 'Hambúrguer Gourmet', sales: 450, revenue: 'R$ 15.750,00', growth: '+12%' },
  { name: 'Batata Frita Especial', sales: 380, revenue: 'R$ 7.600,00', growth: '+5%' },
  { name: 'Combo Família', sales: 210, revenue: 'R$ 18.900,00', growth: '+18%' },
  { name: 'Refrigerante Lata', sales: 520, revenue: 'R$ 3.640,00', growth: '-2%' },
  { name: 'Sobremesa Brownie', sales: 145, revenue: 'R$ 2.175,00', growth: '+25%' },
];

export function ProductAnalysis() {
  return (
    <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-7">
      <Card className="col-span-3 border-none shadow-sm">
        <CardHeader>
          <CardTitle className="text-lg font-semibold text-slate-900">Vendas por Canal</CardTitle>
          <CardDescription>Distribuição de pedidos por plataforma</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="h-[300px] w-full">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={channelData}
                  cx="50%"
                  cy="50%"
                  innerRadius={60}
                  outerRadius={80}
                  paddingAngle={5}
                  dataKey="value"
                >
                  {channelData.map((entry, index) => (
                    <Cell key={`cell-${index}`} fill={entry.color} />
                  ))}
                </Pie>
                <Tooltip 
                  contentStyle={{ backgroundColor: '#fff', borderRadius: '8px', border: 'none', boxShadow: '0 4px 12px rgba(0,0,0,0.1)' }}
                />
                <Legend verticalAlign="bottom" height={36}/>
              </PieChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-4 space-y-2">
            {channelData.map((item) => (
              <div key={item.name} className="flex items-center justify-between text-sm">
                <div className="flex items-center gap-2">
                  <div className="w-3 h-3 rounded-full" style={{ backgroundColor: item.color }} />
                  <span className="text-slate-600">{item.name}</span>
                </div>
                <span className="font-semibold text-slate-900">{item.value}%</span>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>

      <Card className="col-span-4 border-none shadow-sm">
        <CardHeader>
          <CardTitle className="text-lg font-semibold text-slate-900">Top Produtos</CardTitle>
          <CardDescription>Produtos mais vendidos e performance</CardDescription>
        </CardHeader>
        <CardContent>
          <Table>
            <TableHeader>
              <TableRow className="hover:bg-transparent border-slate-100">
                <TableHead className="text-slate-500">Produto</TableHead>
                <TableHead className="text-slate-500 text-right">Vendas</TableHead>
                <TableHead className="text-slate-500 text-right">Receita</TableHead>
                <TableHead className="text-slate-500 text-right">Cresc.</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {topProducts.map((product) => (
                <TableRow key={product.name} className="border-slate-50 hover:bg-slate-50/50 transition-colors">
                  <TableCell className="font-medium text-slate-900">{product.name}</TableCell>
                  <TableCell className="text-right text-slate-600">{product.sales}</TableCell>
                  <TableCell className="text-right text-slate-600">{product.revenue}</TableCell>
                  <TableCell className="text-right">
                    <Badge variant="outline" className={product.growth.startsWith('+') ? "text-emerald-600 bg-emerald-50 border-emerald-100" : "text-rose-600 bg-rose-50 border-rose-100"}>
                      {product.growth}
                    </Badge>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
    </div>
  );
}
