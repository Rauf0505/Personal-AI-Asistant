"use client";
import React, { useState } from "react";
import Link from "next/link";
import { get } from "@/lib/api";
import { ErrorBanner, Loading, PageHeader } from "@/components/UI";

type Results = Record<string, Array<{ id: string; title: string; status?: string; href: string }>>;

export default function SearchPage() {
  const [q, setQ] = useState("");
  const [results, setResults] = useState<Results | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const run = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!q.trim()) return;
    setLoading(true); setError(null);
    try { setResults(await get<Results>(`/api/search?q=${encodeURIComponent(q.trim())}`)); }
    catch (x: any) { setError(x.message); }
    finally { setLoading(false); }
  };

  const total = results ? Object.values(results).reduce((n, arr) => n + arr.length, 0) : 0;

  return (
    <div className="max-w-3xl">
      <PageHeader title="Global search" subtitle="Search tasks, reminders, calendar events, memories and conversations." />
      <ErrorBanner error={error} />
      <form onSubmit={run} className="k-card mb-5 flex gap-2 p-3">
        <input autoFocus className="k-input" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Type a keyword and press Enter…" />
        <button className="k-btn-primary">Search</button>
      </form>
      {loading ? <Loading /> : results ? (
        total === 0 ? <div className="k-card p-8 text-center text-body-md text-light-on-surface-variant">No results for “{q}”.</div> :
          <div className="flex flex-col gap-4">
            {Object.entries(results).map(([key, items]) => items.length > 0 && (
              <section key={key} className="k-card p-gutter-lg">
                <h2 className="mb-3 text-title-lg capitalize">{key} <span className="text-label-md text-light-on-surface-variant">({items.length})</span></h2>
                <ul className="divide-y divide-light-outline-variant dark:divide-dark-outline-variant">
                  {items.map((item) => <li key={item.id} className="py-2"><Link href={item.href} className="flex items-center justify-between text-body-md hover:text-light-primary dark:hover:text-dark-primary"><span>{item.title}</span><span className="material-symbols-outlined text-[16px]">arrow_forward</span></Link></li>)}
                </ul>
              </section>
            ))}
          </div>
      ) : null}
    </div>
  );
}
