"""NetworkX graph construction with full database provenance."""

from __future__ import annotations

import hashlib
import json
from typing import Iterable

import networkx as nx

from app.engines.graph.schema import GraphEdge, GraphNode
from app.models import HospitalizationClaim


def make_node_id(entity_type: str, entity_id: int) -> str:
    return f"{entity_type}:{entity_id}"


def build_claim_graph(
    claims: Iterable[HospitalizationClaim],
    *,
    include_shared_contact: bool = True,
) -> tuple[nx.Graph, dict[str, GraphNode], list[GraphEdge], str]:
    """
    Build a deterministic undirected NetworkX graph from hospitalization claims
    and their linked patients, providers, hospitals, and insurance policies.

    Returns (graph, nodes_by_id, edges_list, graph_fingerprint).
    """
    graph = nx.Graph()
    nodes: dict[str, GraphNode] = {}
    edges: list[GraphEdge] = []
    seen_edge_keys: set[tuple[str, str, str, str]] = set()
    contact_groups: dict[str, list[int]] = {}

    def add_node(node: GraphNode) -> None:
        if node.node_id not in nodes:
            nodes[node.node_id] = node
            graph.add_node(
                node.node_id,
                entity_type=node.entity_type,
                entity_id=node.entity_id,
                label=node.label,
                **node.metadata,
            )

    def add_edge(edge: GraphEdge) -> None:
        u, v = sorted((edge.source, edge.target))
        dedup_key = (u, v, edge.relationship_type, edge.provenance_id)
        if dedup_key in seen_edge_keys:
            return
        seen_edge_keys.add(dedup_key)
        edges.append(edge)
        if graph.has_edge(edge.source, edge.target):
            existing = graph[edge.source][edge.target]
            existing["weight"] = float(existing["weight"]) + float(edge.weight)
            existing["relationship_types"].add(edge.relationship_type)
            existing["provenance"].append(
                {
                    "relationship_type": edge.relationship_type,
                    "provenance_table": edge.provenance_table,
                    "provenance_id": edge.provenance_id,
                    "claim_id": edge.claim_id,
                }
            )
        else:
            graph.add_edge(
                edge.source,
                edge.target,
                weight=float(edge.weight),
                relationship_types={edge.relationship_type},
                provenance=[
                    {
                        "relationship_type": edge.relationship_type,
                        "provenance_table": edge.provenance_table,
                        "provenance_id": edge.provenance_id,
                        "claim_id": edge.claim_id,
                    }
                ],
            )

    sorted_claims = sorted(claims, key=lambda c: c.id)
    for claim in sorted_claims:
        claim_nid = make_node_id("claim", claim.id)
        add_node(
            GraphNode(
                node_id=claim_nid,
                entity_type="claim",
                entity_id=claim.id,
                label=claim.claim_number,
                metadata={
                    "claim_number": claim.claim_number,
                    "status": claim.status,
                    "total_billed_amount": float(claim.total_billed_amount),
                    "length_of_stay_days": int(claim.length_of_stay_days),
                    "is_synthetic": bool(claim.is_synthetic),
                },
            )
        )

        # Patient node (strictly non-PII attributes)
        if claim.patient is not None:
            p = claim.patient
            patient_nid = make_node_id("patient", p.id)
            add_node(
                GraphNode(
                    node_id=patient_nid,
                    entity_type="patient",
                    entity_id=p.id,
                    label=p.external_patient_ref,
                    metadata={
                        "external_patient_ref": p.external_patient_ref,
                        "age_band": p.age_band,
                        "region": p.region,
                    },
                )
            )
            add_edge(
                GraphEdge(
                    edge_id=f"pat-claim-{p.id}-{claim.id}",
                    source=patient_nid,
                    target=claim_nid,
                    relationship_type="PATIENT_SUBMITTED_CLAIM",
                    provenance_table="claims",
                    provenance_id=str(claim.id),
                    claim_id=claim.id,
                )
            )
            if include_shared_contact and p.shared_contact_hash:
                contact_groups.setdefault(p.shared_contact_hash, [])
                if p.id not in contact_groups[p.shared_contact_hash]:
                    contact_groups[p.shared_contact_hash].append(p.id)

        # Hospital node
        if claim.hospital is not None:
            h = claim.hospital
            hosp_nid = make_node_id("hospital", h.id)
            add_node(
                GraphNode(
                    node_id=hosp_nid,
                    entity_type="hospital",
                    entity_id=h.id,
                    label=h.name,
                    metadata={
                        "hospital_code": h.hospital_code,
                        "facility_type": h.facility_type,
                        "city": h.city,
                        "region": h.region,
                    },
                )
            )
            add_edge(
                GraphEdge(
                    edge_id=f"claim-hosp-{claim.id}-{h.id}",
                    source=claim_nid,
                    target=hosp_nid,
                    relationship_type="CLAIM_AT_HOSPITAL",
                    provenance_table="claims",
                    provenance_id=str(claim.id),
                    claim_id=claim.id,
                )
            )

        # Policy node
        if claim.policy is not None:
            pol = claim.policy
            pol_nid = make_node_id("policy", pol.id)
            add_node(
                GraphNode(
                    node_id=pol_nid,
                    entity_type="policy",
                    entity_id=pol.id,
                    label=pol.policy_number,
                    metadata={
                        "policy_number": pol.policy_number,
                        "plan_type": pol.plan_type,
                        "status": pol.status,
                    },
                )
            )
            add_edge(
                GraphEdge(
                    edge_id=f"claim-pol-{claim.id}-{pol.id}",
                    source=claim_nid,
                    target=pol_nid,
                    relationship_type="CLAIM_UNDER_POLICY",
                    provenance_table="claims",
                    provenance_id=str(claim.id),
                    claim_id=claim.id,
                )
            )
            if pol.patient_id is not None:
                holder_nid = make_node_id("patient", pol.patient_id)
                if holder_nid in nodes:
                    add_edge(
                        GraphEdge(
                            edge_id=f"pat-pol-{pol.patient_id}-{pol.id}",
                            source=holder_nid,
                            target=pol_nid,
                            relationship_type="PATIENT_HOLDS_POLICY",
                            provenance_table="insurance_policies",
                            provenance_id=str(pol.id),
                            claim_id=claim.id,
                        )
                    )

        # Provider links
        sorted_links = sorted(claim.provider_links or [], key=lambda l: l.id)
        for link in sorted_links:
            prov = link.provider
            if prov is None:
                continue
            prov_nid = make_node_id("provider", prov.id)
            add_node(
                GraphNode(
                    node_id=prov_nid,
                    entity_type="provider",
                    entity_id=prov.id,
                    label=prov.full_name,
                    metadata={
                        "provider_code": prov.provider_code,
                        "specialty": prov.specialty,
                        "risk_tier": prov.risk_tier,
                    },
                )
            )
            add_edge(
                GraphEdge(
                    edge_id=f"claim-prov-{claim.id}-{prov.id}-{link.id}",
                    source=claim_nid,
                    target=prov_nid,
                    relationship_type="CLAIM_BILLED_PROVIDER",
                    provenance_table="claim_provider_links",
                    provenance_id=str(link.id),
                    claim_id=claim.id,
                    metadata={"provider_role": link.provider_role},
                )
            )
            if prov.hospital is not None:
                aff_hosp_nid = make_node_id("hospital", prov.hospital.id)
                add_node(
                    GraphNode(
                        node_id=aff_hosp_nid,
                        entity_type="hospital",
                        entity_id=prov.hospital.id,
                        label=prov.hospital.name,
                        metadata={
                            "hospital_code": prov.hospital.hospital_code,
                            "facility_type": prov.hospital.facility_type,
                            "city": prov.hospital.city,
                            "region": prov.hospital.region,
                        },
                    )
                )
                add_edge(
                    GraphEdge(
                        edge_id=f"prov-hosp-{prov.id}-{prov.hospital.id}",
                        source=prov_nid,
                        target=aff_hosp_nid,
                        relationship_type="PROVIDER_AFFILIATED_HOSPITAL",
                        provenance_table="healthcare_providers",
                        provenance_id=str(prov.id),
                    )
                )

    # Shared non-PII contact hash links between patients
    if include_shared_contact:
        for contact_hash, pids in sorted(contact_groups.items()):
            if len(pids) < 2:
                continue
            pids_sorted = sorted(pids)
            for idx in range(len(pids_sorted)):
                for jdx in range(idx + 1, len(pids_sorted)):
                    u_nid = make_node_id("patient", pids_sorted[idx])
                    v_nid = make_node_id("patient", pids_sorted[jdx])
                    add_edge(
                        GraphEdge(
                            edge_id=f"shared-contact-{pids_sorted[idx]}-{pids_sorted[jdx]}",
                            source=u_nid,
                            target=v_nid,
                            relationship_type="SHARED_CONTACT_LINK",
                            provenance_table="patients",
                            provenance_id=contact_hash[:16],
                        )
                    )

    canonical_edges = sorted(
        (e.source, e.target, e.relationship_type, e.provenance_table, e.provenance_id)
        for e in edges
    )
    canonical_nodes = sorted(nodes.keys())
    fingerprint = hashlib.sha256(
        json.dumps({"nodes": canonical_nodes, "edges": canonical_edges}).encode("utf-8")
    ).hexdigest()

    return graph, nodes, edges, fingerprint
