# ATS CV Validator: Approach Document

> **Date:** 2026-04-10
> **Status:** Decision document — Hybrid Compose recommended
> **Scope:** Candidate-side CV validator for UK and European markets

---

## 1. Executive Summary

This document defines the approach for building a **candidate-side ATS CV validator** that checks CVs for ATS compatibility and aligns them to job postings, with a primary focus on the **UK and European markets**.

**Recommended approach: Hybrid Compose** (Approach C). After evaluating three build strategies — Build From Zero, Fork Existing Tool, and Hybrid Compose — the Hybrid approach offers the best balance of time-to-quality, parsing accuracy, and UK/EU readiness. It leverages battle-tested open-source components (Docling for document parsing, pre-trained NER models for entity extraction, ESCO for skills taxonomy) while building custom logic only where market-specific differentiation is required.

**Key constraints:**

- **UK/EU market focus** — UK CV conventions, European country-specific norms, multilingual awareness
- **Dual taxonomy** — ESCO for skills (multilingual, EU-native); UK SOC 2020 for occupation/job-title normalization
- **EU AI Act awareness** — candidate-side advisory positioning (lower risk tier), but adopt best practices proactively
- **Best-tool-first** — tools selected purely on quality and capability, regardless of license (GPL/AGPL acceptable); cloud APIs (GPT, Claude, cloud NER) are viable accelerators

---

## 2. Product Scope

### 2.1 Core Features

The validator delivers two distinct capabilities:

1. **General CV Validation (Standalone Mode)** — Assesses parseability, formatting safety, structural completeness, and contact information extraction without requiring a job description. Scores against Parseability, Section Completeness, and Consistency dimensions (see ats_process.md §5.12, Mode 2).

2. **JD Alignment (Full Score Mode)** — When a job description is provided, adds keyword matching, skills gap analysis, and semantic similarity scoring. Scores across all five dimensions including Keyword Alignment (see ats_process.md §5.12, Mode 1).

### 2.2 Target User

Candidates applying to UK and European jobs — primarily job seekers directly, with potential expansion to career coaches and recruitment agencies.

### 2.3 UK/EU-Specific Requirements

#### UK CV Conventions
- **2-page standard** — do not penalize 2-page CVs (3 pages acceptable for senior roles)
- **Personal Statement / Profile** at the top is normal and expected
- **Key Skills** section is common and ATS-helpful
- **UK date formats** — prefer `Month YYYY`; accept `DD/MM/YYYY` but warn about international ambiguity
- **No photo** — warn against photos in UK mode (anti-discrimination alignment)
- **"References available on request"** — accept but do not require
- **British English** as default spelling/terminology
- **UK-specific qualifications the validator must recognize:**
  - **Academic:** GCSEs, AS-Levels, A-Levels, Foundation Degrees, BSc/BA (Hons), MSc/MA, PhD/DPhil
  - **Vocational:** HNC, HND, BTECs, NVQ/RQF levels 1–8, City & Guilds
  - **Apprenticeships:** Levels 2–7 (Intermediate through Degree Apprenticeships)
  - **Chartered/professional statuses:** MRICS, ACCA, CIPD, CEng, MCIPS, PRINCE2, CFA, CIMA, ACA, RIBA, etc.
- **UK-specific extraction fields:**
  - Right-to-work status / visa sponsorship requirements
  - Notice period
  - Driving licence (full/clean UK)
  - Security clearance levels (SC, DV, CTC, BPSS)

#### European CV Conventions
- **Europass awareness** — support parsing; recommend for EU/public-sector portability but note limitations for competitive private-sector roles
- **Country-specific norms** (see §2.4 Market Profiles):
  - DACH: photo common (traditional employers), structured/complete CVs, gaps scrutinized
  - France: short targeted CV, education prominence, photo declining
  - Nordics: clean/minimal, equality-oriented, photo strongly discouraged
  - Southern Europe: more personal-detail tolerant, photo common
- **CEFR language levels** (`A1–C2`) widely understood and expected
- **Education prominence** — higher than US norms in many European markets

#### Skills & Occupation Taxonomy Architecture
- **UK SOC 2020 is primary for UK job title and occupation normalization** — direct alignment with ONS labour-market data, UK government statistics, and UK-specific role classifications
- **ESCO is primary for skills taxonomy, multilingual synonyms, and EU crosswalks** — 28 languages, EU-native, maps to ISCO occupations; use for skill-level matching and gap analysis
- **Mapping layer between UK SOC and ESCO is required** — no official crosswalk exists; build approximate bidirectional mapping for occupation ↔ skill linkage
- Custom synonym dictionaries for UK-specific job titles and colloquial terms

#### Processing Model
- **Cloud and local processing both acceptable** — no GDPR-driven constraint on processing location
- **Cloud LLM APIs** (GPT, Claude, etc.) are viable for parsing, entity extraction, and analysis
- **External NER services** (Google NLP, AWS Comprehend, Azure AI) are acceptable options
- **Data storage is permissible** — user CVs, results, and analytics can be retained if useful
- **Best practices still recommended:** transparency about data handling, data minimization where practical, avoid deriving sensitive demographic attributes

#### EU AI Act Considerations (from uk-eu-research.md §4)
- **Candidate-side advisory tool = likely not high-risk** under Annex III (not used by employers for hiring decisions)
- **Could become high-risk** if scope expands to employer-side screening
- Adopt best practices proactively: AI disclosure, explainable recommendations, fairness testing, no demographic inference
- **[NEEDS DECISION]** Edge cases if suitability scores are shared with recruiters

#### UK/EU ATS Platforms
- **Core platforms** (already referenced): Workday, Taleo, Greenhouse, Lever, iCIMS, SuccessFactors
- **UK-specific additions:**
  - **Bullhorn** — dominant in UK recruitment agencies; critical for agency-side compatibility
  - **Trac (NHS Jobs)** — used across NHS and UK public sector
  - **Oleeo** — UK-origin, used by large UK corporates and public sector
  - **Tribepad** — UK-developed, growing in UK mid-market
