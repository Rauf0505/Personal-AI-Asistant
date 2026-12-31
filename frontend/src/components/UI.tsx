"use client";
import React, { useEffect, useState } from "react";

export function PageHeader({ title, subtitle, actions }: { title: string; subtitle?: string; actions?: React.ReactNode }) {
  return (
    <div className="mb-6 flex flex-wrap items-start justify-between gap-4">
      <div>
        <h1 className="font-display text-display-lg">{title}</h1>
        {subtitle && <p className="mt-1 text-body-md text-light-on-surface-variant dark:text-dark-on-surface-variant">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

export function StatusBadge({ status }: { status: string }) {
  const map: Record<string, string> = {
    completed: "bg-light-success-container text-light-success dark:bg-dark-success-container dark:text-dark-success",
    sent: "bg-light-success-container text-light-success dark:bg-dark-success-container dark:text-dark-success",
    executed: "bg-light-success-container text-light-success dark:bg-dark-success-container dark:text-dark-success",
    connected: "bg-light-success-container text-light-success dark:bg-dark-success-container dark:text-dark-success",
    succeeded: "bg-light-success-container text-light-success dark:bg-dark-success-container dark:text-dark-success",
    approved: "bg-light-success-container text-light-success dark:bg-dark-success-container dark:text-dark-success",
    pending: "bg-light-primary-container text-light-on-primary-container dark:bg-dark-primary-container dark:text-dark-on-primary-container",
    todo: "bg-light-surface-container dark:bg-dark-surface-container text-light-on-surface-variant dark:text-dark-on-surface-variant",
    in_progress: "bg-light-primary-container text-light-on-primary-container dark:bg-dark-primary-container dark:text-dark-on-primary-container",
    high: "bg-light-primary-container text-light-on-primary-container dark:bg-dark-primary-container dark:text-dark-on-primary-container",
    urgent: "bg-light-error-container text-light-error dark:bg-dark-error-container dark:text-dark-error",
    failed: "bg-light-error-container text-light-error dark:bg-dark-error-container dark:text-dark-error",
    error: "bg-light-error-container text-light-error dark:bg-dark-error-container dark:text-dark-error",
    rejected: "bg-light-error-container text-light-error dark:bg-dark-error-container dark:text-dark-error",
    cancelled: "bg-light-surface-container dark:bg-dark-surface-container text-light-on-surface-variant dark:text-dark-on-surface-variant",
    expired: "bg-light-surface-container dark:bg-dark-surface-container text-light-on-surface-variant dark:text-dark-on-surface-variant",
  };
  return <span className={`k-pill capitalize ${map[status] || "bg-light-surface-container dark:bg-dark-surface-container"}`}>{status.replace("_", " ")}</span>;
}

export function EmptyState({ icon = "inbox", title, description, action }: { icon?: string; title: string; description?: string; action?: React.ReactNode }) {
  return <div className="k-card flex flex-col items-center justify-center px-6 py-12 text-center">
    <span className="material-symbols-outlined mb-3 text-[32px] text-light-outline dark:text-dark-outline">{icon}</span>
    <h3 className="text-title-lg">{title}</h3>
    {description && <p className="mt-1 max-w-md text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{description}</p>}
    {action && <div className="mt-4">{action}</div>}
  </div>;
}

export function ErrorBanner({ error }: { error: string | null }) {
  if (!error) return null;
  return <div className="mb-4 rounded border border-light-error/30 bg-light-error-container px-4 py-3 text-body-sm text-light-error dark:bg-dark-error-container dark:text-dark-error">{error}</div>;
}

export function Loading() {
  return <div className="k-card p-8 text-center text-body-md text-light-on-surface-variant dark:text-dark-on-surface-variant">Loading…</div>;
}

export function useAsync<T>(fn: () => Promise<T>, deps: any[] = []) {
  const [data, setData] = useState<T | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [nonce, setNonce] = useState(0);
  useEffect(() => {
    let alive = true;
    setLoading(true); setError(null);
    fn().then((d) => alive && setData(d)).catch((e) => alive && setError(e.message || "Request failed")).finally(() => alive && setLoading(false));
    return () => { alive = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, nonce]);
  return { data, loading, error, reload: () => setNonce((n) => n + 1), setData };
}

export function Modal({ open, onClose, title, children }: { open: boolean; onClose: () => void; title: string; children: React.ReactNode }) {
  if (!open) return null;
  return <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4" onClick={onClose}>
    <div role="dialog" aria-modal="true" aria-label={title} className="max-h-[90dvh] w-full max-w-lg overflow-y-auto rounded-lg border border-light-outline-variant dark:border-dark-outline-variant bg-light-surface dark:bg-dark-surface shadow-xl" onClick={(e) => e.stopPropagation()}>
      <div className="flex items-center justify-between border-b border-light-outline-variant dark:border-dark-outline-variant px-5 py-4">
        <h2 className="text-title-lg">{title}</h2>
        <button onClick={onClose} aria-label="Close" className="k-btn-secondary px-2 py-1"><span className="material-symbols-outlined">close</span></button>
      </div>
      <div className="p-5">{children}</div>
    </div>
  </div>;
}
