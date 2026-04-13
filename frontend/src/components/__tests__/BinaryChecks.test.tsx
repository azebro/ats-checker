import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { BinaryChecks } from "@/components/BinaryChecks";

const checks = [
  {
    name: "No photo included",
    passed: true,
    severity: "info" as const,
    message: "No photo was detected."
  },
  {
    name: "No tables",
    passed: false,
    severity: "critical" as const,
    message: "A table layout was found."
  },
  {
    name: "Consistent dates",
    passed: false,
    severity: "warning" as const,
    message: "One date format differs from the rest."
  }
];

describe("BinaryChecks", () => {
  it("renders checks across critical, warning, and info severities", () => {
    render(<BinaryChecks checks={checks} />);

    expect(screen.getByText("No tables")).toBeInTheDocument();
    expect(screen.getByText("Consistent dates")).toBeInTheDocument();
    expect(screen.getByText("No photo included")).toBeInTheDocument();
  });

  it("shows pass and fail indicators", () => {
    render(<BinaryChecks checks={checks} />);

    expect(screen.getByText("Needs attention (2)")).toBeInTheDocument();
    expect(screen.getByText("Passing checks (1)")).toBeInTheDocument();
    expect(screen.getByText("✓")).toBeInTheDocument();
    expect(screen.getAllByText("✗")).toHaveLength(2);
  });

  it("handles empty checks", () => {
    render(<BinaryChecks checks={[]} />);

    expect(screen.getAllByText("No items in this group.")).toHaveLength(2);
  });
});
