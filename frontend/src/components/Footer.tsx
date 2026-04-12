const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export function Footer() {
  return (
    <footer className="panel px-6 py-5 text-sm text-slate-600 sm:px-8">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <p className="font-semibold text-slate-900">ATS CV Validator</p>
          <p className="mt-1 max-w-2xl leading-6">
            Candidate-side scoring only. Uploaded data is processed for validation, exportable on
            request, and scheduled for deletion after 24 hours.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-4 text-sm font-medium text-slate-700">
          <a className="transition hover:text-slate-950" href={`${API_BASE}/api/v1/privacy/policy`} rel="noreferrer" target="_blank">
            Privacy policy
          </a>
          <a className="transition hover:text-slate-950" href={`${API_BASE}/api/v1/health`} rel="noreferrer" target="_blank">
            API health
          </a>
        </div>
      </div>
    </footer>
  );
}