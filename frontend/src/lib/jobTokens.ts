const TOKEN_PREFIX = "ats-checker:job-token:";

export function saveJobToken(jobId: string, token: string): void {
  if (typeof jobId !== "string" || !jobId.trim() || typeof token !== "string" || !token.trim()) {
    throw new Error("The validation job was created, but its access token was missing. Its results cannot be accessed.");
  }

  try {
    window.sessionStorage.setItem(TOKEN_PREFIX + jobId, token);
  } catch {
    throw new Error("The validation job was created, but its access token could not be saved in this browser session. Its results cannot be accessed.");
  }
}

export function getJobToken(jobId: string): string {
  let token: string | null;
  try {
    token = window.sessionStorage.getItem(TOKEN_PREFIX + jobId);
  } catch {
    throw new Error("Browser session storage is unavailable. The access token for this job cannot be read.");
  }
  if (!token?.trim()) {
    throw new Error("No access token is available for this job in this browser session. Start a new validation.");
  }
  return token;
}

export function removeJobToken(jobId: string): void {
  try {
    window.sessionStorage.removeItem(TOKEN_PREFIX + jobId);
  } catch {
    throw new Error("The job was deleted, but its access token could not be removed from browser session storage.");
  }
}
