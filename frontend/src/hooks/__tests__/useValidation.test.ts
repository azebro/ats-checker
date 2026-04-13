import { act, renderHook, waitFor } from "@testing-library/react";
import { HttpResponse, http } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, describe, expect, it, vi } from "vitest";

import { useValidation } from "@/hooks/useValidation";
import { createJobResponse } from "@/test-fixtures";

const server = setupServer();
const BACKOFF_DELAYS = [800, 1200, 1800, 2600, 4000, 6000, 9000];

beforeAll(() => {
  server.listen({ onUnhandledRequest: "error" });
});

afterEach(() => {
  server.resetHandlers();
  vi.useRealTimers();
  vi.restoreAllMocks();
});

afterAll(() => {
  server.close();
});

describe("useValidation", () => {
  it("starts in the idle state when no job is provided", () => {
    const { result } = renderHook(() => useValidation());

    expect(result.current.state).toBe("idle");
    expect(result.current.jobId).toBeNull();
    expect(result.current.job).toBeNull();
    expect(result.current.error).toBeNull();
  });

  it("uploads a CV, polls, and completes successfully", async () => {
    server.use(
      http.post(/\/api\/v1\/cv\/validate$/, () =>
        HttpResponse.json({
          job_id: "job-123",
          status: "queued"
        })
      ),
      http.get(/\/api\/v1\/jobs\/job-123$/, () =>
        HttpResponse.json(createJobResponse({ status: "completed" }))
      )
    );

    const { result } = renderHook(() => useValidation());
    const file = new File(["cv"], "resume.pdf", { type: "application/pdf" });

    await act(async () => {
      const jobId = await result.current.upload(file, "JD text", "uk");
      expect(jobId).toBe("job-123");
    });

    await waitFor(() => {
      expect(result.current.state).toBe("completed");
    });

    expect(result.current.jobId).toBe("job-123");
    expect(result.current.job?.status).toBe("completed");
    expect(result.current.error).toBeNull();
  });

  it("surfaces upload failures", async () => {
    server.use(
      http.post(/\/api\/v1\/cv\/validate$/, () =>
        HttpResponse.json(
          {
            error: {
              message: "Unsupported file format."
            },
            request_id: "req-1"
          },
          { status: 400 }
        )
      )
    );

    const { result } = renderHook(() => useValidation());
    const file = new File(["bad"], "resume.txt", { type: "text/plain" });

    await expect(result.current.upload(file)).rejects.toThrow("Unsupported file format.");

    await waitFor(() => {
      expect(result.current.state).toBe("failed");
    });

    expect(result.current.error).toBe("Unsupported file format.");
  });

  it("uses exponential backoff while polling", async () => {
    let callCount = 0;
    const queuedCallbacks: Array<() => void> = [];
    const originalSetTimeout = window.setTimeout.bind(window);
    const timeoutSpy = vi
      .spyOn(window, "setTimeout")
      .mockImplementation(((callback: TimerHandler, delay?: number) => {
        const numericDelay = Number(delay);
        if (BACKOFF_DELAYS.includes(numericDelay)) {
          queuedCallbacks.push(callback as () => void);
          return queuedCallbacks.length;
        }

        return originalSetTimeout(callback, delay);
      }) as typeof window.setTimeout);

    server.use(
      http.get(/\/api\/v1\/jobs\/job-123$/, () => {
        callCount += 1;

        return HttpResponse.json(
          createJobResponse({
            status: callCount >= 4 ? "completed" : "processing",
            completed_at: callCount >= 4 ? "2026-01-01T09:05:00Z" : null
          })
        );
      })
    );

    renderHook(() => useValidation("job-123"));

    await waitFor(() => {
      expect(callCount).toBe(1);
    });

    expect(timeoutSpy).toHaveBeenCalledWith(expect.any(Function), 800);

    await act(async () => {
      queuedCallbacks.shift()?.();
    });

    await waitFor(() => {
      expect(callCount).toBe(2);
    });
    expect(timeoutSpy).toHaveBeenCalledWith(expect.any(Function), 1200);

    await act(async () => {
      queuedCallbacks.shift()?.();
    });

    await waitFor(() => {
      expect(callCount).toBe(3);
    });
    expect(timeoutSpy).toHaveBeenCalledWith(expect.any(Function), 1800);
  });

  it.each(["completed", "failed", "expired", "deleted", "dead_lettered"] as const)(
    "stops polling in the %s terminal state",
    async (status) => {
      let callCount = 0;
      const timeoutSpy = vi.spyOn(window, "setTimeout");

      server.use(
        http.get(/\/api\/v1\/jobs\/job-123$/, () => {
          callCount += 1;
          return HttpResponse.json(
            createJobResponse({
              status,
              error:
                status === "completed"
                  ? null
                  : {
                      code: "terminal",
                      message: `Job ${status}.`,
                      details: {},
                      transient: false
                    }
            })
          );
        })
      );

      const { result } = renderHook(() => useValidation("job-123"));

      await waitFor(() => {
        expect(result.current?.state).toBe(status === "completed" ? "completed" : "failed");
      });

      expect(callCount).toBe(1);
      expect(
        timeoutSpy.mock.calls.some(([, delay]) => BACKOFF_DELAYS.includes(Number(delay)))
      ).toBe(false);
    }
  );

  it("handles polling errors", async () => {
    server.use(
      http.get(/\/api\/v1\/jobs\/job-123$/, () =>
        HttpResponse.json(
          {
            error: {
              message: "Backend unavailable."
            }
          },
          { status: 503 }
        )
      )
    );

    const { result } = renderHook(() => useValidation("job-123"));

    await waitFor(() => {
      expect(result.current?.state).toBe("failed");
    });

    expect(result.current?.error).toBe("Backend unavailable.");
  });

  it("refreshes the current job on demand", async () => {
    let status = "processing";

    server.use(
      http.get(/\/api\/v1\/jobs\/job-123$/, () =>
        HttpResponse.json(createJobResponse({ status: status as "processing" | "completed" }))
      )
    );

    const { result } = renderHook(() => useValidation("job-123"));

    expect(result.current?.state).toBe("processing");

    status = "completed";

    await act(async () => {
      await result.current?.refresh();
    });

    await waitFor(() => {
      expect(result.current?.state).toBe("completed");
    });
  });
});
