import type { ReactNode } from "react";
import { Link, useLocation } from "react-router-dom";
import { TruClaimBrand } from "../components/brand";
import { NotificationBell } from "../components/notifications/NotificationBell";
import { PWABanner, PWAControls } from "../components/pwa/PWABanner";
import { Badge, Button } from "../components/ui";
import { useAuth } from "../context/AuthContext";

interface BaseLayoutProps {
  children: ReactNode;
}

export function BaseLayout({ children }: BaseLayoutProps) {
  const location = useLocation();
  const { isAuthenticated, user, hasRole, logout } = useAuth();

  return (
    <div className="min-h-screen bg-surface-canvas text-ink-primary flex flex-col">
      <header className="border-b border-line-subtle bg-surface-card">
        <div className="mx-auto max-w-5xl px-4 py-3.5 sm:px-6 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-4">
            <TruClaimBrand size="sm" surface="light" />
            <Badge variant="neutral">Phase 1 Foundation</Badge>
          </div>
          <nav aria-label="Primary navigation" className="flex flex-wrap items-center gap-2">
            <Link
              to="/"
              className={`rounded-lg px-3 py-1.5 text-xs font-medium transition-colors ${
                location.pathname === "/"
                  ? "bg-navy-900 text-ink-inverse"
                  : "text-ink-secondary hover:bg-surface-muted hover:text-navy-900"
              }`}
            >
              Foundation
            </Link>
            <Link
              to="/design-system"
              className={`rounded-lg px-3 py-1.5 text-xs font-medium transition-colors ${
                location.pathname === "/design-system"
                  ? "bg-navy-900 text-ink-inverse"
                  : "text-ink-secondary hover:bg-surface-muted hover:text-navy-900"
              }`}
            >
              Design System
            </Link>

            {isAuthenticated && hasRole(["admin", "investigator"]) && (
              <>
                <Link
                  to="/claims"
                  className={`rounded-lg px-3 py-1.5 text-xs font-medium transition-colors ${
                    location.pathname.startsWith("/claims")
                      ? "bg-navy-900 text-ink-inverse"
                      : "text-ink-secondary hover:bg-surface-muted hover:text-navy-900"
                  }`}
                >
                  Claims
                </Link>
                <Link
                  to="/network"
                  className={`rounded-lg px-3 py-1.5 text-xs font-medium transition-colors ${
                    location.pathname.startsWith("/network")
                      ? "bg-navy-900 text-ink-inverse"
                      : "text-ink-secondary hover:bg-surface-muted hover:text-navy-900"
                  }`}
                >
                  Network Explorer
                </Link>
                <Link
                  to="/investigations"
                  className={`rounded-lg px-3 py-1.5 text-xs font-medium transition-colors ${
                    location.pathname.startsWith("/investigations")
                      ? "bg-navy-900 text-ink-inverse"
                      : "text-ink-secondary hover:bg-surface-muted hover:text-navy-900"
                  }`}
                >
                  Investigations
                </Link>
                <Link
                  to="/reports"
                  className={`rounded-lg px-3 py-1.5 text-xs font-medium transition-colors ${
                    location.pathname.startsWith("/reports")
                      ? "bg-navy-900 text-ink-inverse"
                      : "text-ink-secondary hover:bg-surface-muted hover:text-navy-900"
                  }`}
                >
                  Reports
                </Link>
              </>
            )}

            {isAuthenticated && hasRole(["admin"]) && (
              <Link
                to="/admin"
                className={`rounded-lg px-3 py-1.5 text-xs font-medium transition-colors ${
                  location.pathname === "/admin"
                    ? "bg-navy-900 text-ink-inverse"
                    : "text-ink-secondary hover:bg-surface-muted hover:text-navy-900"
                }`}
              >
                Admin Area
              </Link>
            )}

            {isAuthenticated && hasRole(["investigator"]) && (
              <Link
                to="/investigator"
                className={`rounded-lg px-3 py-1.5 text-xs font-medium transition-colors ${
                  location.pathname === "/investigator"
                    ? "bg-navy-900 text-ink-inverse"
                    : "text-ink-secondary hover:bg-surface-muted hover:text-navy-900"
                }`}
              >
                Investigator Area
              </Link>
            )}

            <PWAControls />
            {isAuthenticated && user ? (
              <div className="flex items-center gap-2 pl-2">
                <NotificationBell />
                <Badge variant="gold">{user.full_name}</Badge>
                <Button
                  size="sm"
                  variant="ghost"
                  onClick={() => void logout()}
                >
                  Sign Out
                </Button>
              </div>
            ) : (
              <>
                <Link
                  to="/login"
                  className="rounded-lg px-3 py-1.5 text-xs font-medium text-navy-900 hover:bg-surface-muted transition-colors"
                >
                  Sign In
                </Link>
                <Link
                  to="/register"
                  className="rounded-lg bg-gold-500 px-3 py-1.5 text-xs font-semibold text-navy-950 hover:bg-gold-400 transition-colors"
                >
                  Register
                </Link>
              </>
            )}
          </nav>
        </div>
      </header>
      <PWABanner />
      <main className="mx-auto w-full max-w-5xl flex-1 px-4 py-8 sm:px-6 sm:py-10">
        {children}
      </main>
    </div>
  );
}
