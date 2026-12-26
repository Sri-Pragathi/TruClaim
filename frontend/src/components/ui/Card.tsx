import type { HTMLAttributes, ReactNode } from "react";

export type CardVariant = "elevated" | "outlined" | "subtle" | "interactive";
export type CardPadding = "none" | "sm" | "md" | "lg";

export interface CardProps extends HTMLAttributes<HTMLDivElement> {
  variant?: CardVariant;
  padding?: CardPadding;
  children: ReactNode;
}

const VARIANT_CLASSES: Record<CardVariant, string> = {
  elevated: "bg-surface-card border border-line-subtle shadow-sm",
  outlined: "bg-surface-card border border-line-default shadow-none",
  subtle: "bg-surface-muted border border-line-subtle shadow-none",
  interactive:
    "bg-surface-card border border-line-subtle shadow-sm transition-all duration-150 hover:border-gold-400 hover:shadow-md"
};

const PADDING_CLASSES: Record<CardPadding, string> = {
  none: "",
  sm: "p-4",
  md: "p-5 sm:p-6",
  lg: "p-6 sm:p-8"
};

export function Card({
  variant = "elevated",
  padding = "md",
  className = "",
  children,
  ...props
}: CardProps) {
  return (
    <div
      className={`rounded-xl ${VARIANT_CLASSES[variant]} ${PADDING_CLASSES[padding]} ${className}`}
      {...props}
    >
      {children}
    </div>
  );
}
