"use client";
import React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useAuth } from "@/components/AppProviders";
import { PageHeader, StatusBadge } from "@/components/UI";

export default function ProfilePage() {
  const { user, logout } = useAuth();
  const router = useRouter();
  if (!user) return null;

  return (
    <div className="max-w-2xl">
      <PageHeader title="Profile & account" subtitle="Your private account, session and channel identity." />
      <div className="k-card p-gutter-lg">
        <div className="flex items-center gap-4">
          <span className="flex h-14 w-14 items-center justify-center rounded-full bg-light-primary-container text-headline-md text-light-on-primary-container dark:bg-dark-primary-container dark:text-dark-on-primary-container">{(user.full_name || "U").slice(0, 2).toUpperCase()}</span>
          <div>
            <div className="text-headline-md">{user.full_name}</div>
            <div className="font-mono text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{user.email}</div>
          </div>
        </div>
        <dl className="mt-6 grid gap-4 border-t border-light-outline-variant dark:border-dark-outline-variant pt-5 sm:grid-cols-2">
          <div><dt className="text-label-md text-light-on-surface-variant">Timezone</dt><dd className="font-mono text-body-md">{user.timezone}</dd></div>
          <div><dt className="text-label-md text-light-on-surface-variant">Language</dt><dd className="font-mono text-body-md">{user.language}</dd></div>
          <div><dt className="text-label-md text-light-on-surface-variant">Appearance</dt><dd className="text-body-md capitalize">{user.theme}</dd></div>
          <div><dt className="text-label-md text-light-on-surface-variant">Onboarding</dt><dd className="mt-1"><StatusBadge status={user.onboarded ? "completed" : "pending"} /></dd></div>
        </dl>
        <div className="mt-6 flex flex-wrap gap-2 border-t border-light-outline-variant dark:border-dark-outline-variant pt-5">
          <Link href="/settings" className="k-btn-primary">Edit preferences</Link>
          <Link href="/integrations" className="k-btn-secondary">Manage connections</Link>
          <button onClick={() => { logout(); router.push("/"); }} className="k-btn-secondary text-light-error dark:text-dark-error">Sign out</button>
        </div>
      </div>
    </div>
  );
}
