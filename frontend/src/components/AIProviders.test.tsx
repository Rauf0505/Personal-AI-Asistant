import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AIProviders } from "./AIProviders";
import { get, post } from "@/lib/api";

vi.mock("@/lib/api", () => ({ get: vi.fn(), post: vi.fn(), del: vi.fn() }));

describe("AI provider setup", () => {
  beforeEach(() => {
    vi.resetAllMocks();
    vi.mocked(get).mockResolvedValue([{ id: "openai", name: "OpenAI", connected: false, active: false, model: null }]);
  });

  it("loads, filters and selects a provider model", async () => {
    vi.mocked(post).mockImplementation(async (path) => path.endsWith("/connect")
      ? { models: [{ id: "alpha", name: "Alpha" }, { id: "beta", name: "Beta" }] }
      : { provider: "openai", model: "beta" });
    render(<AIProviders />);
    const key = await screen.findByLabelText("API key");
    fireEvent.change(key, { target: { value: "test-key" } });
    fireEvent.click(screen.getByRole("button", { name: "Connect and load models" }));
    await screen.findByLabelText("Available models (2)");
    expect(key).toHaveValue("");
    fireEvent.change(screen.getByLabelText("Search models"), { target: { value: "beta" } });
    expect(screen.getByLabelText("Available models (1 of 2)")).toHaveValue("beta");
    fireEvent.click(screen.getByRole("button", { name: "Use this model" }));
    await waitFor(() => expect(post).toHaveBeenCalledWith("/api/ai-providers/openai/select", { model: "beta" }));
  });
});
