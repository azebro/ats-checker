# Phase 1: MVP — CV Validation + Basic JD Alignment (8–12 weeks)

[← Phase 0: Foundation](phase-0-foundation.md) | [Phase 2: Semantic Matching →](phase-2-semantic.md)

---

## Sprint 1.0 — Validation Bake-off (1–2 weeks)

**Goal:** Validate that Docling + cloud LLM NER meet the acceptance criteria from `docs/approach.md` §7.1 before committing the full stack.

**Bake-off Corpus (stratified by format and market):**

| Segment | Count | Format | Source |
|---------|-------|--------|--------|
| Standard UK CVs | 10 | PDF | Synthetic (LLM-generated) |
| Standard UK CVs | 10 | DOCX | Synthetic |
| Europass CVs | 5 | PDF | Europass template |
| Two-column PDFs | 5 | PDF | Creative templates |
| Scanned documents | 3 | PDF (image) | Degraded quality range |
| Agency-format CVs | 3 | DOCX | Bullhorn/Trac export style |
| Public-sector CVs | 2 | DOCX/PDF | NHS/Oleeo style |

**Bake-off Protocol:**
1. Run Docling on all documents — measure text extraction completeness per format
2. Run cloud LLM (Azure AI Foundry) structured extraction on Docling output — measure entity extraction quality per format
3. Run local BERT NER fallback — compare to cloud LLM baseline (benchmark, don't gate on it)
4. Measure section detection accuracy using rule-based detector
5. Record cost/document and P95 latency for cloud LLM calls

**Pass/Fail Criteria (per format, not just aggregate):**
- ≥90% section detection accuracy (per format segment)
- ≥85% entity extraction F1 (cloud LLM, per format segment)
- ≥95% of corpus parsed without critical failures (overall)
- P95 latency < 30s per document (cloud LLM path)
- Cost < $0.10 per document (cloud LLM path)

**Failure Taxonomy:** For each failure, categorize as: format issue, extraction issue, section detection issue, LLM issue — to guide component-level remediation.

**If bake-off fails:** Re-evaluate component choices per segment. Consider Unstructured (Apache-2.0) as Docling alternative for failing formats. Consider different LLM models or prompt strategies. Document findings and adjust plan before proceeding.

**Testing:**
- `test_section_detection_accuracy.py` — asserts ≥90% accuracy per format segment
- `test_entity_extraction_f1.py` — asserts ≥85% F1 for cloud LLM per format, records local NER baseline
- `test_corpus_parse_rate.py` — asserts ≥95% parse success rate overall
- `test_llm_cost_latency.py` — asserts P95 < 30s and cost < $0.10/doc

---

## Sprint 1.1 — Document Ingestion (2 weeks)

**Components:** C1, C2, C3, C4, C22

**Deliverables:**
- Stage 1 (File Triage): file format detection (magic bytes + extension), encoding detection (chardet), file size validation (<5MB warning, >5MB critical)
- Docling adapter: PDF + DOCX text extraction with reading-order preservation
- Surya adapter: OCR pipeline for scanned PDFs (runs on GPU container)
- PyMuPDF4LLM adapter: multi-column PDF extraction fallback
- Parser base class with consistent interface: `parse(file: bytes, format: FileFormat) → ParseResult`
- `ParseResult` model: raw_text, reading_order_text, metadata (pages, format, encoding, ocr_used, ocr_confidence)

**Testing:**
- Unit tests for file format detection (all supported formats + unsupported)
- Unit tests for encoding detection and file size thresholds
- Integration tests: Docling against 5 PDFs + 5 DOCX files
- Integration tests: Surya OCR against 3 scanned PDFs
- Integration tests: PyMuPDF4LLM against 3 multi-column PDFs
- Edge case tests: corrupt files, empty files, password-protected PDFs, >5MB files
- Test each parser adapter independently AND through the triage router

---

## Sprint 1.2 — Layout Analysis + Section Detection (2 weeks)

**Components:** C5, C6, C7

**Deliverables:**
- Stage 2 (Layout Risk Analysis): multi-column detection, table detection, header/footer detection, text-box detection, image-only page detection
- Hidden text detector: compare rendered vs extracted text, white-on-white check, zero-size font check
- Section heading detector: rule-based engine with UK/EU heading dictionary (from ats_process.md §4.8)
- Section heading synonym dictionary covering: experience, education, skills, summary, certifications, projects, languages, publications, references, contact + UK-specific: "Personal Statement", "Key Skills", "Career History", "Core Skills", "Areas of Expertise"
- Section boundary output: `list[Section(heading, canonical_name, start_pos, end_pos, text)]`

**Testing:**
- Unit tests for each layout risk detector (multi-column, tables, headers/footers, text-boxes, image-only)
- Unit tests for hidden text detection (white-on-white, zero-size fonts, normal text passes)
- Unit tests for section heading detection against the full synonym dictionary
- Unit tests for UK-specific headings ("Personal Statement" → summary, "Key Skills" → skills, "Career History" → experience)
- Edge case tests: creative headings ("My Journey", "Toolbox"), no headings at all, mixed case, headings with separators (===, ---)
- Integration tests: full layout analysis on 10 test CVs with known layout characteristics

---

## Sprint 1.3 — Entity Extraction (2 weeks)

**Components:** C8, C9, C10

**Deliverables:**
- LLM extractor (primary): Azure AI Foundry `StructuredExtractor[CandidateRecord]` with structured output for full CandidateRecord extraction, returning `ExtractionResult[CandidateRecord]` with model_id, cost_usd, confidence, fallback_used metadata
- **3-step provider fallback chain** (per architecture §16): Primary model → Alternate model (different deployment) → Local BERT NER. Each step populates `ExtractionMetadata` on the `CandidateRecord`
- Local BERT NER extractor (fallback): adapter for resume-ner-bert-v2 with chunking for >512 tokens
- Contact extractor: regex patterns for UK phone numbers, email, LinkedIn, GitHub + NER hybrid (name from first 500 chars, cross-validate with email prefix)
- Date extractor: multi-format parsing (Month YYYY, DD/MM/YYYY, YYYY, "Present"/"Current"/"Ongoing"), interval merging, total experience calculation
- Experience calculation: parse all date ranges → merge overlapping intervals → sum months
- **UK-specific field extraction:** right-to-work/visa status, notice period, driving licence (full/clean UK), security clearance (SC, DV, CTC, BPSS) — extracted as structured optional fields in CandidateRecord

**UK-Specific Phone Regex:**
```python
UK_PHONE = r'(?:\+?44[\s\-\.]?|0)\d{2,4}[\s\-\.]?\d{3,4}[\s\-\.]?\d{3,4}'
UK_MOBILE = r'(?:\+?44[\s\-\.]?7|07)\d{3}[\s\-\.]?\d{6}'
```

**Testing:**
- Unit tests for LLM extractor with mocked LLM responses (test prompt construction, response parsing, error handling, fallback to local NER)
- Unit tests for contact extraction: UK phone formats (landline, mobile, +44, 0-prefix), international formats, email edge cases, LinkedIn/GitHub URLs
- Unit tests for date parsing: all format variants, "Present" synonyms, ambiguous dates (03/04/2024), date ranges, gap detection
- Unit tests for experience calculation: overlapping roles, concurrent positions, gaps, "Present" as end date
- Integration tests: LLM extraction on 5 synthetic CVs, compare against expected CandidateRecord
- Fallback tests: simulate primary LLM failure → verify alternate model attempt → verify BERT NER fallback; each step populates `ExtractionResult.fallback_used`

---

## Sprint 1.4 — Scoring Engine + Basic JD Matching (2 weeks)

**Components:** C14 (partial), C15 (partial), C17 (partial), C20 (partial)

> **Note:** MVP scoring is a **"Parseability + Basic Alignment" score** — it operates without taxonomy enrichment, semantic matching, or full education/certification depth. Scores are accurate for format/structure assessment but should be labelled as "preliminary" for keyword alignment until Phase 2 adds ESCO/semantic matching.

**Deliverables:**
- Scoring engine implementing §5.12 weighted model, taking `ScoringInput` (LayoutReport + CandidateRecord + MatchResult + MarketContext) as input per architecture §3:
  - Dimension A — Parseability (0–40): file format (15), text extraction (10), layout simplicity (10), header/footer safety (5)
  - Dimension B — Section Completeness (0–25): contact (8), experience (10), education (4), skills/certs (3)
  - Dimension C — Keyword Alignment (0–25): required exact-match (15), synonyms (5), coverage across sections (5) — only in Full Score mode
  - Dimension D — Consistency (0–10): dates (4), headings (3), entry schema (3)
  - Dimension E — Penalties (0 to −15 cap): hidden text (−15), image-only (−15), header/footer info (−10), columns/tables (−8), creative headings (−4), excessive repetition (−4)
- Two operating modes: Standalone (rescale A+B+D to 100) and Full Score (all dimensions)
- Score interpretation bands: 90–100 Strong, 75–89 Usable, 60–74 Moderate risk, <60 Likely issues
- 15 binary checks (pass/fail with severity: Critical/Warning/Info) per §5.12
- Basic JD parser: deterministic keyword extraction from JD text (required vs preferred skills, experience threshold, education level)
- Exact-match keyword gap analysis: required skills from JD vs skills found in CV
- Report generator: structured JSON output + human-readable fix recommendations

**Testing:**
- Unit tests for each scoring dimension (A through E) independently with known inputs and expected scores
- Unit tests for penalty calculation: each penalty type, cap at −15, floor at 0
- Unit tests for mode switching: Standalone rescaling vs Full Score
- Unit tests for all 15 binary checks with pass/fail examples
- Unit tests for score interpretation bands (boundary values: 59, 60, 74, 75, 89, 90)
- Unit tests for JD keyword extraction from sample JDs
- Unit tests for exact-match gap analysis
- Unit tests for report generation (JSON structure, recommendation text)
- Integration tests: full pipeline (Stage 1→5) on 5 CVs, verify end-to-end scores match manual calculations
- Parameterized tests: score same CV in both Standalone and Full Score modes, verify consistency

---

## Sprint 1.5 — API + Integration + Polish (1–2 weeks)

**Components:** C21 (partial)

**Deliverables:**
- FastAPI application with routes:
  - `POST /api/v1/cv/validate` — upload CV (PDF/DOCX), optional JD text → returns job ID (async)
  - `GET /api/v1/jobs/{id}` — poll job status/result → ScoreReport when complete
  - `GET /api/v1/health` — health check
  - `GET /api/v1/health/ready` — readiness check (DB + LLM + queue connectivity)
  - `DELETE /api/v1/jobs/{id}` — delete job and associated data
- Request validation (file type, file size, content type, MIME sniffing, macro detection)
- Async processing: API uploads CV to Blob Storage → enqueues job_id to Service Bus → Worker reads from Blob → processes → stores result in SQL → deletes/expires blob
- Error handling middleware (structured error responses)
- **Per-stage failure handling** per architecture §16: corrupt file → fail immediately, OCR low confidence → proceed with warning, LLM timeout → 3-step fallback chain, ESCO unavailable → proceed without taxonomy
- OpenAPI documentation (auto-generated)
- Application Insights integration (request tracing, LLM call metrics, cost per document)
- Pipeline orchestrator: wire all 5 stages with `ValidationJob` state machine transitions (queued → leased → processing → completed/failed)
- Redaction pipeline active: sensitive fields stripped before LLM calls
- Deployment to dev environment via GitHub Actions

**Testing:**
- API endpoint tests using FastAPI `TestClient`
- Upload validation tests (wrong file type, too large, empty file, malformed PDF, macros, valid PDF, valid DOCX)
- Async job flow tests: submit → poll → receive ScoreReport
- Job deletion tests: verify cascade across SQL **and** Blob Storage
- Health endpoint tests (healthy and degraded states)
- Error handling tests (LLM timeout, parser failure, invalid input, queue unavailable)
- Redaction tests: verify LLM receives redacted input (no DOB, photo, nationality)
- Security tests: MIME sniffing, file-bomb rejection, macro rejection
- Load testing baseline: establish response time benchmarks
- **LLM provider contract tests:** freeze canonical extraction schema, verify `ExtractionResult[T]` output structure across approved models
- **Per-stage failure scenario tests:** each of the 11 scenarios from architecture §16 (corrupt file, password-protected, OCR low confidence, LLM timeout, etc.)

---

## Phase 1 Exit Criteria

- ✅ Accepts PDF/DOCX uploads via async API (submit → poll → result)
- ✅ Detects layout risks (columns, tables, hidden text)
- ✅ Extracts contacts and sections with UK awareness
- ✅ Produces 0–100 ATS compatibility score (labelled "preliminary" for keyword dimension)
- ✅ Provides actionable fix suggestions
- ✅ When JD provided: deterministic keyword extraction + exact-match gap analysis
- ✅ Cloud LLM (Azure AI Foundry) operational with local NER fallback benchmarked
- ✅ Redaction pipeline active before LLM calls
- ✅ UK-specific fields extracted (right-to-work, notice period, driving licence, security clearance)
- ✅ Deployed to dev environment on Azure Container Apps
- ✅ ≥85% test coverage, all CI gates passing
