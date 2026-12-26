import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis
} from "recharts";
import { Card, EmptyState, SectionHeader } from "../ui";
import type {
  ClaimTrendPoint,
  DetectionOverviewPoint,
  InvestigationWorkloadPoint,
  RiskDistributionPoint
} from "../../types/admin";

const RISK_COLORS: Record<string, string> = {
  Low: "#15803D",
  Medium: "#B45309",
  High: "#C2410C",
  Critical: "#B91C1C"
};

export function ClaimTrendsChart({ data }: { data: ClaimTrendPoint[] }) {
  return (
    <Card className="space-y-4">
      <SectionHeader
        title="Claim Trends"
        description="Daily hospitalization claim submissions and flagged items."
      />
      {data.length === 0 ? (
        <EmptyState
          title="No Claim Trend Data Yet"
          description="Hospitalization claim volume trends will appear here once claims are ingested."
        />
      ) : (
        <div className="h-64 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={data} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
              <XAxis dataKey="date" tick={{ fontSize: 11, fill: "#435772" }} />
              <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "#435772" }} />
              <Tooltip />
              <Area
                type="monotone"
                dataKey="claims"
                name="Total Claims"
                stroke="#1D63C7"
                fill="#E7F0FC"
                strokeWidth={2}
              />
              <Area
                type="monotone"
                dataKey="flagged"
                name="Flagged"
                stroke="#B88F35"
                fill="#F8F1DE"
                strokeWidth={2}
              />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      )}
    </Card>
  );
}

export function RiskDistributionChart({ data }: { data: RiskDistributionPoint[] }) {
  const hasData = data.some((d) => d.count > 0);

  return (
    <Card className="space-y-4">
      <SectionHeader
        title="Risk Category Distribution"
        description="Assessed claims grouped by Low, Medium, High, and Critical."
      />
      {!hasData ? (
        <EmptyState
          title="No Risk Assessments Yet"
          description="Risk distribution across Low, Medium, High, and Critical will populate once claims are assessed."
        />
      ) : (
        <div className="h-64 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
              <XAxis dataKey="category" tick={{ fontSize: 12, fill: "#0F213A" }} />
              <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "#435772" }} />
              <Tooltip />
              <Bar dataKey="count" name="Claims" radius={[6, 6, 0, 0]}>
                {data.map((entry) => (
                  <Cell
                    key={entry.category}
                    fill={RISK_COLORS[entry.category] ?? "#1D63C7"}
                  />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
    </Card>
  );
}

export function DetectionOverviewChart({
  data
}: {
  data: DetectionOverviewPoint[];
}) {
  const hasData = data.some((d) => d.count > 0);

  return (
    <Card className="space-y-4">
      <SectionHeader
        title="Fraud Detection Overview"
        description="Signals emitted across Rule, ML, Anomaly, and Graph engines."
      />
      {!hasData ? (
        <EmptyState
          title="No Detection Signals Recorded"
          description="Signals from Rule, ML, Anomaly, and Graph engines will appear once detection runs."
        />
      ) : (
        <div className="h-64 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
              <XAxis dataKey="engine" tick={{ fontSize: 12, fill: "#0F213A" }} />
              <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "#435772" }} />
              <Tooltip />
              <Bar dataKey="count" name="Signals" fill="#0F213A" radius={[6, 6, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
    </Card>
  );
}

export function InvestigationWorkloadChart({
  data
}: {
  data: InvestigationWorkloadPoint[];
}) {
  const hasData = data.some((d) => d.count > 0);

  return (
    <Card className="space-y-4">
      <SectionHeader
        title="Investigation Workload"
        description="Active and closed hospitalization investigations by status."
      />
      {!hasData ? (
        <EmptyState
          title="No Active Investigations"
          description="Investigation workload metrics will display once cases are opened."
        />
      ) : (
        <div className="h-64 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
              <XAxis dataKey="status" tick={{ fontSize: 11, fill: "#0F213A" }} />
              <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "#435772" }} />
              <Tooltip />
              <Bar dataKey="count" name="Cases" fill="#B88F35" radius={[6, 6, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
    </Card>
  );
}
