import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Badge, Button, Divider, Input } from "../components/ui";
import { useAuth } from "../context/AuthContext";
import { AuthExecutiveLayout } from "../layouts/AuthExecutiveLayout";
import { ApiError } from "../services/api";

const EMAIL_REGEX = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export function RegisterPage() {
  const navigate = useNavigate();
  const { register } = useAuth();

  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setErrorMessage(null);

    const trimmedName = fullName.trim();
    const trimmedEmail = email.trim().toLowerCase();

    if (trimmedName.length < 2) {
      setErrorMessage("Full name must be at least 2 characters.");
      return;
    }
    if (!EMAIL_REGEX.test(trimmedEmail)) {
      setErrorMessage("Please provide a valid email address.");
      return;
    }
    if (password.length < 8) {
      setErrorMessage("Password must be at least 8 characters long.");
      return;
    }
    if (password !== confirmPassword) {
      setErrorMessage("Passwords do not match.");
      return;
    }

    setIsSubmitting(true);
    try {
      await register({
        full_name: trimmedName,
        email: trimmedEmail,
        password
      });
      setPassword("");
      setConfirmPassword("");
      navigate("/investigator", { replace: true });
    } catch (err) {
      if (err instanceof ApiError) {
        setErrorMessage(err.message);
      } else {
        setErrorMessage("Unable to complete registration. Please try again.");
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <AuthExecutiveLayout
      eyebrow="Investigator Onboarding"
      cardTitle="Create your account"
      cardSubtitle="Register for TruClaim hospitalization claim investigation access."
    >
      <form onSubmit={(e) => void handleSubmit(e)} noValidate className="space-y-4">
        {errorMessage && (
          <div
            role="alert"
            className="rounded-lg border border-status-danger-border bg-status-danger-bg px-4 py-3 text-sm text-status-danger"
          >
            {errorMessage}
          </div>
        )}

        <div className="flex items-center justify-between rounded-lg border border-line-subtle bg-surface-muted px-3.5 py-2.5 text-xs text-ink-secondary">
          <span>Assigned Account Role</span>
          <Badge variant="gold">Investigator</Badge>
        </div>

        <Input
          label="Full Name"
          type="text"
          name="full_name"
          autoComplete="name"
          placeholder="Dr. Priya Nair"
          value={fullName}
          onChange={(e) => setFullName(e.target.value)}
          required
        />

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
              htmlFor="register-password"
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
            id="register-password"
            type={showPassword ? "text" : "password"}
            name="password"
            autoComplete="new-password"
            placeholder="Minimum 8 characters"
            helperText="Use at least 8 characters."
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
          />
        </div>

        <Input
          label="Confirm Password"
          type={showPassword ? "text" : "password"}
          name="confirm_password"
          autoComplete="new-password"
          placeholder="Re-enter your password"
          value={confirmPassword}
          onChange={(e) => setConfirmPassword(e.target.value)}
          required
        />

        <Button
          type="submit"
          variant="gold"
          size="lg"
          loading={isSubmitting}
          className="w-full"
        >
          Create Investigator Account
        </Button>

        <Divider label="Existing Account" className="pt-1" />

        <p className="text-center text-sm text-ink-secondary">
          Already have an account?{" "}
          <Link
            to="/login"
            className="font-semibold text-horizon-600 hover:text-horizon-700"
          >
            Sign in
          </Link>
        </p>
      </form>
    </AuthExecutiveLayout>
  );
}
