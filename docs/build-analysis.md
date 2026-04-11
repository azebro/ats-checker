# ATS CV Validator: Build Approach Analysis

> **Date:** 2026-04-10
> **Purpose:** Evaluate three approaches for building the ATS validator — Build From Zero, Fork/Extend Existing, Hybrid Compose — with effort, risk, and trade-off analysis per component.
> **Note:** This document does NOT make a final recommendation. It provides the analytical inputs for a decision that will incorporate UK/EU-specific requirements research.

---

## 1. Component Inventory

Before comparing approaches, here is the full component list derived from sections 3–5 of the technical reference and section 6 of the open-source research.

| # | Component | Description | Ref Section |
|---|-----------|-------------|-------------|
| C1 | File format detection & triage | Magic-byte / extension detection; route PDF vs DOCX vs TXT vs scanned | 3.2, 4.4 |
| C2 | Text extraction (PDF) | Extract text streams preserving reading order from native PDFs | 3.2, 4.4 |
| C3 | Text extraction (DOCX) | Parse Open XML including headers, footers, text boxes | 3.2, 4.4 |
| C4 | OCR pipeline | Scanned PDF → image → preprocess → Tesseract → text | 4.2 |
| C5 | Layout risk analysis | Detect multi-column, tables, text boxes, header/footer content, image-only pages | 5.1, 5.14 |
| C6 | Hidden text detection | White-on-white text, zero-size fonts, invisible keyword stuffing | 5.11, 5.12 |
| C7 | Section heading detection | Rule-based + ML fallback for mapping headings to canonical sections | 4.8 |
| C8 | Contact info extraction | Regex + NER hybrid for name, email, phone, location, LinkedIn, GitHub | 4.7 |
| C9 | NER / entity extraction | Structured extraction of skills, job titles, companies, education, dates | 3.9, 4.7 |
| C10 | Date parsing & experience calc | Multi-format date parsing, interval merging, total duration | 4.9 |
| C11 | Education parsing | Degree pattern matching, level hierarchy, institution extraction | 4.10 |
| C12 | Skills extraction & normalization | Map raw skill strings to canonical taxonomy entries (ESCO/O*NET) | 3.4, 4.5 |
| C13 | Skills taxonomy integration | Load, index, and query ESCO + O*NET + optionally Lightcast | 4.5, 6.4 |
| C14 | JD parsing | Extract required/preferred skills, experience thresholds, certifications from job descriptions | 4.6 |
| C15 | Keyword matching (exact + fuzzy) | TF counting, Levenshtein/Jaro-Winkler fuzzy match, synonym expansion | 3.5 |
| C16 | Semantic matching | Sentence-BERT embeddings, cosine similarity between resume sections and JD | 3.5, 3.9 |
| C17 | Scoring engine | Weighted composite score (Parseability/Sections/Keywords/Consistency/Penalties) with two modes | 5.12 |
| C18 | ATS profile simulation | Simulate scoring behaviour of different ATS vendors (Workday, Taleo, etc.) | 6.2 (ATS Screener) |
| C19 | Cover letter validation | Optional module: extractability, keyword overlap, structure checks | 5.15 |
| C20 | Reporting / explainable output | Actionable fix suggestions, per-check pass/fail, severity levels, score breakdown | 5.12, 5.13 |
| C21 | API / CLI interface | User-facing surface: web API, CLI tool, or both | Architecture decision |
| C22 | File size / encoding checks | File size thresholds, encoding detection (chardet), format validation | 5.1, 5.12 |

---

## 2. Approach A: Build From Zero

### 2.1 What You'd Need to Build

Every component (C1–C22) would be implemented in-house, though "from zero" still means selecting and composing libraries — you would not rewrite PDF rendering or NLP transformers.

### 2.2 Per-Component Effort Estimate

