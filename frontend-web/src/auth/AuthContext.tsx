import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import type { ReactNode } from "react";
import { apiRequest, jsonBody } from "../api/client";
import type { CurrentUser } from "../api/types";

type AuthValue = {
  user: CurrentUser | null;
  loading: boolean;
  login: (username: string, password: string) => Promise<void>;
  logout: () => void;
  hasAnyRole: (...roles: string[]) => boolean;
};

const AuthContext = createContext<AuthValue | null>(null);

function clearCredentials() {
  sessionStorage.removeItem("capricho.access");
  sessionStorage.removeItem("capricho.refresh");
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<CurrentUser | null>(null);
  const [loading, setLoading] = useState(true);

  const loadProfile = useCallback(async () => {
    const access = sessionStorage.getItem("capricho.access");
    if (!access) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      setUser(await apiRequest<CurrentUser>("/auth/me/"));
    } catch {
      clearCredentials();
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadProfile();
    const expired = () => {
      setUser(null);
      setLoading(false);
    };
    window.addEventListener("capricho:auth-expired", expired);
    return () => window.removeEventListener("capricho:auth-expired", expired);
  }, [loadProfile]);

  const login = useCallback(async (username: string, password: string) => {
    const tokens = await apiRequest<{ access: string; refresh: string }>("/auth/token/", {
      method: "POST",
      body: jsonBody({ username, password }),
    });
    sessionStorage.setItem("capricho.access", tokens.access);
    sessionStorage.setItem("capricho.refresh", tokens.refresh);
    setUser(await apiRequest<CurrentUser>("/auth/me/"));
  }, []);

  const logout = useCallback(() => {
    clearCredentials();
    setUser(null);
  }, []);

  const roles = user?.roles.map((role) => role.codigo) ?? [];
  const value = useMemo<AuthValue>(() => ({
    user,
    loading,
    login,
    logout,
    hasAnyRole: (...allowed) => Boolean(user?.is_superuser || allowed.some((role) => roles.includes(role))),
  }), [user, loading, login, logout, roles.join("|")]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const value = useContext(AuthContext);
  if (!value) throw new Error("useAuth debe usarse dentro de AuthProvider.");
  return value;
}
