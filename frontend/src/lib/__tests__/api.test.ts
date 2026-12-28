import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import {
  deleteJob,
  deleteUserData,
  exportUserData,
  getJobStatus,
  getProfiles,
  validateCV
} from "@/lib/api";
import { getJobToken, saveJobToken } from "@/lib/jobTokens";
import { createJobResponse, sampleProfiles } from "@/test-fixtures";

const fetchMock = vi.fn();

describe("API client", () => {
  beforeEach(() => {
    fetchMock.mockReset();
    vi.stubGlobal("fetch", fetchMock);
    sessionStorage.clear();
    saveJobToken("job-123", "token-123");
    saveJobToken("missing", "token-missing");
  });

  afterEach(() => {
    vi.restoreAllMocks();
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
          Accept: "application/json",
          Authorization: "Bearer token-123"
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
          status: "queued",
          access_token: "token-999"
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
    expect(getJobToken("job-999")).toBe("token-999");
    expect(init.method).toBe("POST");
    expect(init.headers).not.toHaveProperty("Authorization");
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
        method: "DELETE",
        headers: expect.objectContaining({ Authorization: "Bearer token-123" })
      })
    );
    expect(() => getJobToken("job-123")).toThrow(/No access token/);
  });

  it("uses the matching token for export and retains other jobs' tokens", async () => {
    saveJobToken("job-456", "token-456");
    fetchMock.mockResolvedValue(new Response("{}", { status: 200 }));
    await exportUserData("job-456");
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/user/data/job-456"),
      expect.objectContaining({ headers: expect.objectContaining({ Authorization: "Bearer token-456" }) })
    );
    expect(getJobToken("job-123")).toBe("token-123");
  });

  it("deletes jobs with their token and handles an empty response", async () => {
    saveJobToken("job-456", "token-456");
    fetchMock.mockResolvedValue(new Response(null, { status: 204 }));
    await deleteJob("job-123");
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/jobs/job-123"),
      expect.objectContaining({ method: "DELETE", headers: expect.objectContaining({ Authorization: "Bearer token-123" }) })
    );
    expect(() => getJobToken("job-123")).toThrow(/No access token/);
    expect(getJobToken("job-456")).toBe("token-456");
  });

  it("retains the token when deletion fails", async () => {
    fetchMock.mockResolvedValue(new Response("{}", { status: 500 }));
    await expect(deleteUserData("job-123")).rejects.toThrow();
    expect(getJobToken("job-123")).toBe("token-123");
  });

  it("fails closed when the token is missing or storage cannot be read", async () => {
    await expect(getJobStatus("absent")).rejects.toThrow(/No access token/);
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => { throw new Error("blocked"); });
    await expect(exportUserData("job-123")).rejects.toThrow(/session storage is unavailable/);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("reports failed token removal after deletion", async () => {
    fetchMock.mockResolvedValue(new Response("{}", { status: 200 }));
    vi.spyOn(Storage.prototype, "removeItem").mockImplementation(() => { throw new Error("blocked"); });
    await expect(deleteUserData("job-123")).rejects.toThrow(/job was deleted.*could not be removed/);
  });

  it("rejects validation responses without a token", async () => {
    fetchMock.mockResolvedValue(new Response(JSON.stringify({ job_id: "job-new", status: "queued" })));
    await expect(validateCV(new File(["cv"], "resume.pdf"))).rejects.toThrow(/access token was missing/);
    expect(() => getJobToken("job-new")).toThrow(/No access token/);
  });
});