| Component | Complexity | Effort (person-weeks) | Notes |
|-----------|-----------|----------------------|-------|
| C1 File format detection | Low | 0.5 | python-magic + extension check |
| C2 Text extraction (PDF) | Medium | 2–3 | pdfplumber / PyMuPDF; reading-order is the hard part |
| C3 Text extraction (DOCX) | Medium | 1–2 | python-docx; must handle headers/text boxes explicitly |
| C4 OCR pipeline | High | 3–4 | Tesseract + OpenCV preprocessing + confidence scoring |
| C5 Layout risk analysis | High | 4–6 | Column detection, table detection, bounding-box analysis |
| C6 Hidden text detection | Medium | 1–2 | Compare rendered vs extracted text; font-size/color checks |
| C7 Section heading detection | Medium | 2–3 | Rule engine + training ML fallback classifier |
| C8 Contact info extraction | Medium | 1–2 | Regex suite + NER on first 500 chars |
| C9 NER / entity extraction | High | 4–6 | Fine-tune or integrate BERT NER; build post-processing rules |
| C10 Date parsing & experience | Medium | 1–2 | dateutil + custom regex + interval merging |
| C11 Education parsing | Medium | 1–2 | Degree hierarchy + regex patterns + international mappings |
| C12 Skills extraction & normalization | High | 3–5 | Synonym mapping, disambiguation, multi-taxonomy lookup |
| C13 Skills taxonomy integration | High | 3–4 | ESCO/O*NET data loading, indexing, crosswalk building |
| C14 JD parsing | Medium | 2–3 | Structured extraction from freeform JD text |
| C15 Keyword matching (exact/fuzzy) | Medium | 1–2 | rapidfuzz + synonym dictionaries |
| C16 Semantic matching | High | 3–4 | sentence-transformers embeddings + vector similarity pipeline |
| C17 Scoring engine | Medium | 2–3 | Configurable weights, two modes, penalty caps |
| C18 ATS profile simulation | High | 4–6 | Vendor-specific heuristics; research-heavy, low ground truth |
| C19 Cover letter validation | Low | 1 | Subset of resume checks |
| C20 Reporting / explainable output | Medium | 2–3 | Structured JSON output + human-readable fix suggestions |
| C21 API / CLI interface | Medium | 2–3 | FastAPI/Flask or Click CLI |
| C22 File size / encoding checks | Low | 0.5 | chardet + simple thresholds |

**Total estimate: ~42–65 person-weeks (~10–16 months for a solo developer, ~3–5 months for a team of 3)**

### 2.3 Dependencies Still Required

Even "from zero" requires these external libraries/data:

| Category | Dependencies |
|----------|-------------|
| PDF extraction | pdfplumber, pdfminer.six, PyMuPDF |
| DOCX extraction | python-docx |
| OCR | pytesseract, opencv-python, Pillow, pdf2image |
| NLP | spacy, transformers, sentence-transformers |
| Fuzzy matching | rapidfuzz |
| Date parsing | python-dateutil |
| Encoding | chardet / charset-normalizer |
| Schema validation | jsonschema |
| Skills data | ESCO download (~tens of MB), O*NET download (~tens of MB) |
| Web framework | FastAPI or Flask (if API) |

### 2.4 Skills / Team Required

- **Python backend** developer with NLP experience (core)
- **ML/NLP** expertise for NER fine-tuning and embeddings pipeline
- **Document processing** experience (PDF internals, DOCX XML)
- **Data engineering** for taxonomy loading and synonym graph construction
- Optional: **Frontend** developer if building a web UI

### 2.5 Pros

- Full control over every component; no upstream coupling
- Can tailor entirely to UK/EU market from day one
- No license inheritance risk (choose your own license for every component)
- Easier to maintain long-term since you understand every line

### 2.6 Cons

- Highest total effort and calendar time
- Requires broad expertise across document processing, NLP, and scoring
- Layout analysis and NER are research-grade problems — high risk of underperformance without significant tuning
- Will likely re-discover edge cases that existing projects have already solved
- Testing/evaluation dataset creation is a hidden cost

---

## 3. Approach B: Fork/Extend Existing Tool

### 3.1 Resume Matcher

