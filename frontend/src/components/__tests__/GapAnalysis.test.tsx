import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { GapAnalysis } from "@/components/GapAnalysis";
import { sampleDimensions, sampleReport } from "@/test-fixtures";

describe("GapAnalysis", () => {
  it("shows matched skills with confidence", () => {
    render(
      <GapAnalysis
        items={sampleReport.gap_analysis}
        keywordAlignment={sampleDimensions.keyword_alignment}
      />
    );

    expect(screen.getByText("python")).toBeInTheDocument();
    expect(screen.getByText("91%")).toBeInTheDocument();
    expect(screen.getByText("stakeholder management")).toBeInTheDocument();
  });

  it("shows missing required and preferred skills", () => {
    render(
      <GapAnalysis
        items={sampleReport.gap_analysis}
        keywordAlignment={sampleDimensions.keyword_alignment}
      />
    );

    expect(screen.getByText("Missing required")).toBeInTheDocument();
    expect(screen.getByText("Missing preferred")).toBeInTheDocument();
    expect(screen.getByText("Azure")).toBeInTheDocument();
    expect(screen.getByText("Leadership")).toBeInTheDocument();
  });

  it("shows an empty state when no gaps exist", () => {
    render(<GapAnalysis items={[]} />);

    expect(
      screen.getByText("No exact or synonym matches were exposed in the current scoring output.")
    ).toBeInTheDocument();
    expect(screen.getByText("No additional JD gaps were reported for this run.")).toBeInTheDocument();
  });
});
