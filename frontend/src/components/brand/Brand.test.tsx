import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ShieldMark, TruClaimBrand } from "./TruClaimLogo";
import { ParticleField } from "../motion";

const { reducedMotionMock } = vi.hoisted(() => ({
  reducedMotionMock: vi.fn(() => false)
}));

vi.mock("framer-motion", async (importOriginal) => {
  const actual = await importOriginal<typeof import("framer-motion")>();
  return {
    ...actual,
    useReducedMotion: reducedMotionMock
  };
});

describe("TruClaim Brand & Motion", () => {
  beforeEach(() => {
    reducedMotionMock.mockReturnValue(false);
  });

  it("renders ShieldMark SVG with accessible label and size", () => {
    render(<ShieldMark size="lg" />);
    const svg = screen.getByRole("img", { name: "TruClaim Signature Shield" });
    expect(svg).toBeInTheDocument();
    expect(svg).toHaveAttribute("width", "48");
    expect(svg).toHaveAttribute("height", "48");
  });

  it("renders TruClaimBrand with wordmark, tagline, and dark surface variant", () => {
    render(<TruClaimBrand size="xl" surface="dark" layout="stacked" />);
    expect(screen.getByText("Tru")).toBeInTheDocument();
    expect(screen.getByText("Claim")).toBeInTheDocument();
    expect(screen.getByText("Intelligence. Integrity. Trust.")).toBeInTheDocument();
  });

  it("respects reduced-motion preference in ParticleField", () => {
    reducedMotionMock.mockReturnValue(true);
    const { container } = render(<ParticleField particleCount={6} />);
    const field = container.querySelector("[data-reduced-motion='true']");
    expect(field).toBeInTheDocument();
  });
});
