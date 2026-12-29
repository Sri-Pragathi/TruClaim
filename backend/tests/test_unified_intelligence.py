"""Backend tests for TruClaim Phase 20 Unified Fraud Intelligence & Explainability."""

from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal

from flask import Flask
from flask.testing import FlaskClient

from app.auth.security import create_access_token, hash_password
from app.extensions import db
from app.models import (
    ClaimItem,
    DetectionSignal,
    Hospital,
    HospitalizationClaim,
    InsurancePolicy,
    Investigation,
    Patient,
    RiskAssessment,
    User,
)
from app.services.ai.copilot_schemas import (
    AIHypothesisItem,
    CopilotCitation,
    CopilotRecommendationItem,
    CopilotStructuredResponse,
    VerifiedFactItem,
)
from app.services.unified_intelligence_service import generate_unified_assessment


def _seed_claim_env(app: Flask) -> dict[str, object]:
    with app.app_context():
        admin = User(
            full_name="Admin User",
            email="admin-u20@truclaim.test",
            password_hash=hash_password("StrongPass123!"),
            role="admin",
            is_active=True,
        )
        inv_a = User(
            full_name="Investigator A",
            email="inv-a-u20@truclaim.test",
            password_hash=hash_password("StrongPass123!"),
            role="investigator",
            is_active=True,
        )
        inv_b = User(
            full_name="Investigator B",
            email="inv-b-u20@truclaim.test",
            password_hash=hash_password("StrongPass123!"),
            role="investigator",
            is_active=True,
        )
        db.session.add_all([admin, inv_a, inv_b])
        db.session.flush()

        patient = Patient(
            external_patient_ref="PAT-U20-001",
            age_band="55-64",
            gender="M",
            region="West",
        )
        hospital = Hospital(
            hospital_code="HOSP-U20",
            name="Summit Medical",
            facility_type="acute_care",
            city="Denver",
            region="West",
        )
        db.session.add_all([patient, hospital])
        db.session.flush()

        policy = InsurancePolicy(
            policy_number="POL-U20-001",
            patient_id=patient.id,
            insurer_name="TruHealth",
            plan_type="Platinum Inpatient",
            coverage_limit=Decimal("300000.00"),
            deductible_amount=Decimal("500.00"),
            effective_from=date(2025, 1, 1),
            effective_to=date(2026, 12, 31),
        )
        db.session.add(policy)
        db.session.flush()

        claim = HospitalizationClaim(
            claim_number="CLM-U20-0001",
            patient_id=patient.id,
            hospital_id=hospital.id,
            policy_id=policy.id,
            admission_date=datetime(2026, 2, 1, tzinfo=timezone.utc),
            discharge_date=datetime(2026, 2, 6, tzinfo=timezone.utc),
            length_of_stay_days=5,
            primary_diagnosis_code="I21.9",
            total_billed_amount=Decimal("82000.00"),
            status="under_review",
        )
        db.session.add(claim)
        db.session.flush()

        # Deliberate line-item mismatch (sum 50000 vs billed 82000) to trigger data_validation
        item = ClaimItem(
            claim_id=claim.id,
            item_code="PROC-99223",
            description="Inpatient critical care",
            category="procedure",
            quantity=1,
            unit_price=Decimal("50000.00"),
            total_price=Decimal("50000.00"),
        )
        inv = Investigation(
            claim_id=claim.id,
            assigned_investigator_id=inv_a.id,
            status="in_progress",
            priority="high",
        )
        db.session.add_all([item, inv])
        db.session.commit()

        admin_token, _ = create_access_token(admin)
        inv_a_token, _ = create_access_token(inv_a)
        inv_b_token, _ = create_access_token(inv_b)

        return {
            "admin_id": admin.id,
            "inv_a_id": inv_a.id,
            "claim_id": claim.id,
            "admin_token": admin_token,
            "inv_a_token": inv_a_token,
            "inv_b_token": inv_b_token,
        }


