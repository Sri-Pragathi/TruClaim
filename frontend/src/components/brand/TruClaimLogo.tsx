import { useId } from "react";
import { motion, useReducedMotion } from "framer-motion";
import { MOTION_EASE } from "../motion/motionTokens";

export type BrandSurface = "light" | "dark";
export type BrandSize = "sm" | "md" | "lg" | "xl";

const SHIELD_PIXEL_MAP: Record<BrandSize, number> = {
  sm: 28,
  md: 36,
  lg: 48,
  xl: 64
};

const SHIELD_PARTICLES = [
  { cx: 10, cy: 14, r: 1.4, delay: 0.04 },
  { cx: 54, cy: 14, r: 1.4, delay: 0.08 },
  { cx: 14, cy: 40, r: 1.2, delay: 0.12 },
  { cx: 50, cy: 40, r: 1.2, delay: 0.16 },
  { cx: 32, cy: 6, r: 1.5, delay: 0.1 },
  { cx: 32, cy: 56, r: 1.3, delay: 0.2 }
];

export interface ShieldMarkProps {
  size?: BrandSize;
  surface?: BrandSurface;
  animated?: boolean;
  className?: string;
}

/**
 * TruClaim Signature Shield SVG Mark (Antique Gold finish + Midnight Navy core).
 * Supports particle-formation entrance and respects prefers-reduced-motion.
 */
export function ShieldMark({
  size = "md",
  surface = "light",
  animated = true,
  className = ""
}: ShieldMarkProps) {
  const uid = useId().replace(/:/g, "");
  const prefersReduced = useReducedMotion();
  const px = SHIELD_PIXEL_MAP[size];
  const shouldAnimate = animated && !prefersReduced;

  const goldGradId = `truclaim-gold-${uid}`;
  const navyGradId = `truclaim-navy-${uid}`;

  return (
    <motion.svg
      width={px}
      height={px}
      viewBox="0 0 64 64"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      role="img"
      aria-label="TruClaim Signature Shield"
      className={`shrink-0 ${className}`}
      initial={shouldAnimate ? { opacity: 0, scale: 0.92 } : false}
      animate={{ opacity: 1, scale: 1 }}
      transition={{ duration: shouldAnimate ? 0.45 : 0, ease: MOTION_EASE }}
    >
      <defs>
        <linearGradient id={goldGradId} x1="8" y1="6" x2="56" y2="58" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#E2C67E" />
          <stop offset="50%" stopColor="#B88F35" />
          <stop offset="100%" stopColor="#7F5F1E" />
        </linearGradient>
        <linearGradient id={navyGradId} x1="16" y1="12" x2="48" y2="52" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor={surface === "dark" ? "#173052" : "#0F213A"} />
          <stop offset="100%" stopColor="#091526" />
        </linearGradient>
      </defs>

      {/* Outer Signature Shield Crest */}
      <motion.path
        d="M32 6L52 13.5V30.5C52 43.2 43.4 53.6 32 58C20.6 53.6 12 43.2 12 30.5V13.5L32 6Z"
        fill={`url(#${navyGradId})`}
        stroke={`url(#${goldGradId})`}
        strokeWidth="2.5"
        initial={shouldAnimate ? { opacity: 0.65 } : false}
        animate={{ opacity: 1 }}
        transition={{ duration: shouldAnimate ? 0.45 : 0, ease: MOTION_EASE }}
      />

      {/* Inner Architectural Facet */}
      <path
        d="M32 12.5L46 17.8V30.2C46 39.7 39.9 47.6 32 51.2C24.1 47.6 18 39.7 18 30.2V17.8L32 12.5Z"
        stroke={`url(#${goldGradId})`}
        strokeOpacity="0.45"
        strokeWidth="1.25"
      />

      {/* Intelligence Axis / Integrity Check Crest */}
      <motion.path
        d="M23.5 31.5L29.5 37.5L41.5 24.5"
        stroke={`url(#${goldGradId})`}
        strokeWidth="3.2"
        strokeLinecap="round"
        strokeLinejoin="round"
        initial={shouldAnimate ? { opacity: 0, scale: 0.9 } : false}
        animate={{ opacity: 1, scale: 1 }}
        transition={{ duration: shouldAnimate ? 0.4 : 0, delay: shouldAnimate ? 0.12 : 0, ease: MOTION_EASE }}
      />

      {/* Particle Formation Accents */}
      {SHIELD_PARTICLES.map((p, idx) => (
        <motion.circle
          key={idx}
          cx={p.cx}
          cy={p.cy}
          r={p.r}
          fill="#CFA84E"
          initial={shouldAnimate ? { opacity: 0, scale: 0 } : { opacity: 0.55 }}
          animate={
            shouldAnimate
              ? { opacity: [0, 0.85, 0.5], scale: [0.4, 1.15, 1] }
              : { opacity: 0.55 }
          }
          transition={{
            duration: shouldAnimate ? 0.7 : 0,
            delay: shouldAnimate ? p.delay : 0,
            ease: MOTION_EASE
          }}
        />
      ))}
    </motion.svg>
  );
}

export interface TruClaimBrandProps {
  size?: BrandSize;
  surface?: BrandSurface;
  showTagline?: boolean;
  animated?: boolean;
  layout?: "horizontal" | "stacked";
  className?: string;
}

const WORDMARK_SIZE_MAP: Record<BrandSize, string> = {
  sm: "text-base",
  md: "text-lg",
  lg: "text-2xl",
  xl: "text-3xl"
};

export function TruClaimBrand({
  size = "md",
  surface = "light",
  showTagline = true,
  animated = true,
  layout = "horizontal",
  className = ""
}: TruClaimBrandProps) {
  const isStacked = layout === "stacked";
  const wordmarkColor = surface === "dark" ? "text-ink-inverse" : "text-navy-900";
  const taglineColor = surface === "dark" ? "text-gold-300" : "text-ink-secondary";

  return (
    <div
      className={`inline-flex ${
        isStacked ? "flex-col items-center text-center gap-2.5" : "items-center gap-3"
      } ${className}`}
    >
      <ShieldMark size={size} surface={surface} animated={animated} />
      <div className="min-w-0">
        <span
          className={`block font-heading font-bold tracking-tight ${WORDMARK_SIZE_MAP[size]} ${wordmarkColor}`}
        >
          Tru<span className="text-gold-500">Claim</span>
        </span>
        {showTagline && (
          <span className={`block text-xs font-medium tracking-wide ${taglineColor}`}>
            Intelligence. Integrity. Trust.
          </span>
        )}
      </div>
    </div>
  );
}
