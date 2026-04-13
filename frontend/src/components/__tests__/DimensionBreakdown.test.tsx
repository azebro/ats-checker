import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { DimensionBreakdown } from "@/components/DimensionBreakdown";
import { sampleDimensions } from "@/test-fixtures";

describe("DimensionBreakdown", () => {
  it("renders all four scoring dimensions", () => {
    render(<DimensionBreakdown dimensions={sampleDimensions} />);

    expect(screen.getByText("Parseability")).toBeInTheDocument();
    expect(screen.getByText("Section completeness")).toBeInTheDocument();
    expect(screen.getByText("Keyword alignment")).toBeInTheDocument();
    expect(screen.getByText("Consistency")).toBeInTheDocument();
  });

  it("shows the dimension scores and max scores", () => {
    render(<DimensionBreakdown dimensions={sampleDimensions} />);

    expect(screen.getByText("34 / 40")).toBeInTheDocument();
    expect(screen.getByText("21 / 25")).toBeInTheDocument();
    expect(screen.getByText("18 / 25")).toBeInTheDocument();
    expect(screen.getByText("8 / 10")).toBeInTheDocument();
  });

  it("shows expandable sub-scores with details", () => {
    render(<DimensionBreakdown dimensions={sampleDimensions} />);

    expect(screen.getByText("Contact Details")).toBeInTheDocument();
    expect(screen.getByText("Name, email, and phone number were found.")).toBeInTheDocument();
    expect(screen.getByText("Python")).toBeInTheDocument();
  });
});