def test_unified_aggregation_missing_engines_overlap_and_failures(app: Flask) -> None:
    ctx = _seed_claim_env(app)
    with app.app_context():
        admin = db.session.get(User, ctx["admin_id"])
        assert admin is not None

        # Seed rule assessment & ML signal that both point to total_billed_amount (overlap test)
        rule_ra = RiskAssessment(
            claim_id=ctx["claim_id"],
            ml_model_id=None,
            overall_score=Decimal("80.0000"),
            risk_category="Critical",
            explanation_summary="High billed amount",
        )
        db.session.add(rule_ra)
        db.session.flush()
        db.session.add(
            DetectionSignal(
                risk_assessment_id=rule_ra.id,
                engine_type="rule",
                signal_code="BILL-001",
                signal_name="High Billed Amount",
                score=Decimal("80.0000"),
                severity="Critical",
                explanation="Billed amount exceeds threshold.",
                evidence_ref_json='{"field": "total_billed_amount", "value": 82000}',
            )
        )
        ml_ra = RiskAssessment(
            claim_id=ctx["claim_id"],
            ml_model_id=None,
            overall_score=Decimal("76.0000"),
            risk_category="Critical",
            explanation_summary="ML anomaly",
        )
        db.session.add(ml_ra)
        db.session.flush()
        db.session.add(
            DetectionSignal(
                risk_assessment_id=ml_ra.id,
                engine_type="anomaly",
                signal_code="ML-IF-001",
                signal_name="Isolation Forest Anomaly",
                score=Decimal("76.0000"),
                severity="Critical",
                explanation="Statistical outlier on billed amount.",
                evidence_ref_json='{"top_feature": "total_billed_amount"}',
            )
        )
        db.session.commit()

        # Run with simulated graph failure & missing document_ocr
        result = generate_unified_assessment(
            admin,
            ctx["claim_id"],
            simulated_failures={"graph"},
        )
        assert result["assessment_version"] == 1
        assert result["risk_category"] in ("High", "Critical")
        # Missing / failed engines must NOT be treated as 0 risk; confidence < 1.0
        assert result["confidence_score"] < 1.0
        assert len(result["engine_failures"]) == 1
        assert result["engine_failures"][0]["engine"] == "graph"
        assert any("documents" in gap.lower() for gap in result["missing_evidence"])

        # Double-counting prevention: claim:<id>:billed_amount factors should merge/corroborate
        billed_factors = [
            f for f in result["ranked_factors"] if "billed" in f["factor_name"].lower() or "mismatch" in f["factor_name"].lower()
        ]
        assert any(len(f["corroborated_by"]) >= 1 for f in billed_factors)

        # Verify explanation separation
        exp = result["explanation"]
        assert exp["verified_facts"]
        assert exp["ai_generated_hypotheses"]
        assert exp["recommendations"]
        assert "not confirmed fraud" in exp["ai_generated_hypotheses"][0]["uncertainty"].lower()


