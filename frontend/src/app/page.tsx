"use client";
import React from "react";
import Link from "next/link";
import { formatLocal, get, DashboardData } from "@/lib/api";
import { EmptyState, ErrorBanner, Loading, PageHeader, StatusBadge, useAsync } from "@/components/UI";
import { useAuth } from "@/components/AppProviders";

export default function DashboardPage() {
  const { user } = useAuth();
  const { data, loading, error } = useAsync(() => get<DashboardData>("/api/dashboard"));
  if (loading) return <Loading />;
  if (error) return <ErrorBanner error={error} />;
  if (!data) return null;

  const cards = [
    { label: "Open tasks", value: data.stats.open_tasks, href: "/tasks", icon: "check_box" },
    { label: "Today's tasks", value: data.stats.today_tasks, href: "/tasks", icon: "today" },
    { label: "Upcoming events", value: data.stats.upcoming_events, href: "/calendar", icon: "calendar_today" },
    { label: "Pending reminders", value: data.stats.pending_reminders, href: "/reminders", icon: "alarm" },
    { label: "Awaiting approval", value: data.stats.pending_approvals, href: "/approvals", icon: "verified_user" },
    { label: "Unread notifications", value: data.stats.unread_notifications, href: "/notifications", icon: "notifications" },
  ];

  return (
    <div>
      <section className="mb-7 md:hidden">
        <p className="text-label-lg font-semibold uppercase tracking-wide text-light-primary dark:text-dark-primary">Your day, in focus</p>
        <h1 className="mt-2 font-display text-[38px] leading-[1.12]">Hello, {user?.full_name?.split(" ")[0] || "there"}.</h1>
        <p className="mt-2 text-body-lg text-light-on-surface-variant dark:text-dark-on-surface-variant">What can I take off your plate?</p>
        <div className="mt-6 rounded-[24px] bg-[#532200] p-6 text-white">
          <p className="text-label-lg uppercase tracking-wide text-[#FFDBCA]">✦ Your assistant</p>
          <h2 className="mt-3 font-display text-[30px] leading-tight">Say it your way.</h2>
          <Link href="/ai" className="mt-5 flex min-h-[52px] items-center justify-between gap-3 rounded-xl bg-white/10 px-4 text-body-md text-white">What would you like me to do?<span aria-hidden="true" className="material-symbols-outlined rounded-lg bg-[#FFDBCA] p-2 text-[#532200]">arrow_forward</span></Link>
        </div>
        {data.stats.pending_approvals > 0 && <Link href="/approvals" className="mt-4 inline-flex items-center gap-2 rounded-full bg-light-primary-container px-4 py-2 text-label-lg text-light-primary dark:bg-dark-primary-container dark:text-dark-primary"><span className="material-symbols-outlined">verified_user</span>{data.stats.pending_approvals} {data.stats.pending_approvals === 1 ? "action needs" : "actions need"} your review</Link>}
      </section>
      <div className="hidden md:block">
      <PageHeader title="Overview" subtitle="A calm view of today, driven by your live data." actions={
        <>
          <Link href="/tasks/new" className="k-btn-primary"><span className="material-symbols-outlined text-[18px]">add</span>Create task</Link>
          <Link href="/ai" className="k-btn-secondary"><span className="material-symbols-outlined text-[18px]">chat_bubble</span>Ask Kanso</Link>
        </>
      } />
      </div>

      <div className="mb-6 hidden grid-cols-2 gap-gutter-md md:grid lg:grid-cols-6">
        {cards.map((c) => (
          <Link key={c.label} href={c.href} className="k-card p-4 transition-colors hover:bg-light-surface-container-low dark:hover:bg-dark-surface-container">
            <div className="flex items-center justify-between text-light-on-surface-variant dark:text-dark-on-surface-variant">
              <span className="text-label-md">{c.label}</span><span className="material-symbols-outlined text-[18px]">{c.icon}</span>
            </div>
            <div className="mt-2 text-[28px] font-semibold leading-8 tabular-nums">{c.value}</div>
          </Link>
        ))}
      </div>

      <div className="grid gap-gutter-lg lg:grid-cols-3">
        <div className="lg:col-span-2 flex flex-col gap-gutter-lg">
          <section className="k-card p-gutter-lg">
            <div className="mb-4 flex items-center justify-between"><h2 className="text-title-lg">Today&apos;s tasks</h2><Link href="/tasks" className="text-label-lg text-light-primary dark:text-dark-primary">View all</Link></div>
            {data.today_tasks.length === 0 ? <EmptyState icon="task_alt" title="No tasks due today" description="Enjoy the breathing room, or add something to your list." action={<Link href="/tasks/new" className="k-btn-primary">Create task</Link>} /> :
              <ul className="divide-y divide-light-outline-variant dark:divide-dark-outline-variant">
                {data.today_tasks.map((t) => (
                  <li key={t.id} className="flex flex-wrap items-center justify-between gap-2 py-3">
                    <div className="flex items-center gap-3">
                      <Link href={`/tasks/${t.id}/edit`} className="text-body-lg hover:text-light-primary dark:hover:text-dark-primary">{t.title}</Link>
                      {t.category && <span className="k-pill bg-light-surface-container dark:bg-dark-surface-container">{t.category}</span>}
                    </div>
                    <div className="flex items-center gap-2"><StatusBadge status={t.priority} /><span className="font-mono text-label-md tabular-nums text-light-on-surface-variant dark:text-dark-on-surface-variant">{formatLocal(t.due_at)}</span></div>
                  </li>
                ))}
              </ul>}
          </section>

          <section className="k-card p-gutter-lg">
            <div className="mb-4 flex items-center justify-between"><h2 className="text-title-lg">Upcoming schedule</h2><Link href="/calendar" className="text-label-lg text-light-primary dark:text-dark-primary">Open calendar</Link></div>
            {data.upcoming_schedule.length === 0 ? <p className="text-body-sm text-light-on-surface-variant">No upcoming events.</p> :
              <ul className="divide-y divide-light-outline-variant dark:divide-dark-outline-variant">
                {data.upcoming_schedule.map((s) => (
                  <li key={s.id} className="flex items-center justify-between gap-3 py-3">
                    <div><div className="text-body-lg">{s.title}</div>{s.location && <div className="text-body-sm text-light-on-surface-variant">{s.location}</div>}</div>
                    <span className="font-mono text-label-md tabular-nums text-light-on-surface-variant dark:text-dark-on-surface-variant">{formatLocal(s.start_at)}</span>
                  </li>
                ))}
              </ul>}
          </section>
        </div>

        <div className="flex flex-col gap-gutter-lg">
          <section className="k-card p-gutter-lg">
            <h2 className="mb-4 text-title-lg">AI insights</h2>
            <ul className="flex flex-col gap-3">
              {data.insights.map((i, idx) => <li key={idx} className="flex gap-2 text-body-md"><span className="material-symbols-outlined text-[18px] text-light-primary dark:text-dark-primary">auto_awesome</span><span>{i}</span></li>)}
            </ul>
          </section>
          <section className="k-card p-gutter-lg">
            <div className="mb-4 flex items-center justify-between"><h2 className="text-title-lg">Reminders</h2><Link href="/reminders" className="text-label-lg text-light-primary dark:text-dark-primary">Manage</Link></div>
            {data.reminders.length === 0 ? <p className="text-body-sm text-light-on-surface-variant">No pending reminders.</p> :
              <ul className="flex flex-col gap-3">{data.reminders.map((r) => (
                <li key={r.id} className="rounded border border-light-outline-variant dark:border-dark-outline-variant p-3">
                  <div className="text-title-md">{r.title}</div>
                  <div className="mt-1 font-mono text-label-md text-light-on-surface-variant">{formatLocal(r.due_at)} · PKT {r.recurrence !== "none" && `· ${r.recurrence}`}</div>
                </li>
              ))}</ul>}
          </section>
          {data.approvals.length > 0 && (
            <section className="k-card p-gutter-lg">
              <div className="mb-4 flex items-center justify-between"><h2 className="text-title-lg">Approvals needed</h2><Link href="/approvals" className="text-label-lg text-light-primary dark:text-dark-primary">Review</Link></div>
              <ul className="flex flex-col gap-2">{data.approvals.map((a) => <li key={a.id} className="text-body-sm">{a.summary}</li>)}</ul>
            </section>
          )}
        </div>
      </div>
    </div>
  );
}
