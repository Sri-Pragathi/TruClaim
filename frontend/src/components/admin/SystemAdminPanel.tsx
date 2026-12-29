import { useCallback, useEffect, useState } from "react";
import { IntelligenceConfigTab } from "./IntelligenceConfigTab";
import {
  Badge,
  Button,
  Card,
  Input,
  LoadingSpinner,
  Modal,
  SectionHeader,
  Select,
} from "../ui";
import { useAuth } from "../../context/AuthContext";
import {
  exportAuditIntelligenceCsv,
  fetchAuditIntelligence,
  fetchManagedMLModels,
  fetchManagedRules,
  fetchSystemHealth,
  fetchSystemSettings,
  transitionMLModelLifecycle,
  updateRuleConfig,
  upsertSystemSetting,
} from "../../services/systemAdminService";
import type {
  AuditIntelligenceItem,
  ManagedMLModelItem,
  ManagedRuleItem,
  SystemHealthResponse,
  SystemSettingItem,
} from "../../types/systemAdmin";

function healthVariant(
  status: string
): "success" | "warning" | "danger" | "neutral" {
  switch (status) {
    case "Healthy":
      return "success";
    case "Degraded":
      return "warning";
    case "Unavailable":
      return "danger";
    default:
      return "neutral";
  }
}

