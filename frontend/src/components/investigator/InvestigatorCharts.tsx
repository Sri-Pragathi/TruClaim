import {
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
  AssignedRiskPoint,
  InvestigationProgressPoint
} from "../../types/investigator";

const RISK_COLORS: Record<string, string> = {
  Low: "#15803D",
  Medium: "#B45309",
  High: "#C2410C",
  Critical: "#B91C1C"
};

export function InvestigationProgressChart({
  data
}: {
  data: InvestigationProgressPoint[];
}) {
  const hasData = data.some((d) => d.count > 0);

  return (
    <Card className="space-y-4">
      <SectionHeader
        title="Investigation Progress"
        description="Your assigned cases grouped by current workflow stage."
      />
      {!hasData ? (
        <EmptyState
          title="No Assigned Investigations Yet"
          description="Your investigation stage breakdown will populate once claims are assigned to you."
        />
      ) : (
        <div className="h-64 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
              <XAxis dataKey="status" tick={{ fontSize: 11, fill: "#0F213A" }} />
              <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "#435772" }} />
              <Tooltip />
              <Bar dataKey="count" name="Assigned Cases" fill="#1D63C7" radius={[6, 6, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
    </Card>
  );
}

export function AssignedRiskChart({ data }: { data: AssignedRiskPoint[] }) {
  const hasData = data.some((d) => d.count > 0);

  return (
    <Card className="space-y-4">
      <SectionHeader
        title="Assigned Risk Breakdown"
        description="Risk classification across claims currently in your queue."
      />
      {!hasData ? (
        <EmptyState
          title="No Assessed Assigned Claims"
          description="Risk tiers for your assigned hospitalization claims will appear here."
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
