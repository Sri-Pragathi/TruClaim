import { useCallback, useEffect, useState } from "react";
import { fetchHealth, fetchReadiness, getApiBaseUrl } from "../services/api";
import type { ConnectionState, HealthResponse } from "../types/health";

export function FoundationPage() {
  const [state, setState] = useState<ConnectionState>("loading");
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [readiness, setReadiness] = useState<HealthResponse | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const checkSystem = useCallback(async () => {
    setState("loading");
    setErrorMessage(null);

    try {
      const [healthData, readinessData] = await Promise.all([
        fetchHealth(),
        fetchReadiness()
      ]);
      setHealth(healthData);
      setReadiness(readinessData);
      setState("success");
    } catch (err) {
      setHealth(null);
      setReadiness(null);
      setErrorMessage(
        err instanceof Error ? err.message : "Unable to reach TruClaim backend."
      );
      setState("error");
    }
  }, []);

  useEffect(() => {
    void checkSystem();
  }, [checkSystem]);

  return (
    <section className="space-y-6">
      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">
          TruClaim
        </h1>
        <p className="mt-1 text-sm font-medium text-slate-600">
          Intelligence. Integrity. Trust.
        </p>
        <p className="mt-3 text-sm text-slate-500">
          Technical foundation verification screen. Configured API base URL:{" "}
          <code className="rounded bg-slate-100 px-1.5 py-0.5 text-xs text-slate-800">
            {getApiBaseUrl()}
          </code>
        </p>
      </div>

      {state === "loading" && (
        <div
          role="status"
          aria-live="polite"
          className="rounded-xl border border-slate-200 bg-white p-6 text-sm text-slate-600 shadow-sm"
        >
          Checking backend API and database readiness...
        </div>
      )}

      {state === "error" && (
        <div
          role="alert"
          className="rounded-xl border border-red-200 bg-red-50 p-6 shadow-sm"
        >
          <h2 className="text-sm font-semibold text-red-900">
            Backend Connection Failed
          </h2>
          <p className="mt-1 text-sm text-red-700">{errorMessage}</p>
          <button
            type="button"
            onClick={() => void checkSystem()}
            className="mt-4 rounded-lg bg-red-700 px-4 py-2 text-xs font-medium text-white hover:bg-red-800"
          >
            Retry Connection
          </button>
        </div>
      )}

      <div className="grid gap-4 sm:grid-cols-3">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <p className="text-xs font-medium uppercase tracking-wider text-slate-500">
            Frontend Status
          </p>
          <p className="mt-2 text-lg font-semibold text-emerald-700">
            Connected
          </p>
          <p className="mt-1 text-xs text-slate-500">React + TypeScript + Vite</p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <p className="text-xs font-medium uppercase tracking-wider text-slate-500">
            Backend API Status
          </p>
          <p className="mt-2 text-lg font-semibold text-slate-900">
            {state === "loading"
              ? "Checking..."
              : state === "success"
                ? `${health?.status ?? "ok"} (${health?.api_version ?? "v1"})`
                : "Unavailable"}
          </p>
          <p className="mt-1 text-xs text-slate-500">
            Environment: {health?.environment ?? "unknown"}
          </p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <p className="text-xs font-medium uppercase tracking-wider text-slate-500">
            Database Readiness
          </p>
          <p className="mt-2 text-lg font-semibold text-slate-900">
            {state === "loading"
              ? "Checking..."
              : state === "success"
                ? `${readiness?.status ?? "ready"} (${readiness?.database ?? "connected"})`
                : "Unavailable"}
          </p>
          <p className="mt-1 text-xs text-slate-500">SQLAlchemy / SQLite</p>
        </div>
      </div>
    </section>
  );
}
