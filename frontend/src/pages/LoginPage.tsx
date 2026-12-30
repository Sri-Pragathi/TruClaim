import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  Badge,
  Button,
  Divider,
  Input,
  StatusIndicator
} from "../components/ui";
import { useAuth } from "../context/AuthContext";
import { AuthExecutiveLayout } from "../layouts/AuthExecutiveLayout";
import { ApiError } from "../services/api";

export function LoginPage() {
  const {
    user,
    isAuthenticated,
    isInitializing,
    sessionNotice,
    login,
    logout,
    clearSessionNotice
  } = useAuth();

  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setErrorMessage(null);
    setSuccessMessage(null);
    clearSessionNotice();

    const trimmedEmail = email.trim();
    if (!trimmedEmail || !password) {
      setErrorMessage("Please enter both your email address and password.");
      return;
    }

    setIsSubmitting(true);
    try {
      const authenticatedUser = await login({
        email: trimmedEmail,
        password
      });
      setPassword("");
      setSuccessMessage(`Signed in as ${authenticatedUser.full_name}.`);
      navigate(authenticatedUser.role === "admin" ? "/admin" : "/investigator", {
        replace: true
      });
    } catch (err) {
      if (err instanceof ApiError) {
        setErrorMessage(err.message);
      } else {
        setErrorMessage("Unable to sign in right now. Please try again.");
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  if (isInitializing) {
    return (
      <AuthExecutiveLayout
        eyebrow="Session Verification"
        cardTitle="Verifying session"
        cardSubtitle="Checking your TruClaim authentication state."
      >
        <div role="status" className="py-4 text-sm text-ink-secondary">
          Validating your active session...
        </div>
      </AuthExecutiveLayout>
    );
  }

  if (isAuthenticated && user) {
    return (
      <AuthExecutiveLayout
        eyebrow="Authenticated Session"
        cardTitle="Welcome back"
        cardSubtitle="Your TruClaim session is active and verified."
      >
        <div className="space-y-5">
          {successMessage && (
            <div
              role="status"
              className="rounded-lg border border-status-success-border bg-status-success-bg px-4 py-3 text-sm text-status-success"
            >
              {successMessage}
            </div>
          )}
          <div className="rounded-xl border border-line-subtle bg-surface-muted p-4 space-y-2">
            <div className="flex items-center justify-between gap-2">
              <span className="font-heading text-base font-semibold text-navy-900">
                {user.full_name}
              </span>
              <Badge variant={user.role === "admin" ? "navy" : "gold"}>
                {user.role === "admin" ? "Admin" : "Investigator"}
              </Badge>
            </div>
            <p className="text-sm text-ink-secondary">{user.email}</p>
            <StatusIndicator status="connected" label="JWT Session Active" pulse />
          </div>

          <p className="text-xs text-ink-muted">
            Role-based dashboards will be enabled in upcoming phases.
          </p>

          <div className="flex flex-wrap items-center gap-3">
            <Button variant="secondary" onClick={() => void logout()}>
              Sign Out
            </Button>
            <Link
              to="/"
              className="text-sm font-medium text-horizon-600 hover:text-horizon-700"
            >
              Return to Foundation
            </Link>
          </div>
        </div>
      </AuthExecutiveLayout>
    );
  }

  return (
    <AuthExecutiveLayout
      eyebrow="Secure Access"
      cardTitle="Sign in to TruClaim"
      cardSubtitle="Enter your authorized credentials to continue."
    >
      <form onSubmit={(e) => void handleSubmit(e)} noValidate className="space-y-4">
        {sessionNotice && (
          <div
            role="alert"
            className="rounded-lg border border-status-warning-border bg-status-warning-bg px-4 py-3 text-sm text-status-warning"
          >
            {sessionNotice}
          </div>
        )}

        {errorMessage && (
          <div
            role="alert"
            className="rounded-lg border border-status-danger-border bg-status-danger-bg px-4 py-3 text-sm text-status-danger"
          >
            {errorMessage}
          </div>
        )}

        <Input
          label="Email Address"
          type="email"
          name="email"
          autoComplete="email"
          placeholder="investigator@truclaim.org"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          required
        />

        <div className="space-y-1.5">
          <div className="flex items-center justify-between">
            <label
              htmlFor="login-password"
              className="block text-sm font-medium text-navy-900"
            >
              Password <span className="text-status-danger">*</span>
            </label>
            <button
              type="button"
              onClick={() => setShowPassword((prev) => !prev)}
              aria-label={showPassword ? "Hide password" : "Show password"}
              className="text-xs font-medium text-horizon-600 hover:text-horizon-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-horizon-500 rounded px-1"
            >
              {showPassword ? "Hide" : "Show"}
            </button>
          </div>
          <Input
            id="login-password"
            type={showPassword ? "text" : "password"}
            name="password"
            autoComplete="current-password"
            placeholder="Enter your password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
          />
        </div>

        <Button
          type="submit"
          variant="primary"
          size="lg"
          loading={isSubmitting}
          className="w-full"
        >
          Sign In
        </Button>

        <Divider label="New Investigator" className="pt-1" />

        <p className="text-center text-sm text-ink-secondary">
          Need an investigator account?{" "}
          <Link
            to="/register"
            className="font-semibold text-horizon-600 hover:text-horizon-700"
          >
            Create an account
          </Link>
        </p>
      </form>
    </AuthExecutiveLayout>
  );
}