| Dimension | Assessment |
|-----------|-----------|
| **What it provides** | Resume-to-JD semantic matching (vector search), keyword extraction, missing-keyword reporting, explainable suggestions. TypeScript frontend + Python backend. |
| **What's missing for UK/EU** | No ESCO integration (US/general skill focus); no layout/parseability analysis; no ATS profile simulation; no cover letter validation; no hidden-text detection; no format-risk scoring. No UK phone/address regex patterns or degree equivalency for UK qualifications (BSc Hons, BTEC, NVQ, etc.). |
| **What you'd modify/add** | Add document ingestion layer (C1–C6); add section detection (C7); add contact extraction with UK patterns (C8); integrate ESCO taxonomy (C12–C13); build scoring engine per spec (C17); add cover letter module (C19). Essentially, you'd build ~60% of the components on top. |
| **License** | Apache-2.0 — permissive, commercially friendly. No copyleft inheritance. ✅ |
| **Community health** | 26.5k stars, active as of Apr 2026. Strong community. Low abandonment risk in near term. |
| **Coupling risk** | Medium. The matching engine is relatively self-contained. The frontend is tightly coupled to the matching workflow, so significant UI rework needed for a validator UX. Python + TypeScript dual-stack adds maintenance overhead. |
| **Verdict** | Best existing foundation for the **matching layer** (C14–C16), but provides little for the **parseability/format analysis** side which is ~50% of the validator's value. |

### 3.2 ATS Screener

| Dimension | Assessment |
|-----------|-----------|
| **What it provides** | Multi-ATS profile simulation (Workday, Taleo, iCIMS, Greenhouse, Lever, SuccessFactors), formatting heuristics, platform-specific scoring weights, explainable UX. SvelteKit/TypeScript. |
| **What's missing for UK/EU** | No local parsing — sends text to external LLMs; no ESCO/UK skills taxonomy; no document ingestion or layout analysis; no NER-based extraction; no cover letter validation. ATS profiles are US-vendor-centric — missing UK-prevalent systems (Workable, Personio, Bullhorn UK market patterns). |
| **What you'd modify/add** | Replace external LLM dependency with local parsing; add full document ingestion layer; add entity extraction; integrate ESCO; add UK-specific ATS profiles; rewrite scoring to match spec (5.12). Would essentially use only the ATS-profile heuristic patterns as reference. |
| **License** | MIT — maximally permissive. ✅ |
| **Community health** | Only 46 stars, small community. High abandonment risk. Treat as a reference, not a dependency. |
| **Coupling risk** | Low (small codebase), but SvelteKit frontend would need to be replaced or heavily adapted. Architecture is presentation-layer-heavy. |
| **Verdict** | Valuable as a **reference for ATS simulation heuristics** (C18), but too thin and externally-dependent to serve as a foundation. |

### 3.3 OpenResume

| Dimension | Assessment |
|-----------|-----------|
| **What it provides** | Browser-based resume builder with PDF import, basic ATS readability checks, ATS-safe template constraints. TypeScript/Next.js. |
| **What's missing for UK/EU** | No JD matching; no scoring engine; no DOCX support; no NER extraction; no skills taxonomy; no cover letter; no ATS simulation; no hidden-text detection; no UK-specific patterns. Focuses on building resumes, not validating them. |
| **What you'd modify/add** | Would need to add essentially all backend components (C4–C19). The PDF parser is client-side JS which limits what's possible. Only the UX patterns for showing ATS-friendliness are reusable. |
| **License** | AGPL-3.0 — strong copyleft. Any modifications or network use requires source distribution. ⚠️ Constrains commercial deployment models. |
| **Community health** | 8.5k stars, but last active Oct 2024. Slowing. |
| **Coupling risk** | High. Browser-only architecture means you can't reuse parsing components server-side. Would effectively be a UI reference only. |
| **Verdict** | **Not viable as a foundation.** Useful only as a UX/design reference for how to present ATS readability feedback. |

### 3.4 AI-Resume-Analyzer

