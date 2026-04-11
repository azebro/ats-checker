# Phase 3: EU Expansion + GDPR + Frontend (6–10 weeks)

[← Phase 2: Semantic Matching](phase-2-semantic.md) | [Phase 4: Advanced Features →](phase-4-advanced.md)

---

## Sprint 3.1 — Market Profiles + Multilingual Support (3–4 weeks)

**Deliverables:**
- Market profile configuration system implementing `MarketProfile` entity per architecture §15: profile_id, name, max_pages, photo_policy, date_format, heading_synonyms. Selectable per-request via `MarketContext` (UK, DACH-traditional, DACH-international, France, Netherlands, Nordics, Southern Europe, CEE, Pan-European/Europass)
- Per-profile rules: page length expectations, photo policy, personal data tolerance, section heading variants, date format preferences
- Language detection for CV and JD (langdetect or fasttext)
- Multilingual section-heading dictionaries (German, French, Dutch, Spanish, Italian, Polish)
- CEFR language level parsing (A1–C2)
- Europass format detection and parsing (XML/PDF structure)
- Country-specific photo/personal-data guidance
- Multilingual skills normalization via ESCO's 28-language support

**Testing:**
- Unit tests for each market profile: verify rules match documented conventions (page limits, photo warnings, heading recognition)
- Unit tests for language detection: English, German, French, Dutch, Spanish, Italian, Polish CVs
- Unit tests for multilingual section headings: "Berufserfahrung" → experience, "Formation" → education, etc.
- Unit tests for CEFR parsing: all levels, various formats ("B2", "Upper Intermediate (B2)", "CEFR B2")
- Unit tests for Europass detection and parsing
- Integration tests: end-to-end pipeline with German, French, and Europass CVs
- Market profile consistency tests: same CV scored under different profiles produces expected variation

---

## Sprint 3.2 — GDPR Compliance Features (2–3 weeks)

> **Note:** A minimum privacy baseline (redaction before LLM calls, ephemeral processing, audit logging) was established in Phase 0. This sprint completes the full GDPR feature set.

**Deliverables:**
- Privacy notice and data processing documentation
- Explicit retention schedule with configurable deletion windows
- User data deletion endpoint (`DELETE /api/v1/user/data`)
- User data export endpoint (`GET /api/v1/user/data/export`)
- Enhanced redaction pipeline: full coverage of all sensitive field types
- Audit logging for data access and processing
- Cookie consent and privacy preferences (frontend)
- Data processing agreements (DPA) documentation for AI providers

**Testing:**
- Unit tests for redaction pipeline: verify all sensitive field types are properly masked
- Unit tests for data deletion: verify cascade across primary storage, derived artifacts, caches
- Unit tests for data export: verify complete data package format
- Integration tests: deletion endpoint → verify data removed from SQL + any caches
- Integration tests: redaction pipeline → verify LLM receives redacted input
- Compliance tests: verify audit log entries for all data operations

---

## Sprint 3.3 — React/Next.js Frontend (3–4 weeks)

**Deliverables:**
- Next.js application with TypeScript
- Upload flow: drag-and-drop CV (PDF/DOCX) + optional JD text area
- Results page: score visualization (gauge/ring chart), dimension breakdown, binary check list, recommendations
- Market profile selector (dropdown/radio)
- Gap analysis visualization: matched/missing/partial skills with color coding
- Responsive design (mobile-friendly)
- Accessibility (WCAG 2.1 AA)
- API client connecting to FastAPI backend
- Docker build + deployment to Azure Container Apps

**Testing:**
- Component tests (React Testing Library): upload form, score display, gap analysis
- E2E tests (Playwright): full upload → results flow
- Accessibility tests: axe-core automated checks
- Responsive tests: viewport breakpoints

---

## Phase 3 Exit Criteria

- ✅ Market profiles selectable for 8 European regions
- ✅ Multilingual section headings recognized (7 languages)
- ✅ Europass format detected and parsed
- ✅ GDPR compliance features operational (delete, export, redaction, audit)
- ✅ Frontend deployed and functional
- ✅ ≥85% backend test coverage, ≥80% frontend coverage
