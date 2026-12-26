import { useState } from "react";
import { TruClaimBrand } from "../components/brand";
import {
  InteractiveScale,
  PageTransition,
  ParticleField,
  RevealCard
} from "../components/motion";
import {
  Badge,
  Button,
  Card,
  Divider,
  EmptyState,
  IconButton,
  Input,
  LoadingSpinner,
  Modal,
  PageHeader,
  SectionHeader,
  Select,
  Skeleton,
  StatusIndicator,
  Tooltip
} from "../components/ui";

const COLOR_SWATCHES = [
  { name: "Midnight Navy 950", token: "--color-navy-950", className: "bg-navy-950" },
  { name: "Midnight Navy 900", token: "--color-navy-900", className: "bg-navy-900" },
  { name: "Midnight Navy 800", token: "--color-navy-800", className: "bg-navy-800" },
  { name: "Antique Gold 500", token: "--color-gold-500", className: "bg-gold-500" },
  { name: "Antique Gold 300", token: "--color-gold-300", className: "bg-gold-300" },
  { name: "Corporate Blue 600", token: "--color-blue-600", className: "bg-horizon-600" },
  { name: "Corporate Blue 500", token: "--color-blue-500", className: "bg-horizon-500" },
  { name: "Canvas Surface", token: "--bg-canvas", className: "bg-surface-canvas border border-line-default" }
];

