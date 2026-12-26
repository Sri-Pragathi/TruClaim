import type { ButtonHTMLAttributes, ReactNode } from "react";
import type { ButtonSize, ButtonVariant } from "./Button";

export interface IconButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  "aria-label": string;
  icon: ReactNode;
  variant?: ButtonVariant;
  size?: ButtonSize;
}

const VARIANT_CLASSES: Record<ButtonVariant, string> = {
  primary: "bg-navy-900 text-ink-inverse hover:bg-navy-800 focus-visible:ring-horizon-500",
  secondary:
    "bg-surface-card text-navy-900 border border-line-default hover:bg-surface-muted focus-visible:ring-horizon-500",
  gold: "bg-gold-500 text-navy-950 hover:bg-gold-400 focus-visible:ring-gold-600",
  ghost: "bg-transparent text-ink-secondary hover:bg-navy-50 hover:text-navy-900 focus-visible:ring-horizon-500",
  danger: "bg-status-danger text-ink-inverse hover:opacity-90 focus-visible:ring-status-danger"
};

const SIZE_CLASSES: Record<ButtonSize, string> = {
  sm: "h-8 w-8 rounded-md",
  md: "h-10 w-10 rounded-lg",
  lg: "h-11 w-11 rounded-lg"
};

export function IconButton({
  icon,
  variant = "ghost",
  size = "md",
  className = "",
  type = "button",
  ...props
}: IconButtonProps) {
  return (
    <button
      type={type}
      className={`inline-flex items-center justify-center transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-offset-2 disabled:pointer-events-none disabled:opacity-50 ${VARIANT_CLASSES[variant]} ${SIZE_CLASSES[size]} ${className}`}
      {...props}
    >
      {icon}
    </button>
  );
}
