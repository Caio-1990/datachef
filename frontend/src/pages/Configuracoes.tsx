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
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useAuth } from "@/contexts/AuthContext";
import { useApiService } from "@/services/api";
import type { RoleDefinition, TenantRecord, TenantUser, UserRoleCode } from "@/types/api";
import { roleBadgeClassName, translateRole } from "@/utils/formatters";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { PasswordRequirementsList } from "@/components/auth/PasswordRequirementsList";
import { isPasswordValid } from "@/utils/passwordPolicy";
import { Bell, Building2, Lock, Pencil, Plus, Trash2, Users } from "lucide-react";
import { toast } from "sonner";

const TENANT_TEAM_ROLES: UserRoleCode[] = ["diretoria", "gerencia", "operacional"];

function RoleProfileBadge({ role }: { role: string }) {
  return (
    <Badge variant="outline" className={roleBadgeClassName(role)}>
      {translateRole(role)}
    </Badge>
  );
}

function slugify(value: string) {
  return value
    .toLowerCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 120);
}

function apiErrorMessage(err: unknown, fallback: string) {
  if (err instanceof Error && err.message) return err.message;
  return fallback;
}

const emptyTenantForm = {
  name: "",
  slug: "",
  admin_email: "",
  admin_name: "",
  admin_password: "",
};

const emptyUserForm = {
  email: "",
  full_name: "",
  password: "",
  role: "diretoria" as UserRoleCode,
};

const emptyUserEditForm = {
  full_name: "",
  role: "diretoria" as UserRoleCode,
  password: "",
};

