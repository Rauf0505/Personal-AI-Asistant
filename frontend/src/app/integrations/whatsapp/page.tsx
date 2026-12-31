"use client";
import React, { useState, useEffect } from "react";
import Link from "next/link";
import { del, formatLocal, get, post } from "@/lib/api";
import { ErrorBanner, Loading, PageHeader, StatusBadge, useAsync } from "@/components/UI";

type Setup = { supported: boolean; method: string; ready: boolean; message?: string; requirements?: string[]; authorization_url: string | null; webhook_url?: string };
type Status = { status: string; account_identifier?: string; display_name?: string; phone_number?: string; last_error?: string; last_checked_at?: string; setup?: Setup };
type WebConnect = { status: string; qr?: string; phone_number?: string; error?: string };
type WebStatus = { status: string; qr?: string; phone_number?: string; error?: string };

export default function WhatsAppPage() {
  const { data, loading, error, reload } = useAsync(() => Promise.all([
    get<Status>("/api/integrations/whatsapp/status"),
    get<Setup>("/api/integrations/whatsapp/setup"),
    get<WebStatus>("/api/integrations/whatsapp-web/status"),
  ]));
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [qrCode, setQrCode] = useState<string | null>(null);
  const status = data?.[0], setup = data?.[1], webStatus = data?.[2];

  useEffect(() => {
    setQrCode(webStatus?.qr || null);
  }, [webStatus?.qr]);

  useEffect(() => {
    if (webStatus?.status !== "waiting" && webStatus?.status !== "qr_ready") return;
    const timer = window.setInterval(reload, 4000);
    return () => window.clearInterval(timer);
    // reload schedules a refresh; the status controls the polling lifetime.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [webStatus?.status]);

  const handleConnect = async () => {
    setBusy(true);
    setErr(null);
    try {
      const result = await post<WebConnect>("/api/integrations/whatsapp-web/connect");
      if (result.qr) {
        setQrCode(result.qr);
      } else if (result.error) {
        setErr(result.error);
      }
      reload();
    } catch (e: any) {
      setErr(e.message || "Failed to connect");
    } finally {
      setBusy(false);
    }
  };

  const handleDisconnect = async () => {
    setBusy(true);
    try {
      const result = await del<WebConnect>("/api/integrations/whatsapp-web/disconnect");
      if (result.status === "error") throw new Error(result.error || "Could not disconnect");
      setQrCode(null);
      reload();
    } catch (e: any) {
      setErr(e.message || "Failed to disconnect");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="max-w-3xl">
      <PageHeader title="WhatsApp connection" subtitle="Connect your personal WhatsApp via QR code (unofficial) or official Meta Business Platform." actions={<Link href="/integrations" className="k-btn-secondary">Back to integrations</Link>} />
      <ErrorBanner error={error || err} />
      {loading ? <Loading /> : (
        <div className="flex flex-col gap-5">
          {/* Official Meta Cloud API Section */}
          <div className="k-card p-gutter-lg">
            <div className="flex items-center justify-between">
              <h2 className="text-title-lg">Official Meta Cloud API</h2>
              <StatusBadge status={status?.status || "disconnected"} />
            </div>
            {status?.display_name && <p className="mt-3 text-body-md">Business account: <strong>{status.display_name}</strong></p>}
            {status?.phone_number && <p className="text-body-md">Phone number: <span className="font-mono">{status.phone_number}</span></p>}
            {status?.last_error && <p className="mt-2 text-body-sm text-light-error">{status.last_error}</p>}
            {status?.status === "connected" && <button disabled={busy} onClick={async () => { setBusy(true); await del("/api/integrations/whatsapp"); reload(); setBusy(false); }} className="k-btn-secondary mt-4 text-light-error">Disconnect Official WhatsApp</button>}
          </div>

          <div className="k-card p-gutter-lg">
            <h2 className="text-title-lg">Official Meta onboarding</h2>
            <p className="mt-2 text-body-md text-light-on-surface-variant dark:text-dark-on-surface-variant">
              {setup?.ready
                ? "Your Meta app is configured. Start the official Embedded Signup flow below. Eligible WhatsApp Business App accounts may scan the official coexistence QR during this flow."
                : setup?.message}
            </p>
            {setup?.requirements && <ul className="mt-4 list-disc pl-5 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{setup.requirements.map((r) => <li key={r}>{r}</li>)}</ul>}
            <div className="mt-5 flex flex-wrap gap-2">
              {setup?.authorization_url ? <a href={setup.authorization_url} className="k-btn-primary"><span className="material-symbols-outlined text-[18px]">qr_code_scanner</span>Start official Meta onboarding</a> : <button disabled className="k-btn-primary">Configure Meta credentials first</button>}
              {setup?.webhook_url && <span className="k-btn-secondary font-mono text-label-md">Webhook: {setup.webhook_url}</span>}
            </div>
          </div>

          {/* Unofficial WhatsApp Web QR Code Section */}
          <div className="k-card p-gutter-lg border-light-primary dark:border-dark-primary">
            <div className="flex items-center justify-between">
              <h2 className="text-title-lg"><span className="material-symbols-outlined text-[22px] mr-2">qr_code</span>Personal WhatsApp (QR Code)</h2>
              <StatusBadge status={webStatus?.status || "disconnected"} />
            </div>

            {webStatus?.status === "connected" && (
              <div className="mt-4 p-4 bg-light-success-container dark:bg-dark-success-container rounded-lg">
                <p className="text-body-md"><strong>Connected!</strong></p>
                {webStatus?.phone_number && <p className="text-body-sm">Phone: <span className="font-mono">{webStatus.phone_number}</span></p>}
                <button disabled={busy} onClick={handleDisconnect} className="k-btn-secondary mt-4 text-light-error">Disconnect WhatsApp Web</button>
              </div>
            )}

            {webStatus?.status === "qr_ready" && qrCode && (
              <div className="mt-4 p-4 bg-light-primary-container dark:bg-dark-primary-container rounded-lg">
                <p className="text-body-md"><strong>Scan this QR code with WhatsApp:</strong></p>
                <div className="mt-3 flex justify-center">
                  <img src={qrCode} alt="WhatsApp QR Code" className="max-w-xs border rounded" />
                </div>
                <p className="mt-3 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">
                  Open WhatsApp → Settings → Linked Devices → Link a Device → Scan QR
                </p>
                <button disabled={busy} onClick={handleDisconnect} className="k-btn-secondary mt-4 text-light-error">Cancel</button>
              </div>
            )}

            {(webStatus?.status === "disconnected" || webStatus?.status === "saved") && (
              <div className="mt-4">
                <p className="text-body-md text-light-on-surface-variant dark:text-dark-on-surface-variant">
                  {webStatus.status === "saved" ? "A previously linked session is saved on this server. Reconnect to resume it or unlink the device." : "Connect your personal WhatsApp account by scanning a QR code. This uses unofficial WhatsApp Web pairing."}
                </p>
                <button disabled={busy} onClick={handleConnect} className="k-btn-primary mt-4">
                  <span className="material-symbols-outlined text-[18px] mr-1">qr_code_scanner</span>{webStatus.status === "saved" ? "Reconnect" : "Generate QR Code"}
                </button>
              </div>
            )}

            {webStatus?.status === "waiting" && <p role="status" className="mt-4 text-body-md">Preparing your connection. This page will update automatically.</p>}

            {webStatus?.status === "error" && (
              <div className="mt-4 p-4 bg-light-error-container dark:bg-dark-error-container rounded-lg">
                <p className="text-body-md text-light-error"><strong>Connection error:</strong> {webStatus?.error || "Unknown error"}</p>
                <div className="mt-4 flex flex-wrap gap-2"><button disabled={busy} onClick={handleConnect} className="k-btn-primary">Retry</button><button disabled={busy} onClick={handleDisconnect} className="k-btn-secondary">Reset pairing</button></div>
              </div>
            )}
          </div>

          <div className="k-card p-gutter-lg">
            <h2 className="text-title-lg">Notes</h2>
            <ul className="mt-2 list-disc pl-5 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">
              <li>Official Meta Cloud API is recommended for production use (business accounts, webhooks, templates).</li>
              <li>QR code pairing uses unofficial WhatsApp Web protocol — may break if WhatsApp changes their API.</li>
              <li>QR pairing currently links the device only; messages are not yet connected to the assistant.</li>
              <li>The local connection runs while the backend is running. Reconnect after restarting it.</li>
              <li>Only one WhatsApp Web session can be active per account.</li>
            </ul>
          </div>
        </div>
      )}
    </div>
  );
}