- **EU-specific** (Phase 3): Personio (DACH), Teamtailor (Nordics), SmartRecruiters
- ATS simulation heuristics (Phase 4) should prioritize UK-dominant platforms first

### 2.4 Market Profiles to Support

| Profile | Key Characteristics | Photo Policy | Personal Data Tolerance |
|---------|-------------------|--------------|------------------------|
| **UK** | 2-page standard, Personal Statement, Key Skills, British English | ❌ Warn | Low — discourage DOB, nationality, marital status |
| **DACH (Traditional)** | Structured, complete, reverse-chronological, gaps scrutinized | ⚠️ Common | Medium — birth date and nationality still seen |
| **DACH (International)** | Modern German employers, closer to UK/US norms | ⚠️ Optional | Low–Medium |
| **France** | Short, targeted, education-weighted | ⚠️ Declining | Medium — age/nationality sometimes included |
| **Nordics** | Clean, minimal, equality-oriented | ❌ Strongly discouraged | Low — minimal personal data |
| **Southern Europe** | 1–2 pages, more personal-detail tolerant | ⚠️ Common | Higher — more personal detail historically |
| **CEE (Poland etc.)** | Formal/traditional structure, shifting toward minimization | ⚠️ Common | Medium — birth date often seen, trend toward less |
| **Pan-European / Europass** | Standardized format, strong for public sector / cross-border | N/A | Per format standard |

### 2.5 Language Support

- **Primary:** English (British English default)
- **Multilingual CV awareness:** detect CV language, recognize multilingual section headings, normalize skills across languages via ESCO
- **Minimum multilingual capabilities:** language detection, multilingual section-heading dictionaries, CEFR parsing, diacritic robustness, British vs American English normalization
- **Target language support (phased):** English → German, French → Dutch, Spanish, Italian, Polish → Nordic cluster

---

## 3. Architecture Overview

### 3.1 High-Level Pipeline

```
CV Upload → Format Triage → Layout Analysis → Text Extraction →
Section Detection → Entity Extraction → Normalization →
[If JD provided] → JD Parsing → Keyword Matching → Gap Analysis →
Scoring → Report Generation
```

### 3.2 Staged Architecture (from ats_process.md §6.7)

```
┌─────────────────────────────────────────────────────────────────┐
│  Stage 1: File Triage                                           │
│  Native PDF │ DOCX │ Scanned PDF │ Bad OCR │ TXT               │
│  → Format detection, encoding check, file size validation       │
├─────────────────────────────────────────────────────────────────┤
│  Stage 2: Layout Risk Analysis                                  │
│  Columns │ Tables │ Headers/Footers │ Text Boxes │ Image-Only   │
│  → Hidden text detection, structural metadata extraction        │
├─────────────────────────────────────────────────────────────────┤
│  Stage 3: Entity Extraction + Normalization                     │
│  NER (names, titles, companies, education, dates, skills)       │
│  → Section detection → Skills normalization (ESCO/SOC)          │
├─────────────────────────────────────────────────────────────────┤
│  Stage 4: JD Matching (if JD provided)                          │
│  Exact keywords │ Synonyms │ Fuzzy match │ Semantic similarity  │
│  → Gap analysis → Missing skills identification                 │
├─────────────────────────────────────────────────────────────────┤
│  Stage 5: Explainable Scoring + Actionable Fixes                │
│  Weighted composite score │ Per-check pass/fail │ Fix guidance   │
│  → ATS profile simulation (optional) → Report generation        │
└─────────────────────────────────────────────────────────────────┘
```

### 3.3 Key Architectural Decisions

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Delivery | **Web application on Azure** | Consumer-facing; Azure App Service or Container Apps for hosting; Azure AI Services for LLM/NER |
| Processing | **Azure cloud (GPU available)** | Azure GPU instances for Surya OCR/local ML; Azure OpenAI or direct API for LLM entity extraction and semantic matching |
| Pipeline design | **Modular / composable** | Swap any component independently; test layers in isolation |
| Operating modes | **Standalone + JD comparison** | Two scoring modes per ats_process.md §5.12 |
| Skills taxonomy | **Dual-primary: ESCO for skills, UK SOC 2020 for occupations** | ESCO for skills/multilingual normalization; UK SOC for UK job-title/occupation alignment |
| Scoring model | **Weighted composite (0–100)** | Per ats_process.md §5.12: Parseability 40, Sections 25, Keywords 25, Consistency 10, Penalties ≤ -15 |
| Development | **GitHub Copilot-assisted, small team (2–3)** | Copilot accelerates boilerplate, tests, and pipeline code; budget is not a constraint |

---

## 4. Build Approach Analysis

### 4.1 Approach A: Build From Zero

#### Component Inventory

22 components across 5 pipeline stages (C1–C22), covering file detection, text extraction, OCR, layout analysis, hidden text detection, section heading detection, contact extraction, NER, date parsing, education parsing, skills extraction/normalization, taxonomy integration, JD parsing, keyword matching, semantic matching, scoring, ATS simulation, cover letter validation, reporting, API/CLI, and encoding checks.

**Total effort estimate: 42–65 person-weeks** (~10–16 months solo, ~3–5 months for a team of 3)

> **Cloud API impact:** Cloud LLM APIs (GPT, Claude) can replace or accelerate several components — NER (C9), JD parsing (C14), semantic matching (C16), and potentially section detection (C7). This could reduce effort by ~20–30% to **30–50 person-weeks**, but creates API cost and vendor dependency.

#### Per-Component Effort Summary

