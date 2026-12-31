"use client";
import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { get, patch, post, Task } from "@/lib/api";
import { ErrorBanner, PageHeader } from "@/components/UI";

function toLocalInput(iso: string | null | undefined): string {
  if (!iso) return "";
  const d = new Date(iso);
  const local = new Date(d.getTime() - d.getTimezoneOffset() * 60000);
  return local.toISOString().slice(0, 16);
}

export function TaskForm({ taskId }: { taskId?: string }) {
  const router = useRouter();
  const [cats, setCats] = useState<any[]>([]);
  const [form, setForm] = useState({
    title: "", description: "", status: "todo", priority: "medium", category_id: "", category: "",
    due_at: "", recurrence: "none", estimated_minutes: "",
  });
  const [loading, setLoading] = useState(!!taskId);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    get<any[]>("/api/categories").then(setCats).catch(() => {});
    if (taskId) get<Task>(`/api/tasks/${taskId}`).then((t) => setForm({
      title: t.title, description: t.description || "", status: t.status, priority: t.priority,
      category_id: t.category_id || "", category: t.category || "", due_at: toLocalInput(t.due_at),
      recurrence: t.recurrence, estimated_minutes: t.estimated_minutes ? String(t.estimated_minutes) : "",
    })).catch((e) => setError(e.message)).finally(() => setLoading(false));
  }, [taskId]);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault(); setBusy(true); setError(null);
    try {
      const payload: any = {
        title: form.title.trim(), description: form.description || null, status: form.status, priority: form.priority,
        recurrence: form.recurrence, category_id: form.category_id || null, category: form.category || null,
        due_at: form.due_at ? new Date(form.due_at).toISOString() : null,
        estimated_minutes: form.estimated_minutes ? Number(form.estimated_minutes) : null,
      };
      if (taskId) await patch(`/api/tasks/${taskId}`, payload); else await post("/api/tasks", payload);
      router.push("/tasks");
    } catch (x: any) { setError(x.message); }
    finally { setBusy(false); }
  };

  if (loading) return <div className="k-card p-8">Loading task…</div>;

  return (
    <div className="max-w-2xl">
      <PageHeader title={taskId ? "Edit task" : "Create task"} subtitle="Deadlines automatically appear on your calendar." />
      <ErrorBanner error={error} />
      <form onSubmit={submit} className="k-card flex flex-col gap-4 p-gutter-lg">
        <div><label className="k-label">Title *</label><input required className="k-input" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} placeholder="What needs to be done?" /></div>
        <div><label className="k-label">Description</label><textarea rows={3} className="k-input" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} /></div>
        <div className="grid gap-4 sm:grid-cols-2">
          <div><label className="k-label">Due date &amp; time (local)</label><input type="datetime-local" className="k-input" value={form.due_at} onChange={(e) => setForm({ ...form, due_at: e.target.value })} /></div>
          <div><label className="k-label">Priority</label><select className="k-input" value={form.priority} onChange={(e) => setForm({ ...form, priority: e.target.value })}>{["low", "medium", "high", "urgent"].map((p) => <option key={p}>{p}</option>)}</select></div>
          <div><label className="k-label">Status</label><select className="k-input" value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value })}>{["todo", "in_progress", "completed", "cancelled"].map((s) => <option key={s} value={s}>{s.replace("_", " ")}</option>)}</select></div>
          <div><label className="k-label">Category</label><select className="k-input" value={form.category_id} onChange={(e) => { const c = cats.find((x) => x.id === e.target.value); setForm({ ...form, category_id: e.target.value, category: c?.name || "" }); }}><option value="">None</option>{cats.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></div>
          <div><label className="k-label">Recurrence</label><select className="k-input" value={form.recurrence} onChange={(e) => setForm({ ...form, recurrence: e.target.value })}>{["none", "daily", "weekdays", "weekly", "monthly", "yearly"].map((r) => <option key={r}>{r}</option>)}</select></div>
          <div><label className="k-label">Estimated minutes</label><input type="number" min={1} max={1440} className="k-input" value={form.estimated_minutes} onChange={(e) => setForm({ ...form, estimated_minutes: e.target.value })} /></div>
        </div>
        <div className="flex justify-end gap-2 pt-2"><button type="button" onClick={() => router.back()} className="k-btn-secondary">Cancel</button><button disabled={busy} className="k-btn-primary">{busy ? "Saving…" : taskId ? "Save changes" : "Create task"}</button></div>
      </form>
    </div>
  );
}
