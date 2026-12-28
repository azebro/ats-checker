"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { getJobStatus, validateCV } from "@/lib/api";
import type { JobResponse } from "@/lib/types";

const TERMINAL_SUCCESS = new Set(["completed"]);
const TERMINAL_FAILURE = new Set(["failed", "expired", "deleted", "dead_lettered"]);
const BACKOFF_MS = [800, 1200, 1800, 2600, 4000, 6000, 9000];

export type ValidationState = "idle" | "uploading" | "processing" | "completed" | "failed";

export interface UseValidationResult {
  state: ValidationState;
  jobId: string | null;
  job: JobResponse | null;
  error: string | null;
  upload: (file: File, jd?: string, profile?: string) => Promise<string>;
  refresh: () => Promise<void>;
  reset: () => void;
}

export function useValidation(initialJobId?: string): UseValidationResult {
  const [state, setState] = useState<ValidationState>(initialJobId ? "processing" : "idle");
  const [jobId, setJobId] = useState<string | null>(initialJobId ?? null);
  const [job, setJob] = useState<JobResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const attemptRef = useRef(0);
  const timerRef = useRef<number | null>(null);
  const mountedRef = useRef(true);

  const clearTimer = useCallback((): void => {
    if (timerRef.current !== null) {
      window.clearTimeout(timerRef.current);
      timerRef.current = null;
    }
  }, []);

  const pollOnce = useCallback(async function poll(activeJobId: string): Promise<void> {
    try {
      const nextJob = await getJobStatus(activeJobId);

      if (!mountedRef.current) return;

      setJob(nextJob);

      if (TERMINAL_SUCCESS.has(nextJob.status)) {
        setState("completed");
        return;
      }

      if (TERMINAL_FAILURE.has(nextJob.status)) {
        setState("failed");
        setError(nextJob.error?.message ?? "Validation failed.");
        return;
      }

      setState("processing");
      const delay = BACKOFF_MS[Math.min(attemptRef.current, BACKOFF_MS.length - 1)];
      attemptRef.current += 1;
      timerRef.current = window.setTimeout(() => {
        void poll(activeJobId);
      }, delay);
    } catch (caughtError) {
      if (!mountedRef.current) return;
      setState("failed");
      setError(caughtError instanceof Error ? caughtError.message : "Validation request failed.");
    }
  }, []);

  async function refresh(): Promise<void> {
    if (!jobId) {
      return;
    }

    clearTimer();
    attemptRef.current = 0;
    setState("processing");
    await pollOnce(jobId);
  }

  async function upload(file: File, jd?: string, profile?: string): Promise<string> {
    setState("uploading");
    setError(null);
    setJob(null);
    attemptRef.current = 0;
    clearTimer();

    try {
      const response = await validateCV(file, jd, profile);

      setJobId(response.job_id);

      if (response.status === "completed") {
        setState("completed");
      } else if (TERMINAL_FAILURE.has(response.status)) {
        setState("failed");
        setError("Validation failed.");
      } else {
        setState("processing");
        void pollOnce(response.job_id);
      }

      return response.job_id;
    } catch (caughtError) {
      setState("failed");
      setError(caughtError instanceof Error ? caughtError.message : "Validation request failed.");
      throw caughtError;
    }
  }

  function reset(): void {
    clearTimer();
    attemptRef.current = 0;
    setState("idle");
    setJobId(null);
    setJob(null);
    setError(null);
  }

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      clearTimer();
    };
  }, [clearTimer]);

  useEffect(() => {
    if (!initialJobId) {
      return undefined;
    }

    clearTimer();
    attemptRef.current = 0;
    void pollOnce(initialJobId);

    return () => {
      clearTimer();
    };
  }, [clearTimer, initialJobId, pollOnce]);

  return {
    state,
    jobId,
    job,
    error,
    upload,
    refresh,
    reset
  };
}
