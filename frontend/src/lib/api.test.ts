import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, api, formatLocal, getToken, setToken } from "./api";

afterEach(() => {
  vi.restoreAllMocks();
  setToken(null);
});

describe("api client", () => {
  it("attaches bearer token and JSON content type", async () => {
    setToken("test-token");
    const fetchMock = vi.fn().mockResolvedValue({ ok: true, status: 200, text: async () => JSON.stringify({ ok: true }) });
    vi.stubGlobal("fetch", fetchMock);
    const res = await api("/api/tasks", { method: "POST", body: JSON.stringify({ title: "A" }) });
    expect(res).toEqual({ ok: true });
    const [url, init] = fetchMock.mock.calls[0] as any;
    expect(url).toContain("/api/tasks");
    expect(init.headers.Authorization).toBe("Bearer test-token");
    expect(init.headers["Content-Type"]).toBe("application/json");
  });

  it("throws ApiError with backend detail", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: false, status: 403, text: async () => JSON.stringify({ detail: "Webhook verification failed" }) }));
    await expect(api("/api/whatsapp/webhook")).rejects.toMatchObject({ status: 403, message: "Webhook verification failed" });
  });

  it("clears token on logout", () => {
    setToken("abc");
    expect(getToken()).toBe("abc");
    setToken(null);
    expect(getToken()).toBeNull();
  });

  it("formats UTC instants in Asia/Karachi", () => {
    const formatted = formatLocal("2026-01-01T15:00:00Z");
    expect(formatted).toContain("01 Jan");
    expect(formatted).toContain("08:00");
    expect(formatted.toLowerCase()).toContain("pm");
  });
});
