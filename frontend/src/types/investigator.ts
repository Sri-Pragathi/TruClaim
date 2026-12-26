export interface InvestigatorKpis {
  total_assigned_claims: number;
  pending_investigations: number;
  active_investigations: number;
  high_risk_assigned_claims: number;
  critical_risk_assigned_claims: number;
  completed_investigations: number;
}

export interface InvestigationProgressPoint {
  status: string;
  count: number;
}

export interface AssignedRiskPoint {
  category: "Low" | "Medium" | "High" | "Critical";
  count: number;
}

export interface AssignedQueueItem {
  investigation_id: number;
  claim_id: number;
  claim_number: string;
  admission_date: string | null;
  discharge_date: string | null;
  length_of_stay_days: number;
  primary_diagnosis_code: string;
  total_billed_amount: string;
  claim_status: string;
  investigation_status: string;
  priority: "low" | "medium" | "high" | "critical";
  escalated_to_admin: boolean;
  risk_category: "Low" | "Medium" | "High" | "Critical" | null;
  overall_score: string | null;
  opened_at: string | null;
}

export interface InvestigatorActivityItem {
  id: number;
  investigation_id: number;
  activity_type: string;
  description: string;
  created_at: string | null;
}

export interface InvestigatorNotificationItem {
  id: number;
  notification_type: string;
  title: string;
  message: string;
  is_read: boolean;
  created_at: string | null;
}

export interface InvestigatorDashboardResponse {
  status: string;
  kpis: InvestigatorKpis;
  investigation_progress: InvestigationProgressPoint[];
  risk_breakdown: AssignedRiskPoint[];
  assigned_queue: AssignedQueueItem[];
  recent_activity: InvestigatorActivityItem[];
  notifications: InvestigatorNotificationItem[];
}
