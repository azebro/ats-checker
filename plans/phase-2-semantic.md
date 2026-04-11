# Phase 2: Semantic Matching + Taxonomy Enrichment (7–10 weeks)

[← Phase 1: MVP](phase-1-mvp.md) | [Phase 3: EU Expansion →](phase-3-eu-expansion.md)

---

## Sprint 2.1 — ESCO + UK SOC Taxonomy Integration (3–4 weeks)

**Components:** C11, C12, C13

**Deliverables:**
- ESCO taxonomy ETL pipeline: download ESCO data (CSV/RDF), parse, load into Azure SQL (relational) + Azure AI Search (full-text/vector index)
- ESCO search index: full-text + vector search on skill names + synonyms across 28 languages via Azure AI Search
- UK SOC 2020 integration: load classification data, index occupation codes
- ESCO ↔ UK SOC crosswalk builder: LLM-assisted initial mapping, human review workflow, bidirectional lookup. Implements `CrosswalkMapping` entity per architecture §15 with fields: soc_code, esco_uri, relation_type, confidence, provenance, reviewer_status, version
- Skills normalization pipeline: raw skill string → ESCO canonical skill + category + related skills
- **Taxonomy versioning:** `TaxonomyVersion` entity tracking version_id, taxonomy_type, loaded_at, record_count, checksum — recorded on every `ValidationJob` as `taxonomy_version`
- Education parser: UK qualification recognition (GCSEs, A-Levels, BSc/BA Hons, MSc/MA, PhD/DPhil, HNC, HND, BTECs, NVQ/RQF, City & Guilds, Apprenticeship levels 2–7, chartered statuses)
- Degree level hierarchy: 5 levels with UK equivalency mapping

**Testing:**
- Unit tests for ESCO data parsing and loading (verify skill count, language coverage, relationship integrity)
- Unit tests for UK SOC data loading and occupation code lookup
- Unit tests for crosswalk mapping (known SOC→ESCO pairs, edge cases with no mapping, confidence thresholds, provenance tracking, reviewer_status workflow)
- Unit tests for skills normalization: exact match, synonym match, fuzzy match, no match
- Unit tests for UK education recognition: all qualification types, edge cases (joint honours, with distinction, 2:1 classification)
- Integration tests: ESCO query performance (response time < 100ms for skill lookup)
- Integration tests: full normalization pipeline on 50 sample skills
- Data quality tests: verify ESCO data completeness after ETL
- Taxonomy version tests: verify checksum, record count, version tracking after each ETL run

---

## Sprint 2.2 — Fuzzy + Semantic Matching (2–3 weeks)

**Components:** C15 (complete), C16

**Deliverables:**
- Fuzzy matcher: rapidfuzz Levenshtein + Jaro-Winkler with configurable thresholds
- ESCO-based synonym expansion: expand JD skills to all known synonyms before matching
- Resume Matcher semantic engine integration: extract core vector-search matching functions
- Semantic matcher: sentence-BERT embeddings, cosine similarity between CV sections and JD requirements
- Combined matching pipeline: exact → synonym → fuzzy → semantic (with match-type labels)
- Match result model: `MatchResult(skill, match_type, confidence, cv_location, jd_requirement)`

**Matching Weights (from ats_process.md §4.6):**
- Required skill exact match: 3.0
- Required skill fuzzy match: 2.5
- Required skill semantic match: 2.0
- Preferred skill any match: 1.5
- Experience meets threshold: 2.0 (partial credit at 80%: 1.0)
- Education meets minimum: 1.5

**Testing:**
- Unit tests for fuzzy matching: near-matches, threshold boundaries, false positives
- Unit tests for synonym expansion: "JS" ↔ "JavaScript", "AWS" ↔ "Amazon Web Services"
- Unit tests for semantic matching: related concepts (Python/Django), unrelated concepts, confidence thresholds
- Unit tests for combined pipeline: verify correct match-type labeling and priority ordering
- Unit tests for matching weight calculation
- Integration tests: Resume Matcher engine on 5 CV+JD pairs, compare to expected matches
- Accuracy tests: precision/recall on hand-labeled CV+JD matching dataset

---

## Sprint 2.3 — Advanced Scoring + Reporting (2–3 weeks)

**Components:** C17 (complete), C20 (complete)

**Deliverables:**
- Enhanced scoring engine: integrate semantic matching results into Keyword Alignment dimension
- Contextual placement weighting: skill found in experience description weighted higher than skills section
- Full score breakdown: per-dimension scores, per-check results, per-skill match details
- Enhanced gap analysis report: missing required skills, missing preferred skills, partial matches, suggested improvements
- Semantic gap explanations: "Your CV mentions 'React' but the JD requires 'React Native' — consider adding specific React Native experience"
- Score comparison: Standalone vs Full Score side-by-side when JD provided

**Testing:**
- Unit tests for contextual placement weighting (skill in experience vs skills section vs summary)
- Unit tests for enhanced gap analysis (missing, partial, full match categorization)
- Unit tests for score comparison between Standalone and Full Score modes
- Integration tests: full pipeline with semantic matching on 10 CV+JD pairs
- Regression tests: all Phase 1 CVs still produce consistent scores
- Report quality tests: verify recommendation text is actionable and UK-appropriate

**Evaluation Dataset:**
- Begin crowdsourcing real anonymized UK CVs
- Expand synthetic dataset to 50 CVs + 20 JDs
- Establish baseline metrics for ongoing regression

---

## Phase 2 Exit Criteria

- ✅ Matches keywords via exact + fuzzy + semantic methods
- ✅ Skills normalized through ESCO taxonomy
- ✅ UK SOC occupation alignment operational
- ✅ Full 0–100 score with per-dimension breakdown and semantic gap analysis
- ✅ UK qualifications recognized (GCSEs through Chartered statuses)
- ✅ ≥85% test coverage maintained
- ✅ Evaluation dataset expanded with real CVs
