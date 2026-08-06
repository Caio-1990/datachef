import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import type { MyPermissionsResponse } from "@/types/api";
import { ApiHttpError, formatApiDetail } from "@/utils/apiHttpError";
import { fallbackPermissionsForRole } from "@/utils/fallbackPermissions";

type UserRole =
  | "dev_admin_global"
  | "admin_tenant"
  | "diretoria"
  | "gerencia"
  | "operacional";

type AuthUser = {
  id: string;
  email: string;
  full_name: string;
  tenant_id: string;
  role: UserRole;
  must_change_password: boolean;
};

type LoginPayload = {
  access_token: string;
  refresh_token?: string;
  token_type: string;
  must_change_password?: boolean;
};

type RequestOptions = {
  skipAuth?: boolean;
  retryOn401?: boolean;
  accessTokenOverride?: string;
};

type AuthContextValue = {
  user: AuthUser | null;
  accessToken: string | null;
  permissions: MyPermissionsResponse | null;
  isAuthenticated: boolean;
  mustChangePassword: boolean;
  isAppLoading: boolean;
  globalError: string | null;
  setGlobalError: (error: string | null) => void;
  login: (email: string, password: string) => Promise<AuthUser>;
  changePassword: (currentPassword: string, newPassword: string) => Promise<AuthUser>;
  logout: () => Promise<void>;
  apiRequest: <T = unknown>(path: string, init?: RequestInit, options?: RequestOptions) => Promise<T>;
};

const AuthContext = createContext<AuthContextValue | null>(null);
const REFRESH_STORAGE_KEY = "refresh_token";
const isDev = import.meta.env.DEV;

