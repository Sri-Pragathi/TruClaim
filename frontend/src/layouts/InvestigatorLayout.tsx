import { useState, type ReactNode } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { TruClaimBrand } from "../components/brand";
import { NotificationBell } from "../components/notifications/NotificationBell";
import { PWABanner, PWAControls } from "../components/pwa/PWABanner";
import { Badge, Button, IconButton } from "../components/ui";
import { useAuth } from "../context/AuthContext";

export type InvestigatorModuleId =
  | "overview"
  | "assigned-claims"
  | "investigations"
  | "evidence-review"
  | "documents"
  | "network-explorer"
  | "ai-copilot"
  | "my-reports"
  | "profile-settings";

export interface InvestigatorNavItem {
  id: InvestigatorModuleId;
  label: string;
  shortCode: string;
}

export const INVESTIGATOR_NAV_ITEMS: InvestigatorNavItem[] = [
  { id: "overview", label: "Command Centre", shortCode: "CC" },
  { id: "assigned-claims", label: "My Assigned Claims", shortCode: "MC" },
  { id: "investigations", label: "Investigations", shortCode: "IN" },
  { id: "evidence-review", label: "Evidence Review", shortCode: "ER" },
  { id: "documents", label: "Documents", shortCode: "DC" },
  { id: "network-explorer", label: "Network Explorer", shortCode: "NE" },
  { id: "ai-copilot", label: "AI Copilot", shortCode: "AI" },
  { id: "my-reports", label: "My Reports", shortCode: "RP" },
  { id: "profile-settings", label: "Profile & Settings", shortCode: "PS" }
];

interface InvestigatorLayoutProps {
  activeModule?: InvestigatorModuleId;
  onSelectModule?: (id: InvestigatorModuleId) => void;
  pageTitle?: string;
  children: ReactNode;
}

/**
 * Sidebar B: White sidebar with Midnight Navy icons for Unified Investigator Command Centre.
 */