| Stage | Components | Effort Range |
|-------|-----------|-------------|
| Document Ingestion (C1–C4) | Format detection, PDF extraction, DOCX extraction, OCR | 7–10w |
| Layout & Structure (C5–C7) | Layout risk, hidden text, section detection | 7–11w |
| Entity Extraction (C8–C13) | Contacts, NER, dates, education, skills, taxonomy | 14–21w |
| JD Matching (C14–C16) | JD parsing, keyword matching, semantic matching | 6–9w |
| Scoring & Output (C17–C22) | Scoring, ATS sim, cover letter, reporting, API, encoding | 12–16w |

#### Dependencies Still Required

Even "from zero" requires: pdfplumber/PyMuPDF, python-docx, pytesseract + OpenCV, spaCy + transformers + sentence-transformers, rapidfuzz, python-dateutil, chardet, ESCO data download, FastAPI/Flask.

#### Pros and Cons

| # | Pros | Cons |
|---|------|------|
| 1 | Full ownership and control over every component | Highest total effort (42–65 person-weeks, or 30–50 with cloud APIs) |
| 2 | Can tailor entirely to UK/EU market from day one | Requires broad expertise: NLP, document processing, ML |
| 3 | No upstream dependency risk | Layout analysis is a research-grade problem — high underperformance risk |
| 4 | Easiest to maintain long-term (you understand every line) | NER fine-tuning is research-grade — significant tuning required |
| 5 | Simplest deployment (single unified codebase) | Longest time to first working prototype |
| 6 | Cloud APIs can replace hardest custom components (NER, JD parsing) | Will re-discover edge cases that existing projects have already solved |
| 7 | Can implement UK/EU conventions without fighting existing architecture | Testing/evaluation dataset creation is a hidden cost |
| 8 | Full control over scoring model and explainability | Requires dedicated ML/NLP expertise on the team (unless using cloud APIs) |
| 9 | Clean IP position for any licensing model | Opportunity cost: months building infrastructure instead of differentiating features |
| 10 | Cloud LLM APIs reduce the ML expertise barrier | Solo developer faces 10–16 month timeline before MVP (7–12 with cloud APIs) |

### 4.2 Approach B: Fork Existing Tool

#### Candidate Comparison Table

| Tool | What It Provides | What's Missing | License | UK/EU Readiness | Verdict |
|------|-----------------|----------------|---------|----------------|---------|
| **Resume Matcher** (26.5k★) | Semantic matching (vector search), keyword extraction, missing-keyword reporting, TypeScript frontend + Python backend | No ESCO; no layout/parseability analysis; no ATS simulation; no cover letter; no hidden-text detection; no UK phone/address patterns; no UK degree equivalency (BSc Hons, BTEC, NVQ) | Apache-2.0 ✅ | ⚠️ Low — US/general focus, no UK/EU-specific patterns | Best existing foundation for matching layer (C14–C16) only; provides ~15–20% of full spec |
| **ATS Screener** (46★) | Multi-ATS profile simulation (Workday, Taleo, iCIMS, Greenhouse, Lever, SuccessFactors), formatting heuristics, SvelteKit/TypeScript | No local parsing; no ESCO; no document ingestion; no NER; no cover letter; ATS profiles US-centric — missing Workable, Personio, Tribepad, Oleeo | MIT ✅ | ⚠️ Low — US-vendor-centric, but external LLM usage is now acceptable | Reference value for ATS simulation heuristics (C18); external LLM approach validates cloud-based parsing strategy |
| **OpenResume** (8.5k★) | Browser-based resume builder, PDF import, basic ATS readability checks, ATS-safe templates | No JD matching; no scoring engine; no DOCX; no NER; no skills taxonomy; no cover letter; no ATS simulation; browser-only JS parser | AGPL-3.0 ✅ | ❌ None — US resume builder, not a validator | **Not viable as foundation.** UX/design reference only |
| **AI-Resume-Analyzer** (833★) | Streamlit app, resume parsing (pyresparser), scoring, role-cluster prediction, admin dashboard | Relies on deprecated pyresparser (GPL-3.0); no ESCO; no DOCX; no layout analysis; no JD matching; no cover letter; older dependency stack, unmaintained since Apr 2024 | MIT ✅ (pyresparser GPL-3.0 now acceptable) | ❌ None — no UK/EU awareness | **Not viable as foundation.** Reference for scorecard UX only |

**Key finding:** No single existing tool covers more than ~20% of the full specification. Resume Matcher is the strongest candidate but only addresses the matching layer.

#### Fork Approach — Effort Savings

| Project | Reusable Components | Missing Components | Effort Saved vs Build Zero |
|---------|--------------------|--------------------|---------------------------|
| Resume Matcher | C14, C15, C16 (partial) | C1–C13, C17–C22 | ~15–20% |
| ATS Screener | C18 (reference), cloud LLM pattern (reference) | C1–C17, C19–C22 | ~5–8% |
| OpenResume | UX reference only | C1–C22 | ~2% |
| AI-Resume-Analyzer | UX reference only | C1–C22 | ~3% |

**Total effort estimate (best case, forking Resume Matcher): 34–52 person-weeks** (28–45 with cloud APIs)

#### Pros and Cons

| # | Pros | Cons |
|---|------|------|
| 1 | Matching engine (C14–C16) works out of the box | Only ~15–20% of components covered by any single tool |
| 2 | Active community for Resume Matcher (26.5k stars) | Still need to build ~80% of the validator from scratch |
| 3 | Apache-2.0 license is commercially clean | TypeScript + Python dual-stack adds maintenance overhead |
| 4 | Faster path to JD-matching feature specifically | Resume Matcher architecture assumptions may fight your design |
| 5 | Can contribute improvements back upstream | Frontend is tightly coupled to RM's matching workflow |
| 6 | Established user base validates the matching approach | Not a significant time savings over Build Zero for a full validator |
| 7 | Some test infrastructure already exists | No UK/EU-specific patterns — all adaptation is custom work |
| 8 | Resume Matcher's vector search approach is well-architected | Dependent on Resume Matcher's release cycle and roadmap |
| 9 | ATS Screener validates the cloud LLM approach for parsing | Must track upstream changes or risk divergence |
| 10 | Community contributions may improve matching quality over time | Cloud API costs add ongoing operational expense |

