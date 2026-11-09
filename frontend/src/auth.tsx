import { useQuery, useQueryClient } from "@tanstack/react-query";
import { LoaderCircle } from "lucide-react";
import { createContext, useCallback, useContext, useEffect, useMemo, type ReactNode } from "react";
import { Navigate, Outlet, useLocation } from "react-router-dom";

import { api, SESSION_EXPIRED_EVENT } from "./api/client";
import type { User } from "./types";

interface AuthState {
  user: User | null;
  loading: boolean;
  isAdmin: boolean;
  login: (email: string, password: string) => Promise<User>;
  register: (name: string, email: string, password: string) => Promise<User>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthState | null>(null);

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const me = useQuery({ queryKey: ["me"], queryFn: api.me, retry: false, staleTime: Infinity });

  const setUser = useCallback((user: User | null) => queryClient.setQueryData(["me"], user), [queryClient]);

  useEffect(() => {
    const onExpired = () => setUser(null);
    window.addEventListener(SESSION_EXPIRED_EVENT, onExpired);
    return () => window.removeEventListener(SESSION_EXPIRED_EVENT, onExpired);
  }, [setUser]);

  const value = useMemo<AuthState>(() => {
    const user = me.data ?? null;
    return {
      user,
      loading: me.isLoading,
      isAdmin: user?.role === "admin",
      login: async (email, password) => {
        const u = await api.login(email, password);
        queryClient.removeQueries({ predicate: (q) => q.queryKey[0] !== "me" });
        setUser(u);
        return u;
      },
      register: async (name, email, password) => {
        const u = await api.register(name, email, password);
        setUser(u);
        return u;
      },
      logout: async () => {
        try {
          await api.logout();
        } finally {
          queryClient.removeQueries({ predicate: (q) => q.queryKey[0] !== "me" });
          setUser(null);
        }
      },
    };
  }, [me.data, me.isLoading, queryClient, setUser]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

function FullScreenLoader() {
  return (
    <div className="grid min-h-screen place-items-center">
      <LoaderCircle className="h-6 w-6 animate-spin text-slate-400" aria-label="Loading" />
    </div>
  );
}

/** Pages that need a signed-in user. */
export function RequireAuth() {
  const { user, loading } = useAuth();
  const location = useLocation();
  if (loading) return <FullScreenLoader />;
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />;
  return <Outlet />;
}

/** Pages only admins may open. */
export function RequireAdmin() {
  const { isAdmin } = useAuth();
  return isAdmin ? <Outlet /> : <Navigate to="/" replace />;
}

/** Sign-in / register: send already signed-in users to the app. */
export function PublicOnly() {
  const { user, loading } = useAuth();
  if (loading) return <FullScreenLoader />;
  return user ? <Navigate to="/" replace /> : <Outlet />;
}
