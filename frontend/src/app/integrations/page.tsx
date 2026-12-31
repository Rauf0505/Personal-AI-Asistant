"use client";
import React from "react";
import Link from "next/link";
import { del, get } from "@/lib/api";
import { ErrorBanner, Loading, PageHeader, StatusBadge, useAsync } from "@/components/UI";
import { AIProviders } from "@/components/AIProviders";

type IntegrationData = {
  connections: Record<string, any>;
  config: { google_configured: boolean; whatsapp_configured: boolean };
};

const ITEMS = [
  { key: "whatsapp", name: "WhatsApp (Official)", icon: "chat", desc: "Official Meta WhatsApp Business Platform", href: "/integrations/whatsapp" },
  { key: "whatsapp_web", name: "WhatsApp (QR Code)", icon: "qr_code_scanner", desc: "Personal WhatsApp via QR code (unofficial)", href: "/integrations/whatsapp" },
  { key: "google_calendar", name: "Google Calendar", icon: "calendar_today", desc: "Read, create and sync calendar events" },
  { key: "gmail", name: "Gmail", icon: "mail", desc: "Search messages and prepare drafts; send only after approval" },
];

export default function IntegrationsPage() {
  const { data, loading, error, reload } = useAsync(() => get<IntegrationData>("/api/integrations"));
  const { data: whatsappWeb } = useAsync(() => get<{ status: string }>("/api/integrations/whatsapp-web/status"));
  const startOAuth = async (provider: string) => {
    try {
      const res = await get<{ authorization_url: string }>(`/api/integrations/google/${provider}/start`);
      window.location.href = res.authorization_url;
    } catch (e: any) { alert(e.message); }
  };

  return (
    <div>
      <PageHeader title="Integrations" subtitle="Verified connections only. Disconnected services are never shown as active." />
      <ErrorBanner error={error} />
      {loading ? <Loading /> : (
        <div className="grid gap-gutter-md md:grid-cols-2 lg:grid-cols-3">
          {ITEMS.map((item) => {
            const conn = data?.connections[item.key];
            const status = item.key === "whatsapp_web" ? (whatsappWeb?.status || "unknown") : (conn?.status || "disconnected");
            return (
              <div key={item.key} className="k-card flex flex-col justify-between p-gutter-lg">
                <div>
                  <div className="flex items-center justify-between"><span className="material-symbols-outlined text-[26px] text-light-primary dark:text-dark-primary">{item.icon}</span><StatusBadge status={status} /></div>
                  <h2 className="mt-4 text-title-lg">{item.name}</h2>
                  <p className="mt-1 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{item.desc}</p>
                  {conn?.account_identifier && <p className="mt-2 font-mono text-label-md">{conn.display_name || conn.account_identifier}</p>}
                  {conn?.last_error && <p className="mt-2 text-body-sm text-light-error">{conn.last_error}</p>}
                </div>
                <div className="mt-5 flex flex-wrap gap-2">
                  {item.key === "whatsapp" && <Link href={item.href!} className="k-btn-primary">Manage connection</Link>}
                  {item.key === "whatsapp_web" && <Link href={item.href!} className="k-btn-primary">Connect via QR</Link>}
                  {(item.key === "google_calendar" || item.key === "gmail") && (status === "connected" ? <button onClick={async () => { await del(`/api/integrations/${item.key}`); reload(); }} className="k-btn-secondary text-light-error">Disconnect</button> : <button onClick={() => startOAuth(item.key)} className="k-btn-primary">Connect {item.name}</button>)}
                </div>
              </div>
            );
          })}
        </div>
      )}
      <AIProviders />
      <div className="k-card mt-6 p-gutter-lg">
        <h2 className="text-title-lg">Configuration status</h2>
        <ul className="mt-3 flex flex-col gap-2 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">
          <li>Google OAuth credentials: {data?.config.google_configured ? "Configured" : "Not configured — set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET"}</li>
          <li>Meta WhatsApp app credentials: {data?.config.whatsapp_configured ? "Configured" : "Not configured — set WHATSAPP_APP_ID, WHATSAPP_APP_SECRET, WHATSAPP_VERIFY_TOKEN"}</li>
        </ul>
      </div>
    </div>
  );
}
