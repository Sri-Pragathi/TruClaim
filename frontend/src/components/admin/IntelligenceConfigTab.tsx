import { useCallback, useEffect, useState } from "react";
import { useAuth } from "../../context/AuthContext";
import {
  fetchIntelligenceAdminOverview,
  rollbackIntelligenceConfig,
  updateIntelligenceConfig
} from "../../services/unifiedIntelligenceService";
import type { IntelligenceAdminOverview } from "../../types/unifiedIntelligence";
import { Badge, Button, Card, Input, LoadingSpinner, SectionHeader } from "../ui";

export function IntelligenceConfigTab() {
  const { token } = useAuth();
  const [overview, setOverview] = useState<IntelligenceAdminOverview | null>(null);
  const [weights, setWeights] = useState<Record<string, number>>({});
  const [thresholds, setThresholds] = useState<Record<string, number>>({});
  const [reason, setReason] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadOverview = useCallback(async () => {
    if (!token) return;
    setLoading(true);
    setError(null);
    try {
      const data = await fetchIntelligenceAdminOverview(token);
      setOverview(data);
      setWeights(data.active_config.weights);
      setThresholds(data.active_config.thresholds);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load intelligence configuration."
      );
    } finally {
      setLoading(false);
    }
  }, [token]);

  useEffect(() => {
    void loadOverview();
  }, [loadOverview]);

  const handleSave = async () => {
    if (!token) return;
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      const updated = await updateIntelligenceConfig(token, {
        weights,
        thresholds,
        reason: reason || "Admin weight/threshold update"
      });
      setNotice(`Saved intelligence configuration v${updated.version}.`);
      setReason("");
      await loadOverview();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update configuration.");
    } finally {
      setSaving(false);
    }
  };

  const handleRollback = async (version: number) => {
    if (!token) return;
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      const rolled = await rollbackIntelligenceConfig(
        token,
        version,
        `Rollback to v${version}`
      );
      setNotice(`Rolled back to configuration v${version} (now v${rolled.version}).`);
      await loadOverview();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Rollback failed.");
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <Card className="flex justify-center py-12">
        <LoadingSpinner label="Loading unified intelligence settings..." />
      </Card>
    );
  }

  if (!overview) return null;

  return (
    <div className="space-y-4">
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

      <Card className="space-y-4">
        <SectionHeader
          title={`Unified Scoring Methodology (${overview.methodology_version})`}
          description={overview.active_config.methodology_notes}
          actions={<Badge variant="gold">Active Config v{overview.active_config.version}</Badge>}
        />

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3 text-xs">
          <div className="rounded-xl border border-line-subtle bg-surface-muted p-3">
            <p className="text-ink-muted">Total Unified Assessments</p>
            <p className="font-display text-xl font-bold text-navy-900">
              {overview.statistics.total_assessments}
            </p>
          </div>
          <div className="rounded-xl border border-line-subtle bg-surface-muted p-3">
            <p className="text-ink-muted">Partial / Engine-Failure Assessments</p>
            <p className="font-display text-xl font-bold text-navy-900">
              {overview.statistics.partial_or_failed_engine_assessments}
            </p>
          </div>
          <div className="rounded-xl border border-line-subtle bg-surface-muted p-3">
            <p className="text-ink-muted">Active ML Models / Graph Runs</p>
            <p className="font-display text-xl font-bold text-navy-900">
              {overview.engine_availability.active_ml_models_count ?? 0} /{" "}
              {overview.engine_availability.graph_runs_count ?? 0}
            </p>
          </div>
        </div>
      </Card>

      <Card className="space-y-4">
        <SectionHeader
          title="Aggregation Weights & Risk Thresholds"
          description="Weights must sum to 1.00. Thresholds must satisfy 0 < Medium < High < Critical <= 100."
        />
        <div className="grid grid-cols-2 gap-3 md:grid-cols-3">
          {Object.entries(weights).map(([key, val]) => (
            <Input
              key={key}
              label={`Weight: ${key}`}
              type="number"
              step="0.01"
              value={String(val)}
              onChange={(e) =>
                setWeights((prev) => ({ ...prev, [key]: Number(e.target.value) }))
              }
            />
          ))}
        </div>

        <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
          {(["Medium", "High", "Critical", "overlap_dampening"] as const).map((k) => (
            <Input
              key={k}
              label={k === "overlap_dampening" ? "Overlap Dampening" : `${k} Min Score`}
              type="number"
              step={k === "overlap_dampening" ? "0.05" : "1"}
              value={String(thresholds[k] ?? 0)}
              onChange={(e) =>
                setThresholds((prev) => ({ ...prev, [k]: Number(e.target.value) }))
              }
            />
          ))}
        </div>

        <div className="flex flex-wrap items-end gap-3">
          <div className="flex-1 min-w-[220px]">
            <Input
              label="Change Reason"
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              placeholder="Document reason for audit log"
            />
          </div>
          <Button variant="primary" loading={saving} onClick={() => void handleSave()}>
            Save New Config Version
          </Button>
        </div>
      </Card>

      <Card className="space-y-3">
        <SectionHeader title="Configuration Version History" />
        <div className="space-y-2 text-xs">
          {overview.config_history.map((cfg) => (
            <div
              key={cfg.version}
              className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-line-subtle p-3"
            >
              <div>
                <span className="font-semibold text-navy-900">v{cfg.version}</span>{" "}
                {cfg.is_active && <Badge size="sm" variant="gold">Active</Badge>}
                <span className="ml-2 text-ink-secondary">{cfg.change_reason}</span>
              </div>
              {!cfg.is_active && (
                <Button
                  size="sm"
                  variant="secondary"
                  disabled={saving}
                  onClick={() => void handleRollback(cfg.version)}
                >
                  Rollback to v{cfg.version}
                </Button>
              )}
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}
