"""Modular hospitalization FWA rule definitions across 4 detection categories."""

from __future__ import annotations

from collections import Counter
from decimal import Decimal
from typing import Any

from app.engines.rules.base import RuleContext, RuleDefinition, RuleHit


def _eval_high_amount(ctx: RuleContext, cfg: dict[str, Any]) -> RuleHit | None:
    max_total = Decimal(str(cfg["max_total_billed"]))
    max_daily = Decimal(str(cfg["max_daily_rate"]))
    billed = ctx.claim.total_billed_amount
    los = max(1, ctx.claim.length_of_stay_days)
    daily_rate = (billed / Decimal(los)).quantize(Decimal("0.01"))

    if billed <= max_total and daily_rate <= max_daily:
        return None

    return RuleHit(
        rule_id="RULE_BILL_HIGH_AMOUNT",
        rule_name="Unusually High Hospitalization Charges",
        description="Flags inpatient claims exceeding total billed or daily rate thresholds.",
        category="billing_anomaly",
        severity="High",
        version="1.0.0",
        score=Decimal("45.0000") if billed <= max_total * 2 else Decimal("60.0000"),
        explanation=(
            f"Total billed ${billed:.2f} (daily rate ${daily_rate:.2f}/day over {los}d) "
            f"exceeds benchmark (${max_total:.2f} total / ${max_daily:.2f}/day)."
        ),
        observed_value=f"total=${billed:.2f}, daily=${daily_rate:.2f}",
        expected_value=f"<= ${max_total:.2f} total, <= ${max_daily:.2f}/day",
        evidence_references=[
            f"claim:{ctx.claim.claim_number}:total_billed_amount",
            f"claim:{ctx.claim.claim_number}:length_of_stay_days",
        ],
    )


def _eval_duplicate_billing(ctx: RuleContext, _cfg: dict[str, Any]) -> RuleHit | None:
    # Check repeated identical line items within claim
    item_sigs = [
        (item.item_code, str(item.unit_price), item.quantity)
        for item in ctx.claim.items
    ]
    counts = Counter(item_sigs)
    dup_items = [sig for sig, cnt in counts.items() if cnt > 1]

    if not dup_items and ctx.overlapping_patient_claims == 0:
        return None

    reasons: list[str] = []
    refs: list[str] = [f"claim:{ctx.claim.claim_number}:items"]
    if dup_items:
        reasons.append(f"Repeated identical line item(s): {', '.join(s[0] for s in dup_items)}")
    if ctx.overlapping_patient_claims > 0:
        reasons.append(
            f"{ctx.overlapping_patient_claims} overlapping hospitalization claim(s) for same patient"
        )
        refs.append(f"patient_id:{ctx.claim.patient_id}:overlapping_stays")

    return RuleHit(
        rule_id="RULE_BILL_DUPLICATE_ITEMS",
        rule_name="Duplicate or Repeated Billing Pattern",
        description="Detects identical line items within a claim or overlapping inpatient stays.",
        category="billing_anomaly",
        severity="High",
        version="1.0.0",
        score=Decimal("50.0000"),
        explanation="; ".join(reasons) + ".",
        observed_value=f"dup_items={len(dup_items)}, overlapping_stays={ctx.overlapping_patient_claims}",
        expected_value="0 duplicate line items and 0 overlapping stays",
        evidence_references=refs,
    )


def _eval_item_total_mismatch(ctx: RuleContext, cfg: dict[str, Any]) -> RuleHit | None:
    if ctx.items_sum is None or len(ctx.claim.items) == 0:
        return None
    tolerance = Decimal(str(cfg["tolerance"]))
    diff = abs(ctx.claim.total_billed_amount - ctx.items_sum)
    if diff <= tolerance:
        return None

    return RuleHit(
        rule_id="RULE_BILL_ITEM_TOTAL_MISMATCH",
        rule_name="Inconsistent Claim & Itemized Totals",
        description="Flags claims where itemized line totals diverge from total_billed_amount.",
        category="data_inconsistency",
        severity="Medium",
        version="1.0.0",
        score=Decimal("30.0000"),
        explanation=(
            f"Claim total (${ctx.claim.total_billed_amount:.2f}) differs from sum of "
            f"line items (${ctx.items_sum:.2f}) by ${diff:.2f}."
        ),
        observed_value=f"claim=${ctx.claim.total_billed_amount:.2f}, items_sum=${ctx.items_sum:.2f}",
        expected_value=f"Difference <= ${tolerance:.2f}",
        evidence_references=[f"claim:{ctx.claim.claim_number}:claim_items"],
    )


