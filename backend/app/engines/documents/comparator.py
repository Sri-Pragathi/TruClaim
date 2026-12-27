"""Cross-document inconsistency detection engine for hospitalization claims."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
import re
from typing import Any
import uuid


@dataclass(frozen=True)
class InconsistencyCandidate:
    finding_uid: str
    finding_category: str
    severity: str
    documents_involved: list[dict[str, Any]]
    page_references: list[dict[str, Any]]
    conflicting_values: list[dict[str, Any]]
    explanation: str
    supporting_evidence: list[dict[str, Any]]


def _norm_str(val: str | None) -> str:
    if not val:
        return ""
    return re.sub(r"\s+", " ", val.strip()).lower()


def _parse_decimal(val: str | None) -> Decimal | None:
    if not val:
        return None
    cleaned = re.sub(r"[^0-9.-]", "", val)
    if not cleaned:
        return None
    try:
        return Decimal(cleaned)
    except InvalidOperation:
        return None


def compare_claim_documents(
    *,
    claim_number: str,
    claim_total_billed: Decimal | None,
    documents: list[dict[str, Any]],
) -> list[InconsistencyCandidate]:
    """
    Compare extracted fields across multiple documents for the same claim.
    Each input item in `documents` expects:
      {id, original_filename, document_type, fields: [{field_name, extracted_value, source_page}], line_items: [...]}
    """
    findings: list[InconsistencyCandidate] = []
    if not documents:
        return findings

    doc_types_present = {d["document_type"] for d in documents}
    if "itemized_bill" in doc_types_present and "discharge_summary" not in doc_types_present:
        bill_docs = [d for d in documents if d["document_type"] == "itemized_bill"]
        findings.append(
            InconsistencyCandidate(
                finding_uid=f"INC-{uuid.uuid4().hex[:10].upper()}",
                finding_category="missing_supporting_document",
                severity="Medium",
                documents_involved=[
                    {"document_id": d["id"], "filename": d["original_filename"], "document_type": d["document_type"]}
                    for d in bill_docs
                ],
                page_references=[],
                conflicting_values=[],
                explanation=(
                    f"Claim {claim_number} includes an itemized hospital bill without an accompanying "
                    "discharge summary for clinical verification."
                ),
                supporting_evidence=[{"expected_document_type": "discharge_summary"}],
            )
        )

    # Compare single-valued fields across documents
    tracked_fields = (
        ("admission_date", "conflicting_admission_date", "High"),
        ("discharge_date", "conflicting_discharge_date", "High"),
        ("patient_reference", "patient_reference_mismatch", "Critical"),
        ("hospital_name", "hospital_identity_inconsistency", "High"),
    )

    for fname, category, severity in tracked_fields:
        observations: list[dict[str, Any]] = []
        for doc in documents:
            for fld in doc.get("fields", []):
                if fld["field_name"] == fname and fld.get("extracted_value"):
                    observations.append(
                        {
                            "document_id": doc["id"],
                            "filename": doc["original_filename"],
                            "document_type": doc["document_type"],
                            "value": fld["extracted_value"],
                            "norm": _norm_str(fld["extracted_value"]),
                            "source_page": fld.get("source_page"),
                        }
                    )
        distinct_norms = {o["norm"] for o in observations if o["norm"]}
        if len(distinct_norms) > 1:
            findings.append(
                InconsistencyCandidate(
                    finding_uid=f"INC-{uuid.uuid4().hex[:10].upper()}",
                    finding_category=category,
                    severity=severity,
                    documents_involved=[
                        {
                            "document_id": o["document_id"],
                            "filename": o["filename"],
                            "document_type": o["document_type"],
                        }
                        for o in observations
                    ],
                    page_references=[
                        {"document_id": o["document_id"], "page": o["source_page"]}
                        for o in observations
                        if o["source_page"] is not None
                    ],
                    conflicting_values=[
                        {
                            "document_id": o["document_id"],
                            "field": fname,
                            "value": o["value"],
                            "page": o["source_page"],
                        }
                        for o in observations
                    ],
                    explanation=(
                        f"Conflicting values detected for '{fname}' across uploaded documents "
                        f"on claim {claim_number}. Requires investigator verification."
                    ),
                    supporting_evidence=[{"field_name": fname, "distinct_values": len(distinct_norms)}],
                )
            )

    # Compare billing totals across bills and against claim total
    bill_totals: list[dict[str, Any]] = []
    for doc in documents:
        for fld in doc.get("fields", []):
            if fld["field_name"] == "total_amount" and fld.get("extracted_value"):
                dec = _parse_decimal(fld["extracted_value"])
                if dec is not None:
                    bill_totals.append(
                        {
                            "document_id": doc["id"],
                            "filename": doc["original_filename"],
                            "document_type": doc["document_type"],
                            "raw_value": fld["extracted_value"],
                            "amount": dec,
                            "source_page": fld.get("source_page"),
                        }
                    )

    if len({bt["amount"] for bt in bill_totals}) > 1:
        findings.append(
            InconsistencyCandidate(
                finding_uid=f"INC-{uuid.uuid4().hex[:10].upper()}",
                finding_category="billing_total_discrepancy",
                severity="High",
                documents_involved=[
                    {
                        "document_id": bt["document_id"],
                        "filename": bt["filename"],
                        "document_type": bt["document_type"],
                    }
                    for bt in bill_totals
                ],
                page_references=[
                    {"document_id": bt["document_id"], "page": bt["source_page"]}
                    for bt in bill_totals
                    if bt["source_page"] is not None
                ],
                conflicting_values=[
                    {
                        "document_id": bt["document_id"],
                        "field": "total_amount",
                        "value": str(bt["amount"]),
                        "page": bt["source_page"],
                    }
                    for bt in bill_totals
                ],
                explanation="Uploaded billing documents report different total billed amounts.",
                supporting_evidence=[{"field_name": "total_amount"}],
            )
        )
    elif bill_totals and claim_total_billed is not None:
        doc_amt = bill_totals[0]["amount"]
        if abs(doc_amt - claim_total_billed) > Decimal("1.00"):
            bt = bill_totals[0]
            findings.append(
                InconsistencyCandidate(
                    finding_uid=f"INC-{uuid.uuid4().hex[:10].upper()}",
                    finding_category="billing_total_discrepancy",
                    severity="High",
                    documents_involved=[
                        {
                            "document_id": bt["document_id"],
                            "filename": bt["filename"],
                            "document_type": bt["document_type"],
                        }
                    ],
                    page_references=(
                        [{"document_id": bt["document_id"], "page": bt["source_page"]}]
                        if bt["source_page"] is not None
                        else []
                    ),
                    conflicting_values=[
                        {"source": "claim_record", "value": str(claim_total_billed)},
                        {"source": bt["filename"], "value": str(doc_amt), "page": bt["source_page"]},
                    ],
                    explanation=(
                        f"Document total ({doc_amt}) differs from claim total_billed_amount ({claim_total_billed})."
                    ),
                    supporting_evidence=[{"claim_total_billed": str(claim_total_billed)}],
                )
            )

    # Duplicate itemized charges across or within bills
    seen_charges: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for doc in documents:
        for item in doc.get("line_items", []):
            desc = _norm_str(item.get("description"))
            amt = _parse_decimal(item.get("amount"))
            if desc and amt is not None:
                key = (desc, str(amt))
                seen_charges.setdefault(key, []).append(
                    {
                        "document_id": doc["id"],
                        "filename": doc["original_filename"],
                        "document_type": doc["document_type"],
                        "description": item.get("description"),
                        "amount": str(amt),
                        "page": item.get("source_page"),
                    }
                )

    for (_desc, _amt), occurrences in seen_charges.items():
        if len(occurrences) >= 2:
            findings.append(
                InconsistencyCandidate(
                    finding_uid=f"INC-{uuid.uuid4().hex[:10].upper()}",
                    finding_category="duplicate_charge",
                    severity="High",
                    documents_involved=[
                        {
                            "document_id": o["document_id"],
                            "filename": o["filename"],
                            "document_type": o["document_type"],
                        }
                        for o in occurrences
                    ],
                    page_references=[
                        {"document_id": o["document_id"], "page": o["page"]}
                        for o in occurrences
                        if o["page"] is not None
                    ],
                    conflicting_values=occurrences,
                    explanation=(
                        f"Repeated itemized charge '{occurrences[0]['description']}' "
                        f"(${occurrences[0]['amount']}) appears {len(occurrences)} times."
                    ),
                    supporting_evidence=[{"occurrence_count": len(occurrences)}],
                )
            )

    return findings