| Dimension | Assessment |
|-----------|-----------|
| **What it provides** | Streamlit app with resume parsing (pyresparser), scoring, role-cluster prediction, recommendation engine, admin analytics dashboard. Python. |
| **What's missing for UK/EU** | Relies on deprecated pyresparser (GPL-3.0, last active 2023); no ESCO/UK taxonomy; no DOCX support beyond basic; no layout analysis; no JD matching; no cover letter; no ATS simulation; no hidden-text detection. Older dependency stack. |
| **What you'd modify/add** | Replace pyresparser with modern extraction; add document ingestion; add layout analysis; integrate ESCO; build keyword matching; replace scoring with spec-compliant engine; modernize deployment. ~70% rebuild. |
| **License** | MIT (project itself), but depends on pyresparser which is GPL-3.0. GPL contaminates downstream. ⚠️ Must remove pyresparser dependency to avoid GPL inheritance. |
| **Community health** | 833 stars but last active Apr 2024. Effectively unmaintained. |
| **Coupling risk** | High. Streamlit UI is tightly coupled to the data flow. pyresparser dependency is core. Brittle setup. |
| **Verdict** | **Not viable as a foundation.** Reference value only for scorecard UX and recommendation flow patterns. |

### 3.5 Fork Approach Summary

| Project | Reusable Components | Missing Components | Effort Saved vs Zero | Fork Viability |
|---------|--------------------|--------------------|---------------------|---------------|
| Resume Matcher | C14, C15, C16 (partial) | C1–C13, C17–C22 | ~15–20% | ⬛⬛⬛◻◻ Medium |
| ATS Screener | C18 (reference only) | C1–C17, C19–C22 | ~5% | ⬛◻◻◻◻ Low |
| OpenResume | UX reference only | C1–C22 | ~2% | ◻◻◻◻◻ Not viable |
| AI-Resume-Analyzer | UX reference only | C1–C22 | ~3% | ◻◻◻◻◻ Not viable |

---

## 4. Approach C: Hybrid (Compose From Best-of-Breed)

### 4.1 Layer-to-Tool Mapping

Based on the Recommended Stack (section 6.7):

| Layer | Stage | Primary Tool | Fallback / Complement | Custom Code Needed |
|-------|-------|-------------|----------------------|-------------------|
| Document ingestion | Stage 1 | **Docling** (MIT, 57.5k★) | **PyMuPDF4LLM** (AGPL-3.0) for lightweight PDF column checks | File triage router, format validation (C1, C22) |
| Layout risk analysis | Stage 2 | **Docling** + **Surya** (GPL-3.0, 19.6k★) for OCR/layout | **Unstructured** (Apache-2.0) as alternative | Hidden-text detector, header/footer analysis (C5, C6) |
| Entity extraction | Stage 3 | **yashpwr/resume-ner-bert-v2** (HF) or **AventIQ BERT NER** (HF) | **ychafiqui/en_cv_info_extr** for spaCy pipeline | Section detection, contact regex, date parser, education parser (C7, C8, C10, C11) |
| Skills normalization | Stage 3 | **ESCO** (CC BY 4.0) + **O*NET** (CC) | **Lightcast** (check commercial terms) | Taxonomy loader, synonym index, crosswalk builder (C12, C13) |
| JD matching | Stage 4 | **Resume Matcher** (Apache-2.0, 26.5k★) for semantic matching | Custom deterministic keyword scorer inspired by **ATS-Scoring-System** | JD parser, fuzzy matcher, exact matcher (C14, C15) |
| ATS simulation | Stage 5 | Heuristics borrowed from **ATS Screener** (MIT) | Custom profiles | Full simulation engine (C18) |
| Scoring & reporting | Stage 5 | **Custom** | — | Scoring engine, reporting, cover letter module (C17, C19, C20) |

### 4.2 Integration Complexity Assessment

