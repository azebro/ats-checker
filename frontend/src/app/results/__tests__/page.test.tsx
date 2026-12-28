import { isValidElement } from "react";
import type { ReactNode } from "react";

import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import ResultsClientPage from "@/app/results/[jobId]/ResultsClientPage";
import ResultsPage from "@/app/results/[jobId]/page";
import { useValidation } from "@/hooks/useValidation";
import { deleteUserData, exportUserData } from "@/lib/api";
import { createJobResponse } from "@/test-fixtures";

const pushMock = vi.fn();
const refreshMock = vi.fn();
const anchorClickMock = vi.fn();
const createObjectUrlMock = vi.fn(() => "blob:test");
const revokeObjectUrlMock = vi.fn();

vi.mock("next/link", () => ({
  default: ({ children, href }: { children: ReactNode; href: string }) => (
    <a href={href}>{children}</a>
  )
}));

vi.mock("next/navigation", () => ({
  useRouter: () => ({
    push: pushMock
  })
}));

vi.mock("@/hooks/useValidation", () => ({
  useValidation: vi.fn()
}));

vi.mock("@/lib/api", () => ({
  exportUserData: vi.fn(),
  deleteUserData: vi.fn()
}));

function mockValidationState(overrides: Partial<ReturnType<typeof useValidation>> = {}) {
  vi.mocked(useValidation).mockReturnValue({
    state: "completed",
    jobId: "job-123",
    job: createJobResponse(),
    error: null,
    upload: vi.fn(),
    refresh: refreshMock,
    reset: vi.fn(),
    ...overrides
  });
}

function renderResultsPage() {
  return render(<ResultsClientPage jobId="job-123" />);
}

describe("results page", () => {
  beforeEach(() => {
    pushMock.mockReset();
    refreshMock.mockReset();
    anchorClickMock.mockReset();
    createObjectUrlMock.mockClear();
    revokeObjectUrlMock.mockClear();
    vi.mocked(exportUserData).mockReset();
    vi.mocked(deleteUserData).mockReset();

    URL.createObjectURL = createObjectUrlMock;
    URL.revokeObjectURL = revokeObjectUrlMock;
    window.confirm = vi.fn(() => true);
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(anchorClickMock);
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("resolves route params before rendering the client page", async () => {
    const page = await ResultsPage({ params: Promise.resolve({ jobId: "job-456" }) });

    expect(isValidElement(page)).toBe(true);
    expect(page.props).toEqual({ jobId: "job-456" });
  });

  it("shows the loading state while processing", async () => {
    mockValidationState({
      state: "processing",
      job: null
    });

    renderResultsPage();

    expect(await screen.findByText("Processing is underway. This page polls the backend until the job is completed or fails.")).toBeInTheDocument();
  });

  it("shows the error state with retry", async () => {
    const user = userEvent.setup();

    mockValidationState({
      state: "failed",
      job: createJobResponse({
        status: "failed",
        result: null,
        error: {
          code: "failed",
          message: "The parser crashed.",
          details: {},
          transient: false
        }
      }),
      error: "The parser crashed."
    });

    renderResultsPage();

    expect(await screen.findByText("Unable to load this validation job.")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Retry Polling" }));
    expect(refreshMock).toHaveBeenCalled();
  });

  it("shows the success state with all report components", async () => {
    mockValidationState();

    renderResultsPage();

    expect(await screen.findByText("CV assessment report")).toBeInTheDocument();
    expect(screen.getByText("Overall ATS readiness")).toBeInTheDocument();
    expect(screen.getByText("Dimension details")).toBeInTheDocument();
    expect(screen.getByText("Binary compliance checks")).toBeInTheDocument();
    expect(screen.getByText("Skill gap analysis")).toBeInTheDocument();
    expect(screen.getByText("Recommended next actions")).toBeInTheDocument();
  });

  it("shows a missing-token error on the results page", async () => {
    mockValidationState({ state: "failed", job: null, error: "No access token is available for this job." });
    renderResultsPage();
    expect(await screen.findByText("No access token is available for this job.")).toBeInTheDocument();
  });

  it("exports the validation data", async () => {
    const user = userEvent.setup();
    vi.mocked(exportUserData).mockResolvedValue({ job_id: "job-123", deleted: false });
    mockValidationState();

    renderResultsPage();
    await screen.findByRole("button", { name: "Export My Data" });
    await user.click(screen.getByRole("button", { name: "Export My Data" }));

    await waitFor(() => {
      expect(exportUserData).toHaveBeenCalledWith("job-123");
    });
    expect(createObjectUrlMock).toHaveBeenCalled();
    expect(anchorClickMock).toHaveBeenCalled();
    expect(revokeObjectUrlMock).toHaveBeenCalledWith("blob:test");
  });

  it("deletes the validation data after confirmation", async () => {
    const user = userEvent.setup();
    vi.mocked(deleteUserData).mockResolvedValue({ deleted: true });
    mockValidationState();

    renderResultsPage();
    await screen.findByRole("button", { name: "Delete My Data" });
    await user.click(screen.getByRole("button", { name: "Delete My Data" }));

    await waitFor(() => {
      expect(deleteUserData).toHaveBeenCalledWith("job-123");
    });
    expect(pushMock).toHaveBeenCalledWith("/");
  });
});
