import { useCallback, useEffect, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useAuth, type UserRole } from "@/contexts/AuthContext";
import { useApiService } from "@/services/api";
import type { RoleDefinition, TenantRecord, TenantUser, TenantUserRole } from "@/types/api";
import { translateRole } from "@/utils/formatters";
import { Bell, Building2, Lock, Plus, Shield, Users } from "lucide-react";
import { toast } from "sonner";

const PERMISSION_LABELS: Record<string, string> = {
  "tenant:create": "Criar tenants",
  "user:manage": "Gerenciar usuários",
  "dashboard:view": "Visualizar dashboards",
  "operations:view": "Visualizar operações",
  "system:admin": "Administração global",
};

const ROLE_ACCENT: Record<string, string> = {
  admin_tenant: "border-l-orange-500",
  diretoria: "border-l-violet-500",
  gerencia: "border-l-blue-500",
  operacional: "border-l-emerald-500",
};

function slugify(value: string) {
  return value
    .toLowerCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 120);
}

export default function ConfiguracoesPage() {
  const { user } = useAuth();
  const api = useApiService();
  const isGlobal = user?.role === "dev_admin_global";

  const [tenants, setTenants] = useState<TenantRecord[]>([]);
  const [users, setUsers] = useState<TenantUser[]>([]);
  const [roles, setRoles] = useState<RoleDefinition[]>([]);
  const [loading, setLoading] = useState(true);

  const [tenantForm, setTenantForm] = useState({
    name: "",
    slug: "",
    admin_email: "",
    admin_full_name: "",
    admin_password: "",
  });

  const [userFormOpen, setUserFormOpen] = useState(false);
  const [userForm, setUserForm] = useState({
    email: "",
    full_name: "",
    password: "",
    role: "diretoria" as TenantUserRole,
  });

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [usersRes, rolesRes] = await Promise.all([api.fetchTenantUsers(), api.fetchRoleDefinitions()]);
      setUsers(usersRes.users);
      setRoles(rolesRes.roles);
      if (isGlobal) {
        const tenantsRes = await api.fetchTenants();
        setTenants(tenantsRes.tenants);
      }
    } catch {
      toast.error("Não foi possível carregar as configurações.");
    } finally {
      setLoading(false);
    }
  }, [api, isGlobal]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleProvisionTenant = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const result = await api.provisionTenant(tenantForm);
      toast.success(`Tenant "${result.tenant.name}" criado com administrador ${result.admin_email}`);
      setTenantForm({ name: "", slug: "", admin_email: "", admin_full_name: "", admin_password: "" });
      await loadData();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Falha ao provisionar tenant.");
    }
  };

  const handleCreateUser = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.createTenantUser(userForm);
      toast.success("Usuário cadastrado.");
      setUserFormOpen(false);
      setUserForm({ email: "", full_name: "", password: "", role: "diretoria" });
      await loadData();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Falha ao cadastrar usuário.");
    }
  };

  const toggleUserActive = async (row: TenantUser) => {
    if (row.id === user?.id) {
      toast.error("Você não pode desativar a si mesmo.");
      return;
    }
    try {
      await api.updateTenantUser(row.id, { is_active: !row.is_active });
      await loadData();
    } catch {
      toast.error("Não foi possível atualizar o usuário.");
    }
  };

  const defaultTab = isGlobal ? "tenants" : "users";

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Configurações</h1>
        <p className="text-slate-500">Gerencie usuários, permissões e preferências do sistema.</p>
      </div>

      <Tabs defaultValue={defaultTab} className="space-y-6">
        <TabsList className="bg-slate-100 p-1 h-auto flex-wrap">
          {isGlobal ? (
            <TabsTrigger value="tenants" className="gap-2 data-[state=active]:bg-white">
              <Building2 className="h-4 w-4" />
              Tenants
            </TabsTrigger>
          ) : null}
          <TabsTrigger value="users" className="gap-2 data-[state=active]:bg-white">
            <Users className="h-4 w-4" />
            Usuários
          </TabsTrigger>
          <TabsTrigger value="roles" className="gap-2 data-[state=active]:bg-white">
            <Shield className="h-4 w-4" />
            Funções e Permissões
          </TabsTrigger>
          <TabsTrigger value="notifications" className="gap-2 data-[state=active]:bg-white">
            <Bell className="h-4 w-4" />
            Notificações
          </TabsTrigger>
          <TabsTrigger value="security" className="gap-2 data-[state=active]:bg-white">
            <Lock className="h-4 w-4" />
            Segurança
          </TabsTrigger>
        </TabsList>

        {isGlobal ? (
          <TabsContent value="tenants" className="space-y-6">
            <Card className="border-none shadow-sm">
              <CardHeader>
                <CardTitle>Novo tenant + administrador</CardTitle>
                <CardDescription>
                  Cadastre o restaurante e o usuário Administrador que gerenciará a equipe interna.
                </CardDescription>
              </CardHeader>
              <CardContent>
                <form onSubmit={handleProvisionTenant} className="grid gap-4 md:grid-cols-2">
                  <div>
                    <Label>Nome do restaurante</Label>
                    <Input
                      value={tenantForm.name}
                      onChange={(e) => {
                        const name = e.target.value;
                        setTenantForm((f) => ({ ...f, name, slug: f.slug || slugify(name) }));
                      }}
                      required
                    />
                  </div>
                  <div>
                    <Label>Slug (identificador)</Label>
                    <Input
                      value={tenantForm.slug}
                      onChange={(e) => setTenantForm((f) => ({ ...f, slug: slugify(e.target.value) }))}
                      required
                      pattern="^[a-z0-9-]+$"
                    />
                  </div>
                  <div>
                    <Label>Nome do administrador</Label>
                    <Input
                      value={tenantForm.admin_full_name}
                      onChange={(e) => setTenantForm((f) => ({ ...f, admin_full_name: e.target.value }))}
                      required
                    />
                  </div>
                  <div>
                    <Label>E-mail do administrador</Label>
                    <Input
                      type="email"
                      value={tenantForm.admin_email}
                      onChange={(e) => setTenantForm((f) => ({ ...f, admin_email: e.target.value }))}
                      required
                    />
                  </div>
                  <div className="md:col-span-2">
                    <Label>Senha inicial</Label>
                    <Input
                      type="password"
                      minLength={8}
                      value={tenantForm.admin_password}
                      onChange={(e) => setTenantForm((f) => ({ ...f, admin_password: e.target.value }))}
                      required
                    />
                  </div>
                  <div className="md:col-span-2">
                    <Button type="submit" className="bg-orange-500 hover:bg-orange-600">
                      Provisionar tenant
                    </Button>
                  </div>
                </form>
              </CardContent>
            </Card>

            <Card className="border-none shadow-sm">
              <CardHeader>
                <CardTitle>Tenants cadastrados</CardTitle>
              </CardHeader>
              <CardContent>
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Nome</TableHead>
                      <TableHead>Slug</TableHead>
                      <TableHead>Status</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {tenants.map((t) => (
                      <TableRow key={t.id}>
                        <TableCell className="font-medium">{t.name}</TableCell>
                        <TableCell className="text-slate-600">{t.slug}</TableCell>
                        <TableCell>
                          <Badge variant={t.is_active ? "default" : "secondary"}>
                            {t.is_active ? "Ativo" : "Inativo"}
                          </Badge>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </CardContent>
            </Card>
          </TabsContent>
        ) : null}

        <TabsContent value="users">
          <Card className="border-none shadow-sm">
            <CardHeader className="flex flex-row items-center justify-between">
              <div>
                <CardTitle>Usuários do tenant</CardTitle>
                <CardDescription>Cadastre Diretoria, Gerência e Operacional.</CardDescription>
              </div>
              <Dialog open={userFormOpen} onOpenChange={setUserFormOpen}>
                <DialogTrigger asChild>
                  <Button className="bg-orange-500 hover:bg-orange-600">
                    <Plus className="h-4 w-4 mr-2" />
                    Novo usuário
                  </Button>
                </DialogTrigger>
                <DialogContent>
                  <DialogHeader>
                    <DialogTitle>Novo usuário</DialogTitle>
                  </DialogHeader>
                  <form onSubmit={handleCreateUser} className="space-y-4">
                    <div>
                      <Label>Nome completo</Label>
                      <Input
                        value={userForm.full_name}
                        onChange={(e) => setUserForm((f) => ({ ...f, full_name: e.target.value }))}
                        required
                      />
                    </div>
                    <div>
                      <Label>E-mail</Label>
                      <Input
                        type="email"
                        value={userForm.email}
                        onChange={(e) => setUserForm((f) => ({ ...f, email: e.target.value }))}
                        required
                      />
                    </div>
                    <div>
                      <Label>Perfil</Label>
                      <Select
                        value={userForm.role}
                        onValueChange={(v) => setUserForm((f) => ({ ...f, role: v as TenantUserRole }))}
                      >
                        <SelectTrigger>
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectItem value="diretoria">Diretoria</SelectItem>
                          <SelectItem value="gerencia">Gerência</SelectItem>
                          <SelectItem value="operacional">Operacional</SelectItem>
                        </SelectContent>
                      </Select>
                    </div>
                    <div>
                      <Label>Senha inicial</Label>
                      <Input
                        type="password"
                        minLength={8}
                        value={userForm.password}
                        onChange={(e) => setUserForm((f) => ({ ...f, password: e.target.value }))}
                        required
                      />
                    </div>
                    <DialogFooter>
                      <Button type="submit" className="bg-orange-500 hover:bg-orange-600">
                        Salvar
                      </Button>
                    </DialogFooter>
                  </form>
                </DialogContent>
              </Dialog>
            </CardHeader>
            <CardContent>
              {loading ? (
                <p className="text-sm text-slate-500">Carregando…</p>
              ) : (
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Nome</TableHead>
                      <TableHead>E-mail</TableHead>
                      <TableHead>Perfil</TableHead>
                      <TableHead>Status</TableHead>
                      <TableHead className="text-right">Ações</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {users.map((row) => (
                      <TableRow key={row.id}>
                        <TableCell className="font-medium">{row.full_name}</TableCell>
                        <TableCell>{row.email}</TableCell>
                        <TableCell>{translateRole(row.role as UserRole)}</TableCell>
                        <TableCell>
                          <Badge variant={row.is_active ? "default" : "secondary"}>
                            {row.is_active ? "Ativo" : "Inativo"}
                          </Badge>
                        </TableCell>
                        <TableCell className="text-right">
                          {row.role !== "dev_admin_global" && row.role !== "admin_tenant" ? (
                            <Button
                              variant="outline"
                              size="sm"
                              disabled={row.id === user?.id}
                              onClick={() => void toggleUserActive(row)}
                            >
                              {row.is_active ? "Desativar" : "Ativar"}
                            </Button>
                          ) : (
                            <span className="text-xs text-slate-400">—</span>
                          )}
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="roles">
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {roles.map((role) => (
              <Card
                key={role.code}
                className={`border-none shadow-sm overflow-hidden border-l-4 ${ROLE_ACCENT[role.code] ?? "border-l-slate-300"}`}
              >
                <CardHeader>
                  <CardTitle className="text-lg">{role.name}</CardTitle>
                  <CardDescription>Permissões padrão para esta função.</CardDescription>
                </CardHeader>
                <CardContent className="space-y-3">
                  {role.permissions.map((perm) => (
                    <div key={perm} className="flex items-center justify-between gap-2 text-sm">
                      <span className="text-slate-600">{PERMISSION_LABELS[perm] ?? perm}</span>
                      <Switch checked disabled />
                    </div>
                  ))}
                  <Button variant="outline" className="w-full mt-2" disabled>
                    Editar permissões
                  </Button>
                  <p className="text-xs text-slate-400 text-center">
                    Permissões definidas no código (RBAC). Customização granular em versão futura.
                  </p>
                </CardContent>
              </Card>
            ))}
          </div>
        </TabsContent>

        <TabsContent value="notifications">
          <Card className="border-none shadow-sm">
            <CardHeader>
              <CardTitle>Notificações</CardTitle>
              <CardDescription>Preferências de alertas e e-mail — em breve.</CardDescription>
            </CardHeader>
            <CardContent>
              <p className="text-sm text-slate-500">
                Esta seção será usada para configurar alertas de integração, metas de logística e resumos
                periódicos.
              </p>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="security">
          <Card className="border-none shadow-sm">
            <CardHeader>
              <CardTitle>Segurança</CardTitle>
              <CardDescription>Políticas de senha, sessão e MFA — em breve.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-2 text-sm text-slate-600">
              <p>Sessão: JWT com refresh em cookie HttpOnly (produção).</p>
              <p>Rate limit ativo em login e APIs principais.</p>
              <p>MFA/2FA: planejado para hardening enterprise.</p>
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  );
}
