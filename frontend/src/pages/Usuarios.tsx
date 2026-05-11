import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useAuth, type AuthUser } from "@/contexts/AuthContext";
import { useEffect, useState } from "react";
import { translateRole } from "@/utils/formatters";

const PERFIS = [
  {
    role: "dev_admin_global",
    podeVer: "Todos os módulos e todos os tenants",
    podeFazer: "Administração global, provisionamento e configuração da plataforma",
  },
  {
    role: "admin_tenant",
    podeVer: "Módulos do tenant e gestão de integrações",
    podeFazer: "Gerenciar usuários, permissões locais e credenciais do tenant",
  },
  {
    role: "diretoria",
    podeVer: "Dashboard executivo e análises financeiras",
    podeFazer: "Acompanhar resultados, definir metas e decisões estratégicas",
  },
  {
    role: "gerencia",
    podeVer: "Pedidos, vendas, cancelamentos e performance",
    podeFazer: "Ajustes táticos de operação e acompanhamento diário",
  },
  {
    role: "operacional",
    podeVer: "Visões operacionais restritas",
    podeFazer: "Monitorar execução diária e indicadores operacionais",
  },
] as const;

export default function UsuariosPage() {
  const { apiRequest } = useAuth();
  const [currentUser, setCurrentUser] = useState<AuthUser | null>(null);

  useEffect(() => {
    let mounted = true;
    const run = async () => {
      try {
        const response = await apiRequest<AuthUser>("/api/auth/me", undefined, { retryOn401: false });
        if (mounted) {
          setCurrentUser(response);
        }
      } catch {
        if (mounted) {
          setCurrentUser(null);
        }
      }
    };
    void run();
    return () => {
      mounted = false;
    };
  }, [apiRequest]);

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold text-slate-900">Usuarios e Perfis</h1>
      <Card className="border-none shadow-sm">
        <CardHeader>
          <CardTitle>Usuário logado atualmente</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid gap-2 text-sm text-slate-700">
            <p>
              <span className="font-medium text-slate-900">Nome:</span> {currentUser?.full_name ?? "Carregando..."}
            </p>
            <p>
              <span className="font-medium text-slate-900">E-mail:</span> {currentUser?.email ?? "Carregando..."}
            </p>
            <p>
              <span className="font-medium text-slate-900">Perfil:</span>{" "}
              {currentUser ? translateRole(currentUser.role) : "Carregando..."}
            </p>
          </div>
        </CardContent>
      </Card>
      <Card className="border-none shadow-sm">
        <CardHeader>
          <CardTitle>Perfis de acesso do sistema (sem CRUD por enquanto)</CardTitle>
        </CardHeader>
        <CardContent>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Perfil</TableHead>
                <TableHead>O que pode ver</TableHead>
                <TableHead>O que pode fazer</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {PERFIS.map((perfil) => (
                <TableRow key={perfil.role}>
                  <TableCell className="font-medium text-slate-900">{translateRole(perfil.role)}</TableCell>
                  <TableCell className="text-slate-600">{perfil.podeVer}</TableCell>
                  <TableCell className="text-slate-600">{perfil.podeFazer}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
    </div>
  );
}
