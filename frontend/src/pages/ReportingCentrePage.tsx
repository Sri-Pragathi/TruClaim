import { useCallback, useEffect, useState } from "react";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  Input,
  LoadingSpinner,
  PageHeader,
  SectionHeader,
  Select,
} from "../components/ui";
import { useAuth } from "../context/AuthContext";
import {
  createReportTemplate,
  deleteReportTemplate,
  downloadReportFile,
  duplicateReportTemplate,
  fetchReportCategories,
  fetchReportHistory,
  fetchReportTemplates,
  generateReport,
  previewReport,
  runReportTemplate,
} from "../services/reportingService";
import type {
  GeneratedReportItem,
  ReportCategoryItem,
  ReportFormat,
  ReportPreviewData,
  ReportTemplateItem,
} from "../types/reporting";

export function ReportingCentrePage() {
  const { token } = useAuth();

  const [categories, setCategories] = useState<ReportCategoryItem[]>([]);
  const [selectedCategory, setSelectedCategory] = useState("claim_reports");
  const [outputFormat, setOutputFormat] = useState<ReportFormat>("pdf");
  const [rangeFilter, setRangeFilter] = useState("30d");
  const [riskFilter, setRiskFilter] = useState("");
  const [claimIdFilter, setClaimIdFilter] = useState("");

  const [templateName, setTemplateName] = useState("");
  const [preview, setPreview] = useState<ReportPreviewData | null>(null);
  const [history, setHistory] = useState<GeneratedReportItem[]>([]);
  const [templates, setTemplates] = useState<ReportTemplateItem[]>([]);

  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    if (!token) return;
    setLoading(true);
    setError(null);
    try {
      const [catRes, histRes, tplRes] = await Promise.all([
        fetchReportCategories(token),
        fetchReportHistory(token),
        fetchReportTemplates(token),
      ]);
      const cats = catRes.categories ?? [];
      setCategories(cats);
      if (cats.length > 0 && !cats.some((c) => c.id === selectedCategory)) {
        setSelectedCategory(cats[0]!.id);
      }
      setHistory(histRes.items ?? []);
      setTemplates(tplRes.items ?? []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load Reporting Centre.");
    } finally {
      setLoading(false);
    }
  }, [token, selectedCategory]);

  useEffect(() => {
    void loadAll();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token]);

  const buildFilters = () => ({
    range: rangeFilter,
    ...(riskFilter ? { risk_category: riskFilter } : {}),
    ...(claimIdFilter.trim() ? { claim_id: Number(claimIdFilter) } : {}),
  });

  const handlePreview = async () => {
    if (!token) return;
    setBusy(true);
    setError(null);
    try {
      const data = await previewReport(token, {
        category: selectedCategory,
        filters: buildFilters(),
      });
      setPreview(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Preview failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleGenerate = async () => {
    if (!token) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const rec = await generateReport(token, {
        category: selectedCategory,
        output_format: outputFormat,
        filters: buildFilters(),
      });
      setNotice(`Generated ${rec.report_uid} (${rec.output_format.toUpperCase()}, ${rec.row_count} row(s)).`);
      const histRes = await fetchReportHistory(token);
      setHistory(histRes.items ?? []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Report generation failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleSaveTemplate = async () => {
    if (!token || !templateName.trim()) return;
    setError(null);
    try {
      await createReportTemplate(token, {
        name: templateName,
        category: selectedCategory,
        output_format: outputFormat,
        filters: buildFilters(),
      });
      setTemplateName("");
      const tplRes = await fetchReportTemplates(token);
      setTemplates(tplRes.items ?? []);
      setNotice("Saved report template.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save template.");
    }
  };

  const handleRunTemplate = async (tplId: number) => {
    if (!token) return;
    setBusy(true);
    setError(null);
    try {
      const rec = await runReportTemplate(token, tplId);
      setNotice(`Executed template -> ${rec.report_uid}.`);
      const histRes = await fetchReportHistory(token);
      setHistory(histRes.items ?? []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Template execution failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleDuplicateTemplate = async (tplId: number) => {
    if (!token) return;
    try {
      await duplicateReportTemplate(token, tplId);
      const tplRes = await fetchReportTemplates(token);
      setTemplates(tplRes.items ?? []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to duplicate template.");
    }
  };

  const handleDeleteTemplate = async (tplId: number) => {
    if (!token) return;
    try {
      await deleteReportTemplate(token, tplId);
      const tplRes = await fetchReportTemplates(token);
      setTemplates(tplRes.items ?? []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete template.");
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Reporting & Export Centre"
        subtitle="Generate traceable PDF, CSV, and Excel XLSX reports from authorized TruClaim records."
      />

      {notice && (
        <div role="status" className="rounded-xl border border-gold-400/50 bg-amber-50 px-4 py-2.5 text-sm text-navy-900">
          {notice}
        </div>
      )}
      {error && (
        <div role="alert" className="rounded-xl border border-red-200 bg-red-50 px-4 py-2.5 text-sm text-red-800">
          {error}
        </div>
      )}

      {loading ? (
        <Card className="flex justify-center py-14">
          <LoadingSpinner label="Loading Reporting Centre..." />
        </Card>
      ) : (
        <>
          {/* Category Cards */}
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
            {categories.map((cat) => {
              const active = cat.id === selectedCategory;
              return (
                <button
                  key={cat.id}
                  type="button"
                  onClick={() => setSelectedCategory(cat.id)}
                  className={`rounded-xl border p-3 text-left transition-colors ${
                    active
                      ? "border-navy-900 bg-navy-50"
                      : "border-line-subtle bg-white hover:border-navy-900/40"
                  }`}
                >
                  <p className="font-display text-xs font-semibold text-navy-900">
                    {cat.title}
                  </p>
                  {cat.admin_only && (
                    <Badge variant="gold" className="mt-1.5">
                      Admin
                    </Badge>
                  )}
                </button>
              );
            })}
          </div>

          {/* Report Builder & Filters */}
          <Card className="space-y-4">
            <SectionHeader title="Report Builder" description="Configure filters, preview live records, or export PDF / CSV / XLSX." />
            <div className="grid grid-cols-1 gap-3 md:grid-cols-4">
              <Select
                label="Time Range"
                value={rangeFilter}
                onChange={(e) => setRangeFilter(e.target.value)}
                options={[
                  { value: "7d", label: "Last 7 days" },
                  { value: "30d", label: "Last 30 days" },
                  { value: "90d", label: "Last 90 days" },
                  { value: "12m", label: "Last 12 months" },
                  { value: "all", label: "All Time" },
                ]}
              />
              <Select
                label="Risk Category"
                value={riskFilter}
                onChange={(e) => setRiskFilter(e.target.value)}
                options={[
                  { value: "", label: "All Risk Levels" },
                  { value: "Low", label: "Low" },
                  { value: "Medium", label: "Medium" },
                  { value: "High", label: "High" },
                  { value: "Critical", label: "Critical" },
                ]}
              />
              <Input
                label="Claim ID (optional)"
                value={claimIdFilter}
                onChange={(e) => setClaimIdFilter(e.target.value)}
                placeholder="e.g. 12"
              />
              <Select
                label="Export Format"
                value={outputFormat}
                onChange={(e) => setOutputFormat(e.target.value as ReportFormat)}
                options={[
                  { value: "pdf", label: "PDF (Printable)" },
                  { value: "csv", label: "CSV (UTF-8)" },
                  { value: "xlsx", label: "Excel XLSX" },
                ]}
              />
            </div>

            <div className="flex flex-wrap items-end justify-between gap-3 pt-2">
              <div className="flex flex-wrap gap-2">
                <Button type="button" variant="secondary" disabled={busy} onClick={() => void handlePreview()}>
                  Preview Report
                </Button>
                <Button type="button" variant="primary" disabled={busy} onClick={() => void handleGenerate()}>
                  Generate & Export
                </Button>
              </div>
              <div className="flex items-end gap-2">
                <Input
                  label="Save as Template"
                  value={templateName}
                  onChange={(e) => setTemplateName(e.target.value)}
                  placeholder="Template name"
                />
                <Button
                  type="button"
                  variant="gold"
                  disabled={!templateName.trim()}
                  onClick={() => void handleSaveTemplate()}
                >
                  Save Template
                </Button>
              </div>
            </div>
          </Card>

          {/* Preview */}
          {preview && (
            <Card className="space-y-3">
              <SectionHeader title={preview.title} description={`Generated ${preview.generated_at} · ${preview.rows.length} row(s)`} />
              {preview.rows.length === 0 ? (
                <EmptyState title="No Matching Records" description="No authorized records matched the selected report filters." />
              ) : (
                <div className="overflow-x-auto rounded-xl border border-line-subtle">
                  <table className="min-w-full divide-y divide-line-subtle text-xs">
                    <thead className="bg-surface-muted text-left text-ink-secondary">
                      <tr>
                        {preview.columns.map((c) => (
                          <th key={c} className="px-3 py-2">{c}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-line-subtle bg-white">
                      {preview.rows.slice(0, 20).map((row, ridx) => (
                        <tr key={ridx}>
                          {row.map((cell, cidx) => (
                            <td key={cidx} className="px-3 py-2 text-ink-primary">
                              {String(cell ?? "")}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
              <p className="text-xs text-ink-secondary">{preview.integrity_notice}</p>
            </Card>
          )}

          {/* Templates & History */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <Card className="space-y-3">
              <SectionHeader title={`Saved Templates (${templates.length})`} />
              {templates.length === 0 ? (
                <p className="text-xs text-ink-secondary">No saved templates yet.</p>
              ) : (
                <ul className="divide-y divide-line-subtle text-xs">
                  {templates.map((t) => (
                    <li key={t.id} className="py-2.5 flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <p className="font-semibold text-navy-900">{t.name}</p>
                        <p className="text-ink-secondary">
                          {t.category} · {t.output_format.toUpperCase()}
                        </p>
                      </div>
                      <div className="flex gap-1.5">
                        <Button type="button" size="sm" variant="secondary" onClick={() => void handleRunTemplate(t.id)}>
                          Re-run
                        </Button>
                        <Button type="button" size="sm" variant="ghost" onClick={() => void handleDuplicateTemplate(t.id)}>
                          Duplicate
                        </Button>
                        <Button type="button" size="sm" variant="ghost" onClick={() => void handleDeleteTemplate(t.id)}>
                          Delete
                        </Button>
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </Card>

            <Card className="space-y-3">
              <SectionHeader title={`Report Generation History (${history.length})`} />
              {history.length === 0 ? (
                <p className="text-xs text-ink-secondary">No reports generated yet.</p>
              ) : (
                <ul className="divide-y divide-line-subtle text-xs">
                  {history.map((h) => (
                    <li key={h.id} className="py-2.5 flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <p className="font-semibold text-navy-900">
                          {h.report_uid} · {h.output_format.toUpperCase()}
                        </p>
                        <p className="text-ink-secondary">
                          {h.category} · {h.row_count} row(s) · {h.generated_by_name}
                        </p>
                      </div>
                      <div className="flex items-center gap-2">
                        <Badge variant={h.status === "completed" ? "success" : "danger"}>
                          {h.status}
                        </Badge>
                        {h.status === "completed" && (
                          <Button
                            type="button"
                            size="sm"
                            variant="primary"
                            onClick={() =>
                              void downloadReportFile(
                                token!,
                                h.id,
                                `${h.category}_${h.report_uid}.${h.output_format}`
                              )
                            }
                          >
                            Download
                          </Button>
                        )}
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          </div>
        </>
      )}
    </div>
  );
}
