import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "./App";

describe("App routing, lazy loading, and protected route guards", () => {
  afterEach(() => {
    vi.restoreAllMocks();
    window.history.pushState({}, "", "/");
  });

  it("redirects unauthenticated users from /admin to /login", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response("{}", { status: 401 }));
    window.history.pushState({}, "", "/admin");

    render(<App />);

    expect(
      await screen.findByText(/Your intelligence workspace awaits\./i)
    ).toBeInTheDocument();
  });

  it("renders lazy-loaded /design-system route cleanly", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response("{}", { status: 200 }));
    window.history.pushState({}, "", "/design-system");

    render(<App />);

    expect(
      await screen.findByRole("heading", { name: /Design System/i })
    ).toBeInTheDocument();
  });
});
