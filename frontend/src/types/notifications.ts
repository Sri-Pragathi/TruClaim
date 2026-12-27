export type NotificationSeverity =
  | "Critical"
  | "High"
  | "Medium"
  | "Low"
  | "Informational";

export type NotificationStatusFilter = "all" | "unread" | "read";

export interface NotificationItem {
  id: number;
  recipient_id: number;
  claim_id: number | null;
  investigation_id: number | null;
  notification_type: string;
  severity: NotificationSeverity;
  title: string;
  message: string;
  target_url: string | null;
  is_read: boolean;
  read_at: string | null;
  created_at: string | null;
}

export interface NotificationPagination {
  page: number;
  per_page: number;
  total: number;
  pages: number;
}

export interface NotificationListResponse {
  unread_count: number;
  items: NotificationItem[];
  pagination: NotificationPagination;
}
