"""Service layer for NetworkX graph analysis, persistence, and RBAC-scoped queries."""

from __future__ import annotations

from decimal import Decimal
import json
from typing import Any
import uuid

from sqlalchemy.orm import selectinload

from app.engines.graph import (
    GRAPH_LIMITATIONS_NOTE,
    NODE_TYPES,
    GraphThresholds,
    analyze_claim_graph,
    build_claim_graph,
    make_node_id,
)
from app.extensions import db
from app.models import (
    ClaimProviderLink,
    GraphAnalysisRun,
    GraphNetworkFinding,
    GraphRelationshipRef,
    HospitalizationClaim,
    Investigation,
    User,
)
from app.services.audit_service import record_audit_event
from app.services.notification_service import notify_graph_high_risk_findings


class GraphServiceError(Exception):
    """Domain error for graph analysis operations."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _parse_json_list(raw: str | None) -> list[Any]:
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, list) else []
    except json.JSONDecodeError:
        return []


def _parse_json_dict(raw: str | None) -> dict[str, Any]:
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except json.JSONDecodeError:
        return {}


def _assigned_claim_ids_for_user(user: User) -> set[int]:
    if user.role == "admin":
        return {
            cid
            for (cid,) in db.session.query(HospitalizationClaim.id).all()
        }
    return {
        cid
        for (cid,) in db.session.query(Investigation.claim_id)
        .filter(Investigation.assigned_investigator_id == user.id)
        .all()
    }


def _load_claims_for_graph(claim_ids: set[int] | None = None) -> list[HospitalizationClaim]:
    query = HospitalizationClaim.query.options(
        selectinload(HospitalizationClaim.patient),
        selectinload(HospitalizationClaim.hospital),
        selectinload(HospitalizationClaim.policy),
        selectinload(HospitalizationClaim.provider_links).selectinload(
            ClaimProviderLink.provider
        ),
    ).order_by(HospitalizationClaim.id.asc())
    if claim_ids is not None:
        if not claim_ids:
            return []
        query = query.filter(HospitalizationClaim.id.in_(claim_ids))
    return query.all()


def _serialize_finding(finding: GraphNetworkFinding) -> dict[str, Any]:
    return {
        "id": finding.id,
        "finding_uid": finding.finding_uid,
        "analysis_run_id": finding.analysis_run_id,
        "pattern_type": finding.pattern_type,
        "title": finding.title,
        "risk_category": finding.risk_category,
        "network_score": float(finding.network_score),
        "cluster_id": finding.cluster_id,
        "involved_entities": _parse_json_list(finding.involved_entities_json),
        "related_claim_ids": _parse_json_list(finding.related_claim_ids_json),
        "supporting_evidence": _parse_json_list(finding.supporting_evidence_json),
        "observed_value": float(finding.observed_value),
        "threshold_value": float(finding.threshold_value),
        "explanation": finding.explanation,
        "finding_fingerprint": finding.finding_fingerprint,
        "created_at": finding.created_at.isoformat() if finding.created_at else None,
        "limitations_note": GRAPH_LIMITATIONS_NOTE,
    }


def _serialize_run(run: GraphAnalysisRun) -> dict[str, Any]:
    return {
        "id": run.id,
        "run_key": run.run_key,
        "triggered_by_user_id": run.triggered_by_user_id,
        "status": run.status,
        "scope": run.scope,
        "node_count": run.node_count,
        "edge_count": run.edge_count,
        "component_count": run.component_count,
        "finding_count": run.finding_count,
        "graph_fingerprint": run.graph_fingerprint,
        "thresholds": _parse_json_dict(run.thresholds_json),
        "summary": _parse_json_dict(run.summary_json),
        "created_at": run.created_at.isoformat() if run.created_at else None,
    }


def _build_cytoscape_elements(
    node_ids: set[str],
    nodes: dict[str, Any],
    edges: list[Any],
    analysis: dict[str, Any],
    findings: list[GraphNetworkFinding],
) -> dict[str, list[dict[str, Any]]]:
    risk_order = {"Low": 1, "Medium": 2, "High": 3, "Critical": 4}
    node_risk: dict[str, str] = {}
    for finding in findings:
        entities = _parse_json_list(finding.involved_entities_json)
        for ent in entities:
            nid = ent.get("node_id")
            if nid:
                prev = node_risk.get(nid, "Low")
                if risk_order.get(finding.risk_category, 0) > risk_order.get(prev, 0):
                    node_risk[nid] = finding.risk_category
        for cid in _parse_json_list(finding.related_claim_ids_json):
            cnid = make_node_id("claim", int(cid))
            prev = node_risk.get(cnid, "Low")
            if risk_order.get(finding.risk_category, 0) > risk_order.get(prev, 0):
                node_risk[cnid] = finding.risk_category

    cy_nodes: list[dict[str, Any]] = []
    for nid in sorted(node_ids):
        node = nodes.get(nid)
        if node is None:
            continue
        cy_nodes.append(
            {
                "data": {
                    "id": node.node_id,
                    "entity_type": node.entity_type,
                    "entity_id": node.entity_id,
                    "label": node.label,
                    "risk_category": node_risk.get(node.node_id, "Low"),
                    "degree_centrality": analysis["degree_centrality"].get(node.node_id, 0.0),
                    "betweenness_centrality": analysis["betweenness_centrality"].get(
                        node.node_id, 0.0
                    ),
                    "metadata": node.metadata,
                }
            }
        )

    cy_edges: list[dict[str, Any]] = []
    for edge in edges:
        if edge.source in node_ids and edge.target in node_ids:
            cy_edges.append(
                {
                    "data": {
                        "id": edge.edge_id,
                        "source": edge.source,
                        "target": edge.target,
                        "relationship_type": edge.relationship_type,
                        "provenance_table": edge.provenance_table,
                        "provenance_id": edge.provenance_id,
                        "claim_id": edge.claim_id,
                    }
                }
            )

    return {"nodes": cy_nodes, "edges": cy_edges}


def run_graph_analysis(
    actor: User,
    *,
    thresholds: GraphThresholds | None = None,
    force: bool = False,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> dict[str, Any]:
    """Execute full NetworkX graph analysis and persist run + findings (Admin only)."""
    cfg = thresholds or GraphThresholds()
    claims = _load_claims_for_graph(None)
    graph, nodes, edges, graph_fingerprint = build_claim_graph(claims)
    thresholds_json = json.dumps(cfg.to_dict(), sort_keys=True)

    if not force:
        latest = GraphAnalysisRun.query.order_by(GraphAnalysisRun.id.desc()).first()
        if (
            latest is not None
            and latest.graph_fingerprint == graph_fingerprint
            and (latest.thresholds_json or "") == thresholds_json
        ):
            record_audit_event(
                action="graph.analysis_run",
                actor_id=actor.id,
                actor_role=actor.role,
                resource_type="graph_analysis_run",
                resource_id=str(latest.id),
                details={"deduplicated": True, "run_key": latest.run_key},
            )
            return {
                "deduplicated": True,
                "run": _serialize_run(latest),
                "findings": [_serialize_finding(f) for f in latest.findings],
                "limitations_note": GRAPH_LIMITATIONS_NOTE,
            }

    analysis = analyze_claim_graph(graph, nodes, edges, thresholds=cfg)
    run_key = f"GPH-{uuid.uuid4().hex[:12].upper()}"

    run = GraphAnalysisRun(
        run_key=run_key,
        triggered_by_user_id=actor.id,
        status="completed",
        scope="full",
        node_count=analysis["node_count"],
        edge_count=analysis["edge_count"],
        component_count=analysis["component_count"],
        finding_count=len(analysis["findings"]),
        graph_fingerprint=graph_fingerprint,
        thresholds_json=thresholds_json,
        summary_json=json.dumps(
            {
                "density": analysis["density"],
                "community_count": len(analysis["communities"]),
                "algorithm_notes": analysis["algorithm_notes"],
            }
        ),
    )
    db.session.add(run)
    db.session.flush()

    created_findings: list[GraphNetworkFinding] = []
    for cand in analysis["findings"]:
        finding = GraphNetworkFinding(
            finding_uid=f"GNF-{uuid.uuid4().hex[:10].upper()}",
            analysis_run_id=run.id,
            pattern_type=cand.pattern_type,
            title=cand.title,
            risk_category=cand.risk_category,
            network_score=Decimal(str(cand.network_score)),
            cluster_id=cand.cluster_id,
            involved_entities_json=json.dumps(cand.involved_entities),
            related_claim_ids_json=json.dumps(cand.related_claim_ids),
            supporting_evidence_json=json.dumps(cand.supporting_evidence),
            observed_value=Decimal(str(round(cand.observed_value, 4))),
            threshold_value=Decimal(str(round(cand.threshold_value, 4))),
            explanation=cand.explanation,
            finding_fingerprint=cand.finding_fingerprint,
        )
        db.session.add(finding)
        created_findings.append(finding)

    # Persist claim-scoped GraphRelationshipRef provenance rows (avoiding duplicates)
    for edge in edges:
        if edge.claim_id is None:
            continue
        src_type, src_id = edge.source.split(":", 1)
        tgt_type, tgt_id = edge.target.split(":", 1)
        exists = GraphRelationshipRef.query.filter_by(
            claim_id=edge.claim_id,
            source_entity_type=src_type,
            source_entity_id=src_id,
            target_entity_type=tgt_type,
            target_entity_id=tgt_id,
            relationship_type=edge.relationship_type,
        ).first()
        if exists is None:
            db.session.add(
                GraphRelationshipRef(
                    claim_id=edge.claim_id,
                    analysis_run_id=run.id,
                    source_entity_type=src_type,
                    source_entity_id=src_id,
                    target_entity_type=tgt_type,
                    target_entity_id=tgt_id,
                    relationship_type=edge.relationship_type,
                    provenance_record_id=f"{edge.provenance_table}:{edge.provenance_id}",
                    weight=Decimal(str(edge.weight)),
                    explanation=f"Provenance {edge.provenance_table}#{edge.provenance_id}",
                )
            )

    db.session.commit()

    record_audit_event(
        action="graph.analysis_run",
        actor_id=actor.id,
        actor_role=actor.role,
        resource_type="graph_analysis_run",
        resource_id=str(run.id),
        details={
            "deduplicated": False,
            "run_key": run.run_key,
            "node_count": run.node_count,
            "edge_count": run.edge_count,
            "finding_count": run.finding_count,
        },
    )

    high_critical_count = sum(
        1 for f in created_findings if f.risk_category in ("High", "Critical")
    )
    if high_critical_count > 0:
        notify_graph_high_risk_findings(
            run_key=run.run_key,
            high_critical_count=high_critical_count,
        )

    return {
        "deduplicated": False,
        "run": _serialize_run(run),
        "findings": [_serialize_finding(f) for f in created_findings],
        "limitations_note": GRAPH_LIMITATIONS_NOTE,
    }


def _authorized_findings_for_latest_run(user: User) -> tuple[GraphAnalysisRun | None, list[GraphNetworkFinding]]:
    latest = GraphAnalysisRun.query.order_by(GraphAnalysisRun.id.desc()).first()
    if latest is None:
        return None, []
    findings = list(latest.findings)
    if user.role == "admin":
        return latest, findings

    allowed_claims = _assigned_claim_ids_for_user(user)
    if not allowed_claims:
        return latest, []
    filtered: list[GraphNetworkFinding] = []
    for f in findings:
        claim_ids = set(int(c) for c in _parse_json_list(f.related_claim_ids_json))
        if claim_ids & allowed_claims:
            filtered.append(f)
    return latest, filtered


def get_graph_overview(user: User) -> dict[str, Any]:
    """Return RBAC-scoped graph overview metrics and latest analysis metadata."""
    allowed_claim_ids = None if user.role == "admin" else _assigned_claim_ids_for_user(user)
    claims = _load_claims_for_graph(allowed_claim_ids)
    graph, nodes, edges, _ = build_claim_graph(claims)
    analysis = analyze_claim_graph(graph, nodes, edges)

    latest_run, authorized_findings = _authorized_findings_for_latest_run(user)
    risk_counts = {"Low": 0, "Medium": 0, "High": 0, "Critical": 0}
    for f in authorized_findings:
        if f.risk_category in risk_counts:
            risk_counts[f.risk_category] += 1

    entity_counts = {etype: 0 for etype in NODE_TYPES}
    for node in nodes.values():
        if node.entity_type in entity_counts:
            entity_counts[node.entity_type] += 1

    return {
        "scope": "full" if user.role == "admin" else "assigned",
        "node_count": analysis["node_count"],
        "edge_count": analysis["edge_count"],
        "component_count": analysis["component_count"],
        "density": analysis["density"],
        "entity_counts": entity_counts,
        "finding_count": len(authorized_findings),
        "risk_distribution": risk_counts,
        "latest_run": _serialize_run(latest_run) if latest_run else None,
        "algorithm_notes": analysis["algorithm_notes"],
        "limitations_note": GRAPH_LIMITATIONS_NOTE,
    }


def list_networks(
    user: User,
    *,
    page: int = 1,
    per_page: int = 20,
    min_risk: str | None = None,
) -> dict[str, Any]:
    """List connected network clusters visible to the current user."""
    allowed_claim_ids = None if user.role == "admin" else _assigned_claim_ids_for_user(user)
    claims = _load_claims_for_graph(allowed_claim_ids)
    graph, nodes, edges, _ = build_claim_graph(claims)
    analysis = analyze_claim_graph(graph, nodes, edges)
    _, authorized_findings = _authorized_findings_for_latest_run(user)

    risk_order = {"Low": 1, "Medium": 2, "High": 3, "Critical": 4}
    findings_by_claim: dict[int, list[GraphNetworkFinding]] = {}
    for f in authorized_findings:
        for cid in _parse_json_list(f.related_claim_ids_json):
            findings_by_claim.setdefault(int(cid), []).append(f)

    networks: list[dict[str, Any]] = []
    for comp in analysis["components"]:
        comp_claims = set(comp["claim_ids"])
        comp_findings: list[GraphNetworkFinding] = []
        seen_fids: set[int] = set()
        for cid in comp_claims:
            for f in findings_by_claim.get(cid, []):
                if f.id not in seen_fids:
                    seen_fids.add(f.id)
                    comp_findings.append(f)

        highest_risk = "Low"
        for f in comp_findings:
            if risk_order.get(f.risk_category, 0) > risk_order.get(highest_risk, 0):
                highest_risk = f.risk_category

        if min_risk and risk_order.get(highest_risk, 0) < risk_order.get(min_risk, 0):
            continue

        networks.append(
            {
                "cluster_id": comp["cluster_id"],
                "node_count": comp["node_count"],
                "edge_count": comp["edge_count"],
                "density": comp["density"],
                "claim_count": comp["claim_count"],
                "provider_count": comp["provider_count"],
                "patient_count": comp["patient_count"],
                "highest_risk": highest_risk,
                "finding_count": len(comp_findings),
                "claim_ids": comp["claim_ids"],
            }
        )

    total = len(networks)
    start = max(0, (page - 1) * per_page)
    end = start + per_page
    return {
        "items": networks[start:end],
        "pagination": {
            "page": page,
            "per_page": per_page,
            "total": total,
            "pages": (total + per_page - 1) // per_page if per_page > 0 else 1,
        },
        "limitations_note": GRAPH_LIMITATIONS_NOTE,
    }


def get_network_detail(user: User, cluster_id: str) -> dict[str, Any]:
    """Return Cytoscape elements and findings for a specific connected cluster."""
    allowed_claim_ids = None if user.role == "admin" else _assigned_claim_ids_for_user(user)
    claims = _load_claims_for_graph(allowed_claim_ids)
    graph, nodes, edges, _ = build_claim_graph(claims)
    analysis = analyze_claim_graph(graph, nodes, edges)

    target_comp = next(
        (c for c in analysis["components"] if c["cluster_id"] == cluster_id),
        None,
    )
    if target_comp is None:
        raise GraphServiceError("Network cluster not found or not authorized.", 404)

    _, authorized_findings = _authorized_findings_for_latest_run(user)
    comp_claim_set = set(target_comp["claim_ids"])
    relevant_findings = [
        f
        for f in authorized_findings
        if set(int(c) for c in _parse_json_list(f.related_claim_ids_json)) & comp_claim_set
    ]

    elements = _build_cytoscape_elements(
        set(target_comp["node_ids"]),
        nodes,
        edges,
        analysis,
        relevant_findings,
    )
    return {
        "cluster": target_comp,
        "elements": elements,
        "findings": [_serialize_finding(f) for f in relevant_findings],
        "limitations_note": GRAPH_LIMITATIONS_NOTE,
    }


def get_entity_neighborhood(user: User, entity_type: str, entity_id: int) -> dict[str, Any]:
    """Return 2-hop Cytoscape neighborhood for a specific entity, scoped by RBAC."""
    if entity_type not in NODE_TYPES:
        raise GraphServiceError(f"Unsupported entity type '{entity_type}'.", 400)

    allowed_claim_ids = None if user.role == "admin" else _assigned_claim_ids_for_user(user)
    claims = _load_claims_for_graph(allowed_claim_ids)
    graph, nodes, edges, _ = build_claim_graph(claims)
    analysis = analyze_claim_graph(graph, nodes, edges)

    target_nid = make_node_id(entity_type, entity_id)
    if target_nid not in nodes:
        raise GraphServiceError("Entity not found in authorized graph.", 404)

    neighborhood_ids = {target_nid}
    for nbr in graph.neighbors(target_nid):
        neighborhood_ids.add(nbr)
        for nbr2 in graph.neighbors(nbr):
            neighborhood_ids.add(nbr2)

    neighborhood_claims = {
        nodes[nid].entity_id
        for nid in neighborhood_ids
        if nodes[nid].entity_type == "claim"
    }
    _, authorized_findings = _authorized_findings_for_latest_run(user)
    relevant_findings = [
        f
        for f in authorized_findings
        if set(int(c) for c in _parse_json_list(f.related_claim_ids_json)) & neighborhood_claims
    ]

    elements = _build_cytoscape_elements(
        neighborhood_ids,
        nodes,
        edges,
        analysis,
        relevant_findings,
    )
    target_node = nodes[target_nid]
    return {
        "entity": {
            "node_id": target_node.node_id,
            "entity_type": target_node.entity_type,
            "entity_id": target_node.entity_id,
            "label": target_node.label,
            "degree_centrality": analysis["degree_centrality"].get(target_nid, 0.0),
            "betweenness_centrality": analysis["betweenness_centrality"].get(target_nid, 0.0),
            "metadata": target_node.metadata,
        },
        "elements": elements,
        "findings": [_serialize_finding(f) for f in relevant_findings],
        "limitations_note": GRAPH_LIMITATIONS_NOTE,
    }


def list_findings(
    user: User,
    *,
    page: int = 1,
    per_page: int = 20,
    risk_category: str | None = None,
    pattern_type: str | None = None,
) -> dict[str, Any]:
    """List paginated graph findings authorized for the current user."""
    latest_run, findings = _authorized_findings_for_latest_run(user)
    filtered = findings
    if risk_category:
        filtered = [f for f in filtered if f.risk_category == risk_category]
    if pattern_type:
        filtered = [f for f in filtered if f.pattern_type == pattern_type]

    total = len(filtered)
    start = max(0, (page - 1) * per_page)
    end = start + per_page
    return {
        "run": _serialize_run(latest_run) if latest_run else None,
        "items": [_serialize_finding(f) for f in filtered[start:end]],
        "pagination": {
            "page": page,
            "per_page": per_page,
            "total": total,
            "pages": (total + per_page - 1) // per_page if per_page > 0 else 1,
        },
        "limitations_note": GRAPH_LIMITATIONS_NOTE,
    }


def get_finding_detail(
    user: User,
    finding_identifier: str,
    *,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> dict[str, Any]:
    """Retrieve a single graph finding by numeric ID or finding_uid with RBAC check."""
    finding: GraphNetworkFinding | None = None
    if finding_identifier.isdigit():
        finding = db.session.get(GraphNetworkFinding, int(finding_identifier))
    else:
        finding = GraphNetworkFinding.query.filter_by(
            finding_uid=finding_identifier
        ).first()

    if finding is None:
        raise GraphServiceError("Graph network finding not found.", 404)

    if user.role != "admin":
        allowed_claims = _assigned_claim_ids_for_user(user)
        finding_claims = set(int(c) for c in _parse_json_list(finding.related_claim_ids_json))
        if not (finding_claims & allowed_claims):
            raise GraphServiceError(
                "You are not authorized to access this network finding.", 403
            )

    record_audit_event(
        action="graph.finding_viewed",
        actor_id=user.id,
        actor_role=user.role,
        resource_type="graph_network_finding",
        resource_id=str(finding.id),
        details={"finding_uid": finding.finding_uid, "pattern_type": finding.pattern_type},
    )

    return _serialize_finding(finding)
