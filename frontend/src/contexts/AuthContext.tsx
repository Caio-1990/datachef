import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";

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
};

type LoginPayload = {
  access_token: string;
  refresh_token?: string;
  token_type: string;
};

type RequestOptions = {
  skipAuth?: boolean;
  retryOn401?: boolean;
  accessTokenOverride?: string;
};

type AuthContextValue = {
  user: AuthUser | null;
  accessToken: string | null;
  isAuthenticated: boolean;
  isAppLoading: boolean;
  globalError: string | null;
  setGlobalError: (error: string | null) => void;
  login: (email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  apiRequest: <T = unknown>(path: string, init?: RequestInit, options?: RequestOptions) => Promise<T>;
};

const AuthContext = createContext<AuthContextValue | null>(null);
const REFRESH_STORAGE_KEY = "refresh_token";
const isDev = import.meta.env.DEV;

/** Sempre envia cookies (HttpOnly refresh em producao; mesma origem ou CORS com credentials). */
const CREDENTIALS: RequestCredentials = "include";

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [accessToken, setAccessToken] = useState<string | null>(null);
  const [isAppLoading, setIsAppLoading] = useState(true);
  const [globalError, setGlobalError] = useState<string | null>(null);
  const refreshInFlightRef = useRef<Promise<string | null> | null>(null);

  const clearAuth = useCallback(() => {
    setUser(null);
    setAccessToken(null);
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
          try {
            await response.text();
          } catch {
            // ignora corpo de erro
          }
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
      if (init?.body && !headers.has("Content-Type")) {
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
        let detail = `Erro HTTP ${response.status}`;
        try {
          const payload = (await response.json()) as { detail?: string };
          if (payload?.detail) {
            detail = payload.detail;
          }
        } catch {
          // ignora payload invalido
        }
        throw new Error(detail);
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

  const bootstrap = useCallback(async () => {
    setGlobalError(null);
    setIsAppLoading(true);
    try {
      const tokenToUse = await refreshAccessToken();
      if (!tokenToUse) {
        clearAuth();
        return;
      }
      const currentUser = await fetchCurrentUser(tokenToUse);
      setUser(currentUser);
    } catch {
      clearAuth();
    } finally {
      setIsAppLoading(false);
    }
  }, [clearAuth, fetchCurrentUser, refreshAccessToken]);

  useEffect(() => {
    void bootstrap();
  }, [bootstrap]);

  const login = useCallback(
    async (email: string, password: string) => {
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
        const currentUser = await fetchCurrentUser(payload.access_token);
        setUser(currentUser);
      } finally {
        setIsAppLoading(false);
      }
    },
    [apiRequest, fetchCurrentUser],
  );

  const logout = useCallback(async () => {
    try {
      await apiRequest(
        "/api/auth/logout",
        {
          method: "POST",
        },
        { retryOn401: false },
      );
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
      isAuthenticated: Boolean(user && accessToken),
      isAppLoading,
      globalError,
      setGlobalError,
      login,
      logout,
      apiRequest,
    }),
    [accessToken, apiRequest, globalError, isAppLoading, login, logout, user],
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
