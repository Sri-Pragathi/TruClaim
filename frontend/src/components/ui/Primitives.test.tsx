import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import {
  Badge,
  Button,
  Card,
  Divider,
  EmptyState,
  IconButton,
  Input,
  LoadingSpinner,
  Modal,
  PageHeader,
  SectionHeader,
  Select,
  Skeleton,
  StatusIndicator,
  Tooltip
} from "./index";

describe("UI Primitives", () => {
  it("handles Button click and loading/disabled states", () => {
    const onClick = vi.fn();
    const { rerender } = render(
      <Button variant="gold" onClick={onClick}>
        Submit Claim
      </Button>
    );

    const btn = screen.getByRole("button", { name: "Submit Claim" });
    fireEvent.click(btn);
    expect(onClick).toHaveBeenCalledTimes(1);

    rerender(
      <Button variant="primary" loading onClick={onClick}>
        Submit Claim
      </Button>
    );
    expect(btn).toBeDisabled();
    expect(btn).toHaveAttribute("aria-busy", "true");
  });

  it("renders IconButton with accessible label", () => {
    render(<IconButton aria-label="Open settings" icon={<span>*</span>} />);
    expect(screen.getByRole("button", { name: "Open settings" })).toBeInTheDocument();
  });

  it("renders Input with accessible label, helper text, and error state", () => {
    const { rerender } = render(
      <Input label="Claim Number" helperText="Inpatient claim ID" required />
    );
    const input = screen.getByLabelText(/Claim Number/);
    expect(input).toBeRequired();
    expect(screen.getByText("Inpatient claim ID")).toBeInTheDocument();

    rerender(
      <Input label="Claim Number" error="Claim number is required" />
    );
    const invalidInput = screen.getByLabelText("Claim Number");
    expect(invalidInput).toHaveAttribute("aria-invalid", "true");
    expect(screen.getByRole("alert")).toHaveTextContent("Claim number is required");
  });

  it("renders Select with options and accessible label", () => {
    render(
      <Select
        label="Risk Level"
        defaultValue="medium"
        options={[
          { value: "low", label: "Low" },
          { value: "medium", label: "Medium" }
        ]}
      />
    );
    const select = screen.getByLabelText("Risk Level") as HTMLSelectElement;
    expect(select.value).toBe("medium");
  });

  it("renders Card, Badge, StatusIndicator, PageHeader, SectionHeader, and Divider", () => {
    render(
      <div>
        <PageHeader eyebrow="Overview" title="Claims" subtitle="Hospitalization queue" />
        <SectionHeader title="Signals" description="Engine breakdown" />
        <Card variant="interactive">
          <Badge variant="danger">Critical</Badge>
          <StatusIndicator status="connected" label="Online" pulse />
        </Card>
        <Divider label="Section" />
      </div>
    );

    expect(screen.getByRole("heading", { name: "Claims" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Signals" })).toBeInTheDocument();
    expect(screen.getByText("Critical")).toBeInTheDocument();
    expect(screen.getByText("Online")).toBeInTheDocument();
    expect(screen.getByRole("separator")).toHaveTextContent("Section");
  });

  it("opens and closes Modal on Escape key", () => {
    const onClose = vi.fn();
    render(
      <Modal isOpen={true} onClose={onClose} title="Confirm Action">
        <p>Modal body</p>
      </Modal>
    );

    expect(screen.getByRole("dialog")).toHaveAttribute("aria-modal", "true");
    fireEvent.keyDown(window, { key: "Escape" });
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("renders Tooltip on focus, LoadingSpinner, Skeleton, and EmptyState", () => {
    render(
      <div>
        <Tooltip content="Helpful hint">
          <button type="button">Hover me</button>
        </Tooltip>
        <LoadingSpinner label="Fetching claims" />
        <Skeleton variant="card" />
        <EmptyState title="No Data" description="Nothing to show yet" />
      </div>
    );

    const trigger = screen.getByRole("button", { name: "Hover me" });
    fireEvent.focus(trigger);
    expect(screen.getByRole("tooltip")).toHaveTextContent("Helpful hint");
    expect(screen.getByRole("status", { name: "Fetching claims" })).toBeInTheDocument();
    expect(screen.getByText("No Data")).toBeInTheDocument();
  });
});
