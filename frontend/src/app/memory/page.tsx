"use client";
import React, { useState } from "react";
import { del, formatLocal, get, patch, post, Memory } from "@/lib/api";
import { EmptyState, ErrorBanner, Loading, Modal, PageHeader, useAsync } from "@/components/UI";

const TYPES = ["profile", "preferences", "personal_context", "projects", "task_context", "document_knowledge", "conversation_summary"];

export default function MemoryPage() {
  const [q, setQ] = useState("");
  const [type, setType] = useState("all");
  const { data, loading, error, reload } = useAsync(() => get<Memory[]>(`/api/memories?q=${encodeURIComponent(q)}&memory_type=${type === "all" ? "" : type}`), [q, type]);
  const [modal, setModal] = useState(false);
  const [editId, setEditId] = useState<string | null>(null);
  const [form, setForm] = useState({ title: "", content: "", memory_type: "personal_context", importance: 0.5, temporary: false, tags: "" });
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const open = (m?: Memory) => {
    setEditId(m?.id || null);
    setForm(m ? { title: m.title, content: m.content, memory_type: m.memory_type, importance: m.importance, temporary: m.temporary, tags: m.tags.join(", ") } : { title: "", content: "", memory_type: "personal_context", importance: 0.5, temporary: false, tags: "" });
    setErr(null); setModal(true);
  };
  const save = async (e: React.FormEvent) => {
    e.preventDefault(); setBusy(true); setErr(null);
    try {
      const body = { ...form, tags: form.tags.split(",").map((x) => x.trim()).filter(Boolean) };
      if (editId) await patch(`/api/memories/${editId}`, body); else await post("/api/memories", body);
      setModal(false); reload();
    } catch (x: any) { setErr(x.message); } finally { setBusy(false); }
  };

  return (
    <div>
      <PageHeader title="Memory" subtitle="Structured personal context that persists across conversations." actions={<button onClick={() => open()} className="k-btn-primary"><span className="material-symbols-outlined text-[18px]">add</span>Add memory</button>} />
      <div className="k-card mb-5 flex flex-wrap gap-3 p-3">
        <input className="k-input max-w-xs" placeholder="Search memories…" value={q} onChange={(e) => setQ(e.target.value)} />
        <select className="k-input w-auto" value={type} onChange={(e) => setType(e.target.value)}><option value="all">All types</option>{TYPES.map((t) => <option key={t} value={t}>{t.replace(/_/g, " ")}</option>)}</select>
      </div>
      <ErrorBanner error={error || err} />
      {loading ? <Loading /> : !data || data.length === 0 ? <EmptyState icon="psychology" title="No memories" description="Save facts, preferences and context so your assistant can help more accurately." action={<button onClick={() => open()} className="k-btn-primary">Add memory</button>} /> : (
        <div className="grid gap-gutter-md md:grid-cols-2">
          {data.map((m) => (
            <div key={m.id} className="k-card flex flex-col justify-between p-gutter-lg">
              <div>
                <div className="flex items-start justify-between gap-2"><h3 className="text-title-lg">{m.title}</h3><span className="k-pill bg-light-primary-container text-light-on-primary-container dark:bg-dark-primary-container dark:text-dark-on-primary-container">{m.memory_type.replace(/_/g, " ")}</span></div>
                <p className="mt-2 text-body-md">{m.content}</p>
                <p className="mt-3 text-label-md text-light-on-surface-variant">Importance {m.importance.toFixed(1)} · {m.temporary ? "Temporary" : "Persistent"} · {formatLocal(m.updated_at)}</p>
              </div>
              <div className="mt-4 flex gap-2"><button onClick={() => open(m)} className="k-btn-secondary text-label-md">Edit</button><button onClick={async () => { await del(`/api/memories/${m.id}`); reload(); }} className="k-btn-secondary text-label-md text-light-error dark:text-dark-error">Delete</button></div>
            </div>
          ))}
        </div>
      )}
      <Modal open={modal} onClose={() => setModal(false)} title={editId ? "Edit memory" : "Add memory"}>
        <form onSubmit={save} className="flex flex-col gap-4">
          <div><label className="k-label">Title *</label><input required className="k-input" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} /></div>
          <div><label className="k-label">Content *</label><textarea required rows={4} className="k-input" value={form.content} onChange={(e) => setForm({ ...form, content: e.target.value })} /></div>
          <div className="grid gap-3 sm:grid-cols-2">
            <div><label className="k-label">Type</label><select className="k-input" value={form.memory_type} onChange={(e) => setForm({ ...form, memory_type: e.target.value })}>{TYPES.map((t) => <option key={t} value={t}>{t.replace(/_/g, " ")}</option>)}</select></div>
            <div><label className="k-label">Importance ({form.importance.toFixed(1)})</label><input type="range" min={0} max={1} step={0.1} value={form.importance} onChange={(e) => setForm({ ...form, importance: Number(e.target.value) })} className="w-full" /></div>
          </div>
          <div><label className="k-label">Tags (comma separated)</label><input className="k-input" value={form.tags} onChange={(e) => setForm({ ...form, tags: e.target.value })} /></div>
          <label className="flex items-center gap-2 text-body-md"><input type="checkbox" checked={form.temporary} onChange={(e) => setForm({ ...form, temporary: e.target.checked })} /> Temporary information</label>
          <div className="flex justify-end gap-2"><button type="button" onClick={() => setModal(false)} className="k-btn-secondary">Cancel</button><button disabled={busy} className="k-btn-primary">{busy ? "Saving…" : "Save memory"}</button></div>
        </form>
      </Modal>
    </div>
  );
}
