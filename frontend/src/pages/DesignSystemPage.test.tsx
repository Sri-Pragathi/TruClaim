import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { DesignSystemPage } from "./DesignSystemPage";

describe("DesignSystemPage", () => {
  it("renders all design system showcase sections", () => {
    render(<DesignSystemPage />);

    expect(
      screen.getByRole("heading", { name: "TruClaim Design System" })
    ).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Brand Identity" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Color Palette" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Typography" })).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { name: "Buttons & Tooltips" })
    ).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { name: "Form Inputs & Selects" })
    ).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { name: "Badges, Status Indicators & Cards" })
    ).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { name: "Loading & Empty States" })
    ).toBeInTheDocument();
  });

  it("opens and closes the sample modal", () => {
    render(<DesignSystemPage />);

    fireEvent.click(screen.getByRole("button", { name: "Open Sample Modal" }));
    expect(screen.getByRole("dialog")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Close modal" }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });
});