def _eval_extended_los(ctx: RuleContext, cfg: dict[str, Any]) -> RuleHit | None:
    max_los = int(cfg["max_los_days"])
    if ctx.claim.length_of_stay_days <= max_los:
        return None

    return RuleHit(
        rule_id="RULE_HOSP_EXTENDED_LOS",
        rule_name="Unusual Length of Stay",
        description="Flags inpatient hospitalizations exceeding typical length-of-stay thresholds.",
        category="hospitalization_anomaly",
        severity="Medium",
        version="1.0.0",
        score=Decimal("25.0000"),
        explanation=(
            f"Hospitalization length of stay ({ctx.claim.length_of_stay_days} days) "
            f"exceeds threshold of {max_los} days."
        ),
        observed_value=f"{ctx.claim.length_of_stay_days} days",
        expected_value=f"<= {max_los} days",
        evidence_references=[
            f"claim:{ctx.claim.claim_number}:admission_date",
            f"claim:{ctx.claim.claim_number}:discharge_date",
        ],
    )


def _eval_frequent_readmission(ctx: RuleContext, cfg: dict[str, Any]) -> RuleHit | None:
    min_adm = int(cfg["min_admissions_30d"])
    if ctx.patient_admissions_30d < min_adm:
        return None

    return RuleHit(
        rule_id="RULE_HOSP_FREQUENT_READMISSION",
        rule_name="Repeated Hospitalization Pattern",
        description="Detects multiple inpatient admissions for the same patient within 30 days.",
        category="hospitalization_anomaly",
        severity="Medium",
        version="1.0.0",
        score=Decimal("25.0000"),
        explanation=(
            f"Patient has {ctx.patient_admissions_30d} inpatient admissions within 30 days "
            f"(threshold >= {min_adm})."
        ),
        observed_value=f"{ctx.patient_admissions_30d} admissions in 30d",
        expected_value=f"< {min_adm} admissions in 30d",
        evidence_references=[f"patient_id:{ctx.claim.patient_id}:admissions_30d"],
    )


def _eval_unbundled_surgery(ctx: RuleContext, cfg: dict[str, Any]) -> RuleHit | None:
    min_surgical = int(cfg["min_surgical_items"])
    surgical_items = [
        item for item in ctx.claim.items if item.category.lower() == "surgery"
    ]
    if len(surgical_items) < min_surgical:
        return None

    return RuleHit(
        rule_id="RULE_HOSP_UNBUNDLED_SURGERY",
        rule_name="Potential Surgical Unbundling Indicator",
        description="Flags multiple separate surgical line items billed on a single inpatient stay.",
        category="hospitalization_anomaly",
        severity="High",
        version="1.0.0",
        score=Decimal("45.0000"),
        explanation=(
            f"Claim contains {len(surgical_items)} separate surgical line items "
            f"({', '.join(i.item_code for i in surgical_items)}); review for unbundling."
        ),
        observed_value=f"{len(surgical_items)} surgical items",
        expected_value=f"< {min_surgical} separate surgical items",
        evidence_references=[f"claim:{ctx.claim.claim_number}:items:surgery"],
    )


def _eval_provider_frequency(ctx: RuleContext, cfg: dict[str, Any]) -> RuleHit | None:
    max_claims = int(cfg["max_claims_30d"])
    if ctx.provider_claims_30d < max_claims:
        return None

    return RuleHit(
        rule_id="RULE_PROV_HIGH_CLAIM_FREQUENCY",
        rule_name="Abnormal Provider Claim Frequency",
        description="Flags providers submitting an elevated volume of inpatient claims in 30 days.",
        category="provider_anomaly",
        severity="Medium",
        version="1.0.0",
        score=Decimal("25.0000"),
        explanation=(
            f"Linked provider submitted {ctx.provider_claims_30d} claims in 30 days "
            f"(threshold >= {max_claims})."
        ),
        observed_value=f"{ctx.provider_claims_30d} claims in 30d",
        expected_value=f"< {max_claims} claims in 30d",
        evidence_references=[f"claim:{ctx.claim.claim_number}:provider_links"],
    )