const CREDENTIALS: RequestCredentials = "include";

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [accessToken, setAccessToken] = useState<string | null>(null);
  const [permissions, setPermissions] = useState<MyPermissionsResponse | null>(null);
  const [isAppLoading, setIsAppLoading] = useState(true);
  const [globalError, setGlobalError] = useState<string | null>(null);
  const refreshInFlightRef = useRef<Promise<string | null> | null>(null);

  const clearAuth = useCallback(() => {
    setUser(null);
    setAccessToken(null);
    setPermissions(null);
    if (isDev) {
      sessionStorage.removeItem(REFRESH_STORAGE_KEY);
    }
  }, []);

  const refreshAccessToken = useCallback(async (): Promise<string | null> => {
    if (refreshInFlightRef.current) {
      return refreshInFlightRef.current;
    }
    const refreshToken = isDev ? sessionStorage.getItem(REFRESH_STORAGE_KEY) : null;
    if (isDev && !refreshToken) {
      return null;
    }
    refreshInFlightRef.current = (async () => {
      try {
        const response = await fetch("/api/auth/refresh", {
          method: "POST",
          headers: refreshToken ? { "Content-Type": "application/json" } : undefined,
          body: refreshToken ? JSON.stringify({ refresh_token: refreshToken }) : undefined,
          mode: "cors",
          credentials: CREDENTIALS,
        });
        if (!response.ok) {
          return null;
        }
        const payload = (await response.json()) as LoginPayload;
        setAccessToken(payload.access_token);
        return payload.access_token;
      } catch {
        return null;
      } finally {
        refreshInFlightRef.current = null;
      }
    })();
    return refreshInFlightRef.current;
  }, []);

  const apiRequest = useCallback(
    async <T,>(path: string, init?: RequestInit, options?: RequestOptions): Promise<T> => {
      const skipAuth = options?.skipAuth ?? false;
      const retryOn401 = options?.retryOn401 ?? true;
      const accessTokenForRequest = options?.accessTokenOverride ?? accessToken;
      const headers = new Headers(init?.headers ?? {});
      if (!skipAuth && accessTokenForRequest) {
        headers.set("Authorization", `Bearer ${accessTokenForRequest}`);
      }
      // FormData precisa do boundary definido pelo browser — não forçar JSON.
      if (init?.body && !(init.body instanceof FormData) && !headers.has("Content-Type")) {
        headers.set("Content-Type", "application/json");
      }

      const response = await fetch(path, {
        ...init,
        headers,
        mode: init?.mode ?? "cors",
        credentials: CREDENTIALS,
      });
      if (response.status === 401 && !skipAuth && retryOn401) {
        const refreshedToken = await refreshAccessToken();
        if (!refreshedToken) {
          clearAuth();
          throw new Error("Sessao expirada. Faca login novamente.");
        }
        return apiRequest<T>(path, init, {
          ...options,
          retryOn401: false,
          accessTokenOverride: refreshedToken,
        });
      }

      if (!response.ok) {
        let rawDetail: unknown;
        try {
          const payload = (await response.json()) as { detail?: unknown };
          rawDetail = payload?.detail;
        } catch {
          rawDetail = undefined;
        }
        const message = formatApiDetail(rawDetail, `Erro HTTP ${response.status}`);
        throw new ApiHttpError(response.status, message, rawDetail);
      }

      if (response.status === 204) {
        return undefined as T;
      }
      return (await response.json()) as T;
    },
    [accessToken, clearAuth, refreshAccessToken],
  );

  const apiRequestRef = useRef(apiRequest);
  apiRequestRef.current = apiRequest;

  const fetchCurrentUser = useCallback(async (token: string): Promise<AuthUser> => {
    return apiRequestRef.current<AuthUser>("/api/auth/me", undefined, {
      retryOn401: false,
      accessTokenOverride: token,
    });
  }, []);

  const loadPermissions = useCallback(async (token: string, roleHint?: string) => {
    try {
      const response = await apiRequestRef.current<MyPermissionsResponse>("/api/permissions/me", undefined, {
        accessTokenOverride: token,
        retryOn401: false,
      });
      setPermissions(response);
    } catch {
      if (roleHint) {
        setPermissions(fallbackPermissionsForRole(roleHint));
        return;
      }
      throw new Error("Nao foi possivel carregar permissoes de acesso.");
    }
  }, []);

  const establishSession = useCallback(
    async (token: string) => {
      const currentUser = await fetchCurrentUser(token);
      setUser(currentUser);
      await loadPermissions(token, currentUser.role);
      return currentUser;
    },
    [fetchCurrentUser, loadPermissions],
  );

  const bootstrap = useCallback(async () => {
    setGlobalError(null);
    setIsAppLoading(true);
    try {
      const tokenToUse = await refreshAccessToken();
      if (!tokenToUse) {
        clearAuth();
        return;
      }
      await establishSession(tokenToUse);
    } catch {
      clearAuth();
    } finally {
      setIsAppLoading(false);
    }
  }, [clearAuth, establishSession, refreshAccessToken]);

  useEffect(() => {
    void bootstrap();
  }, [bootstrap]);

  const login = useCallback(
    async (email: string, password: string): Promise<AuthUser> => {
      setIsAppLoading(true);
      setGlobalError(null);
      try {
        const payload = await apiRequest<LoginPayload>(
          "/api/auth/login",
          {
            method: "POST",
            body: JSON.stringify({ email, password }),
          },
          { skipAuth: true, retryOn401: false },
        );
        setAccessToken(payload.access_token);
        if (isDev && payload.refresh_token) {
          sessionStorage.setItem(REFRESH_STORAGE_KEY, payload.refresh_token);
        }
        return await establishSession(payload.access_token);
      } finally {
        setIsAppLoading(false);
      }
    },
    [apiRequest, establishSession],
  );

  const changePassword = useCallback(
    async (currentPassword: string, newPassword: string): Promise<AuthUser> => {
      const updatedUser = await apiRequest<AuthUser>(
        "/api/auth/change-password",
        {
          method: "POST",
          body: JSON.stringify({
            current_password: currentPassword,
            new_password: newPassword,
          }),
        },
        { retryOn401: false },
      );

      const refreshedToken = await refreshAccessToken();
      if (refreshedToken) {
        return await establishSession(refreshedToken);
      }

      setUser(updatedUser);
      if (accessToken) {
        await loadPermissions(accessToken);
      }
      return updatedUser;
    },
    [accessToken, apiRequest, establishSession, loadPermissions, refreshAccessToken],
  );

  const logout = useCallback(async () => {
    try {
      await apiRequest("/api/auth/logout", { method: "POST" }, { retryOn401: false });
    } catch {
      // ignora falha no logout remoto
    } finally {
      clearAuth();
    }
  }, [apiRequest, clearAuth]);

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      accessToken,
      permissions,
      isAuthenticated: Boolean(user && accessToken),
      mustChangePassword: Boolean(user?.must_change_password),
      isAppLoading,
      globalError,
      setGlobalError,
      login,
      changePassword,
      logout,
      apiRequest,
    }),
    [
      accessToken,
      apiRequest,
      changePassword,
      globalError,
      isAppLoading,
      login,
      logout,
      permissions,
      user,
    ],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth deve ser usado dentro de AuthProvider.");
  }
  return context;
}

export function getRoleLabel(role: UserRole) {
  const roleLabels: Record<UserRole, string> = {
    dev_admin_global: "Dev Admin Global",
    admin_tenant: "Admin Tenant",
    diretoria: "Diretoria",
    gerencia: "Gerencia",
    operacional: "Operacional",
  };
  return roleLabels[role];
}

export type { UserRole, AuthUser };
