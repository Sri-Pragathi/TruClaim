export type GraphEntityType = "patient" | "provider" | "hospital" | "policy" | "claim";

export interface GraphRunSummary {
  id: number;
  run_key: string;
  triggered_by_user_id: number | null;
  status: string;
  scope: string;
  node_count: number;
  edge_count: number;
  component_count: number;
  finding_count: number;
  graph_fingerprint: string;
  thresholds: Record<string, number>;
  summary: Record<string, unknown>;
  created_at: string | null;
}

export interface GraphOverview {
  scope: "full" | "assigned";
  node_count: number;
  edge_count: number;
  component_count: number;
  density: number;
  entity_counts: Record<GraphEntityType, number>;
  finding_count: number;
  risk_distribution: Record<"Low" | "Medium" | "High" | "Critical", number>;
  latest_run: GraphRunSummary | null;
  algorithm_notes: string[];
  limitations_note: string;
}

export interface NetworkClusterSummary {
  cluster_id: string;
  node_count: number;
  edge_count: number;
  density: number;
  claim_count: number;
  provider_count: number;
  patient_count: number;
  highest_risk: "Low" | "Medium" | "High" | "Critical";
  finding_count: number;
  claim_ids: number[];
}

export interface GraphNodeData {
  id: string;
  entity_type: GraphEntityType;
  entity_id: number;
  label: string;
  risk_category: "Low" | "Medium" | "High" | "Critical";
  degree_centrality: number;
  betweenness_centrality: number;
  metadata: Record<string, unknown>;
}

export interface GraphEdgeData {
  id: string;
  source: string;
  target: string;
  relationship_type: string;
  provenance_table: string;
  provenance_id: string;
  claim_id: number | null;
}

export interface CytoscapeGraphElements {
  nodes: Array<{ data: GraphNodeData }>;
  edges: Array<{ data: GraphEdgeData }>;
}

export interface GraphNetworkFinding {
  id: number;
  finding_uid: string;
  analysis_run_id: number;
  pattern_type: string;
  title: string;
  risk_category: "Low" | "Medium" | "High" | "Critical";
  network_score: number;
  cluster_id: string | null;
  involved_entities: Array<{
    node_id: string;
    entity_type: GraphEntityType;
    entity_id: number;
    label: string;
    role: string;
  }>;
  related_claim_ids: number[];
  supporting_evidence: Array<{
    relationship_type: string;
    source: string;
    target: string;
    provenance_table: string;
    provenance_id: string;
    claim_id: number | null;
  }>;
  observed_value: number;
  threshold_value: number;
  explanation: string;
  finding_fingerprint: string;
  created_at: string | null;
  limitations_note: string;
}

export interface GraphNetworkDetail {
  cluster: NetworkClusterSummary & { node_ids: string[] };
  elements: CytoscapeGraphElements;
  findings: GraphNetworkFinding[];
  limitations_note: string;
}

export interface GraphEntityNeighborhood {
  entity: {
    node_id: string;
    entity_type: GraphEntityType;
    entity_id: number;
    label: string;
    degree_centrality: number;
    betweenness_centrality: number;
    metadata: Record<string, unknown>;
  };
  elements: CytoscapeGraphElements;
  findings: GraphNetworkFinding[];
  limitations_note: string;
}

export interface GraphAnalyzeResponse {
  deduplicated: boolean;
  run: GraphRunSummary;
  findings: GraphNetworkFinding[];
  limitations_note: string;
}
