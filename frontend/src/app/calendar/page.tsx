"use client";
import React, { useMemo, useState } from "react";
import Link from "next/link";
import { del, formatLocal, get, patch, post, Schedule, Task } from "@/lib/api";
import { EmptyState, ErrorBanner, Loading, Modal, PageHeader, useAsync } from "@/components/UI";

function toLocalInput(iso: string | undefined): string {
  if (!iso) return "";
  const d = new Date(iso);
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
}

export default function CalendarPage() {
  const [view, setView] = useState<"month" | "week" | "day">("month");
  const [anchor, setAnchor] = useState(new Date());
  const [modal, setModal] = useState(false);
  const [editId, setEditId] = useState<string | null>(null);
  const [form, setForm] = useState({ title: "", start_at: "", end_at: "", location: "", description: "" });
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const { data, loading, error: loadErr, reload } = useAsync(() => Promise.all([get<Schedule[]>("/api/schedules"), get<Task[]>("/api/tasks")]));
  const schedules = React.useMemo(() => data?.[0] || [], [data]);
  const tasks = React.useMemo(() => data?.[1] || [], [data]);

  const conflicts = useMemo(() => {
    const out: Record<string, string[]> = {};
    for (let i = 0; i < schedules.length; i++) for (let j = i + 1; j < schedules.length; j++) {
      const a = schedules[i], b = schedules[j];
      if (new Date(a.start_at) < new Date(b.end_at) && new Date(b.start_at) < new Date(a.end_at)) {
        (out[a.id] ||= []).push(b.title); (out[b.id] ||= []).push(a.title);
      }
    }
    return out;
  }, [schedules]);

  const openCreate = (date?: Date) => {
    const start = date || anchor;
    setEditId(null);
    setForm({ title: "", start_at: toLocalInput(start.toISOString()), end_at: toLocalInput(new Date(start.getTime() + 3600000).toISOString()), location: "", description: "" });
    setError(null); setModal(true);
  };
  const openEdit = (s: Schedule) => {
    setEditId(s.id);
    setForm({ title: s.title, start_at: toLocalInput(s.start_at), end_at: toLocalInput(s.end_at), location: s.location || "", description: s.description || "" });
    setError(null); setModal(true);
  };
  const save = async (e: React.FormEvent) => {
    e.preventDefault(); setBusy(true); setError(null);
    try {
      const body = { ...form, start_at: new Date(form.start_at).toISOString(), end_at: new Date(form.end_at).toISOString() };
      if (editId) await patch(`/api/schedules/${editId}`, body); else await post("/api/schedules", body);
      setModal(false); reload();
    } catch (x: any) { setError(x.message); } finally { setBusy(false); }
  };
  const shift = (dir: number) => setAnchor((a) => new Date(a.getFullYear(), a.getMonth() + (view === "month" ? dir : 0), a.getDate() + (view === "day" ? dir : view === "week" ? dir * 7 : 0)));

  const visible = useMemo(() => {
    const start = new Date(anchor);
    if (view === "month") { start.setDate(1); start.setHours(0, 0, 0, 0); }
    else if (view === "week") { start.setDate(start.getDate() - start.getDay()); start.setHours(0, 0, 0, 0); }
    else start.setHours(0, 0, 0, 0);
    const end = view === "month" ? new Date(start.getFullYear(), start.getMonth() + 1, 1) : new Date(start.getTime() + (view === "week" ? 7 : 1) * 86400000);
    return {
      start, end,
      events: schedules.filter((s) => new Date(s.start_at) >= start && new Date(s.start_at) < end),
      dueTasks: tasks.filter((t) => t.due_at && t.status !== "completed" && new Date(t.due_at) >= start && new Date(t.due_at) < end),
    };
  }, [anchor, view, schedules, tasks]);

  const days = useMemo(() => {
    const arr: Date[] = [];
    const start = new Date(visible.start);
    if (view === "month") start.setDate(start.getDate() - start.getDay());
    const count = view === "month" ? 42 : view === "week" ? 7 : 1;
    for (let i = 0; i < count; i++) arr.push(new Date(start.getFullYear(), start.getMonth(), start.getDate() + i));
    return arr;
  }, [visible.start, view]);

  const agenda = useMemo(() => [
    ...visible.events.map((event) => ({ id: event.id, title: event.title, at: event.start_at, event, kind: "event" as const })),
    ...visible.dueTasks.filter((task) => task.due_at).map((task) => ({ id: task.id, title: task.title, at: task.due_at!, kind: "task" as const })),
  ].sort((a, b) => new Date(a.at).getTime() - new Date(b.at).getTime()), [visible.events, visible.dueTasks]);

  return (
    <div>
      <PageHeader title="Calendar" subtitle="Schedules, deadlines and conflicts in one view (local time)." actions={
        <>
          <div className="flex rounded border border-light-outline-variant dark:border-dark-outline-variant p-0.5">
            {(["month", "week", "day"] as const).map((v) => <button key={v} onClick={() => setView(v)} className={`rounded px-3 py-1.5 text-label-lg capitalize ${view === v ? "bg-light-primary-container text-light-on-primary-container dark:bg-dark-primary-container dark:text-dark-on-primary-container" : ""}`}>{v}</button>)}
          </div>
          <button onClick={() => openCreate()} className="k-btn-primary"><span className="material-symbols-outlined text-[18px]">add</span>Create event</button>
        </>
      } />
      <ErrorBanner error={loadErr || error} />
      <div className="k-card p-4">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2"><button aria-label="Previous period" onClick={() => shift(-1)} className="k-btn-secondary px-2 py-1"><span className="material-symbols-outlined">chevron_left</span></button><h2 className="text-title-lg capitalize">{anchor.toLocaleDateString("en-PK", { month: "long", year: "numeric", ...(view === "day" ? { day: "numeric" } : {}) })}</h2><button aria-label="Next period" onClick={() => shift(1)} className="k-btn-secondary px-2 py-1"><span className="material-symbols-outlined">chevron_right</span></button><button onClick={() => setAnchor(new Date())} className="k-btn-secondary text-label-md">Today</button></div>
          <span className="text-label-md text-light-on-surface-variant">Asia/Karachi</span>
        </div>
        {loading ? <Loading /> : (
          <div className={`grid gap-px overflow-hidden rounded border border-light-outline-variant dark:border-dark-outline-variant bg-light-outline-variant dark:bg-dark-outline-variant ${view === "day" ? "grid-cols-1" : "grid-cols-[repeat(7,minmax(0,1fr))]"}`}>
            {view !== "day" && ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"].map((d) => <div key={d} className="bg-light-surface dark:bg-dark-surface px-0 py-2 text-center text-label-md text-light-on-surface-variant sm:px-2"><span className="sm:hidden">{d[0]}</span><span className="hidden sm:inline">{d}</span></div>)}
            {days.map((day) => {
              const dayEvents = visible.events.filter((e) => new Date(e.start_at).toDateString() === day.toDateString());
              const dayTasks = visible.dueTasks.filter((t) => t.due_at && new Date(t.due_at).toDateString() === day.toDateString());
              const inMonth = day.getMonth() === anchor.getMonth() || view !== "month";
              return (
                <div key={day.toISOString()} className={`min-h-[90px] min-w-0 bg-light-surface p-1 dark:bg-dark-surface sm:min-h-[110px] sm:p-2 ${inMonth ? "" : "opacity-50"}`}>
                  <div className="mb-1 flex items-center justify-between"><button onClick={() => openCreate(day)} aria-label={`Add event on ${day.toDateString()}`} className={`text-label-md tabular-nums ${day.toDateString() === new Date().toDateString() ? "rounded-full bg-light-primary px-1.5 text-light-on-primary" : ""}`}>{day.getDate()}</button><button onClick={() => openCreate(day)} aria-label={`Add event on ${day.toDateString()}`} className="hidden text-light-on-surface-variant hover:text-light-primary sm:block"><span className="material-symbols-outlined text-[14px]">add</span></button></div>
                  <div className="flex flex-col gap-1">
                    {dayEvents.map((e) => <button key={e.id} onClick={() => openEdit(e)} className={`truncate rounded px-1.5 py-1 text-left text-label-md ${conflicts[e.id]?.length ? "border border-light-error text-light-error dark:border-dark-error" : "bg-light-primary-container text-light-on-primary-container dark:bg-dark-primary-container dark:text-dark-on-primary-container"}`} title={conflicts[e.id]?.length ? `Conflicts with: ${conflicts[e.id].join(", ")}` : formatLocal(e.start_at)}>{e.title}</button>)}
                    {dayTasks.map((t) => <div key={t.id} className="truncate rounded bg-light-surface-container px-1.5 py-1 text-label-md text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant" title={`Task due: ${formatLocal(t.due_at)}`}>✓ {t.title}</div>)}
                  </div>
                </div>
              );
            })}
          </div>
        )}
        {Object.keys(conflicts).length > 0 && <p className="mt-3 text-body-sm text-light-error dark:text-dark-error"><span className="material-symbols-outlined align-middle text-[16px]">warning</span> {Object.keys(conflicts).length} event(s) have scheduling conflicts (highlighted).</p>}
      </div>
      {!loading && <section className="k-card mt-4 p-4 sm:hidden" aria-label="Calendar agenda">
        <h2 className="text-title-lg">Agenda</h2>
        {agenda.length === 0 ? <p className="mt-2 text-body-sm text-light-on-surface-variant">No events or deadlines in this view.</p> : <ul className="mt-2 divide-y divide-light-outline-variant dark:divide-dark-outline-variant">{agenda.map((item) => <li key={`${item.kind}-${item.id}`} className="py-3">
          {item.kind === "event" ? <button className="text-left text-body-md font-medium" onClick={() => openEdit(item.event)}>{item.title}</button> : <Link className="text-body-md font-medium" href={`/tasks/${item.id}/edit`}>{item.title}</Link>}
          <p className="mt-1 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{item.kind === "event" ? "Event" : "Task due"} · {formatLocal(item.at)}</p>
        </li>)}</ul>}
      </section>}
      <Modal open={modal} onClose={() => setModal(false)} title={editId ? "Edit event" : "Create event"}>
        <form onSubmit={save} className="flex flex-col gap-4">
          <div><label className="k-label">Title *</label><input required className="k-input" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} /></div>
          <div className="grid gap-3 sm:grid-cols-2"><div><label className="k-label">Start *</label><input required type="datetime-local" className="k-input" value={form.start_at} onChange={(e) => setForm({ ...form, start_at: e.target.value })} /></div><div><label className="k-label">End *</label><input required type="datetime-local" className="k-input" value={form.end_at} onChange={(e) => setForm({ ...form, end_at: e.target.value })} /></div></div>
          <div><label className="k-label">Location</label><input className="k-input" value={form.location} onChange={(e) => setForm({ ...form, location: e.target.value })} /></div>
          <div><label className="k-label">Description</label><textarea rows={2} className="k-input" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} /></div>
          <div className="flex justify-end gap-2">{editId && <button type="button" onClick={async () => { await del(`/api/schedules/${editId}`); setModal(false); reload(); }} className="k-btn-secondary text-light-error">Delete event</button>}<button type="button" onClick={() => setModal(false)} className="k-btn-secondary">Cancel</button><button disabled={busy} className="k-btn-primary">{busy ? "Saving…" : "Save event"}</button></div>
        </form>
      </Modal>
      {!loading && schedules.length === 0 && <div className="mt-4"><EmptyState icon="calendar_today" title="No events yet" description="Create an event or set a task deadline." /></div>}
    </div>
  );
}
