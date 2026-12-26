import { useEffect, useId, type ReactNode } from "react";
import { IconButton } from "./IconButton";

export interface ModalProps {
  isOpen: boolean;
  onClose: () => void;
  title: string;
  description?: string;
  children: ReactNode;
  footer?: ReactNode;
}

export function Modal({
  isOpen,
  onClose,
  title,
  description,
  children,
  footer
}: ModalProps) {
  const titleId = useId();
  const descriptionId = useId();

  useEffect(() => {
    if (!isOpen) return;
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        onClose();
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4"
      role="presentation"
    >
      <div
        className="fixed inset-0 bg-navy-950/50 backdrop-blur-xs"
        onClick={onClose}
        aria-hidden="true"
      />
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        aria-describedby={description ? descriptionId : undefined}
        className="relative z-10 w-full max-w-lg rounded-2xl border border-line-subtle bg-surface-card p-6 shadow-lg"
      >
        <div className="flex items-start justify-between gap-4">
          <div>
            <h2 id={titleId} className="font-heading text-lg font-semibold text-navy-900">
              {title}
            </h2>
            {description && (
              <p id={descriptionId} className="mt-1 text-sm text-ink-secondary">
                {description}
              </p>
            )}
          </div>
          <IconButton
            aria-label="Close modal"
            size="sm"
            variant="ghost"
            onClick={onClose}
            icon={
              <span aria-hidden="true" className="text-lg leading-none">
                ×
              </span>
            }
          />
        </div>
        <div className="mt-4 text-sm text-ink-primary">{children}</div>
        {footer && (
          <div className="mt-6 flex items-center justify-end gap-3 border-t border-line-subtle pt-4">
            {footer}
          </div>
        )}
      </div>
    </div>
  );
}
