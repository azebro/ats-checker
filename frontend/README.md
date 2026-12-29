# ATS Checker — Frontend

Next.js 16 / React 19 interface for CV upload and report viewing. Read the [root README](../README.md#current-limitations-and-privacy) before using personal data or hosting the application.

## Development

Use Node.js 22.13+ on the 22.x line (as in CI), or Node.js 24+, and npm. Run from `frontend/` with a backend available:

```bash
npm ci
npm run dev          # http://localhost:3000
npm test             # Vitest
npm run typecheck
npm run lint
npm run build
npm run start        # starts a production build
```

Next.js supports ESLint 10, but some bundled lint plugins have not updated their peer dependency ranges, so npm may emit peer warnings.

The Next.js server proxies `/api/*` to the backend using **`API_URL`**, defaulting to `http://localhost:8000`. Set it in `.env.local` when the backend is elsewhere:

```bash
API_URL=http://localhost:8000
```

This URL is resolved from the Next.js server, not the browser. The proxy does not read `NEXT_PUBLIC_API_URL`. The proxy times out after 30 seconds; long synchronous validations may fail at the proxy even if processing continues on the backend. Do not expose the app publicly without protecting the backend and reviewing the privacy limitations.

Docker builds exclude `.env` files; provide `API_URL` to the running container
through its environment instead.

## Layout

- `src/app/page.tsx`: upload page; `src/app/results/[jobId]/page.tsx`: results.
- `src/app/api/[...path]/route.ts`: server-side API proxy.
- `src/components/`, `src/hooks/`, `src/lib/`: UI, validation state and API client.
- `src/**/__tests__/`: component, hook, API client and page tests.

The UI supports PDF/DOCX uploads, market profiles, optional JD input and data export/deletion controls. The latter do not guarantee deletion from all logs, caches, backups or external providers. See the [backend README](../backend/README.md) for API details.

Each validation requires a backend that returns an anonymous, per-job access token. The frontend keeps it in the current tab's `sessionStorage` and sends it in the Authorization header for job status, export and deletion requests. A result link alone does not grant access: use the same browser session, and expect access to be lost when session storage is cleared or the tab is closed. Storage may be copied when a tab is duplicated; do not rely on tab isolation as a security boundary. Browser scripts on the same origin can read these tokens, so protect the app against XSS and use HTTPS. If storage is unavailable or the token is missing, the UI reports an error; if saving fails after upload, the job may already exist but cannot be accessed from the UI.
