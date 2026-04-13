import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { Recommendations } from "@/components/Recommendations";

const recommendations = [
  {
    category: "Content",
    severity: "warning" as const,
    message: "Add more metrics",
    fix_suggestion: "Quantify the impact in your latest role."
  },
  {
    category: "Content",
    severity: "critical" as const,
    message: "Fix the headline",
    fix_suggestion: "Use a role-specific summary at the top."
  },
  {
    category: "Formatting",
    severity: "info" as const,
    message: "Tighten spacing",
    fix_suggestion: "Reduce extra white space between sections."
  }
];

describe("Recommendations", () => {
  it("groups recommendations by category", () => {
    render(<Recommendations recommendations={recommendations} />);

    expect(screen.getByText("Content")).toBeInTheDocument();
    expect(screen.getByText("Formatting")).toBeInTheDocument();
  });

  it("sorts recommendations by severity within a category", () => {
    render(<Recommendations recommendations={recommendations} />);
    const contentGroup = screen.getByText("Content").closest("details");

    expect(contentGroup?.textContent?.indexOf("Fix the headline")).toBeLessThan(
      contentGroup?.textContent?.indexOf("Add more metrics") ?? Number.POSITIVE_INFINITY
    );
  });

  it("shows recommendation text and fix suggestions", () => {
    render(<Recommendations recommendations={recommendations} />);

    expect(screen.getByText("Fix the headline")).toBeInTheDocument();
    expect(screen.getByText("Use a role-specific summary at the top.")).toBeInTheDocument();
  });
});
