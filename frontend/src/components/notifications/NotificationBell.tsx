import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import {
  markAllNotificationsRead,
  markNotificationRead,
  subscribeToNotifications
} from "../../services/notificationService";
import type { NotificationItem, NotificationSeverity } from "../../types/notifications";
import { Badge, type BadgeVariant } from "../ui";

function severityBadgeVariant(severity: NotificationSeverity): BadgeVariant {
  switch (severity) {
    case "Critical":
      return "danger";
    case "High":
      return "warning";
    case "Medium":
      return "gold";
    case "Low":
      return "blue";
    default:
      return "neutral";
  }
}

export function NotificationBell() {
  const { token, isAuthenticated } = useAuth();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const [unreadCount, setUnreadCount] = useState(0);
  const [items, setItems] = useState<NotificationItem[]>([]);
  const [busy, setBusy] = useState(false);
  const containerRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!isAuthenticated || !token) {
      setUnreadCount(0);
      setItems([]);
      return;
    }

    const unsubscribe = subscribeToNotifications(token, (data) => {
      setUnreadCount(data.unread_count);
      setItems(data.items);
    });

    return unsubscribe;
  }, [isAuthenticated, token]);

  useEffect(() => {
    function handleOutsideClick(event: MouseEvent) {
      if (
        containerRef.current &&
        !containerRef.current.contains(event.target as Node)
      ) {
        setOpen(false);
      }
    }
    if (open) {
      document.addEventListener("mousedown", handleOutsideClick);
    }
    return () => {
      document.removeEventListener("mousedown", handleOutsideClick);
    };
  }, [open]);

  const handleMarkRead = useCallback(
    async (item: NotificationItem) => {
      if (!token) return;
      if (!item.is_read) {
        try {
          const updated = await markNotificationRead(token, item.id);
          setItems((prev) =>
            prev.map((row) => (row.id === item.id ? updated : row))
          );
          setUnreadCount((prev) => Math.max(0, prev - 1));
        } catch {
          // Non-fatal: still allow navigation
        }
      }
      setOpen(false);
      if (item.target_url) {
        navigate(item.target_url);
      }
    },
    [navigate, token]
  );

  const handleMarkAllRead = useCallback(async () => {
    if (!token || unreadCount === 0) return;
    setBusy(true);
    try {
      await markAllNotificationsRead(token);
      setItems((prev) => prev.map((row) => ({ ...row, is_read: true })));
      setUnreadCount(0);
    } finally {
      setBusy(false);
    }
  }, [token, unreadCount]);

  if (!isAuthenticated) {
    return null;
  }

  return (
    <div ref={containerRef} className="relative">
      <button
        type="button"
        aria-label={`Notifications${unreadCount > 0 ? ` (${unreadCount} unread)` : ""}`}
        aria-expanded={open}
        onClick={() => setOpen((prev) => !prev)}
        className="relative inline-flex h-9 w-9 items-center justify-center rounded-lg border border-border-subtle bg-surface-primary text-navy-900 transition-colors hover:bg-surface-secondary focus:outline-none focus:ring-2 focus:ring-gold-500"
      >
        <svg
          className="h-5 w-5"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.8"
          strokeLinecap="round"
          strokeLinejoin="round"
          aria-hidden="true"
        >
          <path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9" />
          <path d="M13.73 21a2 2 0 0 1-3.46 0" />
        </svg>
        {unreadCount > 0 ? (
          <span
            data-testid="notification-unread-badge"
            className="absolute -right-1 -top-1 inline-flex min-w-[1.15rem] items-center justify-center rounded-full bg-danger-600 px-1 py-0.5 text-[10px] font-bold leading-none text-white"
          >
            {unreadCount > 99 ? "99+" : unreadCount}
          </span>
        ) : null}
      </button>

      {open ? (
        <div
          role="dialog"
          aria-label="Recent notifications"
          className="absolute right-0 z-50 mt-2 w-80 rounded-xl border border-border-subtle bg-surface-primary shadow-xl sm:w-96"
        >
          <div className="flex items-center justify-between border-b border-border-subtle px-4 py-3">
            <div>
              <p className="font-heading text-sm font-semibold text-navy-900">
                Notifications
              </p>
              <p className="text-xs text-text-muted">
                {unreadCount} unread alert{unreadCount === 1 ? "" : "s"}
              </p>
            </div>
            <button
              type="button"
              disabled={busy || unreadCount === 0}
              onClick={() => void handleMarkAllRead()}
              className="text-xs font-medium text-blue-700 hover:text-blue-800 disabled:cursor-not-allowed disabled:opacity-40"
            >
              Mark all read
            </button>
          </div>

          <div className="max-h-80 divide-y divide-border-subtle overflow-y-auto">
            {items.length === 0 ? (
              <div className="px-4 py-6 text-center text-xs text-text-muted">
                No alerts or notifications at this time.
              </div>
            ) : (
              items.slice(0, 8).map((item) => (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => void handleMarkRead(item)}
                  className={`flex w-full flex-col gap-1 px-4 py-3 text-left transition-colors hover:bg-surface-secondary ${
                    item.is_read ? "opacity-75" : "bg-gold-50/40"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <Badge size="sm" variant={severityBadgeVariant(item.severity)}>
                      {item.severity}
                    </Badge>
                    {!item.is_read ? (
                      <span className="h-2 w-2 rounded-full bg-gold-600" aria-label="Unread" />
                    ) : null}
                  </div>
                  <p className="text-xs font-semibold text-navy-900">
                    {item.title}
                  </p>
                  <p className="line-clamp-2 text-xs text-text-secondary">
                    {item.message}
                  </p>
                </button>
              ))
            )}
          </div>

          <div className="border-t border-border-subtle px-4 py-2.5 text-center">
            <Link
              to="/notifications"
              onClick={() => setOpen(false)}
              className="text-xs font-semibold text-navy-900 hover:text-gold-700"
            >
              Open Notification Centre
            </Link>
          </div>
        </div>
      ) : null}
    </div>
  );
}
