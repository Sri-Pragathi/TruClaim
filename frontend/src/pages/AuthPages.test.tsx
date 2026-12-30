import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AuthProvider } from "../context/AuthContext";
import { LoginPage } from "./LoginPage";
import { RegisterPage } from "./RegisterPage";

function renderAuthRoute(initialPath: string) {
  return render(
    <AuthProvider>
      <MemoryRouter initialEntries={[initialPath]}>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route path="/admin" element={<div>Admin Dashboard Redirected</div>} />
          <Route path="/investigator" element={<div>Investigator Dashboard Redirected</div>} />
        </Routes>
      </MemoryRouter>
    </AuthProvider>
  );
}

describe("LoginPage & RegisterPage", () => {
  beforeEach(() => {
    window.sessionStorage.clear();
  });

  afterEach(() => {
    vi.restoreAllMocks();
    window.sessionStorage.clear();
  });

  it("renders Executive Split login with approved heading, tagline, and password toggle", () => {
    renderAuthRoute("/login");

    expect(
      screen.getByRole("heading", { name: "Your intelligence workspace awaits." })
    ).toBeInTheDocument();
    expect(screen.getAllByText("Intelligence. Integrity. Trust.").length).toBeGreaterThan(0);

    const passwordInput = screen.getByLabelText(/Password/) as HTMLInputElement;
    expect(passwordInput.type).toBe("password");

    fireEvent.click(screen.getByRole("button", { name: "Show password" }));
    expect(passwordInput.type).toBe("text");
  });

  it("shows loading state and authenticates user on valid login", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(() =>
      Promise.resolve(
        new Response(
          JSON.stringify({
            status: "ok",
            access_token: "jwt-test-token",
            token_type: "Bearer",
            expires_in: 3600,
            user: {
              id: 1,
              email: "investigator@truclaim.org",
              full_name: "Dr. Priya Nair",
              role: "investigator",
              is_active: true,
              created_at: null,
              last_login_at: null
            }
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        )
      )
    );

    renderAuthRoute("/login");

    fireEvent.change(screen.getByLabelText(/Email Address/), {
      target: { value: "investigator@truclaim.org" }
    });
    fireEvent.change(screen.getByLabelText(/Password/), {
      target: { value: "StrongPassword123!" }
    });
    fireEvent.click(screen.getByRole("button", { name: "Sign In" }));

    await waitFor(() => {
      expect(
        screen.getByText("Investigator Dashboard Redirected")
      ).toBeInTheDocument();
    });
    expect(window.sessionStorage.getItem("truclaim_session_token")).toBe(
      "jwt-test-token"
    );
  });

  it("displays error alert on invalid login credentials", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(
        JSON.stringify({
          status: "error",
          error: "invalid_credentials",
          message: "Invalid email or password."
        }),
        { status: 401, headers: { "Content-Type": "application/json" } }
      )
    );

    renderAuthRoute("/login");

    fireEvent.change(screen.getByLabelText(/Email Address/), {
      target: { value: "investigator@truclaim.org" }
    });
    fireEvent.change(screen.getByLabelText(/Password/), {
      target: { value: "WrongPassword" }
    });
    fireEvent.click(screen.getByRole("button", { name: "Sign In" }));

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent(
        "Invalid email or password."
      );
    });
  });

  it("clears expired session token and displays session notice", async () => {
    window.sessionStorage.setItem("truclaim_session_token", "expired-jwt");
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(
        JSON.stringify({
          status: "error",
          error: "token_expired",
          message: "Session has expired. Please sign in again."
        }),
        { status: 401, headers: { "Content-Type": "application/json" } }
      )
    );

    renderAuthRoute("/login");

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent(
        "Session has expired. Please sign in again."
      );
    });
    expect(window.sessionStorage.getItem("truclaim_session_token")).toBeNull();
  });

  it("renders RegisterPage defaulting to Investigator and validates input", async () => {
    renderAuthRoute("/register");

    expect(
      screen.getByRole("heading", { name: "Create your account" })
    ).toBeInTheDocument();
    expect(screen.getByText("Investigator")).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText(/Full Name/), {
      target: { value: "Arjun Mehta" }
    });
    fireEvent.change(screen.getByLabelText(/Email Address/), {
      target: { value: "arjun@truclaim.org" }
    });
    fireEvent.change(screen.getByLabelText(/^Password/), {
      target: { value: "Password123!" }
    });
    fireEvent.change(screen.getByLabelText(/Confirm Password/), {
      target: { value: "DifferentPassword!" }
    });
    fireEvent.click(
      screen.getByRole("button", { name: "Create Investigator Account" })
    );

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent(
        "Passwords do not match."
      );
    });
  });
});
