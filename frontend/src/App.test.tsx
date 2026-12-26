import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "./App";

describe("App", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("renders the foundation layout and TruClaim identity", () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(
      () => new Promise(() => {})
    );

    render(<App />);

    expect(screen.getByRole("banner")).toHaveTextContent("TruClaim");
    expect(screen.getByRole("banner")).toHaveTextContent("Phase 1 Foundation");
    expect(screen.getByRole("heading", { name: "TruClaim" })).toBeInTheDocument();
  });
});
