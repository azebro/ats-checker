import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import {
  deleteUserData,
  exportUserData,
  getJobStatus,
  getProfiles,
  validateCV
} from "@/lib/api";
import { createJobResponse, sampleProfiles } from "@/test-fixtures";

const fetchMock = vi.fn();

describe("API client", () => {
  beforeEach(() => {
    fetchMock.mockReset();
    vi.stubGlobal("fetch", fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("returns parsed JSON for successful requests", async () => {
    fetchMock.mockResolvedValue(
      new Response(JSON.stringify(createJobResponse()), {
        status: 200,
        headers: {
          "Content-Type": "application/json"
        }
      })
    );

    const response = await getJobStatus("job-123");

    expect(response.job_id).toBe("job-123");
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/jobs/job-123"),
      expect.objectContaining({
        cache: "no-store",
        headers: expect.objectContaining({
          Accept: "application/json"
        })
      })
    );
  });

  it("extracts market profiles from the response payload", async () => {
    fetchMock.mockResolvedValue(
      new Response(JSON.stringify({ profiles: sampleProfiles }), {
        status: 200,
        headers: {
          "Content-Type": "application/json"
        }
      })
    );

    const profiles = await getProfiles();

    expect(profiles).toHaveLength(2);
    expect(profiles[0].profile_id).toBe("uk");
  });

  it("throws structured API errors for failed responses", async () => {
    fetchMock.mockResolvedValue(
      new Response(
        JSON.stringify({
          error: {
            message: "Job not found."
          },
          request_id: "req-404"
        }),
        {
          status: 404,
          headers: {
            "Content-Type": "application/json"
          }
        }
      )
    );

    await expect(getJobStatus("missing")).rejects.toMatchObject({
      name: "ApiError",
      status: 404,
      message: "Job not found.",
      requestId: "req-404"
    });
  });

  it("bubbles up network errors", async () => {
    fetchMock.mockRejectedValue(new Error("Network down"));

    await expect(exportUserData("job-123")).rejects.toThrow("Network down");
  });

  it("formats validation requests as multipart form data", async () => {
    fetchMock.mockResolvedValue(
      new Response(
        JSON.stringify({
          job_id: "job-999",
          status: "queued"
        }),
        {
          status: 200,
          headers: {
            "Content-Type": "application/json"
          }
        }
      )
    );

    const file = new File(["cv"], "resume.pdf", { type: "application/pdf" });
    const response = await validateCV(file, "JD text", "uk");

    const [, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    const body = init.body as FormData;
    const uploadedFile = body.get("file") as File;

    expect(response.job_id).toBe("job-999");
    expect(init.method).toBe("POST");
    expect(uploadedFile.name).toBe("resume.pdf");
    expect(body.get("jd_text")).toBe("JD text");
    expect(body.get("market_profile")).toBe("uk");
  });

  it("uses the DELETE method for data deletion", async () => {
    fetchMock.mockResolvedValue(
      new Response(JSON.stringify({ deleted: true }), {
        status: 200,
        headers: {
          "Content-Type": "application/json"
        }
      })
    );

    await deleteUserData("job-123");

    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/user/data/job-123"),
      expect.objectContaining({
        method: "DELETE"
      })
    );
  });
});
