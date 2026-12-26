import { Badge, Card, PageHeader } from "../components/ui";
import { useAuth } from "../context/AuthContext";

interface ProtectedAreaPlaceholderPageProps {
  area: "admin" | "investigator";
}

export function ProtectedAreaPlaceholderPage({
  area
}: ProtectedAreaPlaceholderPageProps) {
  const { user, permissions } = useAuth();
  const isAdmin = area === "admin";

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="RBAC Protected Route"
        title={isAdmin ? "Administrative Workspace" : "Investigator Workspace"}
        subtitle={
          isAdmin
            ? "Role-protected administrative boundary (full dashboard arrives in Phase 6)."
            : "Role-protected investigator boundary (full dashboard arrives in Phase 7)."
        }
        actions={
          <Badge variant={isAdmin ? "navy" : "gold"} size="md">
            Role: {user?.role ?? area}
          </Badge>
        }
      />

      <Card className="space-y-3">
        <p className="text-sm font-medium text-navy-900">
          Granted Permissions ({permissions.length})
        </p>
        <div className="flex flex-wrap gap-2">
          {permissions.map((perm) => (
            <Badge key={perm} variant="blue">
              {perm}
            </Badge>
          ))}
        </div>
      </Card>
    </div>
  );
}
