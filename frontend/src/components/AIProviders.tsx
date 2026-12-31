"use client";
import React, { useState } from "react";
import { del, get, post } from "@/lib/api";
import { ErrorBanner, Loading, useAsync } from "@/components/UI";

type Provider = { id: string; name: string; connected: boolean; active: boolean; model: string | null };
type Model = { id: string; name: string };
type Catalog = { models: Model[] };

export function AIProviders() {
  const { data, loading, error, reload } = useAsync(() => get<Provider[]>("/api/ai-providers"));
  const [selected, setSelected] = useState("openai");
  const [key, setKey] = useState("");
  const [models, setModels] = useState<Model[]>([]);
  const [model, setModel] = useState("");
  const [modelQuery, setModelQuery] = useState("");
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const current = data?.find((p) => p.id === selected);
  const active = data?.find((p) => p.active);
  const visibleModels = models.filter((item) => `${item.name} ${item.id}`.toLowerCase().includes(modelQuery.trim().toLowerCase()));

  const run = async (action: () => Promise<void>) => {
    setBusy(true); setFailure(null); setNotice(null);
    try { await action(); } catch (e: any) { setFailure(e.message || "Could not complete the request."); }
    finally { setBusy(false); }
  };
  const showModels = (result: Catalog) => {
    setModelQuery("");
    setModels(result.models);
    setModel(result.models.some((m) => m.id === current?.model) ? current!.model! : result.models[0]?.id || "");
  };

  return <section className="mt-8" aria-labelledby="ai-connections-title">
    <div className="mb-4">
      <h2 id="ai-connections-title" className="text-headline-md">AI models</h2>
      <p className="mt-1 text-body-md text-light-on-surface-variant dark:text-dark-on-surface-variant">Connect a provider, load its available models, and choose one for your assistant.</p>
    </div>
    <div className="k-card p-gutter-lg">
      <p className="mb-5 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{active ? <>Active: <strong>{active.name}</strong> · {active.model}</> : "No provider selected. The assistant uses its server configuration or development mode."}</p>
      <ErrorBanner error={error || failure} />
      {notice && <p role="status" className="mb-4 text-body-sm text-light-success dark:text-dark-success">{notice}</p>}
      {loading ? <Loading /> : <div className="flex max-w-2xl flex-col gap-4">
        <div>
          <label htmlFor="ai-provider" className="k-label">Provider</label>
          <select id="ai-provider" className="k-input" value={selected} disabled={busy} onChange={(e) => { setSelected(e.target.value); setKey(""); setModels([]); setModel(""); setModelQuery(""); setFailure(null); setNotice(null); }}>
            {(data || []).map((p) => <option key={p.id} value={p.id}>{p.name}{p.connected ? " · connected" : ""}</option>)}
          </select>
        </div>
        <div>
          <label htmlFor="ai-key" className="k-label">API key {current?.connected && <span>(enter a new key to replace it)</span>}</label>
          <input id="ai-key" type="password" autoComplete="off" className="k-input" value={key} disabled={busy} onChange={(e) => setKey(e.target.value)} placeholder="Paste provider API key" />
          <p className="mt-2 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Your key is sent to the selected provider to retrieve its catalog and is stored encrypted by this server.</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button className="k-btn-primary" disabled={busy || !key.trim()} onClick={() => run(async () => { const result = await post<Catalog>(`/api/ai-providers/${selected}/connect`, { api_key: key }); setKey(""); showModels(result); reload(); setNotice("Provider connected. Choose a model below."); })}>{busy ? "Working…" : "Connect and load models"}</button>
          {current?.connected && <button className="k-btn-secondary" disabled={busy} onClick={() => run(async () => { showModels(await get<Catalog>(`/api/ai-providers/${selected}/models`)); setNotice("Model list refreshed."); })}>Refresh models</button>}
          {current?.connected && <button className="k-btn-secondary text-light-error dark:text-dark-error" disabled={busy} onClick={() => run(async () => { await del(`/api/ai-providers/${selected}`); setModels([]); setModel(""); reload(); setNotice("Provider disconnected."); })}>Disconnect</button>}
        </div>
        {models.length > 0 && <div className="border-t border-light-outline-variant pt-4 dark:border-dark-outline-variant">
          <label htmlFor="ai-model-search" className="k-label">Search models</label>
          <input id="ai-model-search" type="search" className="k-input mb-3" value={modelQuery} disabled={busy} placeholder="Filter by name or ID" onChange={(e) => { const query = e.target.value; const matches = models.filter((item) => `${item.name} ${item.id}`.toLowerCase().includes(query.trim().toLowerCase())); setModelQuery(query); if (!matches.some((item) => item.id === model)) setModel(matches[0]?.id || ""); }} />
          <label htmlFor="ai-model" className="k-label">Available models ({visibleModels.length}{visibleModels.length !== models.length ? ` of ${models.length}` : ""})</label>
          <select id="ai-model" className="k-input" value={model} disabled={busy || visibleModels.length === 0} onChange={(e) => setModel(e.target.value)}>{visibleModels.length === 0 ? <option value="">No matching models</option> : visibleModels.map((m) => <option key={m.id} value={m.id}>{m.name}{m.name !== m.id ? ` (${m.id})` : ""}</option>)}</select>
          <p className="mt-2 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Catalog access does not guarantee that every model supports chat or tool use, or is available under your billing plan.</p>
          <button className="k-btn-primary mt-3" disabled={busy || !model} onClick={() => run(async () => { await post(`/api/ai-providers/${selected}/select`, { model }); reload(); setNotice("Model selected for the assistant."); })}>Use this model</button>
        </div>}
      </div>}
    </div>
  </section>;
}
