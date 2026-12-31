"use client";
import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/components/AppProviders";
import { ErrorBanner, PageHeader } from "@/components/UI";

const TIMEZONES = ["Asia/Karachi", "UTC", "Asia/Dubai", "Europe/London", "America/New_York"];
const LANGUAGES = ["en", "ur"];

export default function OnboardingPage() {
  const { user, updateUser } = useAuth();
  const router = useRouter();
  const [form, setForm] = useState({
    full_name: user?.full_name || "",
    language: user?.language || "en",
    timezone: user?.timezone || "Asia/Karachi",
    theme: user?.theme || "light",
    notification_preferences: user?.notification_preferences || { in_app: true, whatsapp: false, email: false },
  });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!user) return null;

  const save = async () => {
    setBusy(true); setError(null);
    try {
      await updateUser({ ...form, onboarded: true });
      router.push("/");
    } catch (e: any) { setError(e.message); }
    finally { setBusy(false); }
  };

  return (
    <div className="max-w-2xl">
      <PageHeader title="Welcome to Kanso AI" subtitle="Set up your private assistant. You can change these any time in Settings." />
      <ErrorBanner error={error} />
      <div className="k-card flex flex-col gap-5 p-gutter-lg">
        <div><label className="k-label">Your name</label><input className="k-input" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} /></div>
        <div className="grid gap-4 sm:grid-cols-2">
          <div><label className="k-label">Language</label><select className="k-input" value={form.language} onChange={(e) => setForm({ ...form, language: e.target.value })}>{LANGUAGES.map((l) => <option key={l} value={l}>{l === "en" ? "English" : "اردو (Urdu)"}</option>)}</select></div>
          <div><label className="k-label">Timezone</label><select className="k-input" value={form.timezone} onChange={(e) => setForm({ ...form, timezone: e.target.value })}>{TIMEZONES.map((t) => <option key={t}>{t}</option>)}</select></div>
        </div>
        <div><label className="k-label">Appearance</label><div className="flex gap-2">{(["light", "dark"] as const).map((t) => <button key={t} type="button" onClick={() => setForm({ ...form, theme: t })} className={`k-btn-secondary capitalize ${form.theme === t ? "border-light-primary text-light-primary dark:border-dark-primary dark:text-dark-primary" : ""}`}>{t}</button>)}</div></div>
        <div className="border-t border-light-outline-variant dark:border-dark-outline-variant pt-4">
          <div className="mb-3 text-title-md">Notification preferences</div>
          {[["in_app", "In-app notifications"], ["whatsapp", "WhatsApp notifications (requires connected account)"], ["email", "Email notifications"]].map(([key, label]) => (
            <label key={key} className="flex items-center gap-2 py-1.5 text-body-md">
              <input type="checkbox" checked={!!form.notification_preferences[key]} onChange={(e) => setForm({ ...form, notification_preferences: { ...form.notification_preferences, [key]: e.target.checked } })} /> {label}
            </label>
          ))}
        </div>
        <div className="flex justify-end gap-2"><button onClick={save} disabled={busy} className="k-btn-primary">{busy ? "Saving…" : "Finish setup"}</button></div>
      </div>
    </div>
  );
}