def test_unified_apis_history_comparison_rbac_and_admin_config(
    app: Flask, client: FlaskClient, monkeypatch
) -> None:
    ctx = _seed_claim_env(app)
    admin_headers = {"Authorization": f"Bearer {ctx['admin_token']}"}
    inv_a_headers = {"Authorization": f"Bearer {ctx['inv_a_token']}"}
    inv_b_headers = {"Authorization": f"Bearer {ctx['inv_b_token']}"}
    cid = ctx["claim_id"]

    # Investigator B (unassigned) blocked from claim intelligence (IDOR protection)
    assert client.get(f"/api/v1/claims/{cid}/intelligence/latest", headers=inv_b_headers).status_code == 403
    assert client.post(f"/api/v1/claims/{cid}/intelligence/assess", headers=inv_b_headers, json={}).status_code == 403

    # Investigator A generates v1
    r1 = client.post(f"/api/v1/claims/{cid}/intelligence/assess", headers=inv_a_headers, json={})
    assert r1.status_code == 201
    assert r1.get_json()["assessment_version"] == 1

    # Mock GeminiProvider for v2 AI explanation test
    from app.services.ai.gemini_provider import GeminiProvider

    monkeypatch.setattr(GeminiProvider, "is_configured", lambda self: True)
    monkeypatch.setattr(
        GeminiProvider,
        "generate_unified_risk_explanation",
        lambda self, grounded_assessment_json: CopilotStructuredResponse(
            summary_headline="Unified claim risk summary",
            verified_facts=[
                VerifiedFactItem(
                    statement="Claim CLM-U20-0001 has a line-item total mismatch.",
                    citations=[
                        CopilotCitation(
                            source_type="claim",
                            source_id=str(cid),
                            label="CLM-U20-0001",
                        )
                    ],
                )
            ],
            hypotheses=[
                AIHypothesisItem(
                    hypothesis="Possible unbundled or mis-keyed billing line.",
                    rationale="Line-item sum differs from total billed.",
                    uncertainty_note="Requires itemized bill verification.",
                )
            ],
            recommendations=[
                CopilotRecommendationItem(
                    action="Reconcile itemized bill against claim header.",
                    addresses_gap="Line-item mismatch",
                )
            ],
            evidence_gaps=["ML and Graph engines have not been executed."],
            insufficient_evidence=False,
            integrity_notice="Advisory only. Investigator retains final decision authority.",
        ),
    )

    r2 = client.post(
        f"/api/v1/claims/{cid}/intelligence/assess",
        headers=inv_a_headers,
        json={"use_ai": True},
    )
    assert r2.status_code == 201
    assert r2.get_json()["assessment_version"] == 2
    assert r2.get_json()["explanation"]["explanation_source"].startswith("gemini:")

    # History & comparison
    hist = client.get(f"/api/v1/claims/{cid}/intelligence/history", headers=inv_a_headers)
    assert hist.status_code == 200
    assert len(hist.get_json()["items"]) == 2

    cmp_res = client.get(
        f"/api/v1/claims/{cid}/intelligence/compare?v1=1&v2=2",
        headers=inv_a_headers,
    )
    assert cmp_res.status_code == 200
    assert cmp_res.get_json()["from_version"] == 1
    assert cmp_res.get_json()["to_version"] == 2

    # Investigator blocked from Admin intelligence config
    assert client.get("/api/v1/admin/intelligence/config", headers=inv_a_headers).status_code == 403
    assert (
        client.put(
            "/api/v1/admin/intelligence/config",
            headers=inv_a_headers,
            json={"weights": {}, "thresholds": {}},
        ).status_code
        == 403
    )

    # Admin reads overview, updates config (v2), and rolls back to v1 (creating v3)
    ov = client.get("/api/v1/admin/intelligence/config", headers=admin_headers)
    assert ov.status_code == 200
    assert ov.get_json()["active_config"]["version"] == 1

    # Invalid weights sum rejected
    bad_upd = client.put(
        "/api/v1/admin/intelligence/config",
        headers=admin_headers,
        json={
            "weights": {
                "rules": 0.90,
                "ml_anomaly": 0.20,
                "graph": 0.20,
                "document_ocr": 0.10,
                "data_validation": 0.10,
                "investigation_history": 0.10,
            },
            "thresholds": {"Medium": 25, "High": 50, "Critical": 75, "overlap_dampening": 0.15},
        },
    )
    assert bad_upd.status_code == 400

    good_upd = client.put(
        "/api/v1/admin/intelligence/config",
        headers=admin_headers,
        json={
            "weights": {
                "rules": 0.35,
                "ml_anomaly": 0.20,
                "graph": 0.15,
                "document_ocr": 0.15,
                "data_validation": 0.08,
                "investigation_history": 0.07,
            },
            "thresholds": {"Medium": 30, "High": 55, "Critical": 80, "overlap_dampening": 0.2},
            "reason": "Increase rule emphasis",
        },
    )
    assert good_upd.status_code == 200
    assert good_upd.get_json()["version"] == 2

    rb = client.post(
        "/api/v1/admin/intelligence/config/rollback",
        headers=admin_headers,
        json={"target_version": 1, "reason": "Restore baseline"},
    )
    assert rb.status_code == 200
    assert rb.get_json()["version"] == 3
    assert rb.get_json()["weights"]["rules"] == 0.3