export function InvestigatorLayout({
  activeModule,
  onSelectModule,
  pageTitle,
  children
}: InvestigatorLayoutProps) {
  const { user, logout } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);

  const isDashboardRoute = location.pathname === "/investigator";
  const activeItem = isDashboardRoute
    ? INVESTIGATOR_NAV_ITEMS.find((item) => item.id === activeModule) ??
      INVESTIGATOR_NAV_ITEMS[0]
    : null;
  const headerTitle = pageTitle ?? activeItem?.label ?? "Investigator Workspace";

  const renderNavList = () => (
    <nav aria-label="Investigator navigation" className="flex-1 space-y-1 px-3 py-4 overflow-y-auto">
      {INVESTIGATOR_NAV_ITEMS.map((item) => {
        const isActive = isDashboardRoute && item.id === activeModule;
        return (
          <button
            key={item.id}
            type="button"
            onClick={() => {
              if (onSelectModule && isDashboardRoute) {
                onSelectModule(item.id);
              } else {
                navigate(`/investigator?module=${item.id}`);
              }
              setMobileOpen(false);
            }}
            aria-current={isActive ? "page" : undefined}
            className={`w-full flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors border-l-[3px] ${
              isActive
                ? "border-horizon-600 bg-navy-50 text-navy-900 font-semibold"
                : "border-transparent text-ink-secondary hover:bg-surface-muted hover:text-navy-900"
            }`}
          >
            <span
              aria-hidden="true"
              className={`inline-flex h-6 w-6 shrink-0 items-center justify-center rounded text-[11px] font-semibold ${
                isActive
                  ? "bg-navy-900 text-gold-300"
                  : "bg-navy-100 text-navy-900"
              }`}
            >
              {item.shortCode}
            </span>
            <span className="truncate">{item.label}</span>
          </button>
        );
      })}
      <div className="pt-3 mt-3 border-t border-line-subtle space-y-0.5">
        <p className="px-3 pb-1 text-[10px] font-semibold uppercase tracking-wider text-ink-muted">
          Workspaces
        </p>
        {[
          { to: "/claims", label: "Assigned Claims", code: "CL" },
          { to: "/investigations", label: "Investigations", code: "IV" },
          { to: "/network", label: "Network Explorer", code: "NE" },
          { to: "/reports", label: "My Reports", code: "RP" },
          { to: "/notifications", label: "Notifications", code: "NT" }
        ].map((link) => {
          const isLinkActive = location.pathname.startsWith(link.to);
          return (
            <Link
              key={link.to}
              to={link.to}
              onClick={() => setMobileOpen(false)}
              className={`w-full flex items-center gap-3 rounded-lg px-3 py-1.5 text-xs font-medium transition-colors border-l-[3px] ${
                isLinkActive
                  ? "border-horizon-600 bg-navy-50 text-navy-900 font-semibold"
                  : "border-transparent text-ink-secondary hover:bg-surface-muted hover:text-navy-900"
              }`}
            >
              <span
                aria-hidden="true"
                className={`inline-flex h-5 w-5 shrink-0 items-center justify-center rounded text-[10px] font-semibold ${
                  isLinkActive
                    ? "bg-navy-900 text-gold-300"
                    : "bg-navy-100 text-navy-900"
                }`}
              >
                {link.code}
              </span>
              <span className="truncate">{link.label}</span>
            </Link>
          );
        })}
      </div>
    </nav>
  );

  return (
    <div className="min-h-screen bg-surface-canvas text-ink-primary flex">
      {/* Desktop Sidebar B: White Sidebar with Midnight Navy Icons */}
      <aside className="hidden lg:flex lg:w-64 lg:flex-col lg:shrink-0 lg:sticky lg:top-0 lg:h-screen bg-surface-card border-r border-line-subtle">
        <div className="px-5 py-5 border-b border-line-subtle">
          <TruClaimBrand size="sm" surface="light" />
        </div>
        {renderNavList()}
        <div className="border-t border-line-subtle px-4 py-4 space-y-1.5">
          <p className="text-[11px] uppercase tracking-wider text-horizon-600 font-semibold">
            Investigator Unit
          </p>
          <p className="text-xs text-ink-secondary truncate">{user?.email}</p>
        </div>
      </aside>

      {/* Mobile Sidebar Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-navy-950/50"
            onClick={() => setMobileOpen(false)}
            aria-hidden="true"
          />
          <aside className="relative z-10 flex w-64 flex-col bg-surface-card shadow-xl border-r border-line-subtle">
            <div className="flex items-center justify-between px-4 py-4 border-b border-line-subtle">
              <TruClaimBrand size="sm" surface="light" showTagline={false} />
              <IconButton
                aria-label="Close investigator menu"
                variant="ghost"
                size="sm"
                onClick={() => setMobileOpen(false)}
                icon={<span aria-hidden="true">×</span>}
              />
            </div>
            {renderNavList()}
          </aside>
        </div>
      )}

      {/* Main Command Centre Content */}
      <div className="flex flex-1 flex-col min-w-0">
        <header className="sticky top-0 z-30 border-b border-line-subtle bg-surface-card/95 backdrop-blur-sm">
          <div className="flex items-center justify-between gap-4 px-4 py-3.5 sm:px-6 lg:px-8">
            <div className="flex items-center gap-3 min-w-0">
              <IconButton
                aria-label="Open investigator menu"
                variant="secondary"
                size="sm"
                className="lg:hidden"
                onClick={() => setMobileOpen(true)}
                icon={<span aria-hidden="true">☰</span>}
              />
              <div className="min-w-0">
                <p className="text-[10px] sm:text-[11px] font-semibold uppercase tracking-wider text-horizon-600 truncate">
                  Investigator Command Centre
                </p>
                <h2 className="font-heading text-sm sm:text-lg font-semibold text-navy-900 truncate">
                  {headerTitle}
                </h2>
              </div>
            </div>

            <div className="flex items-center gap-2 sm:gap-3 shrink-0">
              <PWAControls />
              <NotificationBell />
              <Badge variant="gold" className="hidden sm:inline-flex">
                {user?.full_name ?? "Investigator"}
              </Badge>
              <Button
                size="sm"
                variant="secondary"
                className="whitespace-nowrap shrink-0"
                onClick={() => void logout()}
              >
                Sign Out
              </Button>
            </div>
          </div>
        </header>

        <PWABanner />
        <main className="flex-1 px-4 py-6 sm:px-6 lg:px-8 max-w-7xl w-full mx-auto">
          {children}
        </main>
      </div>
    </div>
  );
}