def _eval_provider_high_value_concentration(
    ctx: RuleContext, cfg: dict[str, Any]
) -> RuleHit | None:
    min_total = int(cfg["min_provider_claims"])
    min_ratio = float(cfg["min_high_value_ratio"])
    if ctx.provider_total_claims < min_total or ctx.provider_high_value_ratio < min_ratio:
        return None

    pct = round(ctx.provider_high_value_ratio * 100, 1)
    return RuleHit(
        rule_id="RULE_PROV_HIGH_VALUE_CONCENTRATION",
        rule_name="High-Value Claim Concentration by Provider",
        description="Flags providers whose inpatient claims show an unusual concentration of high-value bills.",
        category="provider_anomaly",
        severity="High",
        version="1.0.0",
        score=Decimal("40.0000"),
        explanation=(
            f"Linked provider has {pct}% high-value claims across "
            f"{ctx.provider_total_claims} total claims (threshold >= {min_ratio * 100:.0f}%)."
        ),
        observed_value=f"{pct}% across {ctx.provider_total_claims} claims",
        expected_value=f"< {min_ratio * 100:.0f}%",
        evidence_references=[f"claim:{ctx.claim.claim_number}:provider_links"],
    )


def _eval_shared_entity_cluster(
    ctx: RuleContext, cfg: dict[str, Any]
) -> RuleHit | None:
    min_shared = int(cfg["min_shared_patients"])
    if ctx.shared_contact_patient_count < min_shared:
        return None

    return RuleHit(
        rule_id="RULE_PROV_SHARED_ENTITY_CLUSTER",
        rule_name="Shared Patient Contact Identifier Cluster",
        description="Indicates multiple synthetic patient records sharing a contact hash.",
        category="provider_anomaly",
        severity="Medium",
        version="1.0.0",
        score=Decimal("25.0000"),
        explanation=(
            f"Patient shares a contact identifier hash with {ctx.shared_contact_patient_count} "
            "patient records; relationship warrants investigator review (not proof of fraud)."
        ),
        observed_value=f"{ctx.shared_contact_patient_count} linked patients",
        expected_value=f"< {min_shared} patients sharing contact hash",
        evidence_references=[f"patient_id:{ctx.claim.patient_id}:shared_contact_hash"],
    )


def _eval_data_inconsistency(ctx: RuleContext, _cfg: dict[str, Any]) -> RuleHit | None:
    issues: list[str] = []
    if not (ctx.claim.primary_diagnosis_code or "").strip():
        issues.append("Missing primary_diagnosis_code")
    if ctx.claim.discharge_date < ctx.claim.admission_date:
        issues.append("Discharge date precedes admission date")
    expected_los = (ctx.claim.discharge_date.date() - ctx.claim.admission_date.date()).days
    if ctx.claim.length_of_stay_days != expected_los:
        issues.append(
            f"length_of_stay_days ({ctx.claim.length_of_stay_days}) != date diff ({expected_los})"
        )

    if not issues:
        return None

    return RuleHit(
        rule_id="RULE_DATA_INCONSISTENCY",
        rule_name="Claim Data Inconsistency",
        description="Detects missing required clinical fields or contradictory hospitalization dates.",
        category="data_inconsistency",
        severity="High",
        version="1.0.0",
        score=Decimal("45.0000"),
        explanation="; ".join(issues) + ".",
        observed_value="; ".join(issues),
        expected_value="Consistent dates, LOS, and primary diagnosis code",
        evidence_references=[f"claim:{ctx.claim.claim_number}:hospitalization"],
    )


