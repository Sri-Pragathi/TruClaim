import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { NotificationBell } from "./NotificationBell";
import { NotificationsPage } from "../../pages/NotificationsPage";

vi.mock("../../context/AuthContext", () => ({
  useAuth: () => ({
    token: "mock-jwt-token",
    isAuthenticated: true,
    user: {
      id: 1,
      full_name: "Test Investigator",
      email: "inv@truclaim.test",
      role: "investigator"
    },
    hasRole: () => true,
    logout: vi.fn()
  })
}));

const sampleResponse = {
  unread_count: 1,
  items: [
    {
      id: 101,
      recipient_id: 1,
      claim_id: 5,
      investigation_id: 2,
      notification_type: "claim_critical_risk",
      severity: "Critical",
      title: "Critical Risk Detected: CLM-0005",
      message: "Claim CLM-0005 scored 92.0/100 (Critical risk).",
      target_url: "/claims/5",
      is_read: false,
      read_at: null,
      created_at: "2026-04-01T10:00:00+00:00"
    }
  ],
  pagination: { page: 1, per_page: 15, total: 1, pages: 1 }
};

describe("NotificationBell and NotificationsPage", () => {
  beforeEach(() => {
    vi.spyOn(globalThis, "fetch").mockImplementation((input, init) => {
      const url = String(input);
      if (url.includes("/api/v1/notifications/stream")) {
        return Promise.resolve(
          new Response(
            `event: notifications\ndata: ${JSON.stringify(sampleResponse)}\n\n`,
            { status: 200, headers: { "Content-Type": "text/event-stream" } }
          )
        );
      }
      if (url.includes("/api/v1/notifications/101/read") && init?.method === "POST") {
        return Promise.resolve(
          new Response(
            JSON.stringify({ ...sampleResponse.items[0], is_read: true }),
            { status: 200 }
          )
        );
      }
      if (url.includes("/api/v1/notifications/read-all") && init?.method === "POST") {
        return Promise.resolve(
          new Response(JSON.stringify({ marked_read: 1 }), { status: 200 })
        );
      }
      if (url.includes("/api/v1/notifications/101/dismiss") && init?.method === "POST") {
        return Promise.resolve(
          new Response(JSON.stringify({ dismissed: true, id: 101 }), { status: 200 })
        );
      }
      return Promise.resolve(
        new Response(JSON.stringify(sampleResponse), { status: 200 })
      );
    });
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("renders NotificationBell unread badge and opens dropdown", async () => {
    render(
      <MemoryRouter>
        <NotificationBell />
      </MemoryRouter>
    );

    const badge = await screen.findByTestId("notification-unread-badge");
    expect(badge).toHaveTextContent("1");

    fireEvent.click(screen.getByRole("button", { name: /Notifications/i }));
    expect(
      await screen.findByText("Critical Risk Detected: CLM-0005")
    ).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Mark all read/i }));
    await waitFor(() => {
      expect(screen.queryByTestId("notification-unread-badge")).not.toBeInTheDocument();
    });
  });

  it("renders NotificationsPage inbox with mark read and dismiss actions", async () => {
    render(
      <MemoryRouter>
        <NotificationsPage />
      </MemoryRouter>
    );

    expect(
      await screen.findByText("Critical Risk Detected: CLM-0005")
    ).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Mark Read" }));
    await waitFor(() => {
      expect(screen.queryByRole("button", { name: "Mark Read" })).not.toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: "Dismiss" }));
    await waitFor(() => {
      expect(
        screen.queryByText("Critical Risk Detected: CLM-0005")
      ).not.toBeInTheDocument();
    });
  });
});
