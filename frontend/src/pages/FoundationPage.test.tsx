import { render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { FoundationPage } from "./FoundationPage";

describe("FoundationPage", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("shows loading state initially", () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(
      () => new Promise(() => {})
    );

    render(<FoundationPage />);

    expect(screen.getByRole("heading", { name: "TruClaim" })).toBeInTheDocument();
    expect(screen.getByText("Intelligence. Integrity. Trust.")).toBeInTheDocument();
    expect(
      screen.getByText("Checking backend API and database readiness...")
    ).toBeInTheDocument();
  });

  it("displays backend and database status on success", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = String(input);
      if (url.endsWith("/health/ready")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              status: "ready",
              api_version: "v1",
              database: "connected",
              environment: "development"
            }),
            { status: 200, headers: { "Content-Type": "application/json" } }
          )
        );
      }
      return Promise.resolve(
        new Response(
          JSON.stringify({
            status: "ok",
            api_version: "v1",
            database: "connected",
            environment: "development"
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        )
      );
    });

    render(<FoundationPage />);

    await waitFor(() => {
      expect(screen.getByText("ok (v1)")).toBeInTheDocument();
    });
    expect(screen.getByText("ready (connected)")).toBeInTheDocument();
    expect(screen.getByText("Environment: development")).toBeInTheDocument();
  });

  it("displays failure alert when backend request fails", async () => {
    vi.spyOn(globalThis, "fetch").mockRejectedValue(
      new Error("Network connection refused")
    );

    render(<FoundationPage />);

    await waitFor(() => {
      expect(screen.getByRole("alert")).toBeInTheDocument();
    });
    expect(screen.getByText("Backend Connection Failed")).toBeInTheDocument();
    expect(screen.getByText("Network connection refused")).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Retry Connection" })
    ).toBeInTheDocument();
  });
});
