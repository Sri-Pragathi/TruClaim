"""Tests for TruClaim Phase 12 Graph-Based Fraud Network Analysis."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal

from flask import Flask
from flask.testing import FlaskClient
import networkx as nx

from app.engines.graph import (
    GraphThresholds,
    analyze_claim_graph,
    build_claim_graph,
)
from app.extensions import db
from app.models import (
    AuditLog,
    ClaimProviderLink,
    GraphAnalysisRun,
    GraphNetworkFinding,
    GraphRelationshipRef,
    HealthcareProvider,
    Hospital,
    HospitalizationClaim,
    InsurancePolicy,
    Investigation,
    Patient,
    User,
)
from app.auth.security import create_access_token, hash_password


def _make_user(app: Flask, *, email: str, role: str) -> tuple[int, str]:
    with app.app_context():
        user = User(
            full_name=f"{role.title()} User",
            email=email,
            password_hash=hash_password("StrongPass123!"),
            role=role,
            is_active=True,
        )
        db.session.add(user)
        db.session.commit()
        token, _ = create_access_token(user)
        return user.id, token


def _seed_normal_and_coordinated_clusters() -> dict[str, int]:
    """Create one normal isolated claim and one synthetic coordinated cluster."""
    now = datetime.now(timezone.utc)

    h1 = Hospital(
        hospital_code="HOSP-G1",
        name="Metro General Hospital",
        facility_type="General",
        city="Boston",
        region="Northeast",
    )
    h2 = Hospital(
        hospital_code="HOSP-G2",
        name="Harbor Community Hospital",
        facility_type="Community",
        city="Austin",
        region="South",
    )
    db.session.add_all([h1, h2])
    db.session.flush()

    prov_a = HealthcareProvider(
        provider_code="PRV-GA",
        full_name="Dr. Network Hub",
        specialty="Orthopedics",
        hospital_id=h1.id,
        risk_tier="Medium",
    )
    prov_b = HealthcareProvider(
        provider_code="PRV-GB",
        full_name="Dr. Cluster Partner",
        specialty="Anesthesiology",
        hospital_id=h1.id,
        risk_tier="Low",
    )
    prov_c = HealthcareProvider(
        provider_code="PRV-GC",
        full_name="Dr. Cluster Billing",
        specialty="Radiology",
        hospital_id=h1.id,
        risk_tier="Low",
    )
    prov_norm = HealthcareProvider(
        provider_code="PRV-NORM",
        full_name="Dr. Isolated Care",
        specialty="Internal Medicine",
        hospital_id=h2.id,
        risk_tier="Low",
    )
    db.session.add_all([prov_a, prov_b, prov_c, prov_norm])
    db.session.flush()

    patients = [
        Patient(
            external_patient_ref=f"SYN-PAT-{i}",
            age_band="45-54",
            gender="F" if i % 2 == 0 else "M",
            region="Northeast",
            shared_contact_hash="shared_hash_cluster_1" if i in (1, 2) else None,
        )
        for i in range(1, 5)
    ]
    db.session.add_all(patients)
    db.session.flush()

    pol_shared = InsurancePolicy(
        policy_number="POL-SHARED-1",
        patient_id=patients[0].id,
        insurer_name="TruShield",
        plan_type="PPO",
        coverage_limit=Decimal("500000.00"),
        effective_from=(now - timedelta(days=365)).date(),
        effective_to=(now + timedelta(days=365)).date(),
        status="active",
    )
    pol_norm = InsurancePolicy(
        policy_number="POL-NORM-1",
        patient_id=patients[3].id,
        insurer_name="TruShield",
        plan_type="HMO",
        coverage_limit=Decimal("250000.00"),
        effective_from=(now - timedelta(days=365)).date(),
        effective_to=(now + timedelta(days=365)).date(),
        status="active",
    )
    db.session.add_all([pol_shared, pol_norm])
    db.session.flush()

    # 4 coordinated claims in Cluster 1 (patients 0, 1, 2 sharing prov_a + prov_b + prov_c + h1)
    cluster_claims: list[HospitalizationClaim] = []
    for idx in range(4):
        pat = patients[idx % 3]
        c = HospitalizationClaim(
            claim_number=f"CLM-G-CLUS-{idx + 1}",
            patient_id=pat.id,
            hospital_id=h1.id,
            policy_id=pol_shared.id if idx < 2 else None,
            admission_date=now - timedelta(days=20 - idx),
            discharge_date=now - timedelta(days=17 - idx),
            length_of_stay_days=3,
            admission_type="elective",
            primary_diagnosis_code="M54.5",
            total_billed_amount=Decimal("42000.00"),
            status="under_review",
            is_synthetic=True,
        )
        db.session.add(c)
        db.session.flush()
        db.session.add(
            ClaimProviderLink(claim_id=c.id, provider_id=prov_a.id, provider_role="attending")
        )
        if idx % 2 == 0:
            db.session.add(
                ClaimProviderLink(claim_id=c.id, provider_id=prov_b.id, provider_role="surgeon")
            )
        else:
            db.session.add(
                ClaimProviderLink(claim_id=c.id, provider_id=prov_c.id, provider_role="consulting")
            )
        cluster_claims.append(c)

    # 1 normal isolated claim in Cluster 2
    norm_claim = HospitalizationClaim(
        claim_number="CLM-G-NORM-1",
        patient_id=patients[3].id,
        hospital_id=h2.id,
        policy_id=pol_norm.id,
        admission_date=now - timedelta(days=10),
        discharge_date=now - timedelta(days=8),
        length_of_stay_days=2,
        admission_type="emergency",
        primary_diagnosis_code="J18.9",
        total_billed_amount=Decimal("8500.00"),
        status="submitted",
        is_synthetic=True,
    )
    db.session.add(norm_claim)
    db.session.flush()
    db.session.add(
        ClaimProviderLink(claim_id=norm_claim.id, provider_id=prov_norm.id, provider_role="attending")
    )
    db.session.commit()

    return {
        "cluster_claim_1": cluster_claims[0].id,
        "normal_claim_id": norm_claim.id,
        "provider_hub_id": prov_a.id,
        "patient_norm_id": patients[3].id,
    }


def test_graph_construction_empty_and_large_graph_safeguard() -> None:
    # Empty graph handling
    g_empty, nodes_e, edges_e, _ = build_claim_graph([])
    res_empty = analyze_claim_graph(g_empty, nodes_e, edges_e)
    assert res_empty["node_count"] == 0
    assert res_empty["component_count"] == 0
    assert res_empty["findings"] == []

    # Large-graph safeguard triggers k-sampled betweenness without crashing
    g_large = nx.path_graph(12)
    nodes_dummy = {}
    from app.engines.graph.schema import GraphNode

    relabeled = nx.Graph()
    for i in g_large.nodes():
        nid = f"claim:{i + 1}"
        nodes_dummy[nid] = GraphNode(
            node_id=nid, entity_type="claim", entity_id=i + 1, label=f"CLM-{i+1}"
        )
        relabeled.add_node(nid)
    for u, v in g_large.edges():
        relabeled.add_edge(f"claim:{u + 1}", f"claim:{v + 1}", weight=1.0)

    res_large = analyze_claim_graph(
        relabeled,
        nodes_dummy,
        [],
        thresholds=GraphThresholds(max_exact_betweenness_nodes=5),
    )
    assert any("approximated betweenness" in note for note in res_large["algorithm_notes"])


def test_network_analysis_patterns_provenance_and_no_pii(app: Flask) -> None:
    with app.app_context():
        _seed_normal_and_coordinated_clusters()
        claims = HospitalizationClaim.query.order_by(HospitalizationClaim.id.asc()).all()
        graph, nodes, edges, fingerprint = build_claim_graph(claims)
        assert len(fingerprint) == 64

        # Verify PII-free patient node metadata
        patient_nodes = [n for n in nodes.values() if n.entity_type == "patient"]
        assert len(patient_nodes) == 4
        for pn in patient_nodes:
            assert "email" not in pn.metadata
            assert "ssn" not in pn.metadata
            assert pn.label.startswith("SYN-PAT-")

        # Verify provenance on edges
        assert all(e.provenance_table and e.provenance_id for e in edges)

        result = analyze_claim_graph(graph, nodes, edges)
        assert result["component_count"] == 2
        assert len(result["communities"]) >= 1
        pattern_types = {f.pattern_type for f in result["findings"]}
        assert "shared_provider_concentration" in pattern_types
        assert "multi_provider_hospital_cluster" in pattern_types
        assert "shared_policy_or_contact_cluster" in pattern_types
        assert "investigative lead" in result["limitations_note"].lower()


def test_graph_api_rbac_deduplication_and_audit_logging(
    app: Flask, client: FlaskClient
) -> None:
    admin_id, admin_tok = _make_user(app, email="g-admin@truclaim.org", role="admin")
    inv1_id, inv1_tok = _make_user(app, email="g-inv1@truclaim.org", role="investigator")
    _inv2_id, inv2_tok = _make_user(app, email="g-inv2@truclaim.org", role="investigator")

    with app.app_context():
        ids = _seed_normal_and_coordinated_clusters()
        # Assign ONLY the isolated normal claim to inv1; cluster claims are NOT assigned to inv1 or inv2
        db.session.add(
            Investigation(
                claim_id=ids["normal_claim_id"],
                assigned_investigator_id=inv1_id,
                status="open",
                priority="low",
            )
        )
        db.session.commit()

    # Investigator cannot run global graph analysis
    r_forbid = client.post(
        "/api/v1/graph/analyze",
        headers={"Authorization": f"Bearer {inv1_tok}"},
        json={},
    )
    assert r_forbid.status_code == 403

    # Admin runs analysis -> 201 Created
    r_run1 = client.post(
        "/api/v1/graph/analyze",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={},
    )
    assert r_run1.status_code == 201
    data1 = r_run1.get_json()
    assert data1["deduplicated"] is False
    assert data1["run"]["finding_count"] >= 2
    cluster_finding_id = data1["findings"][0]["id"]

    # Repeat run on unchanged graph -> 200 deduplicated
    r_run2 = client.post(
        "/api/v1/graph/analyze",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={},
    )
    assert r_run2.status_code == 200
    assert r_run2.get_json()["deduplicated"] is True

    # Admin overview & networks
    r_ov_admin = client.get(
        "/api/v1/graph/overview",
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert r_ov_admin.status_code == 200
    assert r_ov_admin.get_json()["component_count"] == 2

    # Investigator 1 only sees assigned claim's component (1 component, 0 cluster findings)
    r_ov_inv1 = client.get(
        "/api/v1/graph/overview",
        headers={"Authorization": f"Bearer {inv1_tok}"},
    )
    assert r_ov_inv1.status_code == 200
    assert r_ov_inv1.get_json()["scope"] == "assigned"
    assert r_ov_inv1.get_json()["component_count"] == 1
    assert r_ov_inv1.get_json()["finding_count"] == 0

    # Investigator 1 blocked from unassigned cluster finding
    r_f_forbid = client.get(
        f"/api/v1/graph/findings/{cluster_finding_id}",
        headers={"Authorization": f"Bearer {inv1_tok}"},
    )
    assert r_f_forbid.status_code == 403

    # Investigator 2 (zero assigned claims) cannot inspect inv1's patient neighborhood
    r_ent_forbid = client.get(
        f"/api/v1/graph/entities/patient/{ids['patient_norm_id']}",
        headers={"Authorization": f"Bearer {inv2_tok}"},
    )
    assert r_ent_forbid.status_code == 404

    # Admin views finding detail -> 200 + audit log recorded
    r_f_admin = client.get(
        f"/api/v1/graph/findings/{cluster_finding_id}",
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert r_f_admin.status_code == 200
    assert r_f_admin.get_json()["id"] == cluster_finding_id

    with app.app_context():
        assert GraphAnalysisRun.query.count() == 1
        assert GraphNetworkFinding.query.count() >= 2
        assert GraphRelationshipRef.query.count() >= 5
        assert AuditLog.query.filter_by(action="graph.analysis_run").count() >= 1
        assert AuditLog.query.filter_by(action="graph.finding_viewed").count() == 1
