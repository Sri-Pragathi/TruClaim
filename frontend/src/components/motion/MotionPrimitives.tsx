import type { ReactNode } from "react";
import { motion, useReducedMotion } from "framer-motion";
import { MOTION_DURATION, MOTION_EASE } from "./motionTokens";

interface MotionWrapperProps {
  children: ReactNode;
  className?: string;
}

export function PageTransition({ children, className }: MotionWrapperProps) {
  const prefersReduced = useReducedMotion();

  return (
    <motion.div
      initial={prefersReduced ? false : { opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{
        duration: prefersReduced ? 0 : MOTION_DURATION.base,
        ease: MOTION_EASE
      }}
      className={className}
    >
      {children}
    </motion.div>
  );
}

interface RevealCardProps extends MotionWrapperProps {
  delay?: number;
}

export function RevealCard({
  children,
  className,
  delay = 0
}: RevealCardProps) {
  const prefersReduced = useReducedMotion();

  return (
    <motion.div
      initial={prefersReduced ? false : { opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{
        duration: prefersReduced ? 0 : MOTION_DURATION.base,
        delay: prefersReduced ? 0 : delay,
        ease: MOTION_EASE
      }}
      className={className}
    >
      {children}
    </motion.div>
  );
}

export function InteractiveScale({ children, className }: MotionWrapperProps) {
  const prefersReduced = useReducedMotion();

  return (
    <motion.div
      whileHover={prefersReduced ? undefined : { y: -2 }}
      whileTap={prefersReduced ? undefined : { scale: 0.99 }}
      transition={{ duration: MOTION_DURATION.fast, ease: MOTION_EASE }}
      className={className}
    >
      {children}
    </motion.div>
  );
}

interface ParticleFieldProps {
  className?: string;
  particleCount?: number;
}

const PARTICLE_ANCHORS = [
  { x: 12, y: 18, r: 2.2 },
  { x: 24, y: 68, r: 1.8 },
  { x: 35, y: 30, r: 2.5 },
  { x: 48, y: 82, r: 1.6 },
  { x: 60, y: 22, r: 2.0 },
  { x: 72, y: 58, r: 2.4 },
  { x: 84, y: 26, r: 1.9 },
  { x: 90, y: 74, r: 2.1 },
  { x: 18, y: 46, r: 1.5 },
  { x: 54, y: 48, r: 1.8 },
  { x: 78, y: 84, r: 1.6 },
  { x: 40, y: 14, r: 2.0 }
];

export function ParticleField({
  className = "",
  particleCount = 12
}: ParticleFieldProps) {
  const prefersReduced = useReducedMotion();
  const particles = PARTICLE_ANCHORS.slice(0, particleCount);

  const posClass = /\b(absolute|fixed|sticky|static)\b/.test(className)
    ? ""
    : "relative";

  return (
    <div
      aria-hidden="true"
      data-reduced-motion={prefersReduced ? "true" : "false"}
      className={`pointer-events-none ${posClass} overflow-hidden ${className}`}
    >
      <svg
        viewBox="0 0 100 100"
        preserveAspectRatio="none"
        className="h-full w-full"
      >
        {particles.map((pt, index) => (
          <motion.circle
            key={`${pt.x}-${pt.y}`}
            cx={pt.x}
            cy={pt.y}
            r={pt.r}
            fill="currentColor"
            initial={
              prefersReduced
                ? { opacity: 0.45 }
                : { opacity: 0, scale: 0.4, y: 6 }
            }
            animate={
              prefersReduced
                ? { opacity: 0.45 }
                : {
                    opacity: [0.25, 0.7, 0.25],
                    scale: [0.9, 1.15, 0.9],
                    y: [0, -2.5, 0]
                  }
            }
            transition={
              prefersReduced
                ? { duration: 0 }
                : {
                    duration: 3.4 + (index % 4) * 0.6,
                    repeat: Infinity,
                    delay: index * 0.14,
                    ease: "easeInOut"
                  }
            }
          />
        ))}
      </svg>
    </div>
  );
}