### 4.3 Approach C: Hybrid Compose (⭐ Recommended)

#### Layer-to-Tool Mapping

| Layer | Recommended Tool | Alternative | License | Why |
|-------|-----------------|-------------|---------|-----|
| **Document ingestion** | **Docling** (57.5k★) | Unstructured (Apache-2.0) | MIT | Best-in-class PDF/DOCX parsing; handles layout, tables, reading order; very active community |
| **Layout risk analysis** | **Docling** metadata + custom detectors | Surya layout detection (GPL-3.0) | MIT / GPL-3.0 | Docling exposes table/structure metadata directly; Surya available as higher-accuracy alternative for layout detection |
| **OCR fallback** | **Surya** (19.6k★, GPL-3.0) | Docling built-in OCR or Tesseract (Apache-2.0) | GPL-3.0 / MIT / Apache-2.0 | Surya is best-in-class for OCR + layout detection; previously excluded for GPL but now the top choice on quality |
| **PDF column handling** | **PyMuPDF4LLM** (AGPL-3.0) | pdfplumber (MIT) or Docling | AGPL-3.0 / MIT | PyMuPDF4LLM excels at multi-column PDF extraction; previously excluded for AGPL but now viable |
| **Entity extraction (NER)** | **Cloud LLM API** (GPT/Claude) | yashpwr/resume-ner-bert-v2 (HuggingFace) or AventIQ BERT NER | Proprietary / HF model card | Cloud LLMs provide highest-quality entity extraction with zero training; local NER models as offline fallback. **⚠️ Cloud = ongoing cost** |
| **Section detection** | Custom rules + NER output | Cloud LLM structured extraction | Custom | Rule engine with UK/EU section-heading dictionaries; cloud LLM or ML fallback from NER |
| **Skills normalization** | **ESCO** (CC BY 4.0) | O*NET (CC) as supplement | CC BY 4.0 / CC | ESCO primary for skills taxonomy + multilingual synonyms; **UK SOC 2020 primary for occupation normalization**; mapping layer required between the two |
| **JD matching (semantic)** | **Resume Matcher** core engine (Apache-2.0) | Custom sentence-transformers pipeline or cloud LLM | Apache-2.0 | Proven vector-search approach; extract matching functions, not full app |
| **JD matching (deterministic)** | Custom keyword scorer | Inspired by ATS-Scoring-System | Custom | TF counting + Levenshtein/Jaro-Winkler fuzzy match + synonym expansion |
| **ATS simulation heuristics** | Custom, referencing **ATS Screener** patterns (MIT) | — | MIT (reference) | Borrow heuristic patterns; no runtime dependency |
| **Scoring engine** | **Custom** | Cloud LLM for explanation generation | Custom | Per ats_process.md §5.12 weighted model; cloud LLM can enhance explanation quality |
| **Reporting** | **Custom** | — | Custom | Structured JSON + human-readable fix suggestions with UK/EU market context |
| **API / CLI** | **FastAPI** or **Click** | Flask | MIT / BSD | Standard Python tooling |

#### Integration Complexity Assessment

| Integration Point | Complexity | Challenge |
|-------------------|-----------|-----------|
| Docling → NER model | ✅ **Low** | Docling outputs structured text; pipe to transformer tokenizer. Well-documented. |
| Docling → layout risk checks | ✅ **Low** | Docling exposes table/structure metadata directly. |
| NER output → skills normalization | ⚠️ **Medium** | NER produces raw spans; need string-to-taxonomy matching pipeline. |
| ESCO data → query index | ⚠️ **Medium** | Large dataset, multiple formats (RDF, CSV); need ETL + search index. |
| Resume Matcher engine → scoring | ⚠️ **Medium–High** | RM has its own I/O assumptions; extract core matching functions and wrap. |
| ATS Screener heuristics → custom profiles | ✅ **Low** | Copy/adapt heuristic rules; no runtime dependency needed. |
| All components → unified scoring engine | ⚠️ **Medium** | Must normalize heterogeneous signals into the 0–100 weighted model. |
| UK SOC ↔ ESCO crosswalk | ⚠️ **Medium** | No official crosswalk; build approximate mapping. |

#### Effort Estimate

| Work Item | Effort (person-weeks) |
|-----------|----------------------|
| Docling integration + file triage | 1–2 |
| Layout risk analysis (leveraging Docling + Surya) | 1–2 |
| Hidden text detector (custom) | 1 |
| NER integration (cloud LLM API or local model) + post-processing | 1–2 |
| Section detection (custom rules + NER) | 1–2 |
| Contact extraction (custom regex + NER) | 1 |
| Date parsing + experience calculation | 1 |
| Education parsing (custom, UK/EU qualifications) | 1 |
| ESCO + O*NET taxonomy ETL + indexing | 2–3 |
| UK SOC integration + ESCO crosswalk | 1–2 |
| Skills normalization pipeline (custom) | 2–3 |
| Resume Matcher matching engine integration | 2–3 |
| Deterministic keyword scorer (custom) | 1–2 |
| JD parser (custom or cloud LLM-assisted) | 1 |
| ATS profile simulation (custom, ref ATS Screener) | 3–4 |
| Scoring engine per spec §5.12 (custom) | 2 |
| Cover letter module (custom) | 1 |
| Reporting / explainable output (custom) | 2 |
| API / CLI interface (custom) | 2 |
| Integration testing + adapter plumbing | 3–4 |
| **TOTAL** | **27–41** |

