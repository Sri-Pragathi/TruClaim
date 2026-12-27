import { useEffect, useState, type FormEvent } from "react";
import { Button, Input, Modal, Select } from "../ui";
import { ApiError } from "../../services/api";
import type { ClaimDetails, ClaimsMetadataResponse } from "../../types/claims";

interface ClaimFormModalProps {
  isOpen: boolean;
  onClose: () => void;
  metadata: ClaimsMetadataResponse | null;
  existingClaim?: ClaimDetails | null;
  onSubmit: (payload: Record<string, unknown>) => Promise<void>;
}

function toDateInput(iso: string | undefined | null): string {
  if (!iso) return "";
  return iso.slice(0, 10);
}

export function ClaimFormModal({
  isOpen,
  onClose,
  metadata,
  existingClaim,
  onSubmit
}: ClaimFormModalProps) {
  const isEdit = Boolean(existingClaim);

  const [patientId, setPatientId] = useState("");
  const [hospitalId, setHospitalId] = useState("");
  const [admissionDate, setAdmissionDate] = useState("");
  const [dischargeDate, setDischargeDate] = useState("");
  const [admissionType, setAdmissionType] = useState("emergency");
  const [primaryDx, setPrimaryDx] = useState("");
  const [totalBilled, setTotalBilled] = useState("");
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  useEffect(() => {
    if (!isOpen) return;
    setErrorMessage(null);
    if (existingClaim) {
      setPatientId(String(existingClaim.patient?.id ?? ""));
      setHospitalId(String(existingClaim.hospital?.id ?? ""));
      setAdmissionDate(toDateInput(existingClaim.hospitalization.admission_date));
      setDischargeDate(toDateInput(existingClaim.hospitalization.discharge_date));
      setAdmissionType(existingClaim.hospitalization.admission_type);
      setPrimaryDx(existingClaim.hospitalization.primary_diagnosis_code);
      setTotalBilled(existingClaim.financials.total_billed_amount);
    } else {
      setPatientId(metadata?.patients[0] ? String(metadata.patients[0].id) : "");
      setHospitalId(metadata?.hospitals[0] ? String(metadata.hospitals[0].id) : "");
      setAdmissionDate("");
      setDischargeDate("");
      setAdmissionType("emergency");
      setPrimaryDx("");
      setTotalBilled("");
    }
  }, [isOpen, existingClaim, metadata]);

  const handleSubmit = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setErrorMessage(null);

    if (!isEdit && (!patientId || !hospitalId)) {
      setErrorMessage("Patient and hospital references are required.");
      return;
    }
    if (!admissionDate || !dischargeDate) {
      setErrorMessage("Admission and discharge dates are required.");
      return;
    }
    if (dischargeDate < admissionDate) {
      setErrorMessage("Discharge date cannot precede admission date.");
      return;
    }
    if (!primaryDx.trim()) {
      setErrorMessage("Primary diagnosis code is required.");
      return;
    }
    const billedNum = Number(totalBilled);
    if (!totalBilled.trim() || Number.isNaN(billedNum) || billedNum < 0) {
      setErrorMessage("Total billed amount must be a valid non-negative number.");
      return;
    }

    const payload: Record<string, unknown> = {
      admission_date: `${admissionDate}T00:00:00Z`,
      discharge_date: `${dischargeDate}T00:00:00Z`,
      admission_type: admissionType,
      primary_diagnosis_code: primaryDx.trim().toUpperCase(),
      total_billed_amount: totalBilled.trim()
    };

    if (!isEdit) {
      payload.patient_id = Number(patientId);
      payload.hospital_id = Number(hospitalId);
    }

    setIsSubmitting(true);
    try {
      await onSubmit(payload);
      onClose();
    } catch (err) {
      setErrorMessage(
        err instanceof ApiError ? err.message : "Failed to save claim."
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title={isEdit ? `Edit Claim ${existingClaim?.claim_number}` : "New Hospitalization Claim"}
      description={
        isEdit
          ? "Update permitted hospitalization details. Audit history is preserved."
          : "Submit a new hospitalization insurance claim."
      }
    >
      <form onSubmit={(e) => void handleSubmit(e)} noValidate className="space-y-4">
        {errorMessage && (
          <div
            role="alert"
            className="rounded-lg border border-status-danger-border bg-status-danger-bg px-3.5 py-2.5 text-xs font-medium text-status-danger"
          >
            {errorMessage}
          </div>
        )}

        {!isEdit && (
          <div className="grid gap-3 sm:grid-cols-2">
            <Select
              label="Patient Reference"
              value={patientId}
              onChange={(e) => setPatientId(e.target.value)}
              options={(metadata?.patients ?? []).map((p) => ({
                value: String(p.id),
                label: `${p.external_patient_ref} (${p.region})`
              }))}
              placeholder="Select patient"
              required
            />
            <Select
              label="Hospital"
              value={hospitalId}
              onChange={(e) => setHospitalId(e.target.value)}
              options={(metadata?.hospitals ?? []).map((h) => ({
                value: String(h.id),
                label: h.name
              }))}
              placeholder="Select hospital"
              required
            />
          </div>
        )}

        <div className="grid gap-3 sm:grid-cols-2">
          <Input
            label="Admission Date"
            type="date"
            value={admissionDate}
            onChange={(e) => setAdmissionDate(e.target.value)}
            required
          />
          <Input
            label="Discharge Date"
            type="date"
            value={dischargeDate}
            onChange={(e) => setDischargeDate(e.target.value)}
            required
          />
        </div>

        <div className="grid gap-3 sm:grid-cols-2">
          <Select
            label="Admission Type"
            value={admissionType}
            onChange={(e) => setAdmissionType(e.target.value)}
            options={[
              { value: "emergency", label: "Emergency" },
              { value: "urgent", label: "Urgent" },
              { value: "elective", label: "Elective" }
            ]}
          />
          <Input
            label="Primary Diagnosis Code"
            placeholder="e.g. I21.9"
            value={primaryDx}
            onChange={(e) => setPrimaryDx(e.target.value)}
            required
          />
        </div>

        <Input
          label="Total Billed Amount ($)"
          type="number"
          step="0.01"
          min="0"
          placeholder="e.g. 45200.00"
          value={totalBilled}
          onChange={(e) => setTotalBilled(e.target.value)}
          required
        />

        <div className="flex items-center justify-end gap-3 pt-2">
          <Button variant="ghost" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" variant="primary" loading={isSubmitting}>
            {isEdit ? "Save Changes" : "Create Claim"}
          </Button>
        </div>
      </form>
    </Modal>
  );
}
