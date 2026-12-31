"use client";
import React, { useState } from "react";
import { formatLocal, get } from "@/lib/api";
import { EmptyState, ErrorBanner, Loading, PageHeader, useAsync } from "@/components/UI";

type Log = { id: string; action: string; resource_type: string | null; resource_id: string | null; channel: string; status: string; details: any; error: string | null; created_at: string };

export default function ActivityPage() {
  const [status, setStatus] = useState("all");
  const [q, setQ] = useState("");
  const { data, loading, error } = useAsync(() => get<Log[]>("/api/activity?limit=200"));
  const filtered = (data || []).filter((l) => (status === "all" || l.status === status) && (!q || l.action.toLowerCase().includes(q.toLowerCase()) || JSON.stringify(l.details || "").toLowerCase().includes(q.toLowerCase())));

  return (
    <div>
      <PageHeader title="Activity history" subtitle="Real execution logs, tool usage, approval events and errors." />
      <div className="k-card mb-5 flex flex-wrap gap-3 p-3">
        <input className="k-input max-w-xs" placeholder="Filter actions…" value={q} onChange={(e) => setQ(e.target.value)} />
        <select className="k-input w-auto" value={status} onChange={(e) => setStatus(e.target.value)}>{["all", "success", "failed"].map((s) => <option key={s}>{s}</option>)}</select>
      </div>
      <ErrorBanner error={error} />
      {loading ? <Loading /> : filtered.length === 0 ? <EmptyState icon="history" title="No activity yet" /> : (
        <div className="k-card overflow-hidden">
          <table className="w-full text-left">
            <thead className="border-b border-light-outline-variant dark:border-dark-outline-variant text-label-sm text-light-on-surface-variant"><tr><th className="px-4 py-3">Action</th><th className="px-4 py-3">Channel</th><th className="px-4 py-3">Status</th><th className="px-4 py-3">Time</th><th className="px-4 py-3">Details</th></tr></thead>
            <tbody className="divide-y divide-light-outline-variant dark:divide-dark-outline-variant">
              {filtered.map((l) => (
                <tr key={l.id} className="text-body-sm">
                  <td className="px-4 py-3 font-mono">{l.action}</td>
                  <td className="px-4 py-3">{l.channel}</td>
                  <td className="px-4 py-3"><span className={`k-pill ${l.status === "failed" ? "bg-light-error-container text-light-error dark:bg-dark-error-container" : "bg-light-success-container text-light-success dark:bg-dark-success-container"}`}>{l.status}</span></td>
                  <td className="px-4 py-3 font-mono tabular-nums text-light-on-surface-variant">{formatLocal(l.created_at)}</td>
                  <td className="max-w-sm truncate px-4 py-3 font-mono text-[11px] text-light-on-surface-variant" title={l.error || JSON.stringify(l.details)}>{l.error || JSON.stringify(l.details || "")}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