~6–10 months solo, ~2–3.5 months for a team of 3.

#### Pros and Cons

| # | Pros | Cons |
|---|------|------|
| 1 | Fastest time to working prototype | Integration plumbing between tools is a hidden cost |
| 2 | Best NLP/ML quality on day one (proven models + cloud LLMs) | Multi-GB deployment footprint if using local ML models |
| 3 | Docling handles the hardest problem (document parsing) | Multiple upstream dependencies to track for updates/breakage |
| 4 | Surya available for best-in-class OCR + layout detection | Heterogeneous APIs and output formats between tools |
| 5 | ESCO is natively EU-oriented — perfect for UK/EU market focus | Cloud API costs add ongoing operational expense |
| 6 | Lowest total effort (27–41 person-weeks) | GPU recommended for optimal local NER/OCR performance |
| 7 | Each layer can be tested and validated in isolation | Version pinning discipline essential across all dependencies |
| 8 | Cloud LLM APIs dramatically simplify entity extraction and JD parsing | Resume Matcher integration requires extracting core functions from a larger app |
| 9 | Modular design allows phased delivery (MVP → full feature set) | Total install footprint is significant; Docker image or layered install strategy needed |
| 10 | Combines the best-in-class tool for each layer of the pipeline | Requires understanding multiple codebases, not just your own |

---

## 5. Approach Comparison Matrix

| Criterion | Build From Zero (A) | Fork Existing (B) | Hybrid Compose (C) |
|-----------|:-------------------:|:------------------:|:-------------------:|
| **Time to MVP** | ❌ 6–8 months solo (5–6 with cloud APIs) | ⚠️ 4–6 months solo | ✅ 2.5–4 months solo |
| **Total effort** | ❌ 42–65 weeks (30–50 with cloud APIs) | ⚠️ 34–52 weeks (28–45 with cloud APIs) | ✅ 27–41 weeks |
| **UK/EU readiness** | ⚠️ Must build from scratch | ❌ No UK/EU features in any fork candidate | ✅ ESCO is EU-native; Docling handles Europass |
| **Parsing quality (day 1)** | ❌ Low — all components immature | ⚠️ Medium — matching works, parsing absent | ✅ High — Docling + Surya + cloud LLM NER |
| **Maintainability** | ✅ Single codebase, full understanding | ⚠️ Must track upstream RM + custom code | ⚠️ Must track multiple upstream projects |
| **Customization flexibility** | ✅ Unlimited — you own everything | ⚠️ Constrained by fork's architecture | ✅ High — modular, swap any layer |
| **Cloud API leverage** | ⚠️ Can use but still heavy custom work | ⚠️ ATS Screener validates the pattern | ✅ Natural fit — cloud APIs slot into modular layers |
| **Dependency count** | ✅ Low (~10 libraries) | ⚠️ Medium (~15 + RM ecosystem) | ❌ High (~20+ libraries + ML models) |
| **Team size needed** | ❌ 2–3 (NLP + doc processing + backend) | ⚠️ 1–2 (but broad skills needed) | ✅ 1–2 (integration focus, less from-scratch work) |
| **Community support** | ❌ None — custom project | ✅ RM has 26.5k stars, active community | ✅ Docling 57.5k★, Surya 19.6k★, RM 26.5k★, ESCO official EU |
| **ESCO integration** | ⚠️ Must build ETL from scratch | ⚠️ Must build ETL from scratch | ✅ Natural fit — ESCO + UK SOC architecture |
| **Scoring accuracy potential** | ⚠️ High ceiling but slow to reach | ⚠️ Medium — matching good, scoring custom | ✅ High — strong foundation from day one |
| **Deployment complexity** | ✅ Low — single process | ⚠️ Medium — TS+Python dual stack | ⚠️ Medium — cloud APIs simplify; local ML adds footprint |

---

## 6. Risk Analysis

### 6.1 Risk Inventory

| # | Risk | Description | Likelihood | Impact |
|---|------|-------------|-----------|--------|
| R1 | **Scope creep / underestimation** | More components and edge cases than initially estimated | High | High |
| R2 | **NLP/ML quality shortfall** | Entity extraction or matching accuracy below usable threshold | Medium | High |
| R3 | **Layout analysis accuracy** | Multi-column, table, and complex PDF layouts parsed incorrectly | Medium | High |
| R4 | **Upstream project abandonment** | Key dependency becomes unmaintained | Medium | Medium |
| R5 | **Integration complexity explosion** | Heterogeneous tools produce incompatible outputs, requiring extensive adapter code | Medium | Medium |
| R6 | **Deployment complexity** | Multi-GB ML model footprint makes installation/distribution difficult | High | Medium |
| R7 | **EU AI Act classification risk** | Product scope expands into employer-side screening, triggering high-risk classification | Low | High |
| R8 | **ESCO/taxonomy staleness** | ESCO updates lag behind emerging skills (AI, cloud, etc.) | Medium | Low |
| R9 | **Multilingual parsing accuracy** | NER and section detection underperform on non-English CVs | High | Medium |
| R10 | **UK SOC ↔ ESCO mapping gaps** | No official crosswalk; approximate mapping may miss UK-specific roles | Medium | Low |
| R11 | **Dependency version conflicts** | Multiple ML libraries requiring incompatible Python/CUDA versions | Medium | Medium |
| R12 | **Testing dataset scarcity** | Lack of labeled UK/EU CV datasets for validation and regression testing | High | Medium |
| R13 | **Special-category data leakage** | CV contains disability, health, or religion info that the tool inadvertently processes or surfaces | Low | High |
| R14 | **Cloud API cost** | Ongoing per-request costs for cloud LLM APIs (GPT, Claude) may exceed budget at scale | Medium | Medium |
| R15 | **Cloud vendor lock-in** | Deep integration with a specific cloud LLM provider creates switching costs and dependency | Medium | Medium |
| R16 | **API rate limits / latency** | Cloud API rate limits or latency may degrade user experience during peak usage | Medium | Low |

