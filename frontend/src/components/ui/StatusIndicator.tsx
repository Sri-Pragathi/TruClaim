export type StatusKind =
  | "connected"
  | "ready"
  | "warning"
  | "error"
  | "pending"
  | "inactive";

export interface StatusIndicatorProps {
  status: StatusKind;
  label: string;
  pulse?: boolean;
  className?: string;
}

const DOT_CLASSES: Record<StatusKind, string> = {
  connected: "bg-status-success",
  ready: "bg-status-success",
  warning: "bg-status-warning",
  error: "bg-status-danger",
  pending: "bg-horizon-500",
  inactive: "bg-line-strong"
};

const TEXT_CLASSES: Record<StatusKind, string> = {
  connected: "text-status-success",
  ready: "text-status-success",
  warning: "text-status-warning",
  error: "text-status-danger",
  pending: "text-horizon-700",
  inactive: "text-ink-muted"
};

export function StatusIndicator({
  status,
  label,
  pulse = false,
  className = ""
}: StatusIndicatorProps) {
  return (
    <span className={`inline-flex items-center gap-2 text-sm font-medium ${TEXT_CLASSES[status]} ${className}`}>
      <span className="relative flex h-2.5 w-2.5" aria-hidden="true">
        {pulse && (
          <span
            className={`absolute inline-flex h-full w-full animate-ping rounded-full opacity-60 motion-reduce:animate-none ${DOT_CLASSES[status]}`}
          />
        )}
        <span className={`relative inline-flex h-2.5 w-2.5 rounded-full ${DOT_CLASSES[status]}`} />
      </span>
      <span>{label}</span>
    </span>
  );
}
