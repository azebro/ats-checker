import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { ScoreGauge } from "@/components/ScoreGauge";

describe("ScoreGauge", () => {
  it("renders the score number and interpretation band", () => {
    render(<ScoreGauge score={81} interpretationBand="Strong" />);

    expect(screen.getByText("81")).toBeInTheDocument();
    expect(screen.getByText("Strong")).toBeInTheDocument();
  });

  it.each([
    [75, "#15803d"],
    [74, "#d97706"],
    [49, "#dc2626"]
  ])("uses the correct colour for score %s", (score, colour) => {
    const { container } = render(<ScoreGauge score={score} interpretationBand="Band" />);
    const progressCircle = container.querySelectorAll("circle")[1];

    expect(progressCircle).toHaveAttribute("stroke", colour);
  });

  it("clamps a score of 0 correctly", () => {
    const { container } = render(<ScoreGauge score={0} interpretationBand="Needs work" />);
    const progressCircle = container.querySelectorAll("circle")[1];

    expect(progressCircle).toHaveAttribute("stroke", "#dc2626");
    expect(screen.getByText("0")).toBeInTheDocument();
  });

  it("clamps a score above 100", () => {
    render(<ScoreGauge score={100} interpretationBand="Excellent" />);

    expect(screen.getByText("100")).toBeInTheDocument();
    expect(screen.getByText("Excellent")).toBeInTheDocument();
  });
});
