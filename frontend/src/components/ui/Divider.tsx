export interface DividerProps {
  orientation?: "horizontal" | "vertical";
  label?: string;
  className?: string;
}

export function Divider({
  orientation = "horizontal",
  label,
  className = ""
}: DividerProps) {
  if (orientation === "vertical") {
    return (
      <div
        role="separator"
        aria-orientation="vertical"
        className={`inline-block h-5 w-px bg-line-subtle ${className}`}
      />
    );
  }

  if (label) {
    return (
      <div
        role="separator"
        aria-orientation="horizontal"
        className={`flex items-center gap-3 ${className}`}
      >
        <div className="h-px flex-1 bg-line-subtle" />
        <span className="text-xs font-medium uppercase tracking-wider text-ink-muted">
          {label}
        </span>
        <div className="h-px flex-1 bg-line-subtle" />
      </div>
    );
  }

  return (
    <hr
      role="separator"
      aria-orientation="horizontal"
      className={`border-0 border-t border-line-subtle ${className}`}
    />
  );
}
