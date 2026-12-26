import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { TruClaimBrand } from "../components/brand";
import { PageTransition, ParticleField, RevealCard } from "../components/motion";
import { Badge, Card } from "../components/ui";

interface AuthExecutiveLayoutProps {
  children: ReactNode;
  eyebrow: string;
  cardTitle: string;
  cardSubtitle: string;
}

export function AuthExecutiveLayout({
  children,
  eyebrow,
  cardTitle,
  cardSubtitle
}: AuthExecutiveLayoutProps) {
  return (
    <div className="min-h-screen grid grid-cols-1 lg:grid-cols-12 bg-surface-canvas">
      {/* Left Executive Brand Panel */}
      <aside className="relative lg:col-span-5 xl:col-span-6 overflow-hidden bg-navy-950 text-ink-inverse px-6 py-10 sm:px-10 lg:px-14 lg:py-14 flex flex-col justify-between">
        {/* Subtle Corporate Blue & Antique Gold Glows */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -top-24 -left-24 h-80 w-80 rounded-full bg-horizon-600/20 blur-3xl"
        />
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -bottom-24 right-0 h-80 w-80 rounded-full bg-gold-500/15 blur-3xl"
        />
        <ParticleField
          className="absolute inset-0 text-gold-400/35"
          particleCount={12}
        />

        <div className="relative z-10 flex items-center justify-between gap-4">
          <TruClaimBrand size="lg" surface="dark" />
          <Badge variant="gold" className="hidden sm:inline-flex">
            Hospitalization FWA
          </Badge>
        </div>

        <div className="relative z-10 my-10 lg:my-0 max-w-lg space-y-5">
          <p className="text-xs font-semibold uppercase tracking-widest text-gold-300">
            Intelligence. Integrity. Trust.
          </p>
          <h1 className="font-heading text-3xl sm:text-4xl xl:text-5xl font-bold tracking-tight text-ink-inverse leading-tight">
            Your intelligence workspace awaits.
          </h1>
          <p className="text-sm sm:text-base text-navy-100/85 leading-relaxed">
            Explainable, auditable hospitalization insurance claim intelligence
            combining deterministic rules, machine learning, anomaly detection,
            and fraud network analysis.
          </p>
        </div>

        <div className="relative z-10 flex flex-wrap items-center justify-between gap-4 border-t border-navy-800/80 pt-5 text-xs text-navy-100/70">
          <span>Human-in-the-Loop Investigation Platform</span>
          <Link
            to="/"
            className="text-gold-300 hover:text-gold-100 transition-colors font-medium"
          >
            System Foundation
          </Link>
        </div>
      </aside>

      {/* Right Floating Auth Card Panel */}
      <main className="relative lg:col-span-7 xl:col-span-6 flex items-center justify-center px-4 py-10 sm:px-8 lg:px-12">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 h-96 w-96 rounded-full bg-gold-400/10 blur-3xl"
        />

        <PageTransition className="relative z-10 w-full max-w-md">
          <RevealCard>
            <Card
              variant="elevated"
              padding="lg"
              className="shadow-lg border-line-subtle/90 bg-surface-card/95 backdrop-blur-sm"
            >
              <div className="mb-6 space-y-1.5">
                <p className="text-xs font-semibold uppercase tracking-wider text-gold-600">
                  {eyebrow}
                </p>
                <h2 className="font-heading text-2xl font-bold tracking-tight text-navy-900">
                  {cardTitle}
                </h2>
                <p className="text-sm text-ink-secondary">{cardSubtitle}</p>
              </div>
              {children}
            </Card>
          </RevealCard>
        </PageTransition>
      </main>
    </div>
  );
}
