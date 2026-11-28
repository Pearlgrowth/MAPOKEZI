// Logged-in staff member, kept in memory only. Refresh or closing the tab = logged out (by design).
import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { api, setToken, setUnauthorizedHandler } from "./api/client";
import type { LoginOut, Role } from "./api/types";

const ROLES: Role[] = ["reception", "counter", "nurse", "lab", "admin"];

export interface Staff { name: string; role: Role }
interface Auth {
  user: Staff | null;
  login: (pin: string) => Promise<Staff>;
  logout: () => void;
}

const Ctx = createContext<Auth | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const [user, setUser] = useState<Staff | null>(null);

  const logout = useCallback(() => {
    setToken(null);
    setUser(null);
    // Drop every cached request, ticket and audit row so the next person at this PC sees nothing.
    queryClient.clear();
  }, [queryClient]);

  useEffect(() => { setUnauthorizedHandler(logout); }, [logout]);

  const login = useCallback(async (pin: string) => {
    const res: LoginOut = await api.login(pin);
    if (!ROLES.includes(res.role)) throw new Error(`Unknown role from server: ${res.role}`);
    setToken(res.token);
    const staff = { name: res.name, role: res.role };
    setUser(staff);
    return staff;
  }, []);

  return <Ctx.Provider value={{ user, login, logout }}>{children}</Ctx.Provider>;
}

export function useAuth() {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}
