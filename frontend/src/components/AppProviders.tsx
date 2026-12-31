"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api, getToken, post, setToken, User } from "@/lib/api";

type AuthContextValue = {
  user: User | null;
  loading: boolean;
  error: string | null;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string, fullName: string) => Promise<void>;
  logout: () => void;
  refreshUser: () => Promise<void>;
  updateUser: (data: Partial<User>) => Promise<void>;
  theme: "light" | "dark";
  toggleTheme: () => void;
};

const AuthContext = createContext<AuthContextValue | null>(null);

export function AppProviders({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [theme, setTheme] = useState<"light" | "dark">("light");

  const applyTheme = useCallback((t: "light" | "dark") => {
    setTheme(t);
    if (typeof document !== "undefined") document.documentElement.classList.toggle("dark", t === "dark");
    try { if (typeof localStorage !== "undefined") localStorage.setItem("kanso_theme", t); } catch { /* storage unavailable */ }
  }, []);

  useEffect(() => {
    let stored: string | null = null;
    try { stored = typeof localStorage !== "undefined" ? localStorage.getItem("kanso_theme") : null; } catch { stored = null; }
    applyTheme((stored === "dark" ? "dark" : "light"));
    if (getToken()) {
      api<User>("/api/auth/me").then((u) => { setUser(u); applyTheme(u.theme); }).catch(() => setToken(null)).finally(() => setLoading(false));
    } else setLoading(false);
  }, [applyTheme]);

  const login = async (email: string, password: string) => {
    const res = await post<{ access_token: string; user: User }>("/api/auth/login", { email, password });
    setToken(res.access_token);
    setUser(res.user);
    applyTheme(res.user.theme);
  };
  const register = async (email: string, password: string, fullName: string) => {
    const res = await post<{ access_token: string; user: User }>("/api/auth/register", { email, password, full_name: fullName });
    setToken(res.access_token);
    setUser(res.user);
  };
  const logout = () => { setToken(null); setUser(null); };
  const refreshUser = async () => { setUser(await api<User>("/api/auth/me")); };
  const updateUser = async (data: Partial<User>) => {
    const u = await api<User>("/api/auth/me", { method: "PATCH", body: JSON.stringify(data) });
    setUser(u);
    if (u.theme) applyTheme(u.theme);
  };
  const toggleTheme = () => {
    const next = theme === "light" ? "dark" : "light";
    applyTheme(next);
    if (user) updateUser({ theme: next }).catch(() => {});
  };

  return (
    <AuthContext.Provider value={{ user, loading, error, login, register, logout, refreshUser, updateUser, theme, toggleTheme }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AppProviders");
  return ctx;
}
