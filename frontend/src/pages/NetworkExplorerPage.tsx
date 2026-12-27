import { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  Input,
  LoadingSpinner,
  PageHeader,
  SectionHeader,
  Select,
} from "../components/ui";
import { CytoscapeNetworkCanvas } from "../components/graph/CytoscapeNetworkCanvas";
import { useAuth } from "../context/AuthContext";
import {
  fetchGraphFindings,
  fetchGraphOverview,
  fetchNetworkDetail,
  fetchNetworks,
  runGraphAnalysis,
} from "../services/graphService";
import type {
  GraphNetworkDetail,
  GraphNetworkFinding,
  GraphNodeData,
  GraphOverview,
  NetworkClusterSummary,
} from "../types/graph";

function riskBadgeVariant(
  risk: string
): "neutral" | "success" | "warning" | "danger" | "gold" {
  switch (risk) {
    case "Critical":
    case "High":
      return "danger";
    case "Medium":
      return "warning";
    case "Low":
      return "success";
    default:
      return "neutral";
  }
}

export function NetworkExplorerPage() {
  const { token, user } = useAuth();
  const isAdmin = user?.role === "admin";

  const [overview, setOverview] = useState<GraphOverview | null>(null);
  const [networks, setNetworks] = useState<NetworkClusterSummary[]>([]);
  const [findings, setFindings] = useState<GraphNetworkFinding[]>([]);
  const [selectedClusterId, setSelectedClusterId] = useState<string | null>(null);
  const [networkDetail, setNetworkDetail] = useState<GraphNetworkDetail | null>(null);
  const [selectedNode, setSelectedNode] = useState<GraphNodeData | null>(null);
  const [highlightedFindingUid, setHighlightedFindingUid] = useState<string | null>(null);

  const [searchTerm, setSearchTerm] = useState("");
  const [riskFilter, setRiskFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [detailLoading, setDetailLoading] = useState(false);
  const [analyzing, setAnalyzing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  const loadGraphWorkspace = useCallback(async () => {
    if (!token) return;
    setLoading(true);
    setError(null);
    try {
      const [ov, nets, fnds] = await Promise.all([
        fetchGraphOverview(token),
        fetchNetworks(token, { per_page: 25, min_risk: riskFilter || undefined }),
        fetchGraphFindings(token, { per_page: 25, risk_category: riskFilter || undefined }),
      ]);
      setOverview(ov);
      setNetworks(nets.items);
      setFindings(fnds.items);
      const firstClusterId = nets.items[0]?.cluster_id ?? null;
      if (firstClusterId) {
        setSelectedClusterId((prev) =>
          prev && nets.items.some((n) => n.cluster_id === prev)
            ? prev
            : firstClusterId
        );
      } else {
        setSelectedClusterId(null);
        setNetworkDetail(null);
      }
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Unable to load fraud network intelligence."
      );
    } finally {
      setLoading(false);
    }
  }, [token, riskFilter]);

  useEffect(() => {
    void loadGraphWorkspace();
  }, [loadGraphWorkspace]);

  useEffect(() => {
    if (!token || !selectedClusterId) {
      setNetworkDetail(null);
      return;
    }
    let cancelled = false;
    setDetailLoading(true);
    fetchNetworkDetail(token, selectedClusterId)
      .then((detail) => {
        if (!cancelled) {
          setNetworkDetail(detail);
          setSelectedNode(detail.elements.nodes[0]?.data ?? null);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(
            err instanceof Error ? err.message : "Unable to load network cluster graph."
          );
        }
      })
      .finally(() => {
        if (!cancelled) setDetailLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [token, selectedClusterId]);

  const handleRunAnalysis = async () => {
    if (!token || !isAdmin) return;
    setAnalyzing(true);
    setError(null);
    setStatusMessage(null);
    try {
      const res = await runGraphAnalysis(token);
      setStatusMessage(
        res.deduplicated
          ? `Graph unchanged; reused verified run ${res.run.run_key} (${res.findings.length} findings).`
          : `Completed NetworkX analysis ${res.run.run_key}: ${res.run.node_count} nodes, ${res.run.edge_count} edges, ${res.run.finding_count} findings.`
      );
      await loadGraphWorkspace();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Graph analysis failed.");
    } finally {
      setAnalyzing(false);
    }
  };

  const filteredNetworks = useMemo(() => {
    const q = searchTerm.trim().toLowerCase();
    if (!q) return networks;
    return networks.filter(
      (n) =>
        n.cluster_id.toLowerCase().includes(q) ||
        n.claim_ids.some((cid) => String(cid).includes(q))
    );
  }, [networks, searchTerm]);

  const highlightedNodeIds = useMemo(() => {
    if (!highlightedFindingUid) return [];
    const target = findings.find((f) => f.finding_uid === highlightedFindingUid);
    if (!target) return [];
    const ids = target.involved_entities.map((e) => e.node_id);
    for (const cid of target.related_claim_ids) {
      ids.push(`claim:${cid}`);
    }
    return ids;
  }, [findings, highlightedFindingUid]);

  const connectedEdgesForSelected = useMemo(() => {
    if (!selectedNode || !networkDetail) return [];
    return networkDetail.elements.edges.filter(
      (e) => e.data.source === selectedNode.id || e.data.target === selectedNode.id
    );
  }, [selectedNode, networkDetail]);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Fraud Network Explorer"
        subtitle="NetworkX + Cytoscape relationship intelligence across patients, providers, hospitals, policies, and hospitalization claims."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            {isAdmin && (
              <Button
                type="button"
                variant="primary"
                onClick={() => void handleRunAnalysis()}
                disabled={analyzing}
              >
                {analyzing ? "Analyzing Graph..." : "Run Network Analysis"}
              </Button>
            )}
            <Link to={isAdmin ? "/admin" : "/investigator"}>
              <Button type="button" variant="secondary">
                Back to Dashboard
              </Button>
            </Link>
          </div>
        }
      />

      {statusMessage && (
        <div
          role="status"
          className="rounded-xl border border-gold-400/50 bg-amber-50 px-4 py-3 text-sm text-navy-900"
        >
          {statusMessage}
        </div>
      )}

      {error && (
        <div
          role="alert"
          className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800"
        >
          {error}
        </div>
      )}

      {loading ? (
        <Card className="flex items-center justify-center py-16">
          <LoadingSpinner label="Loading fraud network intelligence..." />
        </Card>
      ) : (
        <>
          {/* Overview KPIs */}
          <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
            <Card>
              <p className="text-xs font-medium uppercase tracking-wider text-ink-muted">
                Graph Entities
              </p>
              <p className="mt-1 font-display text-2xl font-bold text-navy-900">
                {overview?.node_count ?? 0}
              </p>
              <p className="mt-1 text-xs text-ink-secondary">
                {overview?.edge_count ?? 0} verified relationships
              </p>
            </Card>
            <Card>
              <p className="text-xs font-medium uppercase tracking-wider text-ink-muted">
                Connected Clusters
              </p>
              <p className="mt-1 font-display text-2xl font-bold text-navy-900">
                {overview?.component_count ?? 0}
              </p>
              <p className="mt-1 text-xs text-ink-secondary">
                Density: {overview?.density ?? 0}
              </p>
            </Card>
            <Card>
              <p className="text-xs font-medium uppercase tracking-wider text-ink-muted">
                Network Findings
              </p>
              <p className="mt-1 font-display text-2xl font-bold text-navy-900">
                {overview?.finding_count ?? 0}
              </p>
              <p className="mt-1 text-xs text-ink-secondary">
                Scope: {overview?.scope === "assigned" ? "Assigned Claims" : "Full Network"}
              </p>
            </Card>
            <Card>
              <p className="text-xs font-medium uppercase tracking-wider text-ink-muted">
                High / Critical Leads
              </p>
              <p className="mt-1 font-display text-2xl font-bold text-navy-900">
                {(overview?.risk_distribution.High ?? 0) +
                  (overview?.risk_distribution.Critical ?? 0)}
              </p>
              <p className="mt-1 text-xs text-ink-secondary">
                Investigative leads only
              </p>
            </Card>
          </div>

          {/* Filters */}
          <Card>
            <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
              <Input
                label="Search Cluster or Claim ID"
                placeholder="e.g. COMP-1 or claim id"
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
              />
              <Select
                label="Minimum Risk Category"
                value={riskFilter}
                onChange={(e) => setRiskFilter(e.target.value)}
                options={[
                  { value: "", label: "All Risk Levels" },
                  { value: "Low", label: "Low & Above" },
                  { value: "Medium", label: "Medium & Above" },
                  { value: "High", label: "High & Critical" },
                  { value: "Critical", label: "Critical Only" },
                ]}
              />
              <div className="flex items-end">
                <Button
                  type="button"
                  variant="secondary"
                  onClick={() => {
                    setSearchTerm("");
                    setRiskFilter("");
                    setHighlightedFindingUid(null);
                  }}
                >
                  Reset Filters
                </Button>
              </div>
            </div>
          </Card>

          {filteredNetworks.length === 0 ? (
            <EmptyState
              title="No network clusters available"
              description="No authorized hospitalization claim relationships match the current filter. Load claims or run network analysis as an Admin."
            />
          ) : (
            <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
              {/* Left: Cluster list */}
              <div className="space-y-3 lg:col-span-3">
                <SectionHeader
                  title="Network Clusters"
                  description={`${filteredNetworks.length} clusters`}
                />
                <div className="space-y-2 max-h-[520px] overflow-y-auto pr-1">
                  {filteredNetworks.map((cluster) => {
                    const active = cluster.cluster_id === selectedClusterId;
                    return (
                      <button
                        key={cluster.cluster_id}
                        type="button"
                        onClick={() => setSelectedClusterId(cluster.cluster_id)}
                        className={`w-full rounded-xl border p-3 text-left transition-colors ${
                          active
                            ? "border-navy-900 bg-navy-50"
                            : "border-line-subtle bg-surface-card hover:border-navy-900/40"
                        }`}
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-display text-sm font-semibold text-navy-900">
                            {cluster.cluster_id}
                          </span>
                          <Badge variant={riskBadgeVariant(cluster.highest_risk)}>
                            {cluster.highest_risk}
                          </Badge>
                        </div>
                        <p className="mt-1 text-xs text-ink-secondary">
                          {cluster.node_count} nodes · {cluster.claim_count} claims ·{" "}
                          {cluster.provider_count} providers
                        </p>
                      </button>
                    );
                  })}
                </div>
              </div>

              {/* Center: Interactive Cytoscape Canvas */}
              <div className="lg:col-span-6">
                <Card>
                  <SectionHeader
                    title={
                      selectedClusterId
                        ? `Cluster Graph: ${selectedClusterId}`
                        : "Relationship Graph"
                    }
                    description="Click any node to inspect verified database provenance and centrality."
                  />
                  <div className="mt-4">
                    {detailLoading || !networkDetail ? (
                      <div className="flex h-[440px] items-center justify-center">
                        <LoadingSpinner label="Rendering network graph..." />
                      </div>
                    ) : (
                      <CytoscapeNetworkCanvas
                        elements={networkDetail.elements}
                        selectedNodeId={selectedNode?.id ?? null}
                        highlightedNodeIds={highlightedNodeIds}
                        onSelectNode={setSelectedNode}
                      />
                    )}
                  </div>
                </Card>
              </div>

              {/* Right: Entity Details */}
              <div className="space-y-4 lg:col-span-3">
                <Card>
                  <SectionHeader
                    title="Entity Details"
                    description="Selected node attributes"
                  />
                  {selectedNode ? (
                    <div className="mt-3 space-y-3 text-sm">
                      <div className="flex items-center justify-between gap-2">
                        <Badge variant="gold">{selectedNode.entity_type}</Badge>
                        <Badge variant={riskBadgeVariant(selectedNode.risk_category)}>
                          {selectedNode.risk_category}
                        </Badge>
                      </div>
                      <div>
                        <p className="font-display font-semibold text-navy-900">
                          {selectedNode.label}
                        </p>
                        <p className="text-xs text-ink-muted">ID: {selectedNode.id}</p>
                      </div>
                      <div className="grid grid-cols-2 gap-2 rounded-lg bg-surface-muted p-2.5 text-xs">
                        <div>
                          <span className="text-ink-muted">Degree Centrality</span>
                          <p className="font-semibold text-navy-900">
                            {selectedNode.degree_centrality}
                          </p>
                        </div>
                        <div>
                          <span className="text-ink-muted">Betweenness</span>
                          <p className="font-semibold text-navy-900">
                            {selectedNode.betweenness_centrality}
                          </p>
                        </div>
                      </div>
                      {selectedNode.entity_type === "claim" && (
                        <Link
                          to={`/claims/${selectedNode.entity_id}`}
                          className="inline-block text-xs font-semibold text-horizon-600 hover:underline"
                        >
                          Open Claim Details →
                        </Link>
                      )}
                      <div>
                        <p className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
                          Connected Relationships ({connectedEdgesForSelected.length})
                        </p>
                        <ul className="mt-1.5 space-y-1.5 max-h-48 overflow-y-auto text-xs">
                          {connectedEdgesForSelected.map((edge) => (
                            <li
                              key={edge.data.id}
                              className="rounded border border-line-subtle bg-surface-muted px-2 py-1.5"
                            >
                              <p className="font-medium text-navy-900">
                                {edge.data.relationship_type}
                              </p>
                              <p className="text-ink-secondary">
                                {edge.data.source} → {edge.data.target}
                              </p>
                              <p className="text-[11px] text-ink-muted">
                                Source: {edge.data.provenance_table}#{edge.data.provenance_id}
                              </p>
                            </li>
                          ))}
                        </ul>
                      </div>
                    </div>
                  ) : (
                    <p className="mt-3 text-xs text-ink-muted">
                      Select a node in the graph to view its details and relationships.
                    </p>
                  )}
                </Card>
              </div>
            </div>
          )}

          {/* Network Findings Panel */}
          <Card>
            <SectionHeader
              title="Network Findings & Suspicious Patterns"
              description="Explainable NetworkX pattern detections. Click Highlight Cluster to emphasize involved entities."
            />
            {findings.length === 0 ? (
              <p className="mt-3 text-sm text-ink-secondary">
                No persisted network findings yet. An Administrator can run Network Analysis to evaluate current claims.
              </p>
            ) : (
              <div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-2">
                {findings.map((finding) => {
                  const isHighlighted = highlightedFindingUid === finding.finding_uid;
                  return (
                    <div
                      key={finding.finding_uid}
                      className={`rounded-xl border p-4 transition-colors ${
                        isHighlighted
                          ? "border-gold-500 bg-amber-50/40"
                          : "border-line-subtle bg-surface-muted/40"
                      }`}
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-display text-sm font-semibold text-navy-900">
                          {finding.title}
                        </span>
                        <div className="flex items-center gap-1.5">
                          <Badge variant={riskBadgeVariant(finding.risk_category)}>
                            {finding.risk_category} ({finding.network_score})
                          </Badge>
                        </div>
                      </div>
                      <p className="mt-1 text-xs font-medium text-horizon-600">
                        Pattern: {finding.pattern_type} · Observed: {finding.observed_value} (Threshold:{" "}
                        {finding.threshold_value})
                      </p>
                      <p className="mt-2 text-xs text-ink-secondary">{finding.explanation}</p>
                      <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
                        <span className="text-[11px] text-ink-muted">
                          Claims: {finding.related_claim_ids.join(", ") || "None"}
                        </span>
                        <Button
                          type="button"
                          size="sm"
                          variant="secondary"
                          onClick={() => {
                            if (finding.cluster_id) {
                              setSelectedClusterId(finding.cluster_id);
                            }
                            setHighlightedFindingUid(
                              isHighlighted ? null : finding.finding_uid
                            );
                          }}
                        >
                          {isHighlighted ? "Clear Highlight" : "Highlight Cluster"}
                        </Button>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
            <p className="mt-4 rounded-lg border border-line-subtle bg-surface-muted px-3 py-2 text-xs text-ink-secondary">
              {overview?.limitations_note ??
                "Graph findings are investigative leads only and must never be treated as confirmed fraud."}
            </p>
          </Card>
        </>
      )}
    </div>
  );
}