export default function ConfiguracoesPage() {
  const { user } = useAuth();
  const api = useApiService();
  const isGlobal = user?.role === "dev_admin_global";
  const canManageUsers = isGlobal || user?.role === "admin_tenant";

  const [tenants, setTenants] = useState<TenantRecord[]>([]);
  const [users, setUsers] = useState<TenantUser[]>([]);
  const [roles, setRoles] = useState<RoleDefinition[]>([]);
  const [loadingTenants, setLoadingTenants] = useState(false);
  const [loadingUsers, setLoadingUsers] = useState(false);

  const [tenantDialogOpen, setTenantDialogOpen] = useState(false);
  const [tenantForm, setTenantForm] = useState(emptyTenantForm);
  const [tenantSubmitting, setTenantSubmitting] = useState(false);

  const [userDialogOpen, setUserDialogOpen] = useState(false);
  const [userForm, setUserForm] = useState(emptyUserForm);
  const [userSubmitting, setUserSubmitting] = useState(false);

  const [userEditDialogOpen, setUserEditDialogOpen] = useState(false);
  const [editingUser, setEditingUser] = useState<TenantUser | null>(null);
  const [userEditForm, setUserEditForm] = useState(emptyUserEditForm);
  const [userEditSubmitting, setUserEditSubmitting] = useState(false);

  const [pendingDelete, setPendingDelete] = useState<
    | { kind: "tenant"; id: string; label: string }
    | { kind: "user"; id: string; label: string }
    | null
  >(null);
  const [deleteSubmitting, setDeleteSubmitting] = useState(false);

  const creatableRoles = isGlobal
    ? roles
    : roles.filter((r) => TENANT_TEAM_ROLES.includes(r.code as UserRoleCode));

  const openCreateUserDialog = () => {
    const defaultRole = (creatableRoles[0]?.code ?? "diretoria") as UserRoleCode;
    setUserForm({ ...emptyUserForm, role: defaultRole });
    setUserDialogOpen(true);
  };

  const openEditUserDialog = (row: TenantUser) => {
    setEditingUser(row);
    setUserEditForm({
      full_name: row.full_name,
      role: row.role,
      password: "",
    });
    setUserEditDialogOpen(true);
  };

  const loadTenants = useCallback(async () => {
    if (!isGlobal) return;
    setLoadingTenants(true);
    try {
      const res = await api.fetchTenants();
      setTenants(res.tenants);
    } catch (err) {
      toast.error(apiErrorMessage(err, "Não foi possível carregar os tenants."));
    } finally {
      setLoadingTenants(false);
    }
  }, [api, isGlobal]);

  const loadUsers = useCallback(async () => {
    if (!canManageUsers) return;
    setLoadingUsers(true);
    try {
      const [usersRes, rolesRes] = await Promise.all([
        api.fetchTenantUsers(),
        api.fetchRoleDefinitions(),
      ]);
      setUsers(usersRes.users);
      setRoles(rolesRes.roles);
    } catch (err) {
      toast.error(apiErrorMessage(err, "Não foi possível carregar os usuários."));
    } finally {
      setLoadingUsers(false);
    }
  }, [api, canManageUsers]);

  useEffect(() => {
    void loadTenants();
  }, [loadTenants]);

  useEffect(() => {
    void loadUsers();
  }, [loadUsers]);

  const openCreateTenantDialog = () => {
    setTenantForm(emptyTenantForm);
    setTenantDialogOpen(true);
  };

  const handleCreateTenant = async (e: React.FormEvent) => {
    e.preventDefault();
    setTenantSubmitting(true);
    try {
      await api.createTenant(tenantForm);
      toast.success(`Tenant "${tenantForm.name}" criado com administrador ${tenantForm.admin_email}.`);
      setTenantDialogOpen(false);
      setTenantForm(emptyTenantForm);
      await loadTenants();
    } catch (err) {
      toast.error(apiErrorMessage(err, "Falha ao criar tenant."));
    } finally {
      setTenantSubmitting(false);
    }
  };

  const handleUpdateUser = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingUser) return;
    setUserEditSubmitting(true);
    try {
      const payload: {
        full_name: string;
        role?: UserRoleCode;
        password?: string;
      } = { full_name: userEditForm.full_name };
      if (editingUser.id !== user?.id) {
        payload.role = userEditForm.role;
      }
      if (userEditForm.password.trim()) {
        payload.password = userEditForm.password;
      }
      await api.updateTenantUser(editingUser.id, payload);
      toast.success("Usuário atualizado com sucesso.");
      setUserEditDialogOpen(false);
      setEditingUser(null);
      setUserEditForm(emptyUserEditForm);
      await loadUsers();
    } catch (err) {
      toast.error(apiErrorMessage(err, "Falha ao atualizar usuário."));
    } finally {
      setUserEditSubmitting(false);
    }
  };

  const handleCreateUser = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!userForm.role) {
      toast.error("Selecione um perfil.");
      return;
    }
    setUserSubmitting(true);
    try {
      await api.createTenantUser(userForm);
      toast.success("Usuário cadastrado com sucesso.");
      setUserDialogOpen(false);
      setUserForm(emptyUserForm);
      await loadUsers();
    } catch (err) {
      toast.error(apiErrorMessage(err, "Falha ao cadastrar usuário."));
    } finally {
      setUserSubmitting(false);
    }
  };

  const toggleUserActive = async (row: TenantUser) => {
    if (row.id === user?.id) {
      toast.error("Você não pode desativar a si mesmo.");
      return;
    }
    try {
      await api.updateTenantUser(row.id, { is_active: !row.is_active });
      toast.success(row.is_active ? "Usuário desativado." : "Usuário ativado.");
      await loadUsers();
    } catch (err) {
      toast.error(apiErrorMessage(err, "Não foi possível atualizar o usuário."));
    }
  };

  const canDeleteUser = (row: TenantUser) => {
    if (row.id === user?.id) return false;
    if (row.role === "admin_tenant" && !isGlobal) return false;
    return canManageUsers;
  };

  const handleConfirmDelete = async () => {
    if (!pendingDelete) return;
    setDeleteSubmitting(true);
    try {
      if (pendingDelete.kind === "tenant") {
        await api.deleteTenant(pendingDelete.id);
        toast.success("Tenant excluído com sucesso.");
        await loadTenants();
      } else {
        await api.deleteTenantUser(pendingDelete.id);
        toast.success("Usuário excluído com sucesso.");
        await loadUsers();
      }
    } catch (err) {
      toast.error(
        apiErrorMessage(
          err,
          pendingDelete.kind === "tenant"
            ? "Não foi possível excluir o tenant."
            : "Não foi possível excluir o usuário.",
        ),
      );
    } finally {
      setDeleteSubmitting(false);
      setPendingDelete(null);
    }
  };

  const defaultTab = isGlobal ? "tenants" : "users";

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Configurações</h1>
        <p className="text-slate-500">Gerencie tenants, usuários e perfis de acesso em um só lugar.</p>
      </div>

      <Tabs defaultValue={defaultTab} className="space-y-6">
        <TabsList className="h-auto flex-wrap gap-1 bg-slate-100 p-1">
          {isGlobal ? (
            <TabsTrigger value="tenants" className="gap-2 data-[state=active]:bg-white">
              <Building2 className="h-4 w-4" />
              Tenants
            </TabsTrigger>
          ) : null}
          {canManageUsers ? (
            <TabsTrigger value="users" className="gap-2 data-[state=active]:bg-white">
              <Users className="h-4 w-4" />
              Usuários
            </TabsTrigger>
          ) : null}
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
          <TabsContent value="tenants">
            <Card className="border-none shadow-sm">
              <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-3">
                <div>
                  <CardTitle>Tenants</CardTitle>
                  <CardDescription>Restaurantes cadastrados na plataforma.</CardDescription>
                </div>
                <Button
                  className="bg-orange-500 hover:bg-orange-600"
                  onClick={openCreateTenantDialog}
                >
                  <Plus className="mr-2 h-4 w-4" />
                  Novo Tenant
                </Button>
              </CardHeader>
              <CardContent>
                {loadingTenants ? (
                  <p className="text-sm text-slate-500">Carregando tenants…</p>
                ) : tenants.length === 0 ? (
                  <p className="text-sm text-slate-500">Nenhum tenant cadastrado.</p>
                ) : (
                  <Table>
                    <TableHeader>
                      <TableRow className="hover:bg-transparent border-slate-100">
                        <TableHead className="text-slate-500">Nome</TableHead>
                        <TableHead className="text-slate-500">Slug</TableHead>
                        <TableHead className="text-slate-500">Status</TableHead>
                        <TableHead className="text-right text-slate-500">Ações</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {tenants.map((t) => (
                        <TableRow key={t.id} className="border-slate-50">
                          <TableCell className="font-medium text-slate-900">{t.name}</TableCell>
                          <TableCell className="text-slate-600">{t.slug}</TableCell>
                          <TableCell>
                            <Badge
                              variant="outline"
                              className={
                                t.is_active
                                  ? "border-emerald-200 bg-emerald-50 text-emerald-700"
                                  : "border-slate-200 bg-slate-50 text-slate-600"
                              }
                            >
                              {t.is_active ? "Ativo" : "Inativo"}
                            </Badge>
                          </TableCell>
                          <TableCell className="text-right">
                            <Button
                              type="button"
                              variant="ghost"
                              size="icon"
                              className="text-red-600 hover:bg-red-50 hover:text-red-700"
                              aria-label={`Excluir tenant ${t.name}`}
                              onClick={() =>
                                setPendingDelete({ kind: "tenant", id: t.id, label: t.name })
                              }
                            >
                              <Trash2 className="h-4 w-4" />
                            </Button>
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                )}
              </CardContent>
            </Card>

            <Dialog
              open={tenantDialogOpen}
              onOpenChange={(open) => {
                setTenantDialogOpen(open);
                if (!open) {
                  setTenantForm(emptyTenantForm);
                }
              }}
            >
              <DialogContent className="sm:max-w-md">
                <DialogHeader>
                  <DialogTitle>Novo Tenant</DialogTitle>
                </DialogHeader>
                <form onSubmit={handleCreateTenant} className="space-y-4" autoComplete="off">
                  <div className="space-y-2">
                    <Label htmlFor="tenant-name">Nome do tenant</Label>
                    <Input
                      id="tenant-name"
                      value={tenantForm.name}
                      onChange={(e) => {
                        const name = e.target.value;
                        setTenantForm((f) => ({
                          ...f,
                          name,
                          slug: f.slug || slugify(name),
                        }));
                      }}
                      required
                      autoComplete="off"
                    />
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="tenant-slug">Slug</Label>
                    <Input
                      id="tenant-slug"
                      value={tenantForm.slug}
                      onChange={(e) => setTenantForm((f) => ({ ...f, slug: slugify(e.target.value) }))}
                      required
                      pattern="^[a-z0-9-]+$"
                      placeholder="meu-restaurante"
                      autoComplete="off"
                    />
                  </div>
                  <div className="border-t border-slate-100 pt-2">
                    <p className="text-sm font-medium text-slate-700">Administrador do tenant</p>
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="admin-name">Nome do admin</Label>
                    <Input
                      id="admin-name"
                      value={tenantForm.admin_name}
                      onChange={(e) => setTenantForm((f) => ({ ...f, admin_name: e.target.value }))}
                      required
                      autoComplete="off"
                    />
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="admin-email">E-mail do admin</Label>
                    <Input
                      id="admin-email"
                      type="email"
                      value={tenantForm.admin_email}
                      onChange={(e) => setTenantForm((f) => ({ ...f, admin_email: e.target.value }))}
                      required
                      autoComplete="off"
                    />
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="admin-password">Senha do admin</Label>
                    <Input
                      id="admin-password"
                      type="password"
                      value={tenantForm.admin_password}
                      onChange={(e) => setTenantForm((f) => ({ ...f, admin_password: e.target.value }))}
                      required
                      autoComplete="new-password"
                    />
                    <PasswordRequirementsList password={tenantForm.admin_password} />
                  </div>
                  <DialogFooter>
                    <Button type="button" variant="outline" onClick={() => setTenantDialogOpen(false)}>
                      Cancelar
                    </Button>
                    <Button
                      type="submit"
                      className="bg-orange-500 hover:bg-orange-600"
                      disabled={tenantSubmitting || !isPasswordValid(tenantForm.admin_password)}
                    >
                      {tenantSubmitting ? "Salvando…" : "Criar tenant"}
                    </Button>
                  </DialogFooter>
                </form>
              </DialogContent>
            </Dialog>
          </TabsContent>
        ) : null}

        {canManageUsers ? (
          <TabsContent value="users">
            <Card className="border-none shadow-sm">
              <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-3">
                <div>
                  <CardTitle>Usuários</CardTitle>
                  <CardDescription>
                    Cadastre usuários e defina o perfil de acesso de cada um.
                  </CardDescription>
                </div>
                <Button
                  className="bg-orange-500 hover:bg-orange-600"
                  onClick={openCreateUserDialog}
                >
                  <Plus className="mr-2 h-4 w-4" />
                  Novo Usuário
                </Button>
              </CardHeader>
              <CardContent>
                {loadingUsers ? (
                  <p className="text-sm text-slate-500">Carregando usuários…</p>
                ) : users.length === 0 ? (
                  <p className="text-sm text-slate-500">Nenhum usuário cadastrado.</p>
                ) : (
                  <Table>
                    <TableHeader>
                      <TableRow className="hover:bg-transparent border-slate-100">
                        <TableHead className="text-slate-500">Nome</TableHead>
                        <TableHead className="text-slate-500">E-mail</TableHead>
                        <TableHead className="text-slate-500">Perfil</TableHead>
                        <TableHead className="text-slate-500">Status</TableHead>
                        <TableHead className="text-right text-slate-500">Ações</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {users.map((row) => (
                        <TableRow key={row.id} className="border-slate-50">
                          <TableCell className="font-medium text-slate-900">{row.full_name}</TableCell>
                          <TableCell className="text-slate-600">{row.email}</TableCell>
                          <TableCell>
                            <RoleProfileBadge role={row.role} />
                          </TableCell>
                          <TableCell>
                            <Badge
                              variant="outline"
                              className={
                                row.is_active
                                  ? "border-emerald-200 bg-emerald-50 text-emerald-700"
                                  : "border-slate-200 bg-slate-50 text-slate-600"
                              }
                            >
                              {row.is_active ? "Ativo" : "Inativo"}
                            </Badge>
                          </TableCell>
                          <TableCell className="text-right">
                            <div className="flex items-center justify-end gap-1">
                              <Button
                                variant="outline"
                                size="sm"
                                onClick={() => openEditUserDialog(row)}
                              >
                                <Pencil className="mr-1 h-3.5 w-3.5" />
                                Editar
                              </Button>
                              {TENANT_TEAM_ROLES.includes(row.role) ? (
                                <Button
                                  variant="outline"
                                  size="sm"
                                  disabled={row.id === user?.id}
                                  onClick={() => void toggleUserActive(row)}
                                >
                                  {row.is_active ? "Desativar" : "Ativar"}
                                </Button>
                              ) : null}
                              {canDeleteUser(row) ? (
                                <Button
                                  type="button"
                                  variant="ghost"
                                  size="icon"
                                  className="text-red-600 hover:bg-red-50 hover:text-red-700"
                                  aria-label={`Excluir usuário ${row.full_name}`}
                                  onClick={() =>
                                    setPendingDelete({
                                      kind: "user",
                                      id: row.id,
                                      label: row.full_name,
                                    })
                                  }
                                >
                                  <Trash2 className="h-4 w-4" />
                                </Button>
                              ) : null}
                            </div>
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                )}
              </CardContent>
            </Card>

            <Dialog open={userDialogOpen} onOpenChange={setUserDialogOpen}>
              <DialogContent className="sm:max-w-md">
                <DialogHeader>
                  <DialogTitle>Novo Usuário</DialogTitle>
                </DialogHeader>
                <form onSubmit={handleCreateUser} className="space-y-4" autoComplete="off">
                  <div className="space-y-2">
                    <Label htmlFor="user-full-name">Nome completo</Label>
                    <Input
                      id="user-full-name"
                      value={userForm.full_name}
                      onChange={(e) => setUserForm((f) => ({ ...f, full_name: e.target.value }))}
                      required
                      autoComplete="off"
                    />
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="user-email">E-mail</Label>
                    <Input
                      id="user-email"
                      type="email"
                      value={userForm.email}
                      onChange={(e) => setUserForm((f) => ({ ...f, email: e.target.value }))}
                      required
                      autoComplete="off"
                    />
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="user-role">Perfil</Label>
                    <Select
                      value={userForm.role}
                      onValueChange={(v) => setUserForm((f) => ({ ...f, role: v as UserRoleCode }))}
                    >
                      <SelectTrigger id="user-role">
                        <SelectValue placeholder="Selecione o perfil *" />
                      </SelectTrigger>
                      <SelectContent>
                        {creatableRoles.map((role) => (
                          <SelectItem key={role.code} value={role.code}>
                            {role.name}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="user-password">Senha</Label>
                    <Input
                      id="user-password"
                      type="password"
                      value={userForm.password}
                      onChange={(e) => setUserForm((f) => ({ ...f, password: e.target.value }))}
                      required
                      autoComplete="new-password"
                    />
                    <PasswordRequirementsList password={userForm.password} />
                  </div>
                  <DialogFooter>
                    <Button type="button" variant="outline" onClick={() => setUserDialogOpen(false)}>
                      Cancelar
                    </Button>
                    <Button
                      type="submit"
                      className="bg-orange-500 hover:bg-orange-600"
                      disabled={
                        userSubmitting || creatableRoles.length === 0 || !isPasswordValid(userForm.password)
                      }
                    >
                      {userSubmitting ? "Salvando…" : "Criar usuário"}
                    </Button>
                  </DialogFooter>
                </form>
              </DialogContent>
            </Dialog>

            <Dialog
              open={userEditDialogOpen}
              onOpenChange={(open) => {
                setUserEditDialogOpen(open);
                if (!open) {
                  setEditingUser(null);
                  setUserEditForm(emptyUserEditForm);
                }
              }}
            >
              <DialogContent className="sm:max-w-md">
                <DialogHeader>
                  <DialogTitle>Editar usuário</DialogTitle>
                </DialogHeader>
                {editingUser ? (
                  <form onSubmit={handleUpdateUser} className="space-y-4" autoComplete="off">
                    <div className="space-y-2">
                      <Label htmlFor="edit-user-email">E-mail</Label>
                      <Input id="edit-user-email" type="email" value={editingUser.email} disabled />
                    </div>
                    <div className="space-y-2">
                      <Label htmlFor="edit-user-full-name">Nome completo</Label>
                      <Input
                        id="edit-user-full-name"
                        value={userEditForm.full_name}
                        onChange={(e) => setUserEditForm((f) => ({ ...f, full_name: e.target.value }))}
                        required
                      />
                    </div>
                    <div className="space-y-2">
                      <Label htmlFor="edit-user-role">Perfil</Label>
                      <Select
                        value={userEditForm.role}
                        onValueChange={(v) => setUserEditForm((f) => ({ ...f, role: v as UserRoleCode }))}
                        disabled={editingUser.id === user?.id}
                      >
                        <SelectTrigger id="edit-user-role">
                          <SelectValue placeholder="Selecione o perfil" />
                        </SelectTrigger>
                        <SelectContent>
                          {creatableRoles.map((role) => (
                            <SelectItem key={role.code} value={role.code}>
                              {role.name}
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                      {editingUser.id === user?.id ? (
                        <p className="text-xs text-slate-500">Você não pode alterar o próprio perfil.</p>
                      ) : null}
                    </div>
                    <div className="space-y-2">
                      <Label htmlFor="edit-user-password">Nova senha (opcional)</Label>
                      <Input
                        id="edit-user-password"
                        type="password"
                        value={userEditForm.password}
                        onChange={(e) => setUserEditForm((f) => ({ ...f, password: e.target.value }))}
                        placeholder="Deixe em branco para manter"
                        autoComplete="new-password"
                      />
                      {userEditForm.password ? (
                        <PasswordRequirementsList password={userEditForm.password} />
                      ) : null}
                    </div>
                    <DialogFooter>
                      <Button type="button" variant="outline" onClick={() => setUserEditDialogOpen(false)}>
                        Cancelar
                      </Button>
                      <Button
                        type="submit"
                        className="bg-orange-500 hover:bg-orange-600"
                        disabled={
                          userEditSubmitting ||
                          (userEditForm.password.trim().length > 0 &&
                            !isPasswordValid(userEditForm.password))
                        }
                      >
                        {userEditSubmitting ? "Salvando…" : "Salvar alterações"}
                      </Button>
                    </DialogFooter>
                  </form>
                ) : null}
              </DialogContent>
            </Dialog>
          </TabsContent>
        ) : null}

        <TabsContent value="notifications">
          <Card className="border-none shadow-sm">
            <CardHeader>
              <CardTitle>Notificações</CardTitle>
              <CardDescription>Preferências de alertas e e-mail — em breve (Fase 2).</CardDescription>
            </CardHeader>
            <CardContent>
              <p className="text-sm text-slate-500">
                Configure alertas de integração, metas de logística e resumos periódicos.
              </p>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="security">
          <Card className="border-none shadow-sm">
            <CardHeader>
              <CardTitle>Segurança</CardTitle>
              <CardDescription>Políticas de senha, sessão e MFA — em breve (Fase 2).</CardDescription>
            </CardHeader>
            <CardContent className="space-y-2 text-sm text-slate-600">
              <p>Sessão: JWT com refresh em cookie HttpOnly (produção).</p>
              <p>Rate limit e lockout de login ativos.</p>
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>

      <AlertDialog
        open={pendingDelete !== null}
        onOpenChange={(open) => {
          if (!open && !deleteSubmitting) setPendingDelete(null);
        }}
      >
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Confirmar exclusão</AlertDialogTitle>
            <AlertDialogDescription>
              Tem certeza que deseja excluir{" "}
              <span className="font-medium text-slate-900">{pendingDelete?.label}</span>?
              {pendingDelete?.kind === "tenant"
                ? " Todos os usuários e dados operacionais deste tenant serão removidos permanentemente."
                : " Esta ação não pode ser desfeita."}
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel disabled={deleteSubmitting}>Cancelar</AlertDialogCancel>
            <AlertDialogAction
              className="bg-red-600 hover:bg-red-700"
              disabled={deleteSubmitting}
              onClick={(e) => {
                e.preventDefault();
                void handleConfirmDelete();
              }}
            >
              {deleteSubmitting ? "Excluindo…" : "Excluir"}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  );
}
