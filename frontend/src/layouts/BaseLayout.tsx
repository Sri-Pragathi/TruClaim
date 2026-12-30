import type { ReactNode } from "react";
import { Link, useLocation } from "react-router-dom";
import { TruClaimBrand } from "../components/brand";
import { PWABanner, PWAControls } from "../components/pwa/PWABanner";
import { Breadcrumbs, type BreadcrumbItem } from "../components/ui";
import { useAuth } from "../context/AuthContext";
import { AdminLayout } from "./AdminLayout";
import { InvestigatorLayout } from "./InvestigatorLayout";

interface BaseLayoutProps {
  children: ReactNode;
}

function getRouteMeta(pathname: string, role?: string): {
  title: string;
  breadcrumbs: BreadcrumbItem[];
} {
  const home =
    role === "admin"
      ? { label: "Admin Command Centre", to: "/admin" }
      : { label: "Investigator Command Centre", to: "/investigator" };

  if (pathname.startsWith("/claims/")) {
    const id = pathname.split("/")[2] ?? "";
    return {
      title: `Claim Investigation #${id}`,
      breadcrumbs: [home, { label: "Claims", to: "/claims" }, { label: `Claim #${id}` }]
    };
  }
  if (pathname.startsWith("/claims")) {
    return {
      title: "Claims Management",
      breadcrumbs: [home, { label: "Claims" }]
    };
  }
  if (pathname.startsWith("/investigations/")) {
    const id = pathname.split("/")[2] ?? "";
    return {
      title: `Investigation Case #${id}`,
      breadcrumbs: [
        home,
        { label: "Investigations", to: "/investigations" },
        { label: `Case #${id}` }
      ]
    };
  }
  if (pathname.startsWith("/investigations")) {
    return {
      title: "Investigations & Case Intelligence",
      breadcrumbs: [home, { label: "Investigations" }]
    };
  }
  if (pathname.startsWith("/network")) {
    return {
      title: "Fraud Network Explorer",
      breadcrumbs: [home, { label: "Network Explorer" }]
    };
  }
  if (pathname.startsWith("/reports")) {
    return {
      title: "Reporting & Export Centre",
      breadcrumbs: [home, { label: "Reporting Centre" }]
    };
  }
  if (pathname.startsWith("/notifications")) {
    return {
      title: "Notification Centre",
      breadcrumbs: [home, { label: "Notifications" }]
    };
  }
  return { title: "TruClaim", breadcrumbs: [] };
}

export function BaseLayout({ children }: BaseLayoutProps) {
  const location = useLocation();
  const { isAuthenticated, user } = useAuth();

  if (isAuthenticated && user) {
    const meta = getRouteMeta(location.pathname, user.role);
    const content = (
      <>
        <Breadcrumbs items={meta.breadcrumbs} />
        {children}
      </>
    );

    if (user.role === "admin") {
      return <AdminLayout pageTitle={meta.title}>{content}</AdminLayout>;
    }
    return <InvestigatorLayout pageTitle={meta.title}>{content}</InvestigatorLayout>;
  }

  return (
    <div className="min-h-screen bg-surface-canvas text-ink-primary flex flex-col">
      <header className="border-b border-line-subtle bg-surface-card">
        <div className="mx-auto max-w-5xl px-4 py-3.5 sm:px-6 flex flex-wrap items-center justify-between gap-4">
          <Link to="/" className="focus:outline-none">
            <TruClaimBrand size="sm" surface="light" />
          </Link>
          <nav aria-label="Primary navigation" className="flex flex-wrap items-center gap-2">
            <PWAControls />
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