| Integration Point | Complexity | Challenge |
|-------------------|-----------|-----------|
| Docling → NER model | **Low** | Docling outputs structured text; pipe to transformer tokenizer. Well-documented. |
| Docling → layout risk checks | **Low** | Docling exposes table/structure metadata directly. |
| Surya → OCR fallback | **Medium** | Different output format from Docling; need adapter. Surya is GPU-preferring. |
| NER output → skills normalization | **Medium** | NER produces raw spans; need string-to-taxonomy matching pipeline. |
| ESCO/O*NET data → query index | **Medium** | Large datasets, multiple formats (RDF, CSV); need ETL + search index. |
| Resume Matcher matching engine → scoring | **Medium-High** | Resume Matcher has its own input/output assumptions; may need to extract core matching functions and wrap them rather than using the full app. |
| ATS Screener heuristics → custom profiles | **Low** | Copy/adapt heuristic rules; no runtime dependency. |
| All components → unified scoring engine | **Medium** | Must normalize heterogeneous signals into the 0–100 weighted model from spec 5.12. |

### 4.3 Dependency Management Burden

| Concern | Severity | Mitigation |
|---------|----------|-----------|
| **Python version conflicts** | Medium | Docling, Surya, transformers, Resume Matcher all need modern Python (3.10+). Pin versions. |
| **GPU/ML runtime** | High | Surya and NER models benefit from GPU. Docling has heavy deps. Increases deployment complexity. |
| **License mixing** | High | Surya is GPL-3.0; PyMuPDF4LLM is AGPL-3.0. If included as runtime deps, GPL/AGPL infects the whole project. Must either: (a) accept copyleft, (b) use only as optional/subprocess-isolated components, or (c) substitute with Apache/MIT alternatives (Unstructured, Docling). |
| **Upstream breakage** | Medium | Multiple external projects means any one can break with an update. Need pinned versions + integration tests. |
| **Total install footprint** | High | ML models (BERT, Surya) + Docling + ESCO data = multi-GB install. Need Docker image or layered install strategy. |
| **TypeScript + Python split** | Medium | Resume Matcher uses both. If only using the Python matching core, manageable. If trying to reuse the frontend, adds a second ecosystem. |

### 4.4 Effort Estimate (Hybrid)

| Work Item | Effort (person-weeks) |
|-----------|----------------------|
| Docling integration + file triage | 1–2 |
| Layout risk analysis (leveraging Docling/Surya) | 2–3 |
| Hidden text detector (custom) | 1 |
| NER model integration + post-processing | 2–3 |
| Section detection (custom rules + NER) | 1–2 |
| Contact extraction (custom regex + NER) | 1 |
| Date parsing + experience calc (custom) | 1 |
| Education parsing (custom) | 1 |
| ESCO + O*NET taxonomy ETL + indexing | 2–3 |
| Skills normalization pipeline (custom) | 2–3 |
| Resume Matcher matching engine integration | 2–3 |
| Deterministic keyword scorer (custom) | 1–2 |
| JD parser (custom) | 1–2 |
| ATS profile simulation (custom, referencing ATS Screener) | 3–4 |
| Scoring engine per spec 5.12 (custom) | 2 |
| Cover letter module (custom) | 1 |
| Reporting / explainable output (custom) | 2 |
| API / CLI interface (custom) | 2 |
| Integration testing + adapter plumbing | 3–4 |

**Total estimate: ~30–45 person-weeks (~7–11 months solo, ~2.5–4 months team of 3)**

---

## 5. Component × Approach × Effort Matrix

