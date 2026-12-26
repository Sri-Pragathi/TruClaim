import type { HTMLAttributes, ReactNode } from "react";

export type BadgeVariant =
  | "neutral"
  | "navy"
  | "gold"
  | "blue"
  | "success"
  | "warning"
  | "high"
  | "danger";

export type BadgeSize = "sm" | "md";

export interface BadgeProps extends HTMLAttributes<HTMLSpanElement> {
  variant?: BadgeVariant;
  size?: BadgeSize;
  children: ReactNode;
}

const VARIANT_CLASSES: Record<BadgeVariant, string> = {
  neutral: "bg-surface-muted text-ink-secondary border-line-default",
  navy: "bg-navy-900 text-ink-inverse border-navy-900",
  gold: "bg-gold-100 text-gold-700 border-gold-300",
  blue: "bg-horizon-50 text-horizon-700 border-status-info-border",
  success: "bg-status-success-bg text-status-success border-status-success-border",
  warning: "bg-status-warning-bg text-status-warning border-status-warning-border",
  high: "bg-status-high-bg text-status-high border-status-high-border",
  danger: "bg-status-danger-bg text-status-danger border-status-danger-border"
};

const SIZE_CLASSES: Record<BadgeSize, string> = {
  sm: "px-2 py-0.5 text-xs",
  md: "px-2.5 py-1 text-xs"
};

export function Badge({
  variant = "neutral",
  size = "sm",
  className = "",
  children,
  ...props
}: BadgeProps) {
  return (
    <span
      className={`inline-flex items-center rounded-full border font-medium leading-none ${VARIANT_CLASSES[variant]} ${SIZE_CLASSES[size]} ${className}`}
      {...props}
    >
      {children}
    </span>
  );
}
