import { getApiBaseUrl, requestJson } from "./api";
import type {
  NotificationItem,
  NotificationListResponse,
  NotificationSeverity,
  NotificationStatusFilter
} from "../types/notifications";

export interface FetchNotificationsParams {
  status?: NotificationStatusFilter;
  severity?: NotificationSeverity | "";
  page?: number;
  perPage?: number;
}

export async function fetchNotifications(
  token: string,
  params: FetchNotificationsParams = {}
): Promise<NotificationListResponse> {
  const query = new URLSearchParams();
  if (params.status && params.status !== "all") {
    query.set("status", params.status);
  }
  if (params.severity) {
    query.set("severity", params.severity);
  }
  if (params.page) {
    query.set("page", String(params.page));
  }
  if (params.perPage) {
    query.set("per_page", String(params.perPage));
  }
  const qs = query.toString();
  return requestJson<NotificationListResponse>(
    `/api/v1/notifications${qs ? `?${qs}` : ""}`,
    { token }
  );
}

export async function markNotificationRead(
  token: string,
  notificationId: number
): Promise<NotificationItem> {
  return requestJson<NotificationItem>(
    `/api/v1/notifications/${notificationId}/read`,
    { method: "POST", token }
  );
}

export async function markAllNotificationsRead(
  token: string
): Promise<{ marked_read: number }> {
  return requestJson<{ marked_read: number }>("/api/v1/notifications/read-all", {
    method: "POST",
    token
  });
}

export async function dismissNotification(
  token: string,
  notificationId: number
): Promise<{ dismissed: boolean; id: number }> {
  return requestJson<{ dismissed: boolean; id: number }>(
    `/api/v1/notifications/${notificationId}/dismiss`,
    { method: "POST", token }
  );
}

export async function fetchNotificationStreamSnapshot(
  token: string
): Promise<NotificationListResponse | null> {
  const response = await fetch(`${getApiBaseUrl()}/api/v1/notifications/stream`, {
    method: "GET",
    headers: {
      Authorization: `Bearer ${token}`,
      Accept: "text/event-stream"
    }
  });
  if (!response.ok) {
    return null;
  }
  const text = await response.text();
  const dataLine = text
    .split("\n")
    .find((line) => line.startsWith("data: "));
  if (!dataLine) {
    return null;
  }
  try {
    return JSON.parse(dataLine.slice(6)) as NotificationListResponse;
  } catch {
    return null;
  }
}

export function subscribeToNotifications(
  token: string,
  onUpdate: (data: NotificationListResponse) => void,
  onError?: () => void,
  intervalMs = 30000
): () => void {
  let cancelled = false;

  const poll = async () => {
    try {
      const snapshot = await fetchNotificationStreamSnapshot(token);
      if (!cancelled && snapshot) {
        onUpdate(snapshot);
        return;
      }
      const fallback = await fetchNotifications(token, { perPage: 10 });
      if (!cancelled) {
        onUpdate(fallback);
      }
    } catch {
      if (!cancelled && onError) {
        onError();
      }
    }
  };

  void poll();
  const timer = window.setInterval(() => {
    void poll();
  }, intervalMs);

  return () => {
    cancelled = true;
    window.clearInterval(timer);
  };
}
