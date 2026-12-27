import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  LoadingSpinner,
  PageHeader,
  Select,
  type BadgeVariant
} from "../components/ui";
import { useAuth } from "../context/AuthContext";
import {
  dismissNotification,
  fetchNotifications,
  markAllNotificationsRead,
  markNotificationRead
} from "../services/notificationService";
import type {
  NotificationItem,
  NotificationSeverity,
  NotificationStatusFilter
} from "../types/notifications";

function severityVariant(severity: NotificationSeverity): BadgeVariant {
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

export function NotificationsPage() {
  const { token } = useAuth();
  const navigate = useNavigate();

  const [statusFilter, setStatusFilter] = useState<NotificationStatusFilter>("all");
  const [severityFilter, setSeverityFilter] = useState<NotificationSeverity | "">("");
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [totalCount, setTotalCount] = useState(0);
  const [unreadCount, setUnreadCount] = useState(0);
  const [items, setItems] = useState<NotificationItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<number | null>(null);
  const [markingAll, setMarkingAll] = useState(false);

  const loadNotifications = useCallback(async () => {
    if (!token) return;
    setLoading(true);
    setError(null);
    try {
      const res = await fetchNotifications(token, {
        status: statusFilter,
        severity: severityFilter,
        page,
        perPage: 15
      });
      setItems(res.items);
      setUnreadCount(res.unread_count);
      setTotalPages(Math.max(1, res.pagination.pages));
      setTotalCount(res.pagination.total);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load notifications."
      );
    } finally {
      setLoading(false);
    }
  }, [page, severityFilter, statusFilter, token]);

  useEffect(() => {
    void loadNotifications();
  }, [loadNotifications]);

  const handleMarkRead = async (item: NotificationItem) => {
    if (!token || item.is_read) return;
    setBusyId(item.id);
    try {
      const updated = await markNotificationRead(token, item.id);
      setItems((prev) => prev.map((row) => (row.id === item.id ? updated : row)));
      setUnreadCount((prev) => Math.max(0, prev - 1));
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Unable to mark notification read."
      );
    } finally {
      setBusyId(null);
    }
  };

  const handleMarkAllRead = async () => {
    if (!token || unreadCount === 0) return;
    setMarkingAll(true);
    try {
      await markAllNotificationsRead(token);
      await loadNotifications();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Unable to mark all read."
      );
    } finally {
      setMarkingAll(false);
    }
  };

  const handleDismiss = async (item: NotificationItem) => {
    if (!token) return;
    setBusyId(item.id);
    try {
      await dismissNotification(token, item.id);
      setItems((prev) => prev.filter((row) => row.id !== item.id));
      if (!item.is_read) {
        setUnreadCount((prev) => Math.max(0, prev - 1));
      }
      setTotalCount((prev) => Math.max(0, prev - 1));
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Unable to dismiss notification."
      );
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Notification Centre"
        subtitle="Role-scoped operational alerts, risk escalations, and investigation updates."
        actions={
          <div className="flex items-center gap-2">
            <Badge variant="gold">{unreadCount} Unread</Badge>
            <Button
              variant="secondary"
              size="sm"
              disabled={markingAll || unreadCount === 0}
              onClick={() => void handleMarkAllRead()}
            >
              {markingAll ? "Updating..." : "Mark all as read"}
            </Button>
          </div>
        }
      />

      <Card padding="md">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-2" role="group" aria-label="Read status filter">
            {(["all", "unread", "read"] as NotificationStatusFilter[]).map((tab) => (
              <Button
                key={tab}
                size="sm"
                variant={statusFilter === tab ? "primary" : "secondary"}
                onClick={() => {
                  setStatusFilter(tab);
                  setPage(1);
                }}
              >
                {tab === "all" ? "All" : tab === "unread" ? "Unread" : "Read"}
              </Button>
            ))}
          </div>

          <div className="w-full sm:w-56">
            <Select
              label="Severity"
              value={severityFilter}
              onChange={(e) => {
                setSeverityFilter(e.target.value as NotificationSeverity | "");
                setPage(1);
              }}
              options={[
                { value: "", label: "All severities" },
                { value: "Critical", label: "Critical" },
                { value: "High", label: "High" },
                { value: "Medium", label: "Medium" },
                { value: "Low", label: "Low" },
                { value: "Informational", label: "Informational" }
              ]}
            />
          </div>
        </div>
      </Card>

      {error ? (
        <Card padding="md">
          <div className="flex items-center justify-between gap-4 text-sm text-danger-600">
            <span>{error}</span>
            <Button size="sm" variant="secondary" onClick={() => void loadNotifications()}>
              Retry
            </Button>
          </div>
        </Card>
      ) : null}

      {loading ? (
        <div className="flex justify-center py-12">
          <LoadingSpinner label="Loading notifications..." />
        </div>
      ) : items.length === 0 ? (
        <EmptyState
          title="No notifications match your filters"
          description="Operational alerts and investigation updates will appear here as events occur."
        />
      ) : (
        <div className="space-y-3">
          {items.map((item) => (
            <Card key={item.id} padding="md">
              <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-start">
                <div className="space-y-1.5">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge size="sm" variant={severityVariant(item.severity)}>
                      {item.severity}
                    </Badge>
                    {!item.is_read ? (
                      <Badge size="sm" variant="gold">
                        Unread
                      </Badge>
                    ) : null}
                    <span className="text-xs text-text-muted">
                      {item.created_at
                        ? new Date(item.created_at).toLocaleString()
                        : ""}
                    </span>
                  </div>
                  <h3 className="font-heading text-sm font-semibold text-navy-900">
                    {item.title}
                  </h3>
                  <p className="text-sm text-text-secondary">{item.message}</p>
                </div>

                <div className="flex shrink-0 flex-wrap items-center gap-2">
                  {item.target_url ? (
                    <Button
                      size="sm"
                      variant="primary"
                      onClick={() => navigate(item.target_url!)}
                    >
                      View Record
                    </Button>
                  ) : null}
                  {!item.is_read ? (
                    <Button
                      size="sm"
                      variant="secondary"
                      disabled={busyId === item.id}
                      onClick={() => void handleMarkRead(item)}
                    >
                      Mark Read
                    </Button>
                  ) : null}
                  <Button
                    size="sm"
                    variant="ghost"
                    disabled={busyId === item.id}
                    onClick={() => void handleDismiss(item)}
                  >
                    Dismiss
                  </Button>
                </div>
              </div>
            </Card>
          ))}

          <div className="flex items-center justify-between pt-2 text-xs text-text-muted">
            <span>
              Showing {items.length} of {totalCount} notification{totalCount === 1 ? "" : "s"}
            </span>
            <div className="flex items-center gap-2">
              <Button
                size="sm"
                variant="secondary"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
              >
                Previous
              </Button>
              <span>
                Page {page} of {totalPages}
              </span>
              <Button
                size="sm"
                variant="secondary"
                disabled={page >= totalPages}
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              >
                Next
              </Button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
