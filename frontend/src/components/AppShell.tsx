"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useAuth } from "./AppProviders";
import { get } from "@/lib/api";

const NAV = [
  { section: "Main", items: [
    { href: "/", label: "Overview", icon: "space_dashboard" },
    { href: "/ai", label: "AI Workspace", icon: "chat_bubble" },
    { href: "/tasks", label: "Tasks", icon: "check_box" },
    { href: "/calendar", label: "Calendar", icon: "calendar_today" },
    { href: "/reminders", label: "Reminders", icon: "alarm" },
    { href: "/approvals", label: "Approvals", icon: "verified_user", badge: true },
  ]},
  { section: "Personal Intelligence", items: [
    { href: "/memory", label: "Memory", icon: "psychology" },
    { href: "/activity", label: "Activity History", icon: "history" },
  ]},
  { section: "Connections", items: [
    { href: "/integrations", label: "Integrations", icon: "hub" },
    { href: "/voice", label: "Voice Assistant", icon: "mic" },
  ]},
  { section: "Preferences", items: [
    { href: "/settings", label: "Settings", icon: "tune" },
  ]},
];

function AuthGate({ children }: { children: React.ReactNode }) {
  const { user, loading, login, register } = useAuth();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [setup, setSetup] = useState<boolean | null>(null);

  useEffect(() => {
    if (user || loading) return;
    get<{ account_exists: boolean }>("/api/auth/setup-status")
      .then((result) => { setSetup(result.account_exists); setMode(result.account_exists ? "login" : "register"); })
      .catch(() => { setSetup(true); setErr("Could not check setup. Make sure the backend is running."); });
  }, [user, loading]);

  if (loading) return <div className="flex min-h-screen items-center justify-center text-body-md text-light-on-surface-variant dark:text-dark-on-surface-variant">Loading Kanso AI…</div>;
  if (user) return <>{children}</>;
  if (setup === null) return <div className="flex min-h-screen items-center justify-center text-body-md">Checking your workspace…</div>;

  const submit = async (e: React.FormEvent) => {
    e.preventDefault(); setBusy(true); setErr(null);
    try { if (mode === "login") await login(email, password); else await register(email, password, name || "Private User"); }
    catch (x: any) { setErr(x.message || "Authentication failed"); }
    finally { setBusy(false); }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-light-background dark:bg-dark-background p-6">
      <div className="k-card w-full max-w-md p-gutter-xl">
        <div className="mb-6 flex items-center gap-gutter-sm">
          <svg className="w-7 h-7 text-light-primary dark:text-dark-primary" viewBox="0 0 28 28" fill="none"><rect x="2" y="2" width="24" height="24" rx="6" stroke="currentColor" strokeWidth="2"/><path d="M9 14h10M14 9v10" stroke="currentColor" strokeWidth="2" strokeLinecap="round"/></svg>
          <h1 className="text-headline-lg">Kanso AI</h1>
        </div>
        <p className="mb-6 text-body-md text-light-on-surface-variant dark:text-dark-on-surface-variant">
          {setup ? "Your private assistant is ready. Sign in to continue." : "Create your personal account to get started."}
        </p>
        <form onSubmit={submit} className="flex flex-col gap-4">
          {mode === "register" && <div><label className="k-label" htmlFor="owner-name">Full name</label><input id="owner-name" className="k-input" value={name} onChange={(e) => setName(e.target.value)} placeholder="Your name" /></div>}
          <div><label className="k-label" htmlFor="owner-email">Email</label><input id="owner-email" className="k-input" type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@example.com" /></div>
          <div><label className="k-label" htmlFor="owner-password">Password</label><input id="owner-password" className="k-input" type="password" autoComplete={mode === "login" ? "current-password" : "new-password"} required minLength={8} value={password} onChange={(e) => setPassword(e.target.value)} placeholder="At least 8 characters" /></div>
          {err && <p className="text-body-sm text-light-error dark:text-dark-error">{err}</p>}
          <button className="k-btn-primary w-full" disabled={busy}>{busy ? "Please wait…" : mode === "login" ? "Sign in" : "Create private account"}</button>
        </form>
      </div>
    </div>
  );
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { user, logout, theme, toggleTheme } = useAuth();
  const [pendingApprovals, setPendingApprovals] = useState(0);
  const [unread, setUnread] = useState(0);
  const [drawer, setDrawer] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  const [searchOpen, setSearchOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [searchResults, setSearchResults] = useState<any>(null);

  useEffect(() => {
    if (!user) return;
    const load = () => {
      get<{ stats: { pending_approvals: number; unread_notifications: number } }>("/api/dashboard")
        .then((d) => { setPendingApprovals(d.stats.pending_approvals); setUnread(d.stats.unread_notifications); })
        .catch(() => {});
    };
    load();
    const id = setInterval(load, 20000);
    return () => clearInterval(id);
  }, [user, pathname]);

  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") { e.preventDefault(); setSearchOpen((v) => !v); }
      if (e.key === "Escape") { setSearchOpen(false); setProfileOpen(false); }
    };
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, []);

  useEffect(() => {
    if (!searchOpen || !searchQuery.trim()) { setSearchResults(null); return; }
    const t = setTimeout(() => get(`/api/search?q=${encodeURIComponent(searchQuery)}`).then(setSearchResults).catch(() => {}), 200);
    return () => clearTimeout(t);
  }, [searchOpen, searchQuery]);

  if (pathname === "/onboarding") return <AuthGate>{children}</AuthGate>;

  const navList = (mobile = false) => NAV.map((group) => (
    <div key={group.section} className="flex flex-col gap-0.5">
      <span className="px-gutter-sm py-1 text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{group.section}</span>
      {group.items.map((item) => {
        const active = pathname === item.href || (item.href !== "/" && pathname.startsWith(item.href + "/"));
        return (
          <Link key={item.href} href={item.href} onClick={() => mobile && setDrawer(false)}
            aria-current={active ? "page" : undefined}
            className={`flex items-center justify-between gap-gutter-sm px-gutter-sm py-2 rounded transition-colors duration-state-change ${active ? "bg-light-primary-container text-light-on-primary-container dark:bg-dark-primary-container dark:text-dark-on-primary-container" : "text-light-on-surface-variant dark:text-dark-on-surface-variant hover:bg-light-surface-container-low dark:hover:bg-dark-surface-container hover:text-light-on-surface dark:hover:text-dark-on-surface"}`}>
            <span className="flex items-center gap-gutter-sm"><span className="material-symbols-outlined text-[18px]">{item.icon}</span><span className="text-label-lg">{item.label}</span></span>
            {item.badge && pendingApprovals > 0 && <span className="inline-flex min-w-[20px] h-5 items-center justify-center rounded-full bg-light-primary-container px-1.5 text-label-sm tabular-nums dark:bg-dark-primary-container">{pendingApprovals}</span>}
          </Link>
        );
      })}
    </div>
  ));

  return (
    <AuthGate>
      <div className="flex min-h-screen">
        <aside className="hidden md:flex md:w-60 md:shrink-0 flex-col justify-between bg-light-surface dark:bg-dark-surface border-r border-light-outline-variant dark:border-dark-outline-variant">
          <div className="flex flex-col gap-gutter-md p-gutter-md">
            <div className="flex items-center justify-between px-gutter-sm py-gutter-xs">
              <Link href="/" className="flex items-center gap-gutter-sm">
                <svg className="w-6 h-6 text-light-primary dark:text-dark-primary" viewBox="0 0 28 28" fill="none"><rect x="2" y="2" width="24" height="24" rx="6" stroke="currentColor" strokeWidth="2"/><path d="M9 14h10M14 9v10" stroke="currentColor" strokeWidth="2" strokeLinecap="round"/></svg>
                <span className="text-title-lg">Kanso AI</span>
              </Link>
            </div>
            <nav aria-label="Primary navigation" className="flex flex-col gap-gutter-md">{navList()}</nav>
          </div>
          <div className="border-t border-light-outline-variant dark:border-dark-outline-variant p-gutter-md text-label-md text-light-on-surface-variant dark:text-dark-on-surface-variant">
            Asia/Karachi · Approval-first
          </div>
        </aside>

        {/* Mobile sidebar overlay */}
        {drawer && (
          <div className="fixed inset-0 z-40 md:hidden" onClick={() => setDrawer(false)}>
            <div className="absolute inset-0 bg-black/40" />
            <aside className="relative h-full w-64 max-w-[85vw] bg-light-surface dark:bg-dark-surface p-gutter-md shadow-xl">
              <div className="flex items-center justify-between mb-4">
                <Link href="/" className="flex items-center gap-gutter-sm" onClick={() => setDrawer(false)}>
                  <svg className="w-6 h-6 text-light-primary dark:text-dark-primary" viewBox="0 0 28 28" fill="none"><rect x="2" y="2" width="24" height="24" rx="6" stroke="currentColor" strokeWidth="2"/><path d="M9 14h10M14 9v10" stroke="currentColor" strokeWidth="2" strokeLinecap="round"/></svg>
                  <span className="text-title-lg">Kanso AI</span>
                </Link>
                <button className="k-btn-secondary p-1.5" onClick={() => setDrawer(false)} aria-label="Close navigation"><span className="material-symbols-outlined">close</span></button>
              </div>
              <nav aria-label="Primary navigation" className="flex flex-col gap-gutter-md">{navList(true)}</nav>
              <div className="mt-auto border-t border-light-outline-variant dark:border-dark-outline-variant pt-gutter-md text-label-md text-light-on-surface-variant dark:text-dark-on-surface-variant">
                Asia/Karachi · Approval-first
              </div>
            </aside>
          </div>
        )}

        <div className="flex min-w-0 flex-1 flex-col">
          <header className="sticky top-0 z-20 flex h-14 items-center justify-between border-b border-light-outline-variant dark:border-dark-outline-variant bg-light-surface dark:bg-dark-surface px-gutter-lg">
            <div className="flex items-center gap-gutter-sm">
              <button className="k-btn-secondary px-2 py-1.5 md:hidden" onClick={() => setDrawer(true)} aria-label="Open navigation"><span className="material-symbols-outlined">menu</span></button>
              <button onClick={() => setSearchOpen(true)} className="flex items-center gap-2 rounded border border-light-outline-variant dark:border-dark-outline-variant px-3 py-1.5 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant hover:bg-light-surface-container-low dark:hover:bg-dark-surface-container">
                <span className="material-symbols-outlined text-[16px]">search</span><span className="hidden sm:inline">Search or jump to…</span><span className="ml-6 hidden font-mono text-label-sm sm:inline">⌘K</span>
              </button>
            </div>
            <div className="flex items-center gap-1">
              <Link href="/voice" className="k-btn-secondary px-2 py-1.5" title="Voice assistant" aria-label="Voice assistant"><span className="material-symbols-outlined">mic</span></Link>
              <button onClick={toggleTheme} className="k-btn-secondary px-2 py-1.5" title="Toggle theme" aria-label="Toggle theme"><span className="material-symbols-outlined">{theme === "dark" ? "light_mode" : "dark_mode"}</span></button>
              <Link href="/notifications" className="k-btn-secondary relative px-2 py-1.5" title="Notifications" aria-label="Notifications">
                <span className="material-symbols-outlined">notifications</span>
                {unread > 0 && <span className="absolute right-0.5 top-0.5 h-2 w-2 rounded-full bg-light-primary dark:bg-dark-primary" />}
              </Link>
              <div className="relative">
                <button onClick={() => setProfileOpen((v) => !v)} className="flex items-center gap-2 rounded-full border border-light-outline-variant dark:border-dark-outline-variant py-1 pl-1 pr-2.5" aria-label="Profile menu">
                  <span className="flex h-7 w-7 items-center justify-center rounded-full bg-light-primary-container text-label-md text-light-on-primary-container dark:bg-dark-primary-container dark:text-dark-on-primary-container">{(user?.full_name || "U").slice(0, 2).toUpperCase()}</span>
                  <span className="hidden sm:inline text-label-lg">{user?.full_name?.split(" ")[0]}</span>
                </button>
                {profileOpen && (
                  <div className="absolute right-0 mt-2 w-56 rounded-md border border-light-outline-variant dark:border-dark-outline-variant bg-light-surface dark:bg-dark-surface p-2 shadow-lg">
                    <div className="border-b border-light-outline-variant dark:border-dark-outline-variant px-2 py-2 text-body-sm">{user?.email}</div>
                    <Link href="/profile" onClick={() => setProfileOpen(false)} className="block rounded px-2 py-2 text-label-lg hover:bg-light-surface-container-low dark:hover:bg-dark-surface-container">Profile &amp; account</Link>
                    <Link href="/onboarding" onClick={() => setProfileOpen(false)} className="block rounded px-2 py-2 text-label-lg hover:bg-light-surface-container-low dark:hover:bg-dark-surface-container">Onboarding</Link>
                    <button onClick={() => { logout(); router.push("/"); }} className="mt-1 block w-full rounded px-2 py-2 text-left text-label-lg text-light-error dark:text-dark-error hover:bg-light-error-container">Sign out</button>
                  </div>
                )}
              </div>
            </div>
          </header>

          <main className="mx-auto w-full max-w-[1280px] flex-1 p-gutter-lg pb-24 md:pb-gutter-xl">{children}</main>
        </div>

        <nav className="fixed bottom-0 left-0 right-0 z-20 flex items-center justify-around border-t border-light-outline-variant dark:border-dark-outline-variant bg-light-surface dark:bg-dark-surface py-1.5 md:hidden safe-area-inset-bottom">
          {[{ href: "/", label: "Today", icon: "home" }, { href: "/ai", label: "Assistant", icon: "chat_bubble" }, { href: "/tasks", label: "Tasks", icon: "check_box" }, { href: "/integrations", label: "Tools", icon: "hub" }].map((i) => (
            <Link key={i.href} href={i.href} aria-current={pathname === i.href ? "page" : undefined} className={`flex flex-col items-center gap-1 text-label-sm min-w-[60px] py-2 ${pathname === i.href ? "text-light-primary dark:text-dark-primary" : "text-light-on-surface-variant dark:text-dark-on-surface-variant"}`}>
              <span className="material-symbols-outlined text-[22px]">{i.icon}</span>{i.label}
            </Link>
          ))}
        </nav>

        {searchOpen && (
          <div className="fixed inset-0 z-50 flex items-start justify-center bg-black/30 p-6 pt-24" onClick={() => setSearchOpen(false)}>
            <div className="w-full max-w-xl rounded-lg border border-light-outline-variant dark:border-dark-outline-variant bg-light-surface dark:bg-dark-surface shadow-xl" onClick={(e) => e.stopPropagation()}>
              <div className="flex items-center gap-2 border-b border-light-outline-variant dark:border-dark-outline-variant px-4 py-3">
                <span className="material-symbols-outlined text-light-on-surface-variant">search</span>
                <input autoFocus className="w-full bg-transparent text-body-lg outline-none" placeholder="Search tasks, reminders, memories, events…" value={searchQuery} onChange={(e) => setSearchQuery(e.target.value)} />
                <Link href="/search" onClick={() => setSearchOpen(false)} className="text-label-md text-light-primary dark:text-dark-primary">Full search</Link>
              </div>
              <div className="max-h-96 overflow-auto p-2">
                {searchResults && Object.entries(searchResults).every(([, v]) => (v as any[]).length === 0) && <p className="p-4 text-body-sm text-light-on-surface-variant">No results for “{searchQuery}”.</p>}
                {searchResults && Object.entries(searchResults).map(([key, items]) => (items as any[]).length > 0 && (
                  <div key={key} className="mb-2">
                    <div className="px-2 py-1 text-label-sm uppercase text-light-on-surface-variant">{key}</div>
                    {(items as any[]).map((item) => (
                      <Link key={item.id} href={item.href} onClick={() => setSearchOpen(false)} className="flex items-center justify-between rounded px-2 py-2 text-body-md hover:bg-light-surface-container-low dark:hover:bg-dark-surface-container">
                        <span>{item.title}</span><span className="material-symbols-outlined text-[16px]">arrow_forward</span>
                      </Link>
                    ))}
                  </div>
                ))}
                {!searchQuery && <div className="p-3 text-body-sm text-light-on-surface-variant">Quick navigation: <Link className="text-light-primary dark:text-dark-primary" href="/tasks" onClick={() => setSearchOpen(false)}>Tasks</Link> · <Link className="text-light-primary dark:text-dark-primary" href="/ai" onClick={() => setSearchOpen(false)}>AI Workspace</Link> · <Link className="text-light-primary dark:text-dark-primary" href="/integrations/whatsapp" onClick={() => setSearchOpen(false)}>WhatsApp</Link></div>}
              </div>
            </div>
          </div>
        )}
      </div>
    </AuthGate>
  );
}