| Component | A: Build Zero | B: Fork Best (Resume Matcher) | C: Hybrid Compose |
|-----------|:------------:|:----------------------------:|:-----------------:|
| **C1** File format detection | 0.5w (custom) | 0.5w (custom) | 0.5w (Docling handles) |
| **C2** PDF text extraction | 2–3w (pdfplumber) | 2–3w (custom) | 1w (Docling) |
| **C3** DOCX text extraction | 1–2w (python-docx) | 1–2w (custom) | 0.5w (Docling) |
| **C4** OCR pipeline | 3–4w (Tesseract) | 3–4w (custom) | 1–2w (Surya/Docling) |
| **C5** Layout risk analysis | 4–6w (custom) | 4–6w (custom) | 2–3w (Docling metadata) |
| **C6** Hidden text detection | 1–2w (custom) | 1–2w (custom) | 1w (custom) |
| **C7** Section heading detection | 2–3w (rules+ML) | 2–3w (custom) | 1–2w (rules + NER) |
| **C8** Contact info extraction | 1–2w (regex+NER) | 1–2w (custom) | 1w (regex + NER model) |
| **C9** NER / entity extraction | 4–6w (train/integrate) | 3–4w (extend existing) | 2–3w (pre-trained NER) |
| **C10** Date parsing & exp calc | 1–2w (dateutil) | 1–2w (custom) | 1w (dateutil) |
| **C11** Education parsing | 1–2w (custom) | 1–2w (custom) | 1w (custom) |
| **C12** Skills extraction & norm | 3–5w (custom) | 2–3w (extend RM) | 2–3w (ESCO + custom) |
| **C13** Skills taxonomy integration | 3–4w (ETL) | 3–4w (add ESCO) | 2–3w (ETL) |
| **C14** JD parsing | 2–3w (custom) | 1w (exists in RM) | 1–2w (leverage RM) |
| **C15** Keyword matching (exact/fuzzy) | 1–2w (rapidfuzz) | 0.5w (exists in RM) | 1w (custom + RM) |
| **C16** Semantic matching | 3–4w (SBERT) | 0.5w (exists in RM) | 1w (leverage RM) |
| **C17** Scoring engine | 2–3w (custom) | 2–3w (custom) | 2w (custom) |
| **C18** ATS profile simulation | 4–6w (research-heavy) | 4–6w (custom) | 3–4w (ref ATS Screener) |
| **C19** Cover letter validation | 1w (custom) | 1w (custom) | 1w (custom) |
| **C20** Reporting / output | 2–3w (custom) | 1–2w (extend RM UI) | 2w (custom) |
| **C21** API / CLI interface | 2–3w (custom) | 1–2w (extend RM) | 2w (custom) |
| **C22** File size / encoding | 0.5w (custom) | 0.5w (custom) | 0.5w (custom) |
| | | | |
| **TOTAL** | **42–65w** | **34–52w** | **30–45w** |

---

## 6. Risk Analysis

### 6.1 Risk Matrix

| Risk | A: Build Zero | B: Fork (Resume Matcher) | C: Hybrid Compose |
|------|:---:|:---:|:---:|
| **Scope creep / underestimation** | 🔴 High — every component is novel | 🟡 Medium — foundation exists but gaps are large | 🟡 Medium — integration surprises |
| **NLP/ML quality** | 🔴 High — training from scratch | 🟡 Medium — RM has working models | 🟢 Low — using proven pre-trained models |
| **Layout analysis accuracy** | 🔴 High — hardest component to get right | 🔴 High — RM has no layout analysis | 🟢 Low — Docling/Surya are battle-tested |
| **License contamination** | 🟢 Low — full control | 🟢 Low — Apache-2.0 | 🟡 Medium — Surya (GPL), PyMuPDF4LLM (AGPL) require care |
| **Upstream project death** | 🟢 None — no upstream | 🟡 Medium — RM is healthy now but single-maintainer risk | 🔴 High — multiple upstreams; any one can go stale |
| **Integration complexity** | 🟢 Low — unified codebase | 🟡 Medium — RM architecture assumptions | 🔴 High — heterogeneous tools with different APIs/formats |
| **Deployment complexity** | 🟢 Low — you control deps | 🟡 Medium — RM's TS+Python dual stack | 🔴 High — ML models, GPU optional, multi-GB footprint |
| **UK/EU adaptation difficulty** | 🟢 Low — designed from scratch | 🟡 Medium — RM is general-purpose | 🟡 Medium — ESCO is EU-native; NER models may need UK tuning |
| **Time to first working prototype** | 🔴 High — longest path | 🟡 Medium — RM works out of the box for matching | 🟢 Low — can assemble basic pipeline quickly |
| **Long-term maintainability** | 🟢 Good — no external coupling | 🟡 Moderate — must track RM releases | 🟡 Moderate — must track multiple projects |
| **Testing / validation effort** | 🔴 High — must build eval suite from scratch | 🟡 Medium — RM has some tests | 🟡 Medium — can test individual layers independently |

