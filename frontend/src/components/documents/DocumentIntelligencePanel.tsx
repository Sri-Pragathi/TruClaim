import { useCallback, useEffect, useState } from "react";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  Input,
  LoadingSpinner,
  SectionHeader,
  Select,
} from "../ui";
import { useAuth } from "../../context/AuthContext";
import {
  compareClaimDocuments,
  correctExtractedField,
  fetchClaimDocuments,
  fetchClaimInconsistencies,
  fetchDocumentDetail,
  markDocumentReviewed,
  resolveClaimInconsistency,
  runDocumentAiExtraction,
  runDocumentOcr,
  uploadClaimDocument,
  verifyExtractedField,
} from "../../services/documentService";
import type {
  ClaimDocumentItem,
  DocumentInconsistencyItem,
  ExtractedFieldItem,
} from "../../types/documents";

interface DocumentIntelligencePanelProps {
  claimId: number;
}

const DOC_TYPE_OPTIONS = [
  { value: "discharge_summary", label: "Discharge Summary" },
  { value: "itemized_bill", label: "Itemized Hospital Bill" },
  { value: "admission_record", label: "Admission Record" },
  { value: "diagnostic_report", label: "Diagnostic / Lab Report" },
  { value: "prescription", label: "Prescription" },
  { value: "insurance_policy", label: "Insurance Policy" },
  { value: "other", label: "Other Supporting Document" },
];

function statusVariant(
  status: string
): "neutral" | "success" | "warning" | "danger" | "gold" {
  switch (status) {
    case "verified":
    case "resolved":
      return "success";
    case "extracted":
    case "ocr_completed":
    case "corrected":
      return "gold";
    case "failed":
    case "rejected":
    case "Critical":
    case "High":
      return "danger";
    case "Medium":
      return "warning";
    default:
      return "neutral";
  }
}

