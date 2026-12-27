"""Comprehensive tests for Rule-Based FWA Detection Engine, Risk Aggregation, RBAC, and Synthetic Scenarios."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal

from flask import Flask
from flask.testing import FlaskClient

from app.auth.security import create_access_token, hash_password
from app.data_engineering import generate_synthetic_hospitalization_data
from app.engines.rules import RuleContext, RuleHit, default_rule_registry
from app.extensions import db
from app.models import (
    AuditLog,
    ClaimItem,
    ClaimProviderLink,
    HealthcareProvider,
    Hospital,
    HospitalizationClaim,
    Investigation,
    Patient,
    RiskAssessment,
    User,
)
from app.services.detection_service import aggregate_rule_risk, evaluate_claim_rules


def _make_user(app: Flask, *, email: str, role: str) -> tuple[int, str]:
    with app.app_context():
        u = User(
            full_name=f"{role.title()} User",
            email=email,
            password_hash=hash_password("StrongPassword123!"),
            role=role,
        )
        db.session.add(u)
        db.session.commit()
        tok, _ = create_access_token(u)
        return u.id, tok


def test_individual_rules_and_thresholds(app: Flask) -> None:
    now = datetime(2026, 10, 15, 8, 0, tzinfo=timezone.utc)
    with app.app_context():
        pat = Patient(
            external_patient_ref="RULE-PAT-1",
            age_band="45-54",
            gender="female",
            region="south",
            shared_contact_hash="shared-hash-1",
        )
        hosp = Hospital(
            hospital_code="RULE-HOSP-1",
            name="Rule Test Hospital",
            facility_type="acute_care",
            city="Bengaluru",
            region="south",
        )
        db.session.add_all([pat, hosp])
        db.session.flush()

        claim = HospitalizationClaim(
            claim_number="CLM-RULE-001",
            patient_id=pat.id,
            hospital_id=hosp.id,
            admission_date=now - timedelta(days=12),
            discharge_date=now,
            length_of_stay_days=12,
            primary_diagnosis_code="I21.9",
            total_billed_amount=Decimal("65000.00"),
            status="submitted",
        )
        db.session.add(claim)
        db.session.flush()

        db.session.add_all(
            [
                ClaimItem(
                    claim_id=claim.id,
                    item_code="SURG-A",
                    category="surgery",
                    description="Surgical A",
                    quantity=1,
                    unit_price=Decimal("20000.00"),
                    total_price=Decimal("20000.00"),
                ),
                ClaimItem(
                    claim_id=claim.id,
                    item_code="SURG-A",
                    category="surgery",
                    description="Surgical A Repeat",
                    quantity=1,
                    unit_price=Decimal("20000.00"),
                    total_price=Decimal("20000.00"),
                ),
            ]
        )
        db.session.commit()

        ctx = RuleContext(
            claim=claim,
            items_sum=Decimal("40000.00"),
            overlapping_patient_claims=1,
            patient_admissions_30d=2,
            provider_claims_30d=5,
            provider_total_claims=4,
            provider_high_value_ratio=0.75,
            shared_contact_patient_count=3,
        )
        hits = default_rule_registry.evaluate_all(ctx)
        hit_ids = {h.rule_id for h in hits}

        assert "RULE_BILL_HIGH_AMOUNT" in hit_ids
        assert "RULE_BILL_DUPLICATE_ITEMS" in hit_ids
        assert "RULE_BILL_ITEM_TOTAL_MISMATCH" in hit_ids
        assert "RULE_HOSP_EXTENDED_LOS" in hit_ids
        assert "RULE_HOSP_FREQUENT_READMISSION" in hit_ids
        assert "RULE_HOSP_UNBUNDLED_SURGERY" in hit_ids
        assert "RULE_PROV_HIGH_CLAIM_FREQUENCY" in hit_ids
        assert "RULE_PROV_HIGH_VALUE_CONCENTRATION" in hit_ids
        assert "RULE_PROV_SHARED_ENTITY_CLUSTER" in hit_ids
        assert "RULE_DATA_INCONSISTENCY" not in hit_ids

        # Test data inconsistency rule on mismatched LOS
        claim.length_of_stay_days = 2
        ctx_bad = RuleContext(
            claim=claim,
            items_sum=Decimal("40000.00"),
            overlapping_patient_claims=0,
            patient_admissions_30d=1,
            provider_claims_30d=1,
            provider_total_claims=1,
            provider_high_value_ratio=0.0,
            shared_contact_patient_count=1,
        )
        bad_ids = {h.rule_id for h in default_rule_registry.evaluate_all(ctx_bad)}
        assert "RULE_DATA_INCONSISTENCY" in bad_ids


def test_risk_aggregation_boundaries_and_disclaimer() -> None:
    score0, cat0, exp0 = aggregate_rule_risk([])
    assert score0 == Decimal("0.0000")
    assert cat0 == "Low"
    assert "do not constitute confirmed fraud" in exp0

    med_hit = RuleHit(
        rule_id="R1",
        rule_name="Med",
        description="d",
        category="billing_anomaly",
        severity="Medium",
        version="1.0.0",
        score=Decimal("25.0000"),
        explanation="e",
        observed_value="1",
        expected_value="0",
    )
    score_m, cat_m, _ = aggregate_rule_risk([med_hit])
    assert score_m == Decimal("25.0000")
    assert cat_m == "Medium"

    high_hit = RuleHit(
        rule_id="R2",
        rule_name="High",
        description="d",
        category="billing_anomaly",
        severity="High",
        version="1.0.0",
        score=Decimal("50.0000"),
        explanation="e",
        observed_value="1",
        expected_value="0",
    )
    assert aggregate_rule_risk([high_hit])[1] == "High"
    assert aggregate_rule_risk([med_hit, high_hit])[1] == "Critical"


def test_duplicate_prevention_history_and_rbac_api(
    app: Flask, client: FlaskClient
) -> None:
    admin_id, admin_tok = _make_user(app, email="rule-admin@truclaim.org", role="admin")
    inv1_id, inv1_tok = _make_user(app, email="rule-inv1@truclaim.org", role="investigator")
    _inv2_id, inv2_tok = _make_user(app, email="rule-inv2@truclaim.org", role="investigator")

    now = datetime(2026, 10, 20, 8, 0, tzinfo=timezone.utc)
    with app.app_context():
        pat = Patient(
            external_patient_ref="API-PAT-1",
            age_band="55-64",
            gender="male",
            region="west",
        )
        hosp = Hospital(
            hospital_code="API-HOSP-1",
            name="API Hospital",
            facility_type="acute_care",
            city="Pune",
            region="west",
        )
        db.session.add_all([pat, hosp])
        db.session.flush()

        claim = HospitalizationClaim(
            claim_number="CLM-API-100",
            patient_id=pat.id,
            hospital_id=hosp.id,
            admission_date=now - timedelta(days=3),
            discharge_date=now,
            length_of_stay_days=3,
            primary_diagnosis_code="I21.9",
            total_billed_amount=Decimal("60000.00"),
            status="submitted",
        )
        db.session.add(claim)
        db.session.flush()
        db.session.add(
            Investigation(
                claim_id=claim.id,
                assigned_investigator_id=inv1_id,
                status="open",
                priority="high",
            )
        )
        db.session.commit()
        claim_id = claim.id

    # Unauthenticated blocked
    assert client.post(f"/api/v1/claims/{claim_id}/evaluate").status_code == 401
    assert client.get("/api/v1/rules").status_code == 401

    # Unassigned investigator blocked (403)
    assert (
        client.post(
            f"/api/v1/claims/{claim_id}/evaluate",
            headers={"Authorization": f"Bearer {inv2_tok}"},
        ).status_code
        == 403
    )

    # Assigned investigator can evaluate
    r1 = client.post(
        f"/api/v1/claims/{claim_id}/evaluate",
        headers={"Authorization": f"Bearer {inv1_tok}"},
    )
    assert r1.status_code == 200
    d1 = r1.get_json()
    assert d1["reused_existing"] is False
    assert d1["history_count"] == 1
    assert d1["risk_assessment"]["risk_category"] == "High"
    assert len(d1["detection_signals"]) >= 1

    # Repeated evaluation on unchanged claim reuses existing (no duplicate signals)
    r2 = client.post(
        f"/api/v1/claims/{claim_id}/evaluate",
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert r2.status_code == 200
    assert r2.get_json()["reused_existing"] is True
    assert r2.get_json()["history_count"] == 1

    # Modify claim -> re-evaluation preserves history (history_count == 2)
    with app.app_context():
        c = db.session.get(HospitalizationClaim, claim_id)
        assert c is not None
        c.total_billed_amount = Decimal("12000.00")
        db.session.commit()

    r3 = client.post(
        f"/api/v1/claims/{claim_id}/evaluate",
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert r3.status_code == 200
    assert r3.get_json()["reused_existing"] is False
    assert r3.get_json()["history_count"] == 2
    assert r3.get_json()["risk_assessment"]["risk_category"] == "Low"

    # Rules endpoint and risk-assessment endpoint work
    assert (
        len(
            client.get(
                "/api/v1/rules", headers={"Authorization": f"Bearer {admin_tok}"}
            ).get_json()["rules"]
        )
        == 10
    )
    assert (
        client.get(
            f"/api/v1/claims/{claim_id}/risk-assessment",
            headers={"Authorization": f"Bearer {inv1_tok}"},
        ).status_code
        == 200
    )

    with app.app_context():
        assert RiskAssessment.query.filter_by(claim_id=claim_id).count() == 2
        assert AuditLog.query.filter_by(action="claim.rule_evaluated").count() == 2


def test_synthetic_scenarios_validation(app: Flask) -> None:
    admin_id, _ = _make_user(app, email="syn-admin@truclaim.org", role="admin")
    with app.app_context():
        actor = db.session.get(User, admin_id)
        assert actor is not None
        syn = generate_synthetic_hospitalization_data(
            seed=42, claim_count=15, load_to_db=True
        )
        by_scenario: dict[str, list[dict[str, object]]] = {}

        for entry in syn["scenario_manifest"]:
            claim = HospitalizationClaim.query.filter_by(
                claim_number=entry["claim_number"]
            ).first()
            assert claim is not None
            res = evaluate_claim_rules(claim_id=claim.id, actor=actor)
            by_scenario.setdefault(entry["synthetic_scenario"], []).append(res)

        # Unusual amount scenarios trigger High/Critical
        for res in by_scenario["unusual_amount"]:
            assert res["risk_assessment"]["risk_category"] in ("High", "Critical")

        # Duplicate billing scenarios trigger RULE_BILL_DUPLICATE_ITEMS
        for res in by_scenario["duplicate_billing"]:
            codes = {s["signal_code"] for s in res["detection_signals"]}
            assert "RULE_BILL_DUPLICATE_ITEMS" in codes

        # Provider anomaly (unbundled surgery) triggers RULE_HOSP_UNBUNDLED_SURGERY
        for res in by_scenario["provider_anomaly"]:
            codes = {s["signal_code"] for s in res["detection_signals"]}
            assert "RULE_HOSP_UNBUNDLED_SURGERY" in codes

        # Network cluster triggers shared entity indicator
        for res in by_scenario["network_cluster"]:
            codes = {s["signal_code"] for s in res["detection_signals"]}
            assert "RULE_PROV_SHARED_ENTITY_CLUSTER" in codes
