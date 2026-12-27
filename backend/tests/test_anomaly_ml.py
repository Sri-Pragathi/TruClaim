"""Comprehensive tests for Feature Engineering, Isolation Forest, SHAP, RBAC, and API."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from flask import Flask
from flask.testing import FlaskClient

from app.auth.security import create_access_token, hash_password
from app.data_engineering import generate_synthetic_hospitalization_data
from app.engines.anomaly import (
    FEATURE_COLUMNS,
    FEATURE_SCHEMA_VERSION,
    build_feature_dataframe,
    extract_claim_feature_dict,
    load_verified_bundle,
    score_and_explain_claim,
    train_isolation_forest_bundle,
)
from app.extensions import db
from app.models import (
    AuditLog,
    DetectionSignal,
    Hospital,
    HospitalizationClaim,
    Investigation,
    MLModelRegistry,
    Patient,
    User,
)
from app.services.anomaly_service import train_and_register_anomaly_model
from app.services.detection_service import evaluate_claim_rules


def _make_user(app: Flask, *, email: str, role: str) -> tuple[int, str]:
    with app.app_context():
        u = User(
            full_name=f"{role.title()} ML",
            email=email,
            password_hash=hash_password("StrongPassword123!"),
            role=role,
        )
        db.session.add(u)
        db.session.commit()
        tok, _ = create_access_token(u)
        return u.id, tok


def test_feature_engineering_no_pii_and_missing_safe(app: Flask) -> None:
    now = datetime(2026, 10, 10, 8, 0, tzinfo=timezone.utc)
    with app.app_context():
        pat = Patient(
            external_patient_ref="PII-FREE-PAT-1",
            age_band="35-44",
            gender="male",
            region="north",
            shared_contact_hash="secret-contact-hash",
        )
        hosp = Hospital(
            hospital_code="ML-HOSP-1",
            name="ML Hospital",
            facility_type="acute_care",
            city="Delhi",
            region="north",
        )
        db.session.add_all([pat, hosp])
        db.session.flush()

        claim = HospitalizationClaim(
            claim_number="CLM-ML-001",
            patient_id=pat.id,
            hospital_id=hosp.id,
            admission_date=now - timedelta(days=4),
            discharge_date=now,
            length_of_stay_days=4,
            primary_diagnosis_code="I21.9",
            secondary_diagnosis_codes_json="invalid-json",
            procedure_codes_json=None,
            total_billed_amount=Decimal("20000.00"),
            status="submitted",
        )
        db.session.add(claim)
        db.session.commit()

        feats = extract_claim_feature_dict(claim)
        assert set(feats.keys()) == set(FEATURE_COLUMNS)
        assert feats["total_billed_amount"] == 20000.0
        assert feats["billed_per_day"] == 5000.0
        assert feats["secondary_diagnosis_count"] == 0.0
        assert feats["procedure_count"] == 0.0
        assert "PII-FREE-PAT-1" not in str(feats)
        assert "secret-contact-hash" not in str(feats)

        df = build_feature_dataframe([claim])
        assert list(df.columns) == list(FEATURE_COLUMNS)
        assert df.shape == (1, len(FEATURE_COLUMNS))


def test_reproducible_training_persistence_and_shap_explanations(
    app: Flask, tmp_path: Path
) -> None:
    with app.app_context():
        generate_synthetic_hospitalization_data(seed=42, claim_count=20, load_to_db=True)
        claims = HospitalizationClaim.query.order_by(HospitalizationClaim.id.asc()).all()
        df = build_feature_dataframe(claims)

        b1 = train_isolation_forest_bundle(
            df, version="v_test_1", models_dir=tmp_path, random_state=42
        )
        b2 = train_isolation_forest_bundle(
            df, version="v_test_2", models_dir=tmp_path, random_state=42
        )
        assert b1["training_stats"] == b2["training_stats"]
        assert b1["feature_schema_version"] == FEATURE_SCHEMA_VERSION

        loaded = load_verified_bundle(
            artifact_path=Path(b1["artifact_path"]),
            expected_sha256=b1["artifact_sha256"],
        )

        # Normal vs extreme anomalous feature vector
        normal_row = extract_claim_feature_dict(claims[0])
        extreme_row = {
            **normal_row,
            "total_billed_amount": 350000.0,
            "billed_per_day": 85000.0,
            "length_of_stay_days": 45.0,
            "claim_item_count": 25.0,
            "max_item_amount": 180000.0,
            "surgical_item_count": 8.0,
            "icu_item_count": 10.0,
            "provider_claims_30d": 50.0,
            "patient_admissions_90d": 6.0,
        }

        pred_norm = score_and_explain_claim(bundle=loaded, feature_row=normal_row)
        pred_ext = score_and_explain_claim(bundle=loaded, feature_row=extreme_row)

        assert pred_ext.anomaly_score > pred_norm.anomaly_score
        assert pred_ext.anomaly_classification in (
            "Moderately Anomalous",
            "Highly Anomalous",
        )
        assert len(pred_ext.top_contributing_features) == 5
        assert "do not represent fraud probability" in pred_ext.limitations_note


def test_ml_api_rbac_missing_model_and_rule_integration(
    app: Flask, client: FlaskClient, tmp_path: Path
) -> None:
    admin_id, admin_tok = _make_user(app, email="ml-admin@truclaim.org", role="admin")
    inv1_id, inv1_tok = _make_user(app, email="ml-inv1@truclaim.org", role="investigator")
    _inv2_id, inv2_tok = _make_user(app, email="ml-inv2@truclaim.org", role="investigator")

    with app.app_context():
        generate_synthetic_hospitalization_data(seed=101, claim_count=15, load_to_db=True)
        claims = HospitalizationClaim.query.order_by(HospitalizationClaim.id.asc()).all()
        target_claim = claims[2]  # unusual_amount scenario
        target_claim_id = target_claim.id

        db.session.add(
            Investigation(
                claim_id=target_claim_id,
                assigned_investigator_id=inv1_id,
                status="open",
                priority="high",
            )
        )
        db.session.commit()

    # Unauthenticated blocked
    assert client.get("/api/v1/ml/models").status_code == 401
    assert client.post("/api/v1/ml/models/train").status_code == 401

    # Investigator cannot train models
    assert (
        client.post(
            "/api/v1/ml/models/train",
            headers={"Authorization": f"Bearer {inv1_tok}"},
            json={},
        ).status_code
        == 403
    )

    # Evaluating before any model is trained returns 503 no_active_model
    no_model = client.post(
        f"/api/v1/claims/{target_claim_id}/anomaly-evaluate",
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert no_model.status_code == 503
    assert no_model.get_json()["error"] == "no_active_model"

    # Admin trains model into tmp_path via service (so repo data/models stays clean in tests)
    with app.app_context():
        admin_user = db.session.get(User, admin_id)
        assert admin_user is not None
        # First run Phase 10 rule evaluation to verify both engines coexist cleanly
        evaluate_claim_rules(claim_id=target_claim_id, actor=admin_user)
        trained = train_and_register_anomaly_model(
            actor=admin_user, models_dir=tmp_path, version="v_api_test"
        )
        assert trained["is_active"] is True

    # Unassigned investigator denied (403)
    assert (
        client.post(
            f"/api/v1/claims/{target_claim_id}/anomaly-evaluate",
            headers={"Authorization": f"Bearer {inv2_tok}"},
        ).status_code
        == 403
    )

    # Assigned investigator can run ML anomaly evaluation
    eval_resp = client.post(
        f"/api/v1/claims/{target_claim_id}/anomaly-evaluate",
        headers={"Authorization": f"Bearer {inv1_tok}"},
    )
    assert eval_resp.status_code == 200
    eval_data = eval_resp.get_json()["anomaly_assessment"]
    assert eval_data["model_version"] == "v_api_test"
    assert len(eval_data["top_contributing_features"]) == 5

    # Rule signals preserved alongside anomaly signal; claim status remains 'submitted'
    with app.app_context():
        claim_obj = db.session.get(HospitalizationClaim, target_claim_id)
        assert claim_obj is not None
        assert claim_obj.status == "submitted"  # Never auto-rejected/approved
        rule_cnt = DetectionSignal.query.filter_by(engine_type="rule").count()
        anom_cnt = DetectionSignal.query.filter_by(engine_type="anomaly").count()
        assert rule_cnt >= 1
        assert anom_cnt == 1
        assert AuditLog.query.filter_by(action="ml_model.trained").count() == 1
        assert AuditLog.query.filter_by(action="claim.anomaly_evaluated").count() == 1

    # Missing artifact handled gracefully (503)
    for p in tmp_path.glob("*.joblib"):
        p.unlink()
    missing_art = client.post(
        f"/api/v1/claims/{target_claim_id}/anomaly-evaluate",
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert missing_art.status_code == 503
    assert missing_art.get_json()["error"] == "model_artifact_unavailable"
