"use client";
import React, { useState } from "react";
import { formatLocal, get, post, Approval } from "@/lib/api";
import { EmptyState, ErrorBanner, Loading, Modal, PageHeader, StatusBadge, useAsync } from "@/components/UI";

export default function ApprovalsPage() {
  const [status, setStatus] = useState("all");
  const { data, loading, error, reload } = useAsync(() => get<Approval[]>(`/api/approvals?status=${status}`), [status]);
  const [busy, setBusy] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [editTarget, setEditTarget] = useState<Approval | null>(null);
  const [reviewTarget, setReviewTarget] = useState<Approval | null>(null);
  const [editedPayload, setEditedPayload] = useState("");

  const decide = async (id: string, decision: string, edited?: Record<string, unknown>) => {
    setBusy(id); setErr(null);
    try { await post(`/api/approvals/${id}/${decision}`, edited ? { edited_payload: edited } : {}); reload(); return true; }
    catch (x: any) { setErr(x.message); reload(); return false; }
    finally { setBusy(null); }
  };

  return (
    <div>
      <PageHeader title="Approvals" subtitle="Sensitive external actions only execute after your explicit approval." />
      <div className="k-card mb-5 flex gap-2 overflow-x-auto p-3">
        {["all", "pending", "approved", "executed", "rejected", "expired", "failed"].map((s) => <button key={s} onClick={() => setStatus(s)} className={`k-btn-secondary shrink-0 whitespace-nowrap capitalize text-label-md ${status === s ? "border-light-primary text-light-primary dark:border-dark-primary dark:text-dark-primary" : ""}`}>{s}</button>)}
      </div>
      <ErrorBanner error={error || err} />
      {loading ? <Loading /> : !data || data.length === 0 ? <EmptyState icon="verified_user" title="Nothing here" description="No approval requests match this filter." /> : (
        <div className="flex flex-col gap-3">
          {data.map((a) => (
            <div key={a.id} className="k-card p-gutter-lg">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2"><span className="font-mono text-label-md uppercase text-light-primary dark:text-dark-primary">{a.action_type.replace(/_/g, " ")}</span><StatusBadge status={a.status} /><span className="k-pill bg-light-surface-container dark:bg-dark-surface-container capitalize">{a.risk_category} risk</span></div>
                  <h3 className="mt-2 text-title-lg">{a.summary}</h3>
                  <p className="mt-1 text-label-md text-light-on-surface-variant dark:text-dark-on-surface-variant">Created {formatLocal(a.created_at)} · Expires {formatLocal(a.expires_at)}</p>
                </div>
                {a.status === "pending" && <div className="flex gap-2">
                  <button disabled={busy === a.id} onClick={() => setReviewTarget(a)} className="k-btn-primary">Review action</button>
                  <button disabled={busy === a.id} onClick={() => { setEditTarget(a); setEditedPayload(JSON.stringify(a.payload, null, 2)); }} className="k-btn-secondary">Edit</button>
                  <button disabled={busy === a.id} onClick={() => decide(a.id, "reject")} className="k-btn-secondary text-light-error dark:text-dark-error">Reject</button>
                </div>}
              </div>
              <details className="mt-3"><summary className="cursor-pointer text-label-lg text-light-on-surface-variant dark:text-dark-on-surface-variant">Exact proposed payload</summary><pre className="mt-2 overflow-auto rounded bg-light-surface-container-low dark:bg-dark-surface-container p-3 font-mono text-[12px]">{JSON.stringify(a.payload, null, 2)}</pre></details>
              {a.result && <p className="mt-2 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Result: {a.result}</p>}
            </div>
          ))}
        </div>
      )}
      <Modal open={reviewTarget !== null} onClose={() => setReviewTarget(null)} title="Review action">
        {reviewTarget && <>
          <StatusBadge status={reviewTarget.status} />
          <h3 className="mt-3 font-display text-[28px] leading-tight">{reviewTarget.summary}</h3>
          <p className="mt-2 text-body-md text-light-on-surface-variant dark:text-dark-on-surface-variant">Review the exact details before approving. Nothing has been sent or changed by this approval yet.</p>
          <div className="mt-5 max-h-64 overflow-auto rounded-lg bg-light-surface-container-low p-4 dark:bg-dark-surface-container">
            {Object.entries(reviewTarget.payload).map(([key, value]) => <div key={key} className="mb-3 last:mb-0"><div className="text-label-md uppercase text-light-on-surface-variant dark:text-dark-on-surface-variant">{key.replace(/_/g, " ")}</div><div className="mt-1 whitespace-pre-wrap break-words text-body-md">{typeof value === "string" ? value : JSON.stringify(value, null, 2)}</div></div>)}
          </div>
          <div className="mt-5 flex flex-wrap gap-2"><button className="k-btn-primary flex-1" disabled={busy === reviewTarget.id} onClick={async () => { if (await decide(reviewTarget.id, "approve")) setReviewTarget(null); }}>Approve action</button><button className="k-btn-secondary" onClick={() => setReviewTarget(null)}>Back</button></div>
          {err && <p role="alert" className="mt-3 text-body-sm text-light-error dark:text-dark-error">{err}</p>}
        </>}
      </Modal>
      <Modal open={editTarget !== null} onClose={() => setEditTarget(null)} title="Edit before approval">
        <p className="mb-3 text-body-sm text-light-on-surface-variant">Approval is bound to the exact payload saved below.</p>
        <textarea rows={8} className="k-input font-mono text-[12px]" value={editedPayload} onChange={(e) => setEditedPayload(e.target.value)} />
        <div className="mt-4 flex justify-end gap-2">
          <button onClick={() => setEditTarget(null)} className="k-btn-secondary">Cancel</button>
          <button onClick={async () => { if (!editTarget) return; try { const parsed = JSON.parse(editedPayload); await decide(editTarget.id, "edit", parsed); setEditTarget(null); } catch (x: any) { setErr("Invalid JSON: " + x.message); } }} className="k-btn-primary">Save edited action</button>
        </div>
      </Modal>
    </div>
  );
}
