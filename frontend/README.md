# ATS Checker — Frontend

Next.js 14 frontend for the ATS CV Validator. Upload a CV (optionally with a JD), pick a market profile, and get a scored report with gap analysis and recommendations.

See the [top-level README](../README.md) for the full project overview.

## Stack

- **Next.js 14** (App Router, standalone output)
- **React 18** · **TypeScript 5**
- **Tailwind CSS 3**
- **Vitest** + **React Testing Library** + **MSW** for tests
- **ESLint** (`next lint`) + `tsc --noEmit` for type safety

## Scripts

```bash
npm install
npm run dev          # Dev server on http://localhost:3000
npm run build        # Production build (standalone)
npm run start        # Run the production build
npm test             # Vitest (52 tests across 10 files)
npm run test:watch
npm run test:coverage
npm run typecheck    # tsc --noEmit
npm run lint         # next lint
```

## Environment

| Variable | Purpose | Default |
|----------|---------|---------|
| `NEXT_PUBLIC_API_URL` | Backend API base URL used by the `/api/[...path]` proxy | `http://localhost:8000` |

Create `frontend/.env.local` to override:

```bash
echo "NEXT_PUBLIC_API_URL=https://<your-api>.azurecontainerapps.io" > .env.local
npm run dev
```

## Project layout

```
src/
├── app/                 Next.js App Router pages + API proxy route
│   ├── page.tsx         Upload page
│   ├── results/         Results page (score, gaps, recommendations)
│   └── api/[...path]/   Catch-all proxy to FastAPI backend
├── components/          UI components (ScoreGauge, GapAnalysis, UploadForm, …)
│   └── __tests__/       Component tests
├── hooks/               Custom hooks (e.g. useValidation with exponential backoff polling)
├── lib/                 API client, formatters, shared utilities
├── test-fixtures.ts     Shared test data
└── test-setup.ts        Vitest + Testing Library global setup
```

## Key features

- Drag-and-drop CV upload (PDF / DOCX)
- Market profile selector (UK, DACH, France, Europass, generic EU — flag emojis)
- Optional JD input for full-score mode
- `ScoreGauge`, `DimensionBreakdown`, `BinaryChecks`, `GapAnalysis`, `Recommendations` components
- GDPR data export and deletion controls
- Exponential-backoff polling (800 ms → 9 s) for async job status
- Error boundaries and loading skeletons
- Responsive, mobile-first design

## Docker

The Dockerfile produces a slim standalone image (see `Dockerfile` and `next.config.mjs`). For local full-stack hot reload use `docker-compose.dev.yml` in the repo root.