### 6.2 Risk × Approach Matrix

| Risk | A: Build Zero | B: Fork Existing | C: Hybrid Compose |
|------|:---:|:---:|:---:|
| **R1** Scope creep | 🔴 High — every component is novel | 🟡 Medium — foundation exists but gaps are large | 🟡 Medium — integration surprises |
| **R2** NLP/ML quality | 🔴 High — training from scratch (🟡 with cloud APIs) | 🟡 Medium — RM has working models | 🟢 Low — proven models + cloud LLMs |
| **R3** Layout analysis | 🔴 High — hardest to build from scratch | 🔴 High — RM has no layout analysis | 🟢 Low — Docling + Surya are battle-tested |
| **R4** Upstream abandonment | 🟢 None — no upstream | 🟡 Medium — RM single-maintainer risk | 🟡 Medium — multiple upstreams |
| **R5** Integration complexity | 🟢 Low — unified codebase | 🟡 Medium — RM architecture assumptions | 🟡 Medium — heterogeneous tools but cloud APIs simplify some layers |
| **R6** Deployment complexity | 🟢 Low — you control deps | 🟡 Medium — TS+Python dual stack | 🟡 Medium — cloud APIs reduce local footprint vs all-local |
| **R7** EU AI Act classification | 🟢 Low — same for all | 🟢 Low — same for all | 🟢 Low — same for all |
| **R8** ESCO staleness | 🟡 Medium — same for all | 🟡 Medium — same for all | 🟡 Medium — same for all |
| **R9** Multilingual parsing | 🔴 High — must build from scratch | 🔴 High — RM is English-only | 🟡 Medium — ESCO helps; cloud LLMs handle multilingual well |
| **R10** UK SOC mapping gaps | 🟡 Medium — same for all | 🟡 Medium — same for all | 🟡 Medium — same for all |
| **R11** Version conflicts | 🟢 Low — fewer deps | 🟡 Medium — RM ecosystem | 🟡 Medium — cloud APIs reduce local ML deps |
| **R12** Testing data scarcity | 🔴 High — no existing eval suite | 🟡 Medium — RM has some tests | 🟡 Medium — can test layers independently |
| **R13** Special-category data | 🟡 Medium — same for all | 🟡 Medium — same for all | 🟡 Medium — same for all |
| **R14** Cloud API cost | 🟡 Medium — if using cloud APIs | 🟡 Medium — ATS Screener pattern | 🟡 Medium — primary NER via cloud adds per-request cost |
| **R15** Cloud vendor lock-in | 🟡 Medium — if using cloud APIs | 🟡 Medium — if using cloud APIs | 🟢 Low — modular design makes provider swappable |
| **R16** API rate limits / latency | 🟡 Medium — if using cloud APIs | 🟡 Medium — if using cloud APIs | 🟢 Low — local fallback available for all cloud components |

### 6.3 Key Mitigations for Hybrid Approach

| Risk | Mitigation |
|------|-----------|
| **R5** Integration complexity | Define clear interface contracts between layers; adapter pattern for each tool; comprehensive integration tests. Cloud APIs simplify NER and JD parsing layers. |
| **R6** Deployment complexity | Docker image with layered install; optional GPU support (CPU fallback for all components). Cloud API mode reduces local footprint significantly. |
| **R9** Multilingual parsing | Start English-only (Phase 1–2); expand language support incrementally; leverage ESCO's multilingual data. Cloud LLMs handle multilingual NER well out of the box. |
| **R11** Version conflicts | Pin all versions; use virtual environments or Docker; CI integration tests on each dependency update. |
| **R12** Testing data scarcity | Build evaluation dataset incrementally; use synthetic CVs for regression testing; crowdsource UK/EU CV samples. |
| **R14** Cloud API cost | Implement usage tracking and budget alerts; cache repeated queries; use local models as fallback for high-volume/low-value operations; batch API calls where possible. |
| **R15** Cloud vendor lock-in | Abstract cloud LLM calls behind a provider-agnostic interface; support multiple providers (OpenAI, Anthropic, local models); avoid provider-specific features. |

---

## 7. Recommendation

### 7.1 Recommended Approach: Hybrid Compose

**The Hybrid Compose approach (C) is recommended** based on the following reasoning:

1. **Best time-to-quality ratio** — 27–41 weeks vs 42–65 for Build Zero, with significantly better parsing quality on day one
2. **Docling handles the hardest problem** — Document parsing and layout analysis are research-grade challenges; Docling (MIT, 57.5k★) solves them at production quality
3. **Surya is now available for best-in-class OCR** — GPL-3.0 license is no longer a constraint; Surya (19.6k★) outperforms MIT alternatives for OCR and layout detection
4. **Cloud LLM APIs dramatically simplify entity extraction** — GPT/Claude provide highest-quality NER with zero training overhead, reducing the ML expertise barrier
5. **ESCO is natively EU-oriented** — Perfect alignment with UK/EU market focus; 28-language support, ISCO mapping, official EU taxonomy
6. **Modular design allows component swaps** — If any tool underperforms or becomes unmaintained, replace it without rewriting the pipeline; cloud and local providers are interchangeable
7. **Pre-trained NER models available as offline fallback** — Resume-specific BERT models for when cloud APIs are unavailable or cost-prohibitive

