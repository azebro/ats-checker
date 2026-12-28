import {
  type ApiErrorPayload,
  type JobResponse,
  type MarketProfile,
  type PrivacyPolicy,
  type ProfilesResponse,
  type ValidateResponse
} from "@/lib/types";
import { getJobToken, removeJobToken, saveJobToken } from "@/lib/jobTokens";

const API_BASE = "";

class ApiError extends Error {
  readonly status: number;
  readonly requestId?: string;

  constructor(message: string, status: number, requestId?: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.requestId = requestId;
  }
}

function resolveUrl(path: string): string {
  if (/^https?:\/\//.test(path)) {
    return path;
  }

  const base =
    API_BASE || (typeof window !== "undefined" ? window.location.origin : "http://localhost");

  return new URL(path, base).toString();
}

const DEFAULT_TIMEOUT_MS = 30_000;

async function requestJson<T>(path: string, init?: RequestInit, onSuccess?: () => void): Promise<T> {
  const response = await fetch(resolveUrl(path), {
    ...init,
    headers: {
      Accept: "application/json",
      ...(init?.headers ?? {})
    },
    signal: init?.signal ?? AbortSignal.timeout(DEFAULT_TIMEOUT_MS),
    cache: "no-store"
  });

  if (!response.ok) {
    let payload: ApiErrorPayload | null = null;

    try {
      payload = (await response.json()) as ApiErrorPayload;
    } catch {
      payload = null;
    }

    const message = payload?.error?.message ?? `Request failed with status ${response.status}`;
    throw new ApiError(message, response.status, payload?.request_id);
  }

  onSuccess?.();
  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

function jobHeaders(jobId: string): HeadersInit {
  return { Authorization: `Bearer ${getJobToken(jobId)}` };
}

export async function validateCV(
  file: File,
  jd?: string,
  profile?: string
): Promise<ValidateResponse> {
  const formData = new FormData();

  formData.append("file", file);

  if (jd && jd.trim().length > 0) {
    formData.append("jd_text", jd);
  }

  if (profile && profile.trim().length > 0) {
    formData.append("market_profile", profile);
  }

  const response = await requestJson<ValidateResponse>("/api/v1/cv/validate", {
    method: "POST",
    body: formData
  });
  saveJobToken(response.job_id, response.access_token);
  return response;
}

export async function getJobStatus(jobId: string): Promise<JobResponse> {
  return requestJson<JobResponse>(`/api/v1/jobs/${jobId}`, { headers: jobHeaders(jobId) });
}

export async function deleteJob(jobId: string): Promise<void> {
  return requestJson<void>(`/api/v1/jobs/${jobId}`, {
    method: "DELETE",
    headers: jobHeaders(jobId)
  }, () => removeJobToken(jobId));
}

export async function getProfiles(): Promise<MarketProfile[]> {
  const response = await requestJson<ProfilesResponse>("/api/v1/profiles");
  return response.profiles;
}

export async function exportUserData(jobId: string): Promise<Record<string, unknown>> {
  return requestJson<Record<string, unknown>>(`/api/v1/user/data/${jobId}`, {
    headers: jobHeaders(jobId)
  });
}

export async function deleteUserData(jobId: string): Promise<Record<string, unknown>> {
  return requestJson<Record<string, unknown>>(`/api/v1/user/data/${jobId}`, {
    method: "DELETE",
    headers: jobHeaders(jobId)
  }, () => removeJobToken(jobId));
}

export async function getPrivacyPolicy(): Promise<PrivacyPolicy> {
  return requestJson<PrivacyPolicy>("/api/v1/privacy/policy");
}

export { API_BASE, ApiError };
