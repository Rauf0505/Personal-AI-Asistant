"use client";
import React, { useState } from "react";
import { del, formatLocal, get, patch, post, Reminder } from "@/lib/api";
import { EmptyState, ErrorBanner, Loading, Modal, PageHeader, StatusBadge, useAsync } from "@/components/UI";

function toLocalInput(iso?: string): string {
  if (!iso) return "";
  const d = new Date(iso);
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
}

export default function RemindersPage() {
  const [status, setStatus] = useState("all");
  const [q, setQ] = useState("");
  const { data, loading, error, reload } = useAsync(() => get<Reminder[]>(`/api/reminders?status=${status}&q=${encodeURIComponent(q)}`), [status, q]);
  const [modal, setModal] = useState(false);
  const [editId, setEditId] = useState<string | null>(null);
  const [history, setHistory] = useState<any[] | null>(null);
  const [form, setForm] = useState({ title: "", message: "", due_at: "", recurrence: "none" });
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const openCreate = () => { setEditId(null); setForm({ title: "", message: "", due_at: toLocalInput(new Date(Date.now() + 3600000).toISOString()), recurrence: "none" }); setErr(null); setModal(true); };
  const openEdit = (r: Reminder) => { setEditId(r.id); setForm({ title: r.title, message: r.message || "", due_at: toLocalInput(r.due_at), recurrence: r.recurrence }); setErr(null); setModal(true); };
  const save = async (e: React.FormEvent) => {
    e.preventDefault(); setBusy(true); setErr(null);
    try {
      const body = { ...form, due_at: new Date(form.due_at).toISOString() };
      if (editId) await patch(`/api/reminders/${editId}`, body); else await post("/api/reminders", body);
      setModal(false); reload();
    } catch (x: any) { setErr(x.message); } finally { setBusy(false); }
  };
  const viewHistory = async (id: string) => setHistory(await get(`/api/reminders/${id}/history`));

  return (
    <div>
      <PageHeader title="Reminders" subtitle="Persistent, reliable reminders with recurrence, snooze and delivery history." actions={<button onClick={openCreate} className="k-btn-primary"><span className="material-symbols-outlined text-[18px]">add</span>Create reminder</button>} />
      <div className="k-card mb-5 flex flex-wrap gap-3 p-3">
        <input className="k-input max-w-xs" placeholder="Search reminders…" value={q} onChange={(e) => setQ(e.target.value)} />
        <select className="k-input w-auto" value={status} onChange={(e) => setStatus(e.target.value)}>{["all", "pending", "sent", "cancelled", "failed"].map((s) => <option key={s}>{s}</option>)}</select>
      </div>
      <ErrorBanner error={error || err} />
      {loading ? <Loading /> : !data || data.length === 0 ? <EmptyState icon="alarm" title="No reminders" description="Create one or ask Kanso: “Remind me tomorrow at 9 AM to call the client.”" action={<button onClick={openCreate} className="k-btn-primary">Create reminder</button>} /> : (
        <div className="flex flex-col gap-3">
          {data.map((r) => (
            <div key={r.id} className="k-card flex flex-wrap items-center justify-between gap-4 p-4">
              <div>
                <div className="flex items-center gap-2"><h3 className="text-title-lg">{r.title}</h3><StatusBadge status={r.status} /></div>
                {r.message && <p className="mt-1 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{r.message}</p>}
                <p className="mt-1 font-mono text-label-md tabular-nums text-light-on-surface-variant dark:text-dark-on-surface-variant">{formatLocal(r.due_at)} PKT{r.recurrence !== "none" && ` · ${r.recurrence}`}</p>
                {r.upcoming.length > 0 && <p className="mt-1 text-label-md text-light-on-surface-variant">Next: {r.upcoming.slice(0, 3).map((u) => formatLocal(u)).join(" · ")}</p>}
                {r.last_error && <p className="mt-1 text-body-sm text-light-error dark:text-dark-error">Delivery failed: {r.last_error}</p>}
              </div>
              <div className="flex flex-wrap gap-2">
                <button onClick={() => viewHistory(r.id)} className="k-btn-secondary text-label-md">History</button>
                <button onClick={() => openEdit(r)} className="k-btn-secondary text-label-md">Edit</button>
                {r.status === "pending" && <button onClick={async () => { await post(`/api/reminders/${r.id}/snooze`, { minutes: 15 }); reload(); }} className="k-btn-secondary text-label-md">Snooze 15m</button>}
                {r.status === "pending" && <button onClick={async () => { await del(`/api/reminders/${r.id}`); reload(); }} className="k-btn-secondary text-label-md text-light-error dark:text-dark-error">Cancel</button>}
              </div>
            </div>
          ))}
        </div>
      )}
      <Modal open={modal} onClose={() => setModal(false)} title={editId ? "Edit reminder" : "Create reminder"}>
        <form onSubmit={save} className="flex flex-col gap-4">
          <div><label className="k-label">Title *</label><input required className="k-input" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} /></div>
          <div><label className="k-label">Message</label><textarea rows={2} className="k-input" value={form.message} onChange={(e) => setForm({ ...form, message: e.target.value })} /></div>
          <div><label className="k-label">Due at (Asia/Karachi) *</label><input required type="datetime-local" className="k-input" value={form.due_at} onChange={(e) => setForm({ ...form, due_at: e.target.value })} /></div>
          <div><label className="k-label">Recurrence</label><select className="k-input" value={form.recurrence} onChange={(e) => setForm({ ...form, recurrence: e.target.value })}>{["none", "daily", "weekdays", "weekly", "monthly", "yearly"].map((r) => <option key={r}>{r}</option>)}</select></div>
          <div className="flex justify-end gap-2"><button type="button" onClick={() => setModal(false)} className="k-btn-secondary">Cancel</button><button disabled={busy} className="k-btn-primary">{busy ? "Saving…" : "Save reminder"}</button></div>
        </form>
      </Modal>
      <Modal open={history !== null} onClose={() => setHistory(null)} title="Job execution history">
        {history && (history.length === 0 ? <p className="text-body-md">No executions recorded yet.</p> : <ul className="divide-y divide-light-outline-variant dark:divide-dark-outline-variant">{history.map((h) => <li key={h.id} className="py-2 text-body-sm"><StatusBadge status={h.status} /> <span className="ml-2 font-mono">{formatLocal(h.scheduled_for)}</span> <span className="ml-2 text-light-on-surface-variant">attempts: {h.attempts}</span>{h.error && <div className="mt-1 text-light-error">{h.error}</div>}</li>)}</ul>)}
      </Modal>
    </div>
  );
}
