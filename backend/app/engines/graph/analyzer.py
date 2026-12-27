"""NetworkX graph analysis, community detection, and suspicious pattern scoring."""

from __future__ import annotations

import hashlib
import json
from typing import Any

import networkx as nx

from app.engines.graph.schema import (
    GRAPH_LIMITATIONS_NOTE,
    GraphEdge,
    GraphNode,
    GraphThresholds,
    NetworkFindingCandidate,
    classify_network_score,
)


def _fingerprint_finding(pattern_type: str, entity_ids: list[str], claim_ids: list[int]) -> str:
    payload = json.dumps(
        {
            "pattern_type": pattern_type,
            "entities": sorted(entity_ids),
            "claims": sorted(claim_ids),
        }
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _entity_summary(node: GraphNode, role: str = "participant") -> dict[str, Any]:
    return {
        "node_id": node.node_id,
        "entity_type": node.entity_type,
        "entity_id": node.entity_id,
        "label": node.label,
        "role": role,
    }


def _collect_provenance_for_nodes(
    edges: list[GraphEdge],
    target_node_ids: set[str],
    *,
    limit: int = 12,
) -> list[dict[str, Any]]:
    evidence: list[dict[str, Any]] = []
    for edge in edges:
        if edge.source in target_node_ids and edge.target in target_node_ids:
            evidence.append(
                {
                    "relationship_type": edge.relationship_type,
                    "source": edge.source,
                    "target": edge.target,
                    "provenance_table": edge.provenance_table,
                    "provenance_id": edge.provenance_id,
                    "claim_id": edge.claim_id,
                }
            )
            if len(evidence) >= limit:
                break
    return evidence


def analyze_claim_graph(
    graph: nx.Graph,
    nodes: dict[str, GraphNode],
    edges: list[GraphEdge],
    *,
    thresholds: GraphThresholds | None = None,
) -> dict[str, Any]:
    """
    Execute deterministic NetworkX metrics, community detection, and
    suspicious-pattern detection on the constructed hospitalization graph.
    """
    cfg = thresholds or GraphThresholds()
    node_count = graph.number_of_nodes()
    edge_count = graph.number_of_edges()

    if node_count == 0:
        return {
            "node_count": 0,
            "edge_count": 0,
            "component_count": 0,
            "density": 0.0,
            "degree_centrality": {},
            "betweenness_centrality": {},
            "components": [],
            "communities": [],
            "findings": [],
            "algorithm_notes": [
                "Graph is empty; no claims or entity relationships available for analysis."
            ],
            "limitations_note": GRAPH_LIMITATIONS_NOTE,
        }

    # 1. Connected components (sorted deterministically)
    raw_components = sorted(
        (sorted(comp) for comp in nx.connected_components(graph)),
        key=lambda c: (-len(c), c[0]),
    )
    node_to_cluster: dict[str, str] = {}
    components_summary: list[dict[str, Any]] = []
    for idx, comp in enumerate(raw_components, start=1):
        cluster_id = f"COMP-{idx}"
        for nid in comp:
            node_to_cluster[nid] = cluster_id
        sub = graph.subgraph(comp)
        claim_ids = sorted(
            nodes[nid].entity_id for nid in comp if nodes[nid].entity_type == "claim"
        )
        provider_ids = sorted(
            nodes[nid].entity_id for nid in comp if nodes[nid].entity_type == "provider"
        )
        patient_ids = sorted(
            nodes[nid].entity_id for nid in comp if nodes[nid].entity_type == "patient"
        )
        components_summary.append(
            {
                "cluster_id": cluster_id,
                "node_count": len(comp),
                "edge_count": sub.number_of_edges(),
                "density": round(float(nx.density(sub)), 4),
                "claim_count": len(claim_ids),
                "provider_count": len(provider_ids),
                "patient_count": len(patient_ids),
                "claim_ids": claim_ids,
                "node_ids": comp,
            }
        )

    # 2. Centrality with large-graph safeguard
    degree_cent = {
        nid: round(float(val), 4) for nid, val in nx.degree_centrality(graph).items()
    }
    algorithm_notes: list[str] = []
    if node_count > cfg.max_exact_betweenness_nodes:
        k_sample = min(100, node_count)
        raw_betw = nx.betweenness_centrality(graph, k=k_sample, seed=42)
        algorithm_notes.append(
            f"Graph has {node_count} nodes (> {cfg.max_exact_betweenness_nodes}); "
            f"approximated betweenness centrality using k={k_sample} deterministic pivots."
        )
    else:
        raw_betw = nx.betweenness_centrality(graph)
        algorithm_notes.append(
            f"Computed exact degree and betweenness centrality on {node_count} nodes and {edge_count} edges."
        )
    betweenness_cent = {nid: round(float(val), 4) for nid, val in raw_betw.items()}

    # 3. Community detection (greedy modularity on connected components >= 3 nodes)
    communities_summary: list[dict[str, Any]] = []
    comm_counter = 0
    if edge_count > 0:
        for comp in raw_components:
            if len(comp) < 3:
                continue
            sub = graph.subgraph(comp)
            if sub.number_of_edges() == 0:
                continue
            detected = nx.community.greedy_modularity_communities(sub)
            for comm in detected:
                comm_nodes = sorted(comm)
                comm_counter += 1
                comm_sub = graph.subgraph(comm_nodes)
                communities_summary.append(
                    {
                        "community_id": f"COMM-{comm_counter}",
                        "node_count": len(comm_nodes),
                        "edge_count": comm_sub.number_of_edges(),
                        "density": round(float(nx.density(comm_sub)), 4),
                        "node_ids": comm_nodes,
                    }
                )

    findings: list[NetworkFindingCandidate] = []

    # Pattern 1: Shared Provider Concentration (multiple patients + elevated claim volume)
    for nid, node in sorted(nodes.items()):
        if node.entity_type != "provider":
            continue
        neighbor_claims = [
            nodes[n] for n in graph.neighbors(nid) if nodes[n].entity_type == "claim"
        ]
        if len(neighbor_claims) < cfg.provider_claim_threshold:
            continue
        linked_patients: set[str] = set()
        for cnode in neighbor_claims:
            for cn in graph.neighbors(cnode.node_id):
                if nodes[cn].entity_type == "patient":
                    linked_patients.add(cn)
        if len(linked_patients) >= cfg.provider_patient_threshold:
            claim_ids = sorted(c.entity_id for c in neighbor_claims)
            entity_set = {nid, *{c.node_id for c in neighbor_claims}, *linked_patients}
            score = min(
                95.0,
                45.0
                + (len(neighbor_claims) - cfg.provider_claim_threshold) * 8.0
                + (len(linked_patients) - cfg.provider_patient_threshold) * 7.0,
            )
            findings.append(
                NetworkFindingCandidate(
                    finding_fingerprint=_fingerprint_finding(
                        "shared_provider_concentration", list(entity_set), claim_ids
                    ),
                    pattern_type="shared_provider_concentration",
                    title=f"Concentrated Billing Network around {node.label}",
                    risk_category=classify_network_score(score),
                    network_score=round(score, 2),
                    cluster_id=node_to_cluster.get(nid),
                    involved_entities=[
                        _entity_summary(node, "hub_provider"),
                        *[_entity_summary(nodes[p], "linked_patient") for p in sorted(linked_patients)[:10]],
                    ],
                    related_claim_ids=claim_ids,
                    supporting_evidence=_collect_provenance_for_nodes(edges, entity_set),
                    observed_value=float(len(neighbor_claims)),
                    threshold_value=float(cfg.provider_claim_threshold),
                    explanation=(
                        f"Provider {node.label} ({node.metadata.get('provider_code')}) is linked to "
                        f"{len(neighbor_claims)} hospitalization claims across {len(linked_patients)} distinct patients. "
                        "High concentration warrants billing review but does not prove fraud."
                    ),
                )
            )

    # Pattern 2: Repeated Patient-Provider Billing Relationships
    pair_claims: dict[tuple[str, str], list[int]] = {}
    for nid, node in sorted(nodes.items()):
        if node.entity_type != "claim":
            continue
        c_patients = [n for n in graph.neighbors(nid) if nodes[n].entity_type == "patient"]
        c_providers = [n for n in graph.neighbors(nid) if nodes[n].entity_type == "provider"]
        for p_nid in c_patients:
            for prov_nid in c_providers:
                pair_claims.setdefault((p_nid, prov_nid), []).append(node.entity_id)
    for (p_nid, prov_nid), cids in sorted(pair_claims.items()):
        unique_cids = sorted(set(cids))
        if len(unique_cids) >= cfg.repeated_pair_threshold:
            entity_set = {p_nid, prov_nid, *(f"claim:{cid}" for cid in unique_cids)}
            score = min(90.0, 42.0 + (len(unique_cids) - cfg.repeated_pair_threshold) * 12.0)
            findings.append(
                NetworkFindingCandidate(
                    finding_fingerprint=_fingerprint_finding(
                        "repeated_patient_provider_billing", list(entity_set), unique_cids
                    ),
                    pattern_type="repeated_patient_provider_billing",
                    title=f"Repeated Patient-Provider Claims ({nodes[prov_nid].label})",
                    risk_category=classify_network_score(score),
                    network_score=round(score, 2),
                    cluster_id=node_to_cluster.get(prov_nid),
                    involved_entities=[
                        _entity_summary(nodes[p_nid], "patient"),
                        _entity_summary(nodes[prov_nid], "provider"),
                    ],
                    related_claim_ids=unique_cids,
                    supporting_evidence=_collect_provenance_for_nodes(edges, entity_set),
                    observed_value=float(len(unique_cids)),
                    threshold_value=float(cfg.repeated_pair_threshold),
                    explanation=(
                        f"Patient {nodes[p_nid].label} and provider {nodes[prov_nid].label} appear together "
                        f"on {len(unique_cids)} distinct hospitalization claims."
                    ),
                )
            )

    # Pattern 3: Multi-Provider Interconnected Cluster
    for comp in components_summary:
        if (
            comp["provider_count"] >= cfg.multi_provider_threshold
            and comp["claim_count"] >= cfg.multi_claim_threshold
        ):
            comp_nodes = set(comp["node_ids"])
            claim_ids = comp["claim_ids"]
            prov_nodes = [
                nodes[nid] for nid in comp["node_ids"] if nodes[nid].entity_type == "provider"
            ]
            hosp_nodes = [
                nodes[nid] for nid in comp["node_ids"] if nodes[nid].entity_type == "hospital"
            ]
            score = min(
                96.0,
                52.0
                + (comp["provider_count"] - cfg.multi_provider_threshold) * 9.0
                + (comp["claim_count"] - cfg.multi_claim_threshold) * 5.0
                + comp["density"] * 20.0,
            )
            findings.append(
                NetworkFindingCandidate(
                    finding_fingerprint=_fingerprint_finding(
                        "multi_provider_hospital_cluster", comp["node_ids"], claim_ids
                    ),
                    pattern_type="multi_provider_hospital_cluster",
                    title=f"Interconnected Multi-Provider Cluster ({comp['cluster_id']})",
                    risk_category=classify_network_score(score),
                    network_score=round(score, 2),
                    cluster_id=comp["cluster_id"],
                    involved_entities=[
                        *[_entity_summary(p, "cluster_provider") for p in prov_nodes[:8]],
                        *[_entity_summary(h, "shared_hospital") for h in hosp_nodes[:4]],
                    ],
                    related_claim_ids=claim_ids,
                    supporting_evidence=_collect_provenance_for_nodes(edges, comp_nodes),
                    observed_value=float(comp["provider_count"]),
                    threshold_value=float(cfg.multi_provider_threshold),
                    explanation=(
                        f"Cluster {comp['cluster_id']} connects {comp['provider_count']} providers and "
                        f"{comp['patient_count']} patients across {comp['claim_count']} claims "
                        f"(density {comp['density']}). Shared facilities may reflect normal clinical teams "
                        "or coordinated billing requiring review."
                    ),
                )
            )

    # Pattern 4: Dense Relationship Community
    for comm in communities_summary:
        comm_nodes = comm["node_ids"]
        claim_ids = sorted(
            nodes[nid].entity_id for nid in comm_nodes if nodes[nid].entity_type == "claim"
        )
        if (
            comm["node_count"] >= cfg.dense_cluster_min_nodes
            and len(claim_ids) >= 2
            and comm["density"] >= cfg.dense_cluster_min_density
        ):
            entity_set = set(comm_nodes)
            score = min(92.0, 48.0 + comm["density"] * 45.0 + len(claim_ids) * 3.0)
            findings.append(
                NetworkFindingCandidate(
                    finding_fingerprint=_fingerprint_finding(
                        "dense_relationship_cluster", comm_nodes, claim_ids
                    ),
                    pattern_type="dense_relationship_cluster",
                    title=f"Dense Relationship Subgraph ({comm['community_id']})",
                    risk_category=classify_network_score(score),
                    network_score=round(score, 2),
                    cluster_id=node_to_cluster.get(comm_nodes[0]),
                    involved_entities=[
                        _entity_summary(nodes[nid], nodes[nid].entity_type)
                        for nid in comm_nodes[:12]
                        if nodes[nid].entity_type != "claim"
                    ],
                    related_claim_ids=claim_ids,
                    supporting_evidence=_collect_provenance_for_nodes(edges, entity_set),
                    observed_value=float(comm["density"]),
                    threshold_value=float(cfg.dense_cluster_min_density),
                    explanation=(
                        f"Modularity community {comm['community_id']} exhibits graph density "
                        f"{comm['density']} across {comm['node_count']} entities and {len(claim_ids)} claims."
                    ),
                )
            )

    # Pattern 5: Shared Policy or Shared Non-PII Contact Across Multiple Patients
    for nid, node in sorted(nodes.items()):
        if node.entity_type == "policy":
            adj_claims = [nodes[n] for n in graph.neighbors(nid) if nodes[n].entity_type == "claim"]
            linked_patients: set[str] = set()
            for cn in adj_claims:
                for p in graph.neighbors(cn.node_id):
                    if nodes[p].entity_type == "patient":
                        linked_patients.add(p)
            if len(linked_patients) >= 2:
                claim_ids = sorted(c.entity_id for c in adj_claims)
                entity_set = {nid, *linked_patients, *(c.node_id for c in adj_claims)}
                score = min(90.0, 58.0 + len(linked_patients) * 10.0)
                findings.append(
                    NetworkFindingCandidate(
                        finding_fingerprint=_fingerprint_finding(
                            "shared_policy_or_contact_cluster", list(entity_set), claim_ids
                        ),
                        pattern_type="shared_policy_or_contact_cluster",
                        title=f"Multiple Patients Linked to Policy {node.label}",
                        risk_category=classify_network_score(score),
                        network_score=round(score, 2),
                        cluster_id=node_to_cluster.get(nid),
                        involved_entities=[
                            _entity_summary(node, "shared_policy"),
                            *[_entity_summary(nodes[p], "patient") for p in sorted(linked_patients)],
                        ],
                        related_claim_ids=claim_ids,
                        supporting_evidence=_collect_provenance_for_nodes(edges, entity_set),
                        observed_value=float(len(linked_patients)),
                        threshold_value=2.0,
                        explanation=(
                            f"Insurance policy {node.label} is referenced by {len(linked_patients)} distinct "
                            f"patient records across {len(claim_ids)} claims."
                        ),
                    )
                )

    for edge in edges:
        if edge.relationship_type == "SHARED_CONTACT_LINK":
            u_node = nodes[edge.source]
            v_node = nodes[edge.target]
            u_claims = [nodes[n].entity_id for n in graph.neighbors(edge.source) if nodes[n].entity_type == "claim"]
            v_claims = [nodes[n].entity_id for n in graph.neighbors(edge.target) if nodes[n].entity_type == "claim"]
            claim_ids = sorted(set(u_claims + v_claims))
            entity_set = {edge.source, edge.target}
            score = 68.0
            findings.append(
                NetworkFindingCandidate(
                    finding_fingerprint=_fingerprint_finding(
                        "shared_policy_or_contact_cluster", list(entity_set), claim_ids
                    ),
                    pattern_type="shared_policy_or_contact_cluster",
                    title=f"Shared Contact Hash Between {u_node.label} and {v_node.label}",
                    risk_category=classify_network_score(score),
                    network_score=round(score, 2),
                    cluster_id=node_to_cluster.get(edge.source),
                    involved_entities=[
                        _entity_summary(u_node, "patient"),
                        _entity_summary(v_node, "patient"),
                    ],
                    related_claim_ids=claim_ids,
                    supporting_evidence=[
                        {
                            "relationship_type": edge.relationship_type,
                            "source": edge.source,
                            "target": edge.target,
                            "provenance_table": edge.provenance_table,
                            "provenance_id": edge.provenance_id,
                            "claim_id": None,
                        }
                    ],
                    observed_value=2.0,
                    threshold_value=2.0,
                    explanation=(
                        f"Synthetic patients {u_node.label} and {v_node.label} share an identical "
                        "non-PII contact hash across hospitalization claims."
                    ),
                )
            )

    # Pattern 6: High-Betweenness Bridge Entity
    for nid, betw in sorted(betweenness_cent.items(), key=lambda item: (-item[1], item[0])):
        node = nodes[nid]
        if node.entity_type not in ("provider", "hospital"):
            continue
        if betw >= cfg.betweenness_threshold and graph.degree(nid) >= 3:
            neighbor_claims = [
                nodes[n].entity_id for n in graph.neighbors(nid) if nodes[n].entity_type == "claim"
            ]
            if len(neighbor_claims) < 2:
                continue
            score = min(88.0, 45.0 + betw * 100.0)
            entity_set = {nid, *graph.neighbors(nid)}
            findings.append(
                NetworkFindingCandidate(
                    finding_fingerprint=_fingerprint_finding(
                        "high_betweenness_bridge", [nid], neighbor_claims
                    ),
                    pattern_type="high_betweenness_bridge",
                    title=f"High-Betweenness Bridge: {node.label}",
                    risk_category=classify_network_score(score),
                    network_score=round(score, 2),
                    cluster_id=node_to_cluster.get(nid),
                    involved_entities=[_entity_summary(node, "bridge_entity")],
                    related_claim_ids=sorted(set(neighbor_claims)),
                    supporting_evidence=_collect_provenance_for_nodes(edges, entity_set),
                    observed_value=float(betw),
                    threshold_value=float(cfg.betweenness_threshold),
                    explanation=(
                        f"{node.entity_type.title()} {node.label} has betweenness centrality {betw} "
                        f"(>= {cfg.betweenness_threshold}), bridging multiple claim pathways."
                    ),
                )
            )

    findings.sort(key=lambda f: (-f.network_score, f.pattern_type, f.finding_fingerprint))

    return {
        "node_count": node_count,
        "edge_count": edge_count,
        "component_count": len(components_summary),
        "density": round(float(nx.density(graph)), 4),
        "degree_centrality": degree_cent,
        "betweenness_centrality": betweenness_cent,
        "components": components_summary,
        "communities": communities_summary,
        "findings": findings,
        "algorithm_notes": algorithm_notes,
        "limitations_note": GRAPH_LIMITATIONS_NOTE,
    }
