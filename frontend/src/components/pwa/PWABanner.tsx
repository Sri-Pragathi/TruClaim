import { usePWA } from "../../hooks/usePWA";
import { Badge, Button } from "../ui";

export function PWAControls() {
  const { isInstalled, canInstall, promptInstall } = usePWA();

  if (isInstalled) {
    return (
      <Badge size="sm" variant="neutral">
        App Installed
      </Badge>
    );
  }

  if (!canInstall) {
    return null;
  }

  return (
    <Button
      type="button"
      size="sm"
      variant="secondary"
      onClick={() => void promptInstall()}
    >
      Install App
    </Button>
  );
}

export function PWABanner() {
  const { isOffline, updateAvailable, applyUpdate } = usePWA();

  if (!isOffline && !updateAvailable) {
    return null;
  }

  return (
    <div className="space-y-2 px-4 pt-3 sm:px-6 mx-auto w-full max-w-5xl">
      {isOffline && (
        <div
          role="status"
          className="rounded-xl border border-amber-300 bg-amber-50 px-4 py-2.5 text-xs text-amber-950"
        >
          <strong>Offline mode:</strong> Live claims, investigations, AI Copilot, and
          backend-dependent operations require an active network connection.
        </div>
      )}
      {updateAvailable && (
        <div
          role="status"
          className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-gold-400/60 bg-gold-50 px-4 py-2.5 text-xs text-navy-900"
        >
          <span>A new version of TruClaim is available.</span>
          <Button type="button" size="sm" variant="gold" onClick={applyUpdate}>
            Update Now
          </Button>
        </div>
      )}
    </div>
  );
}
