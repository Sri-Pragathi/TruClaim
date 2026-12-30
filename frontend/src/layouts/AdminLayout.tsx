import { useState, type ReactNode } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { TruClaimBrand } from "../components/brand";
import { NotificationBell } from "../components/notifications/NotificationBell";
import { PWABanner, PWAControls } from "../components/pwa/PWABanner";
import { Badge, Button, IconButton } from "../components/ui";
import { useAuth } from "../context/AuthContext";

export type AdminModuleId =
  | "overview"
  | "claims-analytics"
  | "risk-distribution"
  | "investigation-monitoring"
  | "user-management"
  | "ai-insights"
  | "system-activity"
  | "audit-logs"
  | "settings";

export interface AdminNavItem {
  id: AdminModuleId;
  label: string;
  shortCode: string;
}

export const ADMIN_NAV_ITEMS: AdminNavItem[] = [
  { id: "overview", label: "Overview", shortCode: "OV" },
  { id: "claims-analytics", label: "Claims Analytics", shortCode: "CA" },
  { id: "risk-distribution", label: "Risk Distribution", shortCode: "RD" },
  { id: "investigation-monitoring", label: "Investigations", shortCode: "IN" },
  { id: "user-management", label: "User Management", shortCode: "UM" },
  { id: "ai-insights", label: "AI Insights", shortCode: "AI" },
  { id: "system-activity", label: "System Activity", shortCode: "SA" },
  { id: "audit-logs", label: "Audit Logs", shortCode: "AL" },
  { id: "settings", label: "Settings", shortCode: "ST" }
];

interface AdminLayoutProps {
  activeModule?: AdminModuleId;
  onSelectModule?: (id: AdminModuleId) => void;
  pageTitle?: string;
  children: ReactNode;
}

export function AdminLayout({
  activeModule,
  onSelectModule,
  pageTitle,
  children
}: AdminLayoutProps) {
  const { user, logout } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);

  const isDashboardRoute = location.pathname === "/admin";
  const activeItem = isDashboardRoute
    ? ADMIN_NAV_ITEMS.find((item) => item.id === activeModule) ?? ADMIN_NAV_ITEMS[0]
    : null;
  const headerTitle = pageTitle ?? activeItem?.label ?? "Admin Workspace";

  const renderNavList = () => (
    <nav aria-label="Admin navigation" className="flex-1 space-y-1 px-3 py-4 overflow-y-auto">
      {ADMIN_NAV_ITEMS.map((item) => {
        const isActive = isDashboardRoute && item.id === activeModule;
        return (
          <button
            key={item.id}
            type="button"
            onClick={() => {
              if (onSelectModule && isDashboardRoute) {
                onSelectModule(item.id);
              } else {
                navigate(`/admin?module=${item.id}`);
              }
              setMobileOpen(false);
            }}
            aria-current={isActive ? "page" : undefined}
            className={`w-full flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors border-l-[3px] ${
              isActive
                ? "border-gold-400 bg-gold-500/15 text-gold-300"
                : "border-transparent text-navy-100/80 hover:bg-navy-800/70 hover:text-ink-inverse"
            }`}
          >
            <span
              aria-hidden="true"
              className={`inline-flex h-6 w-6 shrink-0 items-center justify-center rounded text-[11px] font-semibold ${
                isActive
                  ? "bg-gold-500 text-navy-950"
                  : "bg-navy-800 text-navy-100/80"
              }`}
            >
              {item.shortCode}
            </span>
            <span className="truncate">{item.label}</span>
          </button>
        );
      })}
      <div className="pt-3 mt-3 border-t border-navy-800 space-y-0.5">
        <p className="px-3 pb-1 text-[10px] font-semibold uppercase tracking-wider text-navy-100/50">
          Workspaces
        </p>
        {[
          { to: "/claims", label: "Claims Management", code: "CL" },
          { to: "/investigations", label: "Investigations", code: "IV" },
          { to: "/network", label: "Network Explorer", code: "NE" },
          { to: "/reports", label: "Reporting Centre", code: "RP" },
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
                  ? "border-gold-400 bg-gold-500/15 text-gold-300"
                  : "border-transparent text-navy-100/80 hover:bg-navy-800/70 hover:text-ink-inverse"
              }`}
            >
              <span
                aria-hidden="true"
                className={`inline-flex h-5 w-5 shrink-0 items-center justify-center rounded text-[10px] font-semibold ${
                  isLinkActive
                    ? "bg-gold-500 text-navy-950"
                    : "bg-navy-800 text-gold-300"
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
      {/* Desktop Sidebar A: Dark Midnight Navy + Gold Active Indicator */}
      <aside className="hidden lg:flex lg:w-64 lg:flex-col lg:shrink-0 lg:sticky lg:top-0 lg:h-screen bg-navy-950 text-ink-inverse border-r border-navy-800">
        <div className="px-5 py-5 border-b border-navy-800">
          <TruClaimBrand size="sm" surface="dark" />
        </div>
        {renderNavList()}
        <div className="border-t border-navy-800 px-4 py-4 space-y-2">
          <p className="text-[11px] uppercase tracking-wider text-gold-300 font-semibold">
            Executive Admin
          </p>
          <p className="text-xs text-navy-100/80 truncate">{user?.email}</p>
        </div>
      </aside>

      {/* Mobile Sidebar Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-navy-950/60"
            onClick={() => setMobileOpen(false)}
            aria-hidden="true"
          />
          <aside className="relative z-10 flex w-64 flex-col bg-navy-950 text-ink-inverse shadow-xl">
            <div className="flex items-center justify-between px-4 py-4 border-b border-navy-800">
              <TruClaimBrand size="sm" surface="dark" showTagline={false} />
              <IconButton
                aria-label="Close navigation menu"
                variant="ghost"
                size="sm"
                className="text-navy-100 hover:bg-navy-800"
                onClick={() => setMobileOpen(false)}
                icon={<span aria-hidden="true">×</span>}
              />
            </div>
            {renderNavList()}
          </aside>
        </div>
      )}

      {/* Main Light Content Area */}
      <div className="flex flex-1 flex-col min-w-0">
        <header className="sticky top-0 z-30 border-b border-line-subtle bg-surface-card/95 backdrop-blur-sm">
          <div className="flex items-center justify-between gap-4 px-4 py-3.5 sm:px-6 lg:px-8">
            <div className="flex items-center gap-3 min-w-0">
              <IconButton
                aria-label="Open navigation menu"
                variant="secondary"
                size="sm"
                className="lg:hidden"
                onClick={() => setMobileOpen(true)}
                icon={<span aria-hidden="true">☰</span>}
              />
              <div className="min-w-0">
                <p className="text-[10px] sm:text-[11px] font-semibold uppercase tracking-wider text-gold-600 truncate">
                  Admin Console
                </p>
                <h2 className="font-heading text-sm sm:text-lg font-semibold text-navy-900 truncate">
                  {headerTitle}
                </h2>
              </div>
            </div>

            <div className="flex items-center gap-2 sm:gap-3 shrink-0">
              <PWAControls />
              <NotificationBell />
              <Badge variant="navy" className="hidden sm:inline-flex">
                {user?.full_name ?? "Admin"}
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
