import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { api, tokenStore } from "./api";
import type { User } from "./types";

interface AuthCtx {
  user: User | null;
  ready: boolean;
  bookmarks: Set<number>;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string, full_name: string) => Promise<void>;
  logout: () => void;
  refreshUser: () => Promise<void>;
  toggleBookmark: (id: number) => Promise<boolean>;
}

const Ctx = createContext<AuthCtx | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [ready, setReady] = useState(false);
  const [bookmarks, setBookmarks] = useState<Set<number>>(new Set());

  const loadBookmarks = useCallback(async () => {
    try { setBookmarks(new Set(await api<number[]>("/api/me/bookmarks/ids"))); } catch { setBookmarks(new Set()); }
  }, []);

  const refreshUser = useCallback(async () => {
    if (!tokenStore.get()) { setUser(null); setReady(true); return; }
    try {
      setUser(await api<User>("/api/auth/me"));
      await loadBookmarks();
    } catch {
      tokenStore.set(null);
      setUser(null);
    } finally { setReady(true); }
  }, [loadBookmarks]);

  useEffect(() => { void refreshUser(); }, [refreshUser]);

  const accept = async (r: { access_token: string; user: User }) => {
    tokenStore.set(r.access_token);
    setUser(r.user);
    await loadBookmarks();
  };

  const value: AuthCtx = {
    user, ready, bookmarks, refreshUser,
    login: async (email, password) => accept(await api("/api/auth/login", { method: "POST", body: { email, password } })),
    register: async (email, password, full_name) =>
      accept(await api("/api/auth/register", { method: "POST", body: { email, password, full_name } })),
    logout: () => { tokenStore.set(null); setUser(null); setBookmarks(new Set()); },
    toggleBookmark: async (id) => {
      const on = bookmarks.has(id);
      await api(`/api/me/bookmarks/${id}`, { method: on ? "DELETE" : "POST" });
      setBookmarks((prev) => { const n = new Set(prev); if (on) n.delete(id); else n.add(id); return n; });
      return !on;
    },
  };
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useAuth(): AuthCtx {
  const c = useContext(Ctx);
  if (!c) throw new Error("useAuth outside AuthProvider");
  return c;
}
