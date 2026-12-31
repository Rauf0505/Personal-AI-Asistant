"use client";
import React, { useEffect, useRef, useState } from "react";
import { formatLocal, get, post } from "@/lib/api";
import { ErrorBanner, PageHeader } from "@/components/UI";

type Conversation = { id: string; title: string; channel: string; updated_at: string };
type Message = { id: string; role: string; content: string; tool_calls: any[]; provider?: string; created_at: string };

export default function AIWorkspacePage() {
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [active, setActive] = useState<string | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [devMode, setDevMode] = useState(false);
  const [historyOpen, setHistoryOpen] = useState(false);
  const endRef = useRef<HTMLDivElement>(null);

  const loadConversations = React.useCallback(() => get<Conversation[]>("/api/conversations").then((c) => { setConversations(c); setActive((prev) => prev || (c.length ? c[0].id : null)); }), []);
  useEffect(() => { loadConversations().catch((e) => setError(e.message)); }, [loadConversations]);
  useEffect(() => { if (active) get(`/api/conversations/${active}`).then((c) => setMessages(c.messages)).catch((e) => setError(e.message)); }, [active]);
  useEffect(() => { endRef.current?.scrollIntoView({ behavior: "smooth" }); }, [messages, busy]);

  const send = async (e?: React.FormEvent, text?: string) => {
    e?.preventDefault();
    const content = (text ?? input).trim();
    if (!content || busy) return;
    setBusy(true); setError(null); setInput("");
    const optimisticId = "temp-" + Date.now();
    setMessages((m) => [...m, { id: optimisticId, role: "user", content, tool_calls: [], created_at: new Date().toISOString() }]);
    try {
      const res = await post<any>(active ? `/api/conversations/${active}/messages` : "/api/chat", { content, channel: "web" });
      setActive(res.conversation_id);
      setDevMode(!!res.development_mode);
      setMessages((m) => [...m, res.message]);
      get<{ messages: Message[] }>(`/api/conversations/${res.conversation_id}`).then((conversation) => setMessages(conversation.messages)).catch(() => {});
      loadConversations();
    } catch (x: any) { setMessages((m) => m.filter((item) => item.id !== optimisticId)); setInput(content); setError(x.message); }
    finally { setBusy(false); }
  };

  const newChat = async () => {
    const c = await post<Conversation>("/api/conversations", { title: "New conversation" });
    setActive(c.id); setMessages([]); loadConversations();
  };

  return (
    <div className="flex h-[calc(100dvh-10rem)] min-h-[20rem] flex-col gap-3 lg:h-[calc(100vh-8rem)] lg:flex-row">
      <aside className="k-card flex max-h-52 w-full shrink-0 flex-col overflow-hidden lg:max-h-none lg:w-64">
        <div className="flex items-center justify-between border-b border-light-outline-variant dark:border-dark-outline-variant p-3">
          <button type="button" onClick={() => setHistoryOpen((open) => !open)} aria-expanded={historyOpen} className="text-title-md lg:pointer-events-none">Conversations <span className="ml-1 text-label-md text-light-primary lg:hidden">{historyOpen ? "Hide" : "Show"}</span></button>
          <button onClick={newChat} className="k-btn-secondary px-2 py-1" aria-label="New conversation"><span className="material-symbols-outlined text-[18px]">add</span></button>
        </div>
        <div className={`${historyOpen ? "block" : "hidden"} flex-1 overflow-auto p-2 lg:block`}>
          {conversations.length === 0 && <p className="p-3 text-body-sm text-light-on-surface-variant">Start a conversation below.</p>}
          {conversations.map((c) => <button key={c.id} onClick={() => setActive(c.id)} className={`mb-1 block w-full rounded px-3 py-2 text-left text-body-sm ${active === c.id ? "bg-light-primary-container text-light-on-primary-container dark:bg-dark-primary-container dark:text-dark-on-primary-container" : "hover:bg-light-surface-container-low dark:hover:bg-dark-surface-container"}`}>
            <div className="truncate font-medium">{c.title}</div>
            <div className="text-label-md opacity-70">{c.channel} · {formatLocal(c.updated_at)}</div>
          </button>)}
        </div>
      </aside>

      <section className="k-card flex min-h-0 min-w-0 flex-1 flex-col overflow-hidden">
        <div className="flex items-center justify-between border-b border-light-outline-variant dark:border-dark-outline-variant px-4 py-3">
          <div><h1 className="text-title-lg">AI Workspace</h1><p className="text-label-md text-light-on-surface-variant">Approval-first · Conversation context persists across channels</p></div>
          {devMode && <span className="k-pill bg-light-primary-container text-light-on-primary-container dark:bg-dark-primary-container">Development intent mode</span>}
        </div>
        <ErrorBanner error={error} />
        <div className="flex-1 space-y-4 overflow-auto p-5">
          {messages.length === 0 && <div className="mx-auto max-w-lg pt-10 text-center">
            <span className="material-symbols-outlined text-[36px] text-light-primary dark:text-dark-primary">chat_bubble</span>
            <h2 className="mt-3 text-headline-md">What should I handle?</h2>
            <p className="mt-1 text-body-md text-light-on-surface-variant">Ask me to remember something, manage tasks, set reminders, or draft an email.</p>
            <div className="mt-5 flex flex-wrap justify-center gap-2">
              {["Remind me tomorrow at 9 AM to call the client", "Remind me every day at 8 PM to review my tasks", "Send an email to the client", "Give me today's briefing"].map((s) => <button key={s} onClick={() => send(undefined, s)} className="k-btn-secondary text-label-md">{s}</button>)}
            </div>
          </div>}
          {messages.map((m) => (
            <div key={m.id} className={`flex flex-col ${m.role === "user" ? "items-end" : "items-start"}`}>
              <div className={`max-w-[85%] whitespace-pre-wrap rounded-md px-4 py-3 text-body-md ${m.role === "user" ? "bg-light-primary-container text-light-on-primary-container dark:bg-dark-primary-container dark:text-dark-on-primary-container" : "border border-light-outline-variant dark:border-dark-outline-variant bg-light-surface-container-low dark:bg-dark-surface-container"}`}>{m.content}</div>
              {m.tool_calls && m.tool_calls.length > 0 && <div className="mt-2 flex flex-wrap gap-1.5">{m.tool_calls.map((t, i) => <span key={i} className="k-pill bg-light-surface-container dark:bg-dark-surface-container font-mono text-[11px]">{t.tool} · {t.status}</span>)}</div>}
              <span className="mt-1 text-label-md text-light-on-surface-variant">{m.role} · {formatLocal(m.created_at, { hour: "2-digit", minute: "2-digit" })}</span>
            </div>
          ))}
          {busy && <p className="text-body-sm text-light-on-surface-variant">Working…</p>}
          <div ref={endRef} />
        </div>
        <form onSubmit={send} className="flex items-center gap-2 border-t border-light-outline-variant dark:border-dark-outline-variant p-3">
          <input aria-label="Message Kanso AI" className="k-input" placeholder="Message Kanso AI…" value={input} onChange={(e) => setInput(e.target.value)} />
          <button disabled={busy || !input.trim()} className="k-btn-primary">Send</button>
        </form>
      </section>
    </div>
  );
}
