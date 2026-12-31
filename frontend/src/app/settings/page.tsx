"use client";
import React, { useEffect, useState } from "react";
import { User, get, post } from "@/lib/api";
import { useAuth } from "@/components/AppProviders";
import { ErrorBanner, Loading, PageHeader, useAsync } from "@/components/UI";
import { InstallApp } from "@/components/InstallApp";

const TIMEZONES = ["Asia/Karachi", "UTC", "Asia/Dubai", "Europe/London", "America/New_York", "Europe/Berlin", "Asia/Kolkata"];

export default function SettingsPage() {
  const { user, updateUser } = useAuth();
  const [form, setForm] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [catName, setCatName] = useState("");
  const [catColor, setCatColor] = useState("#9B4500");
  const { data: categories, loading: catsLoading, reload: reloadCats } = useAsync(() => get<any[]>("/api/categories"));
  const { data: voiceConfig } = useAsync(() => get("/api/voice/config"));

  useEffect(() => {
    if (user && !form) setForm({
      full_name: user.full_name, language: user.language, timezone: user.timezone, theme: user.theme,
      notification_preferences: { in_app: true, whatsapp: false, email: false, ...user.notification_preferences },
      ai_preferences: { tone: "calm", daily_briefing: true, proactive_updates: true, ...user.ai_preferences },
      voice_preferences: { language: "en-US", auto_play: true, ...user.voice_preferences },
      privacy_preferences: { save_conversations: true, require_approval_external: true, ...user.privacy_preferences },
    });
  }, [user, form]);

  const save = async (e: React.FormEvent) => {
    e.preventDefault(); setBusy(true); setError(null); setSuccess(null);
    try { await updateUser(form); setSuccess("Preferences saved."); }
    catch (x: any) { setError(x.message); }
    finally { setBusy(false); }
  };
  const toggle = (group: string, key: string) => setForm({ ...form, [group]: { ...form[group], [key]: !form[group][key] } });

  if (!form) return <Loading />;

  return (
    <div className="max-w-3xl">
      <PageHeader title="Settings" subtitle="Preferences are stored per account and applied across all channels." />
      <ErrorBanner error={error} />
      {success && <div className="mb-4 rounded bg-light-success-container px-4 py-3 text-body-sm text-light-success dark:bg-dark-success-container dark:text-dark-success">{success}</div>}
      <form onSubmit={save} className="flex flex-col gap-5">
        <section className="k-card p-gutter-lg">
          <h2 className="mb-4 text-title-lg">General</h2>
          <div className="grid gap-4 sm:grid-cols-3">
            <div><label className="k-label">Display name</label><input className="k-input" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} /></div>
            <div><label className="k-label">Language</label><select className="k-input" value={form.language} onChange={(e) => setForm({ ...form, language: e.target.value })}><option value="en">English</option><option value="ur">اردو</option></select></div>
            <div><label className="k-label">Timezone</label><select className="k-input" value={form.timezone} onChange={(e) => setForm({ ...form, timezone: e.target.value })}>{TIMEZONES.map((t) => <option key={t}>{t}</option>)}</select></div>
          </div>
          <div className="mt-4"><label className="k-label">Theme</label><div className="flex gap-2">{(["light", "dark"] as const).map((t) => <button key={t} type="button" onClick={() => setForm({ ...form, theme: t })} className={`k-btn-secondary capitalize ${form.theme === t ? "border-light-primary text-light-primary dark:border-dark-primary dark:text-dark-primary" : ""}`}>{t}</button>)}</div></div>
        </section>

        <section className="k-card p-gutter-lg">
          <h2 className="mb-3 text-title-lg">Notifications</h2>
          {[["in_app", "In-app notifications"], ["whatsapp", "WhatsApp notifications (only when officially connected)"], ["email", "Email notifications"]].map(([key, label]) => (
            <label key={key} className="flex items-center gap-2 py-1.5 text-body-md"><input type="checkbox" checked={!!form.notification_preferences[key]} onChange={() => toggle("notification_preferences", key)} /> {label}</label>
          ))}
        </section>

        <section className="k-card p-gutter-lg">
          <h2 className="mb-3 text-title-lg">AI behaviour</h2>
          <div className="grid gap-4 sm:grid-cols-2">
            <div><label className="k-label">Tone</label><select className="k-input" value={form.ai_preferences.tone} onChange={(e) => setForm({ ...form, ai_preferences: { ...form.ai_preferences, tone: e.target.value } })}>{["calm", "direct", "detailed"].map((t) => <option key={t}>{t}</option>)}</select></div>
            <div className="flex flex-col justify-center gap-2">
              <label className="flex items-center gap-2 text-body-md"><input type="checkbox" checked={!!form.ai_preferences.daily_briefing} onChange={() => toggle("ai_preferences", "daily_briefing")} /> Daily briefing</label>
              <label className="flex items-center gap-2 text-body-md"><input type="checkbox" checked={!!form.ai_preferences.proactive_updates} onChange={() => toggle("ai_preferences", "proactive_updates")} /> Proactive updates</label>
            </div>
          </div>
        </section>

        <section className="k-card p-gutter-lg">
          <h2 className="mb-3 text-title-lg">Voice &amp; privacy</h2>
          <div className="grid gap-4 sm:grid-cols-2">
            <div><label className="k-label">Voice language</label><select className="k-input" value={form.voice_preferences.language} onChange={(e) => setForm({ ...form, voice_preferences: { ...form.voice_preferences, language: e.target.value } })}><option value="en-US">English (US)</option><option value="en-PK">English (Pakistan)</option><option value="ur-PK">اردو (Pakistan)</option></select></div>
            <div className="text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Speech transcription: <strong>{voiceConfig?.transcription || "…"}</strong> · Playback: <strong>{voiceConfig?.speech || "…"}</strong></div>
          </div>
          <div className="mt-3">
            <label className="flex items-center gap-2 py-1.5 text-body-md"><input type="checkbox" checked={!!form.voice_preferences.auto_play} onChange={() => toggle("voice_preferences", "auto_play")} /> Auto-play assistant replies</label>
            <label className="flex items-center gap-2 py-1.5 text-body-md"><input type="checkbox" checked={!!form.privacy_preferences.save_conversations} onChange={() => toggle("privacy_preferences", "save_conversations")} /> Save conversations for continuity</label>
            <label className="flex items-center gap-2 py-1.5 text-body-md"><input type="checkbox" checked={!!form.privacy_preferences.require_approval_external} onChange={() => toggle("privacy_preferences", "require_approval_external")} /> Require approval for all external actions</label>
          </div>
        </section>

        <div className="flex justify-end"><button disabled={busy} className="k-btn-primary">{busy ? "Saving…" : "Save preferences"}</button></div>
      </form>

      <InstallApp />
      <section className="k-card mt-6 p-gutter-lg">
        <h2 className="mb-3 text-title-lg">Task categories</h2>
        {catsLoading ? <p className="text-body-sm">Loading…</p> : (
          <div className="flex flex-wrap gap-2">
            {(categories || []).map((c) => <span key={c.id} className="k-pill border border-light-outline-variant dark:border-dark-outline-variant"><span className="mr-1.5 inline-block h-2 w-2 rounded-full" style={{ backgroundColor: c.color }} />{c.name}</span>)}
          </div>
        )}
        <div className="mt-4 flex flex-wrap items-end gap-2">
          <div className="flex-1 min-w-[160px]"><label className="k-label">New category</label><input className="k-input" value={catName} onChange={(e) => setCatName(e.target.value)} placeholder="Category name" /></div>
          <input type="color" value={catColor} onChange={(e) => setCatColor(e.target.value)} className="h-[38px] w-12 rounded border border-light-outline-variant bg-transparent" aria-label="Category color" />
          <button onClick={async () => { if (!catName.trim()) return; await post("/api/categories", { name: catName.trim(), color: catColor }); setCatName(""); reloadCats(); }} className="k-btn-primary">Add category</button>
        </div>
      </section>
    </div>
  );
}