> **Early Validation Gate**: Before committing the stack, conduct a **UK/EU corpus bake-off** testing Docling + chosen NER against:
> - Standard UK 2-page CVs (DOCX and PDF)
> - Europass format CVs
> - Agency/public-sector CV samples (Bullhorn, Trac exports)
> - Two-column PDF templates
> - Scanned documents (varying quality)
>
> **Minimum acceptance criteria**: 90% section detection accuracy, 85% entity extraction F1, successful parsing of 95% of test corpus without critical failures. Fail this gate → re-evaluate component choices before proceeding.

### 7.2 Recommended Technology Stack

| Layer | Tool | License | Notes |
|-------|------|---------|-------|
| **Document ingestion** | Docling | MIT | Primary parser for PDF, DOCX; handles layout, tables, reading order |
| **OCR + layout detection** | Surya | GPL-3.0 | Best-in-class OCR and layout detection (19.6k★); previously excluded for GPL — now primary choice |
| **OCR fallback** | Docling built-in + Tesseract | MIT / Apache-2.0 | Lightweight fallback for simple scanned PDFs |
| **PDF column handling** | PyMuPDF4LLM | AGPL-3.0 | Excels at multi-column PDF extraction; previously excluded for AGPL — now viable |
| **Entity extraction (primary)** | Cloud LLM API (GPT/Claude) | Proprietary | Highest-quality entity extraction with zero training; structured output mode for reliable parsing |
| **Entity extraction (fallback)** | yashpwr/resume-ner-bert-v2 | HF model card | Local offline fallback; pre-trained on resume data. **⚠️ Provisional** (see below) |

> **⚠️ Provisional**: `resume-ner-bert-v2` is English-only, optimized for tech/business resumes, and has a 512-token context window that may underperform on 2-page UK CVs. Before committing, run a **UK/EU corpus benchmark** across UK CVs, Europass CVs, and scanned documents. Consider chunking strategies or alternative models if accuracy drops below 85% F1 on UK test corpus. Cloud LLM APIs are the recommended primary path, with local NER as offline fallback.
| **Section detection** | Custom rules engine | Custom | UK/EU heading dictionaries + NER output |
| **Skills taxonomy** | ESCO (skills primary) + UK SOC 2020 (occupations primary) | CC BY 4.0 / Open | ESCO for skills + multilingual synonyms; UK SOC 2020 for UK job-title/occupation normalization; crosswalk builder required |
| **JD matching (semantic)** | Resume Matcher core functions | Apache-2.0 | Extract matching engine; don't use the full app |
| **JD matching (deterministic)** | Custom scorer | Custom | rapidfuzz + synonym dictionaries |
| **Scoring engine** | Custom | Custom | Per ats_process.md §5.12 weighted model |
| **ATS simulation** | Custom heuristics | Custom | Reference ATS Screener patterns for vendor profiles |
| **Reporting** | Custom | Custom | JSON + human-readable output with market-specific guidance; cloud LLM can enhance explanation quality |
| **API / CLI** | FastAPI (API) + Click (CLI) | MIT / BSD | Standard Python tooling |
| **Date parsing** | python-dateutil + custom regex | Apache-2.0 | Multi-format date support including UK/EU conventions |
| **Fuzzy matching** | rapidfuzz | MIT | Levenshtein/Jaro-Winkler for near-match detection |

### 7.3 Build vs Off-the-Shelf Breakdown

| Custom-Built | Off-the-Shelf |
|-------------|---------------|
| File triage router | Docling (document parsing) |
| Hidden text detector | Surya (OCR + layout detection) |
| Section heading detection (UK/EU dictionaries) | PyMuPDF4LLM (PDF column handling) |
| Contact extraction regex (UK patterns) | Cloud LLM API (entity extraction, JD parsing) |
| Education parsing (UK/EU qualifications) | Pre-trained NER model (offline fallback) |
| Skills normalization pipeline | ESCO (skills taxonomy) |
| UK SOC ↔ ESCO crosswalk | Resume Matcher (semantic matching core) |
| Deterministic keyword scorer | rapidfuzz (fuzzy string matching) |
| Scoring engine (§5.12 model) | python-dateutil (date parsing) |
| ATS profile simulation | FastAPI / Click (API/CLI framework) |
| Cover letter module | |
| Reporting / explainable output | |
| Market profile rule sets | |

---

## 8. Implementation Phases

### Phase 1: MVP — CV Validation + Basic JD Alignment (8–12 weeks)

**Goal:** Standalone CV validation **plus** deterministic JD keyword matching — parseability, format checks, section detection, contact extraction, and basic skills gap analysis. UK English only. Cloud LLM APIs accelerate NER and JD parsing.

| Deliverable | Components | Effort |
|-------------|-----------|--------|
| Docling + Surya integration + file triage | C1, C2, C3, C4, C22 | 2w |
| Layout risk analysis (Docling + Surya) | C5 | 1–2w |
| Hidden text detection | C6 | 1w |
| Section heading detection (UK headings) | C7 | 1–2w |
| Contact extraction (UK phone, email, location) | C8 | 1w |
| Basic NER integration (cloud LLM primary, local fallback) | C9 | 1–2w |
| Date parsing + experience calculation | C10 | 1w |
| Deterministic JD keyword/requirements extraction | C14 | 1w |
| Exact-match keyword gap analysis | C15 (partial) | 1w |
| Basic skills gap report (missing keywords list) | C20 (partial) | 1w |
| Standalone + basic JD scoring engine | C17 (partial) | 1–2w |
| Basic reporting with fix suggestions | C20 (partial) | 1w |
| CLI interface | C21 (partial) | 1w |

**Exit criteria:** Accepts PDF/DOCX, detects layout risks, extracts contacts and sections, produces a standalone ATS compatibility score (0–100) with actionable fix suggestions for UK CVs. When a JD is provided, performs deterministic keyword extraction and exact-match gap analysis, reporting missing keywords and basic alignment score. Cloud LLM API integration operational with local NER fallback.

### Phase 2: Semantic Matching + Taxonomy Enrichment (7–10 weeks)

**Goal:** Upgrade JD matching from deterministic to semantic/vector-based, integrate ESCO skills taxonomy and UK SOC occupation normalization, and add fuzzy matching. Cloud LLMs enhance semantic matching and skill synonym expansion.

| Deliverable | Components | Effort |
|-------------|-----------|--------|
| ESCO taxonomy ETL + search index | C13 | 2–3w |
| UK SOC integration + ESCO ↔ SOC crosswalk | C13 (extension) | 1–2w |
| Skills extraction + normalization pipeline | C12 | 2–3w |
| Education parsing (UK qualifications) | C11 | 1w |
| ESCO-based skill synonym expansion | C15 (extension) | 1w |
| Fuzzy matching (rapidfuzz Levenshtein/Jaro-Winkler) | C15 (extension) | 1w |
| Resume Matcher semantic matching integration | C16 | 1–2w |
| Advanced scoring with contextual placement weighting | C17 (complete) | 1–2w |
| Enhanced reporting with semantic gap analysis | C20 (complete) | 1w |

**Exit criteria:** Matches keywords via exact + fuzzy + semantic methods, identifies skills gaps with ESCO-normalized taxonomy, produces full 0–100 score with per-dimension breakdown, leverages ESCO for multilingual skill normalization and UK SOC for occupation alignment.

### Phase 3: EU Expansion (6–10 weeks)

**Goal:** Multilingual CV support, country-specific market profiles, Europass awareness.

| Deliverable | Components | Effort |
|-------------|-----------|--------|
| Market profile rule sets (DACH, France, Nordics, Southern Europe, CEE) | Custom | 2–3w |
| Multilingual section-heading dictionaries | C7 (extension) | 1–2w |
| Language detection for CV and JD | Custom | 1w |
| Europass format detection and parsing | Custom | 1w |
| CEFR language-level parsing | Custom | 0.5w |
| Country-specific photo/personal-data guidance | Custom | 0.5w |
| Multilingual skills normalization via ESCO | C12/C13 (extension) | 1–2w |
| European ATS profile heuristics (Personio, Teamtailor, Tribepad) | C18 (partial) | 1–2w |

**Exit criteria:** Supports selectable market profiles with country-appropriate validation rules, detects CV language, handles Europass format, provides multilingual skill matching via ESCO.

### Phase 4: Advanced Features (8–12 weeks)

**Goal:** Semantic matching depth, cover letter validation, ATS-profile-specific scoring, API interface.

| Deliverable | Components | Effort |
|-------------|-----------|--------|
| Deep semantic matching (section-level SBERT similarity) | C16 (extension) | 2–3w |
| Cover letter validation module | C19 | 1w |
| ATS profile simulation (Workday, Taleo, Greenhouse, UK-specific) | C18 (complete) | 3–4w |
| REST API interface (FastAPI) | C21 (complete) | 2w |
| Score explanation / confidence indicators | C20 (extension) | 1w |
| Performance optimization + caching | Infrastructure | 1–2w |

**Exit criteria:** Full-featured validator with semantic matching, cover letter support, ATS-specific scoring profiles, both CLI and API interfaces, production-ready performance.

### Phase Summary

| Phase | Focus | Effort | Cumulative |
|-------|-------|--------|-----------|
| Phase 1 | MVP: CV validation + basic JD alignment (UK) | 8–12w | 8–12w |
| Phase 2 | Semantic matching + taxonomy enrichment | 7–10w | 15–22w |
| Phase 3 | EU expansion | 6–10w | 21–32w |
| Phase 4 | Advanced features | 8–12w | 29–44w |

---

## 9. Decisions Log

### Resolved Decisions

| # | Question | Decision | Implications |
|---|----------|----------|-------------|
| 1 | **Delivery format** | **Web application** | Browser-based UI; Azure-hosted backend; no desktop/CLI needed for MVP |
| 2 | **Cloud platform** | **Azure Foundry + GitHub Copilot** | Azure AI Services for LLM/NER, Azure App Service or Container Apps for hosting, GitHub Copilot for development acceleration |
| 3 | **Budget** | **No concern** | Use best-quality cloud models (GPT-4o/Claude) without cost optimization pressure; Azure GPU instances available for any local ML workloads |
| 4 | **Team composition** | **Small team (2–3)** | Phase parallelism limited but manageable; one backend/ML engineer + one frontend + one generalist |
| 5 | **Target users** | **Job seekers directly** | Consumer-facing UX: simple upload → report flow; no agency/bulk features in MVP |
| 6 | **GPU availability** | **Azure cloud GPU available** | Can run Surya OCR, local NER models, and embedding models on Azure GPU instances; use cloud LLM APIs for entity extraction and semantic matching |

| 7 | **UK SOC ↔ ESCO crosswalk** | **Approximate automated mapping with AI assistance** | Use LLM to generate initial SOC↔ESCO mappings, then human-review corrections; maintains both taxonomies without manual curation burden |
| 8 | **Europass handling** | **Full parsing support** | Dedicated Europass parser recognising its XML/PDF structure; extract all Europass-specific fields (language passport, digital competences); important for EU market reach |
| 9 | **ATS simulation depth** | **Most comprehensive possible** | Vendor-specific profiles for all major ATS platforms (Workday, Greenhouse, Lever, iCIMS, Taleo, SuccessFactors, Bullhorn, Trac); research-intensive but maximises value to job seekers |
| 10 | **Evaluation dataset** | **Combination** | Build from scratch + synthetic generation + crowdsource UK/EU CV samples; needed for regression testing across all ATS profiles |

All 10 decisions are now resolved.

---

*End of approach document. Cross-references: ats_process.md (technical reference), build-analysis.md (approach analysis), uk-eu-research.md (UK/EU requirements).*
