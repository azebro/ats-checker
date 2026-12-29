import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { UploadForm } from "@/components/UploadForm";
import { useValidation } from "@/hooks/useValidation";
import { getProfiles } from "@/lib/api";
import { sampleProfiles } from "@/test-fixtures";

const pushMock = vi.fn();
const uploadMock = vi.fn();

vi.mock("next/navigation", () => ({
  useRouter: () => ({
    push: pushMock
  })
}));

vi.mock("@/lib/api", () => ({
  getProfiles: vi.fn()
}));

vi.mock("@/hooks/useValidation", () => ({
  useValidation: vi.fn()
}));

function renderUploadForm(state: "idle" | "uploading" = "idle", error: string | null = null) {
  vi.mocked(useValidation).mockReturnValue({
    state,
    jobId: null,
    job: null,
    error,
    upload: uploadMock,
    refresh: vi.fn(),
    reset: vi.fn()
  });

  return render(<UploadForm />);
}

describe("UploadForm", () => {
  beforeEach(() => {
    pushMock.mockReset();
    uploadMock.mockReset();
    vi.mocked(getProfiles).mockResolvedValue(sampleProfiles);
  });

  it("renders the file input, profile selector, and optional JD area", async () => {
    const { container } = renderUploadForm();

    expect(screen.getByText("Upload a CV")).toBeInTheDocument();
    expect(container.querySelector('input[type="file"]')).toBeInTheDocument();
    expect(await screen.findByText("Market profile")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Add JD" })).toBeInTheDocument();
  });

  it.each([
    ["resume.pdf", "application/pdf"],
    ["resume.docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"]
  ])("accepts valid %s files", async (name, type) => {
    const user = userEvent.setup();
    const { container } = renderUploadForm();
    const input = container.querySelector('input[type="file"]') as HTMLInputElement;
    const file = new File(["content"], name, { type });

    await user.upload(input, file);

    expect(await screen.findByText(/resume\.(pdf|docx)/i)).toBeInTheDocument();
    expect(screen.queryByText("Only PDF and DOCX files are supported.")).not.toBeInTheDocument();
  });

  it("rejects invalid file types", async () => {
    renderUploadForm();
    const zone = screen.getByRole("button", { name: "Upload CV file" });
    const file = new File(["content"], "resume.txt", { type: "text/plain" });

    fireEvent.drop(zone, {
      dataTransfer: {
        files: {
          0: file,
          length: 1,
          item: (index: number) => (index === 0 ? file : null)
        }
      }
    });

    expect(await screen.findByText("Only PDF and DOCX files are supported.")).toBeInTheDocument();
  });

  it("rejects files larger than 5MB", async () => {
    const user = userEvent.setup();
    const { container } = renderUploadForm();
    const input = container.querySelector('input[type="file"]') as HTMLInputElement;
    const file = new File([new Uint8Array(5 * 1024 * 1024 + 1)], "large.pdf", {
      type: "application/pdf"
    });

    await user.upload(input, file);

    expect(await screen.findByText("The CV file must be 5MB or smaller.")).toBeInTheDocument();
  });

  it("supports drag and drop", async () => {
    renderUploadForm();
    const zone = screen.getByRole("button", { name: "Upload CV file" });
    const file = new File(["content"], "dragged.pdf", { type: "application/pdf" });

    fireEvent.dragEnter(zone);
    expect(zone.className).toContain("border-primary-500");

    fireEvent.drop(zone, {
      dataTransfer: {
        files: {
          0: file,
          length: 1,
          item: (index: number) => (index === 0 ? file : null)
        }
      }
    });

    expect(await screen.findByText(/dragged\.pdf/i)).toBeInTheDocument();
  });

  it("submits the form with the selected file and optional JD", async () => {
    uploadMock.mockResolvedValue("job-999");
    const user = userEvent.setup();
    const { container } = renderUploadForm();
    const input = container.querySelector('input[type="file"]') as HTMLInputElement;
    const file = new File(["content"], "resume.pdf", { type: "application/pdf" });

    await user.upload(input, file);
    await user.click(screen.getByRole("button", { name: "Add JD" }));
    await user.type(screen.getByPlaceholderText("Paste the vacancy or job description here."), "Senior React Engineer");
    await user.selectOptions(screen.getByRole("combobox"), "europass");
    await user.click(screen.getByRole("button", { name: "Validate CV" }));

    await waitFor(() => {
      expect(uploadMock).toHaveBeenCalledWith(file, "Senior React Engineer", "europass");
    });

    expect(pushMock).toHaveBeenCalledWith("/results/job-999");
  });

  it("stays disabled while an upload is in progress", async () => {
    renderUploadForm("uploading");

    expect(await screen.findByRole("button", { name: "Uploading CV..." })).toBeDisabled();
    expect(screen.getByRole("combobox")).toBeDisabled();
  });

  it("shows a storage failure without navigating after upload", async () => {
    uploadMock.mockRejectedValue(new Error("The access token could not be saved."));
    const user = userEvent.setup();
    const { container } = renderUploadForm();
    await user.upload(container.querySelector('input[type="file"]') as HTMLInputElement,
      new File(["cv"], "resume.pdf", { type: "application/pdf" }));
    await user.click(screen.getByRole("button", { name: "Validate CV" }));
    expect(await screen.findByText("The access token could not be saved.")).toBeInTheDocument();
    expect(pushMock).not.toHaveBeenCalled();
  });

  it("shows hook-level upload errors", async () => {
    renderUploadForm("idle", "The upload failed.");

    expect(await screen.findByText("The upload failed.")).toBeInTheDocument();
  });
});