DEFAULT_RULES: list[RuleDefinition] = [
    RuleDefinition(
        rule_id="RULE_BILL_HIGH_AMOUNT",
        name="Unusually High Hospitalization Charges",
        description="Flags inpatient claims exceeding total billed or daily rate thresholds.",
        category="billing_anomaly",
        severity="High",
        version="1.0.0",
        thresholds={"max_total_billed": "50000.00", "max_daily_rate": "12000.00"},
        evaluator=_eval_high_amount,
    ),
    RuleDefinition(
        rule_id="RULE_BILL_DUPLICATE_ITEMS",
        name="Duplicate or Repeated Billing Pattern",
        description="Detects identical line items within a claim or overlapping inpatient stays.",
        category="billing_anomaly",
        severity="High",
        version="1.0.0",
        thresholds={"check_overlapping_stays": True},
        evaluator=_eval_duplicate_billing,
    ),
    RuleDefinition(
        rule_id="RULE_BILL_ITEM_TOTAL_MISMATCH",
        name="Inconsistent Claim & Itemized Totals",
        description="Flags claims where itemized line totals diverge from total_billed_amount.",
        category="data_inconsistency",
        severity="Medium",
        version="1.0.0",
        thresholds={"tolerance": "1.00"},
        evaluator=_eval_item_total_mismatch,
    ),
    RuleDefinition(
        rule_id="RULE_HOSP_EXTENDED_LOS",
        name="Unusual Length of Stay",
        description="Flags inpatient hospitalizations exceeding typical length-of-stay thresholds.",
        category="hospitalization_anomaly",
        severity="Medium",
        version="1.0.0",
        thresholds={"max_los_days": 10},
        evaluator=_eval_extended_los,
    ),
    RuleDefinition(
        rule_id="RULE_HOSP_FREQUENT_READMISSION",
        name="Repeated Hospitalization Pattern",
        description="Detects multiple inpatient admissions for the same patient within 30 days.",
        category="hospitalization_anomaly",
        severity="Medium",
        version="1.0.0",
        thresholds={"min_admissions_30d": 2},
        evaluator=_eval_frequent_readmission,
    ),
    RuleDefinition(
        rule_id="RULE_HOSP_UNBUNDLED_SURGERY",
        name="Potential Surgical Unbundling Indicator",
        description="Flags multiple separate surgical line items billed on a single inpatient stay.",
        category="hospitalization_anomaly",
        severity="High",
        version="1.0.0",
        thresholds={"min_surgical_items": 2},
        evaluator=_eval_unbundled_surgery,
    ),
    RuleDefinition(
        rule_id="RULE_PROV_HIGH_CLAIM_FREQUENCY",
        name="Abnormal Provider Claim Frequency",
        description="Flags providers submitting an elevated volume of inpatient claims in 30 days.",
        category="provider_anomaly",
        severity="Medium",
        version="1.0.0",
        thresholds={"max_claims_30d": 5},
        evaluator=_eval_provider_frequency,
    ),
    RuleDefinition(
        rule_id="RULE_PROV_HIGH_VALUE_CONCENTRATION",
        name="High-Value Claim Concentration by Provider",
        description="Flags providers whose inpatient claims show an unusual concentration of high-value bills.",
        category="provider_anomaly",
        severity="High",
        version="1.0.0",
        thresholds={"min_provider_claims": 3, "min_high_value_ratio": 0.6},
        evaluator=_eval_provider_high_value_concentration,
    ),
    RuleDefinition(
        rule_id="RULE_PROV_SHARED_ENTITY_CLUSTER",
        name="Shared Patient Contact Identifier Cluster",
        description="Indicates multiple synthetic patient records sharing a contact hash.",
        category="provider_anomaly",
        severity="Medium",
        version="1.0.0",
        thresholds={"min_shared_patients": 3},
        evaluator=_eval_shared_entity_cluster,
    ),
    RuleDefinition(
        rule_id="RULE_DATA_INCONSISTENCY",
        name="Claim Data Inconsistency",
        description="Detects missing required clinical fields or contradictory hospitalization dates.",
        category="data_inconsistency",
        severity="High",
        version="1.0.0",
        thresholds={},
        evaluator=_eval_data_inconsistency,
    ),
]