export function DesignSystemPage() {
  const [modalOpen, setModalOpen] = useState(false);
  const [sampleInput, setSampleInput] = useState("");
  const [sampleSelect, setSampleSelect] = useState("high");

  return (
    <PageTransition className="space-y-10">
      <PageHeader
        eyebrow="Phase 2 — Brand & Design System"
        title="TruClaim Design System"
        subtitle="Golden Intelligence + Blue Horizon visual language, typography, reusable primitives, and motion system."
        actions={
          <Button variant="gold" onClick={() => setModalOpen(true)}>
            Open Sample Modal
          </Button>
        }
      />

      {/* Brand Identity */}
      <section className="space-y-4">
        <SectionHeader
          title="Brand Identity"
          description="Signature Shield mark with antique-gold finish on light and dark surfaces."
        />
        <div className="grid gap-4 md:grid-cols-2">
          <RevealCard>
            <Card className="flex items-center justify-between">
              <TruClaimBrand size="lg" surface="light" />
              <Badge variant="gold">Light Surface</Badge>
            </Card>
          </RevealCard>
          <RevealCard delay={0.05}>
            <Card className="relative overflow-hidden bg-navy-950 border-navy-800 flex items-center justify-between">
              <ParticleField className="absolute inset-0 text-gold-400/40" particleCount={8} />
              <div className="relative z-10">
                <TruClaimBrand size="lg" surface="dark" />
              </div>
              <Badge variant="gold" className="relative z-10">
                Dark Surface
              </Badge>
            </Card>
          </RevealCard>
        </div>
      </section>

      <Divider />

      {/* Color Palette */}
      <section className="space-y-4">
        <SectionHeader
          title="Color Palette"
          description="Centralized CSS custom properties integrated with Tailwind CSS."
        />
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
          {COLOR_SWATCHES.map((swatch) => (
            <Card key={swatch.name} padding="sm" className="space-y-2.5">
              <div className={`h-14 w-full rounded-lg ${swatch.className}`} />
              <div>
                <p className="text-xs font-semibold text-navy-900">{swatch.name}</p>
                <p className="text-[11px] text-ink-muted">{swatch.token}</p>
              </div>
            </Card>
          ))}
        </div>
      </section>

      <Divider />

      {/* Typography */}
      <section className="space-y-4">
        <SectionHeader
          title="Typography"
          description="Sora for headings and Inter for body and analytical interface text."
        />
        <Card className="space-y-3">
          <h1 className="font-heading text-3xl font-bold text-navy-900">
            Heading 1 — Sora Bold
          </h1>
          <h2 className="font-heading text-2xl font-semibold text-navy-900">
            Heading 2 — Sora Semibold
          </h2>
          <h3 className="font-heading text-lg font-semibold text-navy-800">
            Heading 3 — Sora Semibold
          </h3>
          <p className="text-base text-ink-primary">
            Body Regular (Inter) — TruClaim assists human investigators in reviewing
            hospitalization claims with transparent, auditable evidence.
          </p>
          <p className="text-xs text-ink-muted">
            Caption / Metadata (Inter) — Model confidence is never conflated with fraud probability.
          </p>
        </Card>
      </section>

      <Divider />

      {/* Buttons & Interactive Controls */}
      <section className="space-y-4">
        <SectionHeader
          title="Buttons & Tooltips"
          description="Accessible focus rings, loading states, and icon buttons."
        />
        <Card className="flex flex-wrap items-center gap-3">
          <Button variant="primary">Primary Action</Button>
          <Button variant="secondary">Secondary</Button>
          <Button variant="gold">Gold Intelligence</Button>
          <Button variant="ghost">Ghost</Button>
          <Button variant="danger">Escalate Alert</Button>
          <Button variant="primary" loading>
            Processing
          </Button>
          <Tooltip content="Inspect claim metadata">
            <IconButton
              aria-label="Inspect claim metadata"
              variant="secondary"
              icon={<span aria-hidden="true">i</span>}
            />
          </Tooltip>
        </Card>
      </section>

      <Divider />

      {/* Inputs & Selects */}
      <section className="space-y-4">
        <SectionHeader
          title="Form Inputs & Selects"
          description="Semantic labels, helper text, and accessible validation states."
        />
        <Card className="grid gap-5 md:grid-cols-3">
          <Input
            label="Claim Reference"
            placeholder="e.g. CLM-2026-00412"
            helperText="Hospitalization claim identifier"
            value={sampleInput}
            onChange={(e) => setSampleInput(e.target.value)}
            required
          />
          <Input
            label="Billed Amount"
            defaultValue="invalid-amount"
            error="Enter a valid numeric currency amount."
          />
          <Select
            label="Risk Category Filter"
            value={sampleSelect}
            onChange={(e) => setSampleSelect(e.target.value)}
            options={[
              { value: "low", label: "Low Risk" },
              { value: "medium", label: "Medium Risk" },
              { value: "high", label: "High Risk" },
              { value: "critical", label: "Critical Risk" }
            ]}
            helperText="Four-tier TruClaim risk classification"
          />
        </Card>
      </section>

      <Divider />

      {/* Badges, Status Indicators & Cards */}
      <section className="space-y-4">
        <SectionHeader
          title="Badges, Status Indicators & Cards"
          description="Semantic risk and system health visual indicators."
        />
        <div className="grid gap-4 md:grid-cols-2">
          <Card className="space-y-4">
            <p className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
              Risk & Category Badges
            </p>
            <div className="flex flex-wrap gap-2">
              <Badge variant="success">Low Risk</Badge>
              <Badge variant="warning">Medium Risk</Badge>
              <Badge variant="high">High Risk</Badge>
              <Badge variant="danger">Critical Risk</Badge>
              <Badge variant="gold">AI Hypothesis</Badge>
              <Badge variant="blue">Verified Fact</Badge>
              <Badge variant="navy">Admin</Badge>
            </div>
          </Card>

          <Card className="space-y-4">
            <p className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
              System Status Indicators
            </p>
            <div className="flex flex-wrap gap-5">
              <StatusIndicator status="connected" label="API Connected" pulse />
              <StatusIndicator status="ready" label="DB Ready" />
              <StatusIndicator status="pending" label="OCR Pending" />
              <StatusIndicator status="warning" label="Low Confidence" />
              <StatusIndicator status="error" label="Unavailable" />
            </div>
          </Card>
        </div>

        <InteractiveScale>
          <Card variant="interactive">
            <p className="font-heading text-sm font-semibold text-navy-900">
              Interactive Elevation Card
            </p>
            <p className="mt-1 text-sm text-ink-secondary">
              Subtle hover lift and gold border highlight, automatically disabled when
              reduced motion is enabled.
            </p>
          </Card>
        </InteractiveScale>
      </section>

      <Divider />

      {/* Loading & Empty States */}
      <section className="space-y-4">
        <SectionHeader
          title="Loading & Empty States"
          description="Spinners, skeletons, and structured empty states."
        />
        <div className="grid gap-4 md:grid-cols-2">
          <Card className="space-y-4">
            <div className="flex items-center gap-4 text-navy-900">
              <LoadingSpinner size="sm" label="Small spinner" />
              <LoadingSpinner size="md" label="Medium spinner" />
              <LoadingSpinner size="lg" label="Large spinner" />
            </div>
            <div className="space-y-2">
              <Skeleton variant="text" className="w-3/4" />
              <Skeleton variant="text" className="w-1/2" />
              <Skeleton variant="rect" />
            </div>
          </Card>

          <EmptyState
            icon={<span aria-hidden="true">◇</span>}
            title="No Claims Selected"
            description="Select a hospitalization claim from your assigned queue to inspect evidence and risk signals."
            action={<Button variant="secondary" size="sm">View Queue</Button>}
          />
        </div>
      </section>

      <Modal
        isOpen={modalOpen}
        onClose={() => setModalOpen(false)}
        title="TruClaim Modal Primitive"
        description="Accessible dialog with Escape key support and backdrop dismissal."
        footer={
          <>
            <Button variant="ghost" onClick={() => setModalOpen(false)}>
              Cancel
            </Button>
            <Button variant="primary" onClick={() => setModalOpen(false)}>
              Confirm
            </Button>
          </>
        }
      >
        <p className="text-ink-secondary">
          This modal uses centralized design tokens, <code>aria-modal="true"</code>, and
          keyboard Escape handling.
        </p>
      </Modal>
    </PageTransition>
  );
}
