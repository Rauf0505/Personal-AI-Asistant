"use client";
import React, { useState } from "react";
import Link from "next/link";
import { del, formatLocal, get, patch, Task } from "@/lib/api";
import { EmptyState, ErrorBanner, Loading, PageHeader, StatusBadge, useAsync } from "@/components/UI";

export default function TasksPage() {
  const [status, setStatus] = useState("all");
  const [priority, setPriority] = useState("all");
  const [category, setCategory] = useState("all");
  const [q, setQ] = useState("");
  const [sort, setSort] = useState("due_at");
  const params = new URLSearchParams({ status, priority, category, q, sort });
  const { data, loading, error, reload } = useAsync(() => get<Task[]>(`/api/tasks?${params}`), [status, priority, category, q, sort]);
  const { data: cats } = useAsync(() => get<any[]>("/api/categories"));
  const [busyId, setBusyId] = useState<string | null>(null);

  const act = async (id: string, fn: () => Promise<any>) => { setBusyId(id); try { await fn(); reload(); } finally { setBusyId(null); } };

  return (
    <div>
      <PageHeader title="Tasks" subtitle="Everything you need to do, persisted and searchable." actions={<Link href="/tasks/new" className="k-btn-primary"><span className="material-symbols-outlined text-[18px]">add</span>Create task</Link>} />
      <div className="k-card mb-5 flex flex-wrap items-center gap-3 p-3">
        <input aria-label="Search tasks" className="k-input max-w-xs" placeholder="Search tasks…" value={q} onChange={(e) => setQ(e.target.value)} />
        <select aria-label="Filter by status" className="k-input w-auto" value={status} onChange={(e) => setStatus(e.target.value)}>{["all", "todo", "in_progress", "completed", "cancelled"].map((s) => <option key={s} value={s}>{s === "all" ? "All statuses" : s.replace("_", " ")}</option>)}</select>
        <select aria-label="Filter by priority" className="k-input w-auto" value={priority} onChange={(e) => setPriority(e.target.value)}>{["all", "low", "medium", "high", "urgent"].map((s) => <option key={s} value={s}>{s === "all" ? "All priorities" : s}</option>)}</select>
        <select aria-label="Filter by category" className="k-input w-auto" value={category} onChange={(e) => setCategory(e.target.value)}><option value="all">All categories</option>{(cats || []).map((c) => <option key={c.id} value={c.name}>{c.name}</option>)}</select>
        <select aria-label="Sort tasks" className="k-input w-auto" value={sort} onChange={(e) => setSort(e.target.value)}><option value="due_at">Sort by due date</option><option value="newest">Sort by newest</option></select>
      </div>
      <ErrorBanner error={error} />
      {loading ? <Loading /> : !data || data.length === 0 ? <EmptyState icon="check_box" title="No matching tasks" description="Try adjusting filters or create a new task." action={<Link href="/tasks/new" className="k-btn-primary">Create task</Link>} /> : (
        <div className="k-card overflow-x-auto">
          <table className="w-full min-w-[700px] text-left">
            <thead className="border-b border-light-outline-variant dark:border-dark-outline-variant text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant"><tr><th className="px-4 py-3">Task</th><th className="px-4 py-3">Status</th><th className="px-4 py-3">Priority</th><th className="px-4 py-3">Due</th><th className="px-4 py-3 text-right">Actions</th></tr></thead>
            <tbody className="divide-y divide-light-outline-variant dark:divide-dark-outline-variant">
              {data.map((t) => (
                <tr key={t.id} className="hover:bg-light-surface-container-low dark:hover:bg-dark-surface-container">
                  <td className="px-4 py-3">
                    <div className="flex items-center gap-3">
                      <input type="checkbox" checked={t.status === "completed"} disabled={busyId === t.id} onChange={() => act(t.id, () => patch(`/api/tasks/${t.id}`, { status: t.status === "completed" ? "todo" : "completed" }))} aria-label={`Complete ${t.title}`} />
                      <div><Link href={`/tasks/${t.id}/edit`} className={`text-body-lg ${t.status === "completed" ? "line-through text-light-on-surface-variant" : ""}`}>{t.title}</Link>{t.category && <div className="text-label-md text-light-on-surface-variant">{t.category}{t.recurrence !== "none" && ` · ${t.recurrence}`}</div>}</div>
                    </div>
                  </td>
                  <td className="px-4 py-3"><StatusBadge status={t.status} /></td>
                  <td className="px-4 py-3"><StatusBadge status={t.priority} /></td>
                  <td className="px-4 py-3 font-mono text-label-md tabular-nums">{formatLocal(t.due_at)}</td>
                  <td className="px-4 py-3 text-right">
                    <Link href={`/tasks/${t.id}/edit`} className="k-btn-secondary px-2 py-1 text-label-md">Edit</Link>{" "}
                    <button disabled={busyId === t.id} onClick={() => act(t.id, () => del(`/api/tasks/${t.id}`))} className="k-btn-secondary px-2 py-1 text-label-md text-light-error dark:text-dark-error">Delete</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