export function SystemAdminPanel() {
  const { token } = useAuth();
  const [tab, setTab] = useState<"health" | "rules" | "models" | "intelligence" | "audit" | "settings">("health");

  const [health, setHealth] = useState<SystemHealthResponse | null>(null);
  const [rules, setRules] = useState<ManagedRuleItem[]>([]);
  const [models, setModels] = useState<ManagedMLModelItem[]>([]);
  const [audits, setAudits] = useState<AuditIntelligenceItem[]>([]);
  const [settings, setSettings] = useState<SystemSettingItem[]>([]);

  const [ruleSearch, setRuleSearch] = useState("");
  const [auditSearch, setAuditSearch] = useState("");
  const [auditRole, setAuditRole] = useState("");
  const [settingKey, setSettingKey] = useState("");
  const [settingValue, setSettingValue] = useState("");

  const [confirmAction, setConfirmAction] = useState<{
    title: string;
    description: string;
    onConfirm: () => Promise<void>;
  } | null>(null);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    if (!token) return;
    setLoading(true);
    setError(null);
    try {
      const [h, r, m, a, s] = await Promise.all([
        fetchSystemHealth(token),
        fetchManagedRules(token, { search: ruleSearch || undefined }),
        fetchManagedMLModels(token),
        fetchAuditIntelligence(token, {
          search: auditSearch || undefined,
          role: auditRole || undefined,
        }),
        fetchSystemSettings(token),
      ]);
      setHealth(h);
      setRules(r.items ?? []);
      setModels(m.items ?? []);
      setAudits(a.items ?? []);
      setSettings(s.items ?? []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load System Administration.");
    } finally {
      setLoading(false);
    }
  }, [token, ruleSearch, auditSearch, auditRole]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleSaveSetting = async () => {
    if (!token || !settingKey.trim()) return;
    setError(null);
    try {
      await upsertSystemSetting(token, {
        setting_key: settingKey,
        setting_value: settingValue,
      });
      setSettingKey("");
      setSettingValue("");
      setNotice("System setting saved.");
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save setting.");
    }
  };

  return (
    <div className="space-y-5">
      <Card className="flex flex-wrap items-center justify-between gap-3">
        <SectionHeader
          title="System Administration & Audit Intelligence"
          description="Monitor subsystem health, manage FWA rules & ML models, configure settings, and inspect immutable audit logs."
        />
        <div className="flex flex-wrap gap-1.5">
          {(["health", "rules", "models", "intelligence", "audit", "settings"] as const).map((t) => (
            <Button
              key={t}
              type="button"
              size="sm"
              variant={tab === t ? "primary" : "secondary"}
              onClick={() => setTab(t)}
            >
              {t === "health"
                ? "Service Health"
                : t === "rules"
                ? "Rule Engine"
                : t === "models"
                ? "ML Registry"
                : t === "intelligence"
                ? "Unified Scoring"
                : t === "audit"
                ? "Audit Intelligence"
                : "Configuration"}
            </Button>
          ))}
        </div>
      </Card>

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
        <Card className="flex justify-center py-12">
          <LoadingSpinner label="Loading administration telemetry..." />
        </Card>
      ) : (
        <>
          {tab === "health" && health && (
            <Card className="space-y-4">
              <SectionHeader title="Subsystem Health" description={`Checked at ${health.checked_at}`} />
              <div className="grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-3">
                {health.services.map((svc) => (
                  <div key={svc.name} className="rounded-xl border border-line-subtle p-3.5 space-y-1.5">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-display text-sm font-semibold text-navy-900">
                        {svc.name}
                      </span>
                      <Badge variant={healthVariant(svc.status)}>{svc.status}</Badge>
                    </div>
                    <p className="text-xs text-ink-secondary">{svc.detail}</p>
                    <p className="text-[11px] text-ink-muted">
                      {svc.verified ? "Verified live check" : "Configuration status"}
                    </p>
                  </div>
                ))}
              </div>
              {health.warnings.length > 0 && (
                <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900 space-y-1">
                  <p className="font-semibold">Operational Warnings</p>
                  {health.warnings.map((w, i) => (
                    <p key={i}>• {w}</p>
                  ))}
                </div>
              )}
            </Card>
          )}

          {tab === "rules" && (
            <Card className="space-y-4">
              <SectionHeader
                title={`Detection Rules (${rules.length})`}
                actions={
                  <Input
                    label="Search Rules"
                    value={ruleSearch}
                    onChange={(e) => setRuleSearch(e.target.value)}
                    placeholder="Filter by ID or name"
                  />
                }
              />
              <div className="space-y-2">
                {rules.map((r) => (
                  <div
                    key={r.rule_id}
                    className="rounded-xl border border-line-subtle p-3 flex flex-wrap items-center justify-between gap-3 text-xs"
                  >
                    <div>
                      <p className="font-semibold text-navy-900">
                        {r.rule_id} — {r.name} (v{r.version}, cfg v{r.config_version})
                      </p>
                      <p className="text-ink-secondary">{r.description}</p>
                    </div>
                    <div className="flex items-center gap-2">
                      <Badge variant={r.enabled ? "success" : "neutral"}>
                        {r.enabled ? "Enabled" : "Disabled"}
                      </Badge>
                      <Button
                        type="button"
                        size="sm"
                        variant="secondary"
                        onClick={() =>
                          setConfirmAction({
                            title: `${r.enabled ? "Disable" : "Enable"} Rule ${r.rule_id}`,
                            description: `Confirm ${r.enabled ? "disabling" : "enabling"} detection rule ${r.name}?`,
                            onConfirm: async () => {
                              await updateRuleConfig(token!, r.rule_id, {
                                enabled: !r.enabled,
                                reason: "Admin dashboard toggle",
                              });
                              setNotice(`Updated rule ${r.rule_id}.`);
                              await loadAll();
                            },
                          })
                        }
                      >
                        {r.enabled ? "Disable" : "Enable"}
                      </Button>
                    </div>
                  </div>
                ))}
              </div>
            </Card>
          )}

          {tab === "models" && (
            <Card className="space-y-4">
              <SectionHeader title={`ML Model Registry (${models.length})`} />
              {models.length === 0 ? (
                <p className="text-xs text-ink-secondary">No ML models registered yet.</p>
              ) : (
                <div className="space-y-2">
                  {models.map((m) => (
                    <div
                      key={m.id}
                      className="rounded-xl border border-line-subtle p-3 flex flex-wrap items-center justify-between gap-3 text-xs"
                    >
                      <div>
                        <p className="font-semibold text-navy-900">
                          {m.model_name} ({m.version}) · {m.algorithm}
                        </p>
                        <p className="text-ink-secondary">
                          Lifecycle: {m.lifecycle_status} · Artifact: {m.integrity_status}
                        </p>
                      </div>
                      <div className="flex gap-1.5">
                        <Button
                          type="button"
                          size="sm"
                          variant="secondary"
                          onClick={async () => {
                            await transitionMLModelLifecycle(token!, m.id, "verify");
                            setNotice(`Verified artifact for ${m.version}.`);
                            await loadAll();
                          }}
                        >
                          Verify
                        </Button>
                        {!m.is_active && m.lifecycle_status !== "retired" && (
                          <Button
                            type="button"
                            size="sm"
                            variant="primary"
                            onClick={() =>
                              setConfirmAction({
                                title: `Activate Model ${m.version}`,
                                description: "Activate this verified Isolation Forest model?",
                                onConfirm: async () => {
                                  await transitionMLModelLifecycle(token!, m.id, "activate");
                                  setNotice(`Activated model ${m.version}.`);
                                  await loadAll();
                                },
                              })
                            }
                          >
                            Activate
                          </Button>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </Card>
          )}

          {tab === "audit" && (
            <Card className="space-y-4">
              <SectionHeader
                title="Audit Intelligence"
                description="Append-only security and administrative audit trail."
                actions={
                  <Button
                    type="button"
                    size="sm"
                    variant="gold"
                    onClick={() => void exportAuditIntelligenceCsv(token!)}
                  >
                    Export CSV
                  </Button>
                }
              />
              <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                <Input
                  label="Search Audit Events"
                  value={auditSearch}
                  onChange={(e) => setAuditSearch(e.target.value)}
                  placeholder="Action, resource, or details"
                />
                <Select
                  label="Actor Role"
                  value={auditRole}
                  onChange={(e) => setAuditRole(e.target.value)}
                  options={[
                    { value: "", label: "All Roles" },
                    { value: "admin", label: "Admin" },
                    { value: "investigator", label: "Investigator" },
                  ]}
                />
              </div>
              <div className="overflow-x-auto">
                <table className="min-w-full divide-y divide-line-subtle text-xs">
                  <thead className="bg-surface-muted text-left text-ink-secondary">
                    <tr>
                      <th className="px-2.5 py-2">Action</th>
                      <th className="px-2.5 py-2">Resource</th>
                      <th className="px-2.5 py-2">Role</th>
                      <th className="px-2.5 py-2">Timestamp</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-line-subtle">
                    {audits.map((a) => (
                      <tr key={a.id}>
                        <td className="px-2.5 py-2 font-medium text-navy-900">{a.action}</td>
                        <td className="px-2.5 py-2">
                          {a.resource_type} {a.resource_id ? `#${a.resource_id}` : ""}
                        </td>
                        <td className="px-2.5 py-2">{a.actor_role ?? "system"}</td>
                        <td className="px-2.5 py-2 text-ink-muted">{a.created_at}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          )}

          {tab === "intelligence" && <IntelligenceConfigTab />}

          {tab === "settings" && (
            <Card className="space-y-4">
              <SectionHeader title="Operational Configuration" description="Manage non-secret system settings." />
              <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
                <Input label="Setting Key" value={settingKey} onChange={(e) => setSettingKey(e.target.value)} />
                <Input label="Setting Value" value={settingValue} onChange={(e) => setSettingValue(e.target.value)} />
                <div className="flex items-end">
                  <Button type="button" variant="primary" onClick={() => void handleSaveSetting()}>
                    Save Setting
                  </Button>
                </div>
              </div>
              <ul className="divide-y divide-line-subtle text-xs">
                {settings.map((s) => (
                  <li key={s.id} className="py-2 flex justify-between">
                    <span className="font-medium text-navy-900">{s.setting_key}</span>
                    <span className="text-ink-secondary">{s.setting_value}</span>
                  </li>
                ))}
              </ul>
            </Card>
          )}
        </>
      )}

      <Modal
        isOpen={confirmAction !== null}
        onClose={() => setConfirmAction(null)}
        title={confirmAction?.title ?? "Confirm Action"}
        description={confirmAction?.description ?? ""}
        footer={
          <>
            <Button variant="ghost" onClick={() => setConfirmAction(null)}>
              Cancel
            </Button>
            <Button
              variant="primary"
              onClick={async () => {
                if (confirmAction) {
                  try {
                    await confirmAction.onConfirm();
                  } catch (err) {
                    setError(err instanceof Error ? err.message : "Action failed.");
                  }
                }
                setConfirmAction(null);
              }}
            >
              Confirm
            </Button>
          </>
        }
      >
        <p className="text-sm text-ink-secondary">
          This administrative change will be recorded in the immutable audit log.
        </p>
      </Modal>
    </div>
  );
}