export function DocumentIntelligencePanel({ claimId }: DocumentIntelligencePanelProps) {
  const { token } = useAuth();

  const [documents, setDocuments] = useState<ClaimDocumentItem[]>([]);
  const [selectedDoc, setSelectedDoc] = useState<ClaimDocumentItem | null>(null);
  const [inconsistencies, setInconsistencies] = useState<DocumentInconsistencyItem[]>([]);

  const [uploadType, setUploadType] = useState("discharge_summary");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);

  const [editingField, setEditingField] = useState<ExtractedFieldItem | null>(null);
  const [correctionValue, setCorrectionValue] = useState("");
  const [correctionReason, setCorrectionReason] = useState("");

  const [loading, setLoading] = useState(true);
  const [busyDocId, setBusyDocId] = useState<number | null>(null);
  const [uploading, setUploading] = useState(false);
  const [comparing, setComparing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    if (!token) return;
    setLoading(true);
    setError(null);
    try {
      const [docsRes, incRes] = await Promise.all([
        fetchClaimDocuments(token, claimId),
        fetchClaimInconsistencies(token, claimId),
      ]);
      setDocuments(Array.isArray(docsRes?.items) ? docsRes.items : []);
      setInconsistencies(Array.isArray(incRes?.items) ? incRes.items : []);
      const firstDoc = docsRes?.items?.[0];
      if (firstDoc && !selectedDoc) {
        const detail = await fetchDocumentDetail(token, claimId, firstDoc.id);
        setSelectedDoc(detail);
      }
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load claim document intelligence."
      );
    } finally {
      setLoading(false);
    }
  }, [token, claimId, selectedDoc]);

  useEffect(() => {
    void loadAll();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [claimId, token]);

  const handleSelectDocument = async (docId: number) => {
    if (!token) return;
    setError(null);
    try {
      const detail = await fetchDocumentDetail(token, claimId, docId);
      setSelectedDoc(detail);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load document details.");
    }
  };

  const handleUpload = async () => {
    if (!token || !selectedFile) return;
    setUploading(true);
    setError(null);
    setNotice(null);
    try {
      const uploaded = await uploadClaimDocument(token, claimId, selectedFile, uploadType);
      setSelectedFile(null);
      setSelectedDoc(uploaded);
      setNotice(`Uploaded '${uploaded.original_filename}'. Run OCR to extract text.`);
      const docsRes = await fetchClaimDocuments(token, claimId);
      setDocuments(Array.isArray(docsRes?.items) ? docsRes.items : []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Document upload failed.");
    } finally {
      setUploading(false);
    }
  };

  const handleRunOcr = async (docId: number) => {
    if (!token) return;
    setBusyDocId(docId);
    setError(null);
    setNotice(null);
    try {
      const updated = await runDocumentOcr(token, claimId, docId);
      setSelectedDoc(updated);
      setNotice(`OCR completed (${updated.page_count ?? 1} page(s)).`);
      const docsRes = await fetchClaimDocuments(token, claimId);
      setDocuments(Array.isArray(docsRes?.items) ? docsRes.items : []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "OCR processing failed.");
    } finally {
      setBusyDocId(null);
    }
  };

  const handleRunExtraction = async (docId: number) => {
    if (!token) return;
    setBusyDocId(docId);
    setError(null);
    setNotice(null);
    try {
      const updated = await runDocumentAiExtraction(token, claimId, docId);
      setSelectedDoc(updated);
      setNotice(
        "Gemini structured extraction completed on redacted OCR text. Fields require investigator verification."
      );
      const docsRes = await fetchClaimDocuments(token, claimId);
      setDocuments(Array.isArray(docsRes?.items) ? docsRes.items : []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gemini extraction failed.");
    } finally {
      setBusyDocId(null);
    }
  };

  const handleMarkReviewed = async (docId: number) => {
    if (!token) return;
    setBusyDocId(docId);
    setError(null);
    try {
      const updated = await markDocumentReviewed(token, claimId, docId);
      setSelectedDoc(updated);
      const docsRes = await fetchClaimDocuments(token, claimId);
      setDocuments(Array.isArray(docsRes?.items) ? docsRes.items : []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to mark document reviewed.");
    } finally {
      setBusyDocId(null);
    }
  };

  const handleVerifyField = async (fieldId: number, action: "verify" | "reject") => {
    if (!token || !selectedDoc) return;
    setError(null);
    try {
      await verifyExtractedField(token, claimId, fieldId, action);
      const updated = await fetchDocumentDetail(token, claimId, selectedDoc.id);
      setSelectedDoc(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Field verification failed.");
    }
  };

  const handleSaveCorrection = async () => {
    if (!token || !selectedDoc || !editingField) return;
    setError(null);
    try {
      await correctExtractedField(
        token,
        claimId,
        editingField.id,
        correctionValue,
        correctionReason
      );
      setEditingField(null);
      setCorrectionValue("");
      setCorrectionReason("");
      const updated = await fetchDocumentDetail(token, claimId, selectedDoc.id);
      setSelectedDoc(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Field correction failed.");
    }
  };

  const handleCompareDocuments = async () => {
    if (!token) return;
    setComparing(true);
    setError(null);
    try {
      const res = await compareClaimDocuments(token, claimId);
      setInconsistencies(res.items);
      setNotice(
        `Compared ${res.documents_compared} document(s): ${res.items.length} inconsistency finding(s).`
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Cross-document comparison failed.");
    } finally {
      setComparing(false);
    }
  };

  const handleResolveInconsistency = async (incId: number) => {
    if (!token) return;
    setError(null);
    try {
      await resolveClaimInconsistency(token, claimId, incId, "resolved", "Reviewed by investigator");
      const incRes = await fetchClaimInconsistencies(token, claimId);
      setInconsistencies(incRes.items);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to resolve inconsistency.");
    }
  };

  return (
    <Card className="space-y-5">
      <SectionHeader
        title="10. Document Intelligence (OCR + Gemini Extraction)"
        description="Upload hospitalization documents, run local OCR, extract structured fields with PII redaction, and verify cross-document consistency."
        actions={
          <Button
            type="button"
            size="sm"
            variant="secondary"
            onClick={() => void handleCompareDocuments()}
            disabled={comparing || documents.length === 0}
          >
            {comparing ? "Comparing..." : "Compare Documents"}
          </Button>
        }
      />

      {notice && (
        <div
          role="status"
          className="rounded-lg border border-gold-400/50 bg-amber-50 px-3 py-2 text-xs text-navy-900"
        >
          {notice}
        </div>
      )}

      {error && (
        <div
          role="alert"
          className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-800"
        >
          {error}
        </div>
      )}

      {/* Upload bar */}
      <div className="grid grid-cols-1 gap-3 rounded-xl border border-line-subtle bg-surface-muted/50 p-4 md:grid-cols-12">
        <div className="md:col-span-4">
          <Select
            label="Document Type"
            value={uploadType}
            onChange={(e) => setUploadType(e.target.value)}
            options={DOC_TYPE_OPTIONS}
          />
        </div>
        <div className="md:col-span-5">
          <label className="block text-xs font-medium text-ink-secondary mb-1">
            PDF or Image File (max 10 MB)
          </label>
          <input
            type="file"
            accept=".pdf,.png,.jpg,.jpeg,.webp"
            aria-label="Upload claim document file"
            onChange={(e) => setSelectedFile(e.target.files?.[0] ?? null)}
            className="block w-full rounded-lg border border-line-subtle bg-white px-3 py-1.5 text-xs text-ink-primary"
          />
        </div>
        <div className="flex items-end md:col-span-3">
          <Button
            type="button"
            variant="primary"
            onClick={() => void handleUpload()}
            disabled={uploading || !selectedFile}
            className="w-full"
          >
            {uploading ? "Uploading..." : "Upload Document"}
          </Button>
        </div>
      </div>

      {loading ? (
        <div className="py-8 flex justify-center">
          <LoadingSpinner label="Loading claim documents..." />
        </div>
      ) : documents.length === 0 ? (
        <EmptyState
          title="No Documents Uploaded"
          description="Upload synthetic discharge summaries, itemized bills, or admission records to run OCR and Gemini structured extraction."
        />
      ) : (
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
          {/* Document List */}
          <div className="space-y-2 lg:col-span-4">
            <p className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
              Claim Documents ({documents.length})
            </p>
            {documents.map((doc) => {
              const active = selectedDoc?.id === doc.id;
              return (
                <div
                  key={doc.id}
                  className={`rounded-xl border p-3 transition-colors ${
                    active ? "border-navy-900 bg-navy-50" : "border-line-subtle bg-white"
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <button
                      type="button"
                      onClick={() => void handleSelectDocument(doc.id)}
                      className="text-left font-medium text-sm text-navy-900 hover:underline"
                    >
                      {doc.original_filename}
                    </button>
                    <Badge variant={statusVariant(doc.processing_status)}>
                      {doc.processing_status}
                    </Badge>
                  </div>
                  <p className="mt-1 text-xs text-ink-secondary">
                    {doc.document_type} · {doc.page_count ?? "—"} page(s)
                  </p>
                  <div className="mt-2.5 flex flex-wrap gap-1.5">
                    <Button
                      type="button"
                      size="sm"
                      variant="secondary"
                      disabled={busyDocId === doc.id}
                      onClick={() => void handleRunOcr(doc.id)}
                    >
                      Run OCR
                    </Button>
                    <Button
                      type="button"
                      size="sm"
                      variant="gold"
                      disabled={busyDocId === doc.id}
                      onClick={() => void handleRunExtraction(doc.id)}
                    >
                      AI Extract
                    </Button>
                    <Button
                      type="button"
                      size="sm"
                      variant="ghost"
                      disabled={busyDocId === doc.id}
                      onClick={() => void handleMarkReviewed(doc.id)}
                    >
                      Mark Reviewed
                    </Button>
                  </div>
                </div>
              );
            })}
          </div>

          {/* Selected Document Details & Verification */}
          <div className="space-y-4 lg:col-span-8">
            {selectedDoc ? (
              <>
                <div className="rounded-xl border border-line-subtle bg-surface-muted/40 p-3 text-xs flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <span className="font-semibold text-navy-900">
                      {selectedDoc.original_filename}
                    </span>{" "}
                    · Engine: {selectedDoc.latest_extraction?.ocr_engine ?? "Not run"} · OCR
                    Confidence:{" "}
                    {selectedDoc.latest_extraction?.ocr_confidence != null
                      ? `${Math.round(selectedDoc.latest_extraction.ocr_confidence * 100)}%`
                      : "—"}
                  </div>
                  <Badge variant={statusVariant(selectedDoc.processing_status)}>
                    {selectedDoc.processing_status}
                  </Badge>
                </div>

                {/* Page-level OCR text */}
                {selectedDoc.pages && selectedDoc.pages.length > 0 && (
                  <div className="space-y-2">
                    <p className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
                      OCR Page Content ({selectedDoc.pages.length} page(s))
                    </p>
                    <div className="max-h-44 overflow-y-auto space-y-2">
                      {selectedDoc.pages.map((p) => (
                        <div
                          key={p.id}
                          className="rounded-lg border border-line-subtle bg-white p-2.5 text-xs"
                        >
                          <div className="flex justify-between font-semibold text-navy-900">
                            <span>Page {p.page_number}</span>
                            <span>
                              Confidence:{" "}
                              {p.ocr_confidence != null
                                ? `${Math.round(p.ocr_confidence * 100)}%`
                                : "—"}
                            </span>
                          </div>
                          <pre className="mt-1 whitespace-pre-wrap font-sans text-ink-secondary">
                            {p.normalized_text || "(No text detected)"}
                          </pre>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* Extracted Fields with Human Verification */}
                {selectedDoc.fields && selectedDoc.fields.length > 0 && (
                  <div className="space-y-2">
                    <p className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
                      Structured Extracted Fields (Unverified until Investigator Review)
                    </p>
                    <div className="overflow-x-auto rounded-xl border border-line-subtle">
                      <table className="min-w-full divide-y divide-line-subtle text-xs">
                        <thead className="bg-surface-muted text-left text-ink-secondary">
                          <tr>
                            <th className="px-3 py-2">Field</th>
                            <th className="px-3 py-2">Value</th>
                            <th className="px-3 py-2">Page</th>
                            <th className="px-3 py-2">Status</th>
                            <th className="px-3 py-2">Actions</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-line-subtle bg-white">
                          {selectedDoc.fields
                            .filter((f) => f.extracted_value !== null)
                            .map((f) => (
                              <tr key={f.id}>
                                <td className="px-3 py-2 font-medium text-navy-900">
                                  {f.field_category}.{f.field_name}
                                </td>
                                <td className="px-3 py-2 text-ink-primary">
                                  {f.extracted_value}
                                </td>
                                <td className="px-3 py-2 text-ink-secondary">
                                  {f.source_page ?? "—"}
                                </td>
                                <td className="px-3 py-2">
                                  <Badge variant={statusVariant(f.verification_status)}>
                                    {f.verification_status}
                                  </Badge>
                                </td>
                                <td className="px-3 py-2 space-x-1">
                                  <Button
                                    type="button"
                                    size="sm"
                                    variant="secondary"
                                    onClick={() => void handleVerifyField(f.id, "verify")}
                                  >
                                    Verify
                                  </Button>
                                  <Button
                                    type="button"
                                    size="sm"
                                    variant="ghost"
                                    onClick={() => {
                                      setEditingField(f);
                                      setCorrectionValue(f.extracted_value ?? "");
                                      setCorrectionReason("");
                                    }}
                                  >
                                    Correct
                                  </Button>
                                  <Button
                                    type="button"
                                    size="sm"
                                    variant="ghost"
                                    onClick={() => void handleVerifyField(f.id, "reject")}
                                  >
                                    Reject
                                  </Button>
                                </td>
                              </tr>
                            ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                )}

                {editingField && (
                  <div className="rounded-xl border border-gold-400 bg-amber-50/50 p-3 space-y-2">
                    <p className="text-xs font-semibold text-navy-900">
                      Correct Field: {editingField.field_name} (Original:{" "}
                      {editingField.original_value ?? "—"})
                    </p>
                    <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                      <Input
                        label="Corrected Value"
                        value={correctionValue}
                        onChange={(e) => setCorrectionValue(e.target.value)}
                      />
                      <Input
                        label="Reason for Correction"
                        value={correctionReason}
                        onChange={(e) => setCorrectionReason(e.target.value)}
                        placeholder="e.g. Verified against discharge page 2"
                      />
                    </div>
                    <div className="flex gap-2">
                      <Button
                        type="button"
                        size="sm"
                        variant="primary"
                        onClick={() => void handleSaveCorrection()}
                        disabled={!correctionReason.trim()}
                      >
                        Save Correction
                      </Button>
                      <Button
                        type="button"
                        size="sm"
                        variant="ghost"
                        onClick={() => setEditingField(null)}
                      >
                        Cancel
                      </Button>
                    </div>
                  </div>
                )}
              </>
            ) : (
              <p className="text-xs text-ink-muted">Select a document to inspect OCR and fields.</p>
            )}
          </div>
        </div>
      )}

      {/* Cross-Document Inconsistencies */}
      {inconsistencies.length > 0 && (
        <div className="space-y-2 border-t border-line-subtle pt-4">
          <p className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
            Cross-Document Inconsistency Findings ({inconsistencies.length})
          </p>
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            {inconsistencies.map((inc) => (
              <div
                key={inc.finding_uid}
                className="rounded-xl border border-line-subtle bg-surface-muted/40 p-3 space-y-2 text-xs"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-navy-900">{inc.finding_category}</span>
                  <div className="flex gap-1.5">
                    <Badge variant={statusVariant(inc.severity)}>{inc.severity}</Badge>
                    <Badge variant={statusVariant(inc.resolution_status)}>
                      {inc.resolution_status}
                    </Badge>
                  </div>
                </div>
                <p className="text-ink-secondary">{inc.explanation}</p>
                {inc.resolution_status === "open" && (
                  <Button
                    type="button"
                    size="sm"
                    variant="secondary"
                    onClick={() => void handleResolveInconsistency(inc.id)}
                  >
                    Mark Resolved
                  </Button>
                )}
              </div>
            ))}
          </div>
        </div>
      )}
    </Card>
  );
}