### 6.2 License Risk Summary

| Approach | Clean Permissive? | Copyleft Risk | Mitigation |
|----------|:-:|:-:|---|
| A: Build Zero | ✅ Yes (you choose) | None | Select MIT/Apache libs only |
| B: Fork RM | ✅ Yes | None (Apache-2.0) | If extending pyresparser-based tools, avoid GPL chain |
| C: Hybrid | ⚠️ Mixed | Surya (GPL-3.0), PyMuPDF4LLM (AGPL-3.0) | Option 1: Substitute Surya with Docling (MIT) for OCR layout. Option 2: Run GPL components as isolated subprocesses (legally debatable). Option 3: Accept GPL for the whole project. |

**Permissive-only hybrid stack** (if needed):
- Replace Surya → Docling + Unstructured (both MIT/Apache)
- Replace PyMuPDF4LLM → Docling or pdfplumber (MIT)
- All other components remain MIT/Apache/CC

---

## 7. Pros and Cons Summary

### Approach A: Build From Zero

| Pros | Cons |
|------|------|
| Full ownership and control | Highest effort (42–65 person-weeks) |
| No license inheritance risk | Requires broad expertise (NLP, doc processing, ML) |
| Tailored to UK/EU from day one | Layout analysis and NER are research-grade hard |
| Simplest deployment (one codebase) | Longest time to first working prototype |
| Easiest to maintain long-term | Will re-discover solved edge cases |
| No upstream dependency risk | Needs dedicated test dataset creation |

### Approach B: Fork/Extend Existing (Resume Matcher)

| Pros | Cons |
|------|------|
| Matching engine (C14–C16) ready out of the box | Only ~15–20% of components covered |
| Active community (26.5k stars) | Still need to build ~80% of the validator |
| Apache-2.0 license is clean | TypeScript + Python dual-stack overhead |
| Faster path to JD-matching feature | RM architecture assumptions may fight your design |
| Can contribute back upstream | Frontend is tightly coupled to RM's workflow |
| | Not a significant time savings over Approach A for a full validator |

### Approach C: Hybrid Compose

| Pros | Cons |
|------|------|
| Fastest time to working prototype | Integration plumbing is the hidden cost |
| Best NLP/ML quality (proven models) | License mixing requires careful management |
| Docling/Surya handle the hardest problems | Multi-GB deployment footprint (ML models + data) |
| Can swap components independently | Multiple upstream dependencies to track |
| ESCO is native to UK/EU market | Heterogeneous APIs between tools |
| Lowest effort (30–45 person-weeks) | GPU recommended for optimal NER/OCR performance |
| Each layer can be tested in isolation | Version pinning discipline essential |

---

## 8. Key Decision Factors (For Recommendation Phase)

These factors should be weighed when combining this analysis with UK/EU-specific research:

1. **License model** — Will the validator be open-source, commercial, or SaaS? This determines whether GPL/AGPL components are acceptable.
2. **Deployment target** — Cloud server, on-premises, or client-side? ML model footprint matters more for on-premises.
3. **UK/EU specificity depth** — How much UK-specific adaptation is needed (ESCO vs O*NET, UK phone formats, BTEC/NVQ/HND degree mappings, UK-prevalent ATS systems)? More adaptation favours Approach A or C.
4. **Team composition** — Solo developer vs small team? Solo developer benefits most from Hybrid (C) to avoid building NLP from scratch.
5. **Time-to-market priority** — If speed matters most, Hybrid (C) wins. If long-term maintainability matters most, Build Zero (A) wins.
6. **Accuracy requirements** — Layout analysis and NER accuracy are significantly better in the Hybrid approach due to battle-tested components.

---

*End of analysis. Recommendation deferred pending UK/EU market research integration.*
