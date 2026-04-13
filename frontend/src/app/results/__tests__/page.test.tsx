import type { ReactNode } from "react";

import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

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

  it("shows the loading state while processing", () => {
    mockValidationState({
      state: "processing",
      job: null
    });

    render(<ResultsPage params={{ jobId: "job-123" }} />);

    expect(screen.getByText("Processing is underway. This page polls the backend until the job is completed or fails.")).toBeInTheDocument();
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

    render(<ResultsPage params={{ jobId: "job-123" }} />);

    expect(screen.getByText("The backend did not complete this validation job.")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Retry Polling" }));
    expect(refreshMock).toHaveBeenCalled();
  });

  it("shows the success state with all report components", () => {
    mockValidationState();

    render(<ResultsPage params={{ jobId: "job-123" }} />);

    expect(screen.getByText("CV assessment report")).toBeInTheDocument();
    expect(screen.getByText("Overall ATS readiness")).toBeInTheDocument();
    expect(screen.getByText("Dimension details")).toBeInTheDocument();
    expect(screen.getByText("Binary compliance checks")).toBeInTheDocument();
    expect(screen.getByText("Skill gap analysis")).toBeInTheDocument();
    expect(screen.getByText("Recommended next actions")).toBeInTheDocument();
  });

  it("exports the validation data", async () => {
    const user = userEvent.setup();
    vi.mocked(exportUserData).mockResolvedValue({ job_id: "job-123", deleted: false });
    mockValidationState();

    render(<ResultsPage params={{ jobId: "job-123" }} />);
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

    render(<ResultsPage params={{ jobId: "job-123" }} />);
    await user.click(screen.getByRole("button", { name: "Delete My Data" }));

    await waitFor(() => {
      expect(deleteUserData).toHaveBeenCalledWith("job-123");
    });
    expect(pushMock).toHaveBeenCalledWith("/");
  });
});
