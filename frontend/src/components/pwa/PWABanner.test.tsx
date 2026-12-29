import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { PWABanner, PWAControls } from "./PWABanner";
import * as usePWAModule from "../../hooks/usePWA";

describe("TruClaim PWA install, offline, and update controls", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("renders Install App button when installable and handles offline/update banners", () => {
    const promptInstall = vi.fn().mockResolvedValue(true);
    const applyUpdate = vi.fn();

    vi.spyOn(usePWAModule, "usePWA").mockReturnValue({
      isInstalled: false,
      canInstall: true,
      isOffline: true,
      updateAvailable: true,
      promptInstall,
      applyUpdate
    });

    render(
      <>
        <PWAControls />
        <PWABanner />
      </>
    );

    fireEvent.click(screen.getByRole("button", { name: "Install App" }));
    expect(promptInstall).toHaveBeenCalledTimes(1);

    expect(screen.getByText(/Offline mode:/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Update Now" }));
    expect(applyUpdate).toHaveBeenCalledTimes(1);
  });

  it("hides install button when already installed and shows Installed badge", () => {
    vi.spyOn(usePWAModule, "usePWA").mockReturnValue({
      isInstalled: true,
      canInstall: false,
      isOffline: false,
      updateAvailable: false,
      promptInstall: vi.fn(),
      applyUpdate: vi.fn()
    });

    render(<PWAControls />);
    expect(screen.getByText("App Installed")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Install App" })).not.toBeInTheDocument();
  });

  it("captures real beforeinstallprompt and offline window events via usePWA", () => {
    function Harness() {
      const pwa = usePWAModule.usePWA();
      return (
        <div>
          <span data-testid="can-install">{String(pwa.canInstall)}</span>
          <span data-testid="is-offline">{String(pwa.isOffline)}</span>
        </div>
      );
    }

    render(<Harness />);
    expect(screen.getByTestId("can-install")).toHaveTextContent("false");

    act(() => {
      const evt = new Event("beforeinstallprompt", { cancelable: true });
      Object.assign(evt, {
        prompt: vi.fn().mockResolvedValue(undefined),
        userChoice: Promise.resolve({ outcome: "accepted", platform: "web" })
      });
      window.dispatchEvent(evt);
      window.dispatchEvent(new Event("offline"));
    });

    expect(screen.getByTestId("can-install")).toHaveTextContent("true");
    expect(screen.getByTestId("is-offline")).toHaveTextContent("true");
  });
});
