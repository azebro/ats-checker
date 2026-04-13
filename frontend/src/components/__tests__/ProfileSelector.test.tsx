import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { ProfileSelector } from "@/components/ProfileSelector";
import { sampleProfiles } from "@/test-fixtures";

describe("ProfileSelector", () => {
  it("renders all available profile options", () => {
    render(
      <ProfileSelector disabled={false} onChange={vi.fn()} profiles={sampleProfiles} value="uk" />
    );

    expect(screen.getByRole("option", { name: "United Kingdom 🇬🇧" })).toBeInTheDocument();
    expect(screen.getByRole("option", { name: "Europass 🇪🇺" })).toBeInTheDocument();
  });

  it("calls onChange when the selection changes", async () => {
    const user = userEvent.setup();
    const onChange = vi.fn();

    render(
      <ProfileSelector disabled={false} onChange={onChange} profiles={sampleProfiles} value="uk" />
    );

    await user.selectOptions(screen.getByRole("combobox"), "europass");

    expect(onChange).toHaveBeenCalledWith("europass");
  });

  it("supports a disabled state", () => {
    render(
      <ProfileSelector disabled onChange={vi.fn()} profiles={sampleProfiles} value="uk" />
    );

    expect(screen.getByRole("combobox")).toBeDisabled();
  });
});
