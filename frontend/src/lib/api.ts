export const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export interface User {
  id: string;
  email: string;
  full_name: string;
  language: string;
  timezone: string;
  theme: "light" | "dark";
  onboarded: boolean;
  notification_preferences: Record<string, boolean>;
  ai_preferences: Record<string, unknown>;
  voice_preferences: Record<string, unknown>;
  privacy_preferences: Record<string, unknown>;
}

export interface Task {
  id: string;
  title: string;
  description: string | null;
  status: "todo" | "in_progress" | "completed" | "cancelled";
  priority: "low" | "medium" | "high" | "urgent";
  category_id: string | null;
  category: string | null;
  due_at: string | null;
  completed_at: string | null;
  recurrence: string;
  source: string;
  estimated_minutes: number | null;
  created_at: string;
  updated_at: string;
}

export interface Schedule {
  id: string;
  title: string;
  description: string | null;
  start_at: string;
  end_at: string;
  location: string | null;
  recurrence: string;
  status: string;
  task_id: string | null;
  source: string;
  timezone: string;
  external_id: string | null;
}

export interface Reminder {
  id: string;
  title: string;
  message: string | null;
  due_at: string;
  original_due_at: string;
  recurrence: string;
  status: string;
  task_id: string | null;
  timezone: string;
  last_error: string | null;
  created_at: string;
  upcoming: string[];
}

export interface Approval {
  id: string;
  action_type: string;
  summary: string;
  payload: Record<string, unknown>;
  risk_category: string;
  status: string;
  conversation_id: string | null;
  created_at: string;
  expires_at: string;
  resolved_at: string | null;
  result: string | null;
}

export interface NotificationItem {
  id: string;
  title: string;
  body: string;
  category: string;
  severity: string;
  is_read: boolean;
  action_url: string | null;
  reminder_id: string | null;
  created_at: string;
  deliveries: Array<{ id: string; channel: string; status: string; attempts: number; last_error: string | null; sent_at: string | null }>;
}

export interface Memory {
  id: string;
  title: string;
  content: string;
  memory_type: string;
  importance: number;
  temporary: boolean;
  source: string;
  tags: string[];
  created_at: string;
  updated_at: string;
}

export interface Conversation {
  id: string;
  title: string;
  channel: string;
  status: string;
  created_at: string;
  updated_at: string;
}

export interface ChatMessage {
  id: string;
  role: string;
  content: string;
  channel: string;
  tool_calls: Array<{ tool: string; status: string; result?: unknown; error?: string }>;
  provider?: string | null;
  created_at: string;
}

export interface DashboardData {
  stats: {
    open_tasks: number;
    completed_tasks: number;
    today_tasks: number;
    upcoming_events: number;
    pending_reminders: number;
    pending_approvals: number;
    unread_notifications: number;
    memories: number;
  };
  today_tasks: Task[];
  upcoming_schedule: Schedule[];
  reminders: Reminder[];
  approvals: Approval[];
  insights: string[];
}

let token: string | null = null;
function browserStorage(): Storage | null {
  if (typeof window === "undefined") return null;
  try { return typeof localStorage !== "undefined" ? localStorage : null; } catch { return null; }
}
export function setToken(t: string | null) {
  token = t;
  const storage = browserStorage();
  if (storage) { if (t) storage.setItem("kanso_token", t); else storage.removeItem("kanso_token"); }
}
export function getToken(): string | null {
  const storage = browserStorage();
  if (!token && storage) token = storage.getItem("kanso_token");
  return token;
}

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

export async function api<T = any>(path: string, options: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = { ...(options.headers as Record<string, string>) };
  const t = getToken();
  if (t) headers.Authorization = `Bearer ${t}`;
  if (options.body && !(options.body instanceof FormData) && !headers["Content-Type"]) headers["Content-Type"] = "application/json";
  const res = await fetch(`${API_URL}${path}`, { ...options, headers, cache: "no-store" });
  if (res.status === 204) return undefined as T;
  const text = await res.text();
  let data: any = null;
  try { data = text ? JSON.parse(text) : null; } catch { data = text; }
  if (!res.ok) {
    const msg = typeof data === "object" && data?.detail
      ? (typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail))
      : `Request failed (${res.status})`;
    throw new ApiError(res.status, msg);
  }
  return data as T;
}

export const get = <T = any>(path: string) => api<T>(path);
export const post = <T = any>(path: string, body?: unknown) => api<T>(path, { method: "POST", body: body instanceof FormData ? body : JSON.stringify(body ?? {}) });
export const patch = <T = any>(path: string, body: unknown) => api<T>(path, { method: "PATCH", body: JSON.stringify(body) });
export const del = <T = any>(path: string) => api<T>(path, { method: "DELETE" });

export function formatLocal(iso: string | null | undefined, opts?: Intl.DateTimeFormatOptions): string {
  if (!iso) return "—";
  try {
    return new Intl.DateTimeFormat("en-PK", { timeZone: "Asia/Karachi", day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit", hour12: true, ...opts }).format(new Date(iso));
  } catch { return iso; }
}
