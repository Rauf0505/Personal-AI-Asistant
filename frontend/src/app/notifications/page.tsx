"use client";
import React, { useState } from "react";
import Link from "next/link";
import { formatLocal, get, post, NotificationItem } from "@/lib/api";
import { EmptyState, ErrorBanner, Loading, PageHeader, useAsync } from "@/components/UI";

export default function NotificationsPage() {
  const [filter, setFilter] = useState<"all" | "unread">("all");
  const { data, loading, error, reload } = useAsync(() => get<NotificationItem[]>("/api/notifications"));
  const [busy, setBusy] = useState(false);
  const items = (data || []).filter((n) => filter === "all" || !n.is_read);
  const unread = (data || []).filter((n) => !n.is_read).length;

  const markRead = async (id: string) => { await post(`/api/notifications/${id}/read`); reload(); };
  const markAll = async () => { setBusy(true); await post("/api/notifications/read-all"); setBusy(false); reload(); };

  return (
    <div>
      <PageHeader title="Notifications" subtitle={data ? `${unread} unread · delivery logs for every channel are shown per item.` : "Updates and delivery history appear here."} actions={
        <button onClick={markAll} disabled={busy || unread === 0} className="k-btn-secondary">Mark all as read</button>
      } />
      <ErrorBanner error={error} />
      <div className="k-card mb-5 flex gap-2 p-3">
        {(["all", "unread"] as const).map((f) => <button key={f} onClick={() => setFilter(f)} className={`k-btn-secondary capitalize text-label-md ${filter === f ? "border-light-primary text-light-primary dark:border-dark-primary dark:text-dark-primary" : ""}`}>{f}</button>)}
      </div>
      {loading ? <Loading /> : error ? <button onClick={reload} className="k-btn-secondary">Try again</button> : items.length === 0 ? <EmptyState icon="notifications" title="All clear" description="No notifications match this filter." /> : (
        <div className="flex flex-col gap-3">
          {items.map((n) => (
            <div key={n.id} className={`k-card p-gutter-lg ${n.is_read ? "opacity-70" : ""}`}>
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="flex items-start gap-3">
                  <span className={`mt-1 h-2 w-2 shrink-0 rounded-full ${n.is_read ? "bg-light-outline-variant" : "bg-light-primary dark:bg-dark-primary"}`} />
                  <div>
                    <div className="flex flex-wrap items-center gap-2"><h3 className="text-title-lg">{n.title}</h3><span className="k-pill bg-light-surface-container dark:bg-dark-surface-container capitalize">{n.category}</span></div>
                    <p className="mt-1 text-body-md">{n.body}</p>
                    <p className="mt-1 font-mono text-label-md text-light-on-surface-variant dark:text-dark-on-surface-variant">{formatLocal(n.created_at)} PKT</p>
                  </div>
                </div>
                <div className="flex gap-2">
                  {n.action_url && <Link href={n.action_url} className="k-btn-secondary text-label-md">Open</Link>}
                  {!n.is_read && <button onClick={() => markRead(n.id)} className="k-btn-secondary text-label-md">Mark read</button>}
                </div>
              </div>
              {n.deliveries.length > 0 && (
                <div className="mt-3 flex flex-wrap gap-2 border-t border-light-outline-variant dark:border-dark-outline-variant pt-3">
                  {n.deliveries.map((d) => (
                    <span key={d.id} className="k-pill bg-light-surface-container-low dark:bg-dark-surface-container font-mono text-[11px]">
                      {d.channel}: {d.status} ({d.attempts} attempt{d.attempts === 1 ? "" : "s"}){d.last_error ? ` — ${d.last_error}` : ""}
                    </span>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
