import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "./App";

describe("App", () => {
  afterEach(() => {
    vi.restoreAllMocks();
    window.history.pushState({}, "", "/");
  });

  it("redirects unauthenticated root / to the TruClaim Executive Login experience", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response("{}", { status: 401 }));
    window.history.pushState({}, "", "/");

    render(<App />);

    expect(
      await screen.findByText(/Your intelligence workspace awaits\./i)
    ).toBeInTheDocument();
  });
});
