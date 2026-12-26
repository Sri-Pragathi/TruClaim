import { Link } from "react-router-dom";
import { TruClaimBrand } from "../components/brand";
import { Badge, Button, Card } from "../components/ui";
import { useAuth } from "../context/AuthContext";

export function AccessDeniedPage() {
  const { user } = useAuth();

  return (
    <div className="min-h-screen bg-surface-canvas flex items-center justify-center px-4 py-12">
      <Card variant="elevated" padding="lg" className="w-full max-w-md space-y-5 text-center">
        <div className="flex justify-center">
          <TruClaimBrand size="md" surface="light" showTagline={false} />
        </div>
        <div className="flex justify-center">
          <Badge variant="danger" size="md">
            403 — Access Denied
          </Badge>
        </div>
        <div className="space-y-2">
          <h1 className="font-heading text-2xl font-bold text-navy-900">
            Insufficient Permissions
          </h1>
          <p className="text-sm text-ink-secondary">
            Your current account{user ? ` (${user.role})` : ""} does not have
            authorization to view this area of TruClaim.
          </p>
        </div>
        <div className="flex flex-wrap items-center justify-center gap-3 pt-2">
          <Link to="/">
            <Button variant="primary">Return Home</Button>
          </Link>
          <Link to="/login">
            <Button variant="secondary">Account Status</Button>
          </Link>
        </div>
      </Card>
    </div>
  );
}
