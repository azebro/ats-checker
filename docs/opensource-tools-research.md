# Open-Source ATS / Resume Validator Research

> **Date:** 2026-04-10  
> **Purpose:** Open-source components that could be incorporated into an ATS validator focused on parseability, keyword matching, formatting checks, and scoring.  
> **Note:** Stars / activity are approximate as of April 2026. Where a project is not on GitHub or does not expose a clear update date, that is noted explicitly.

## 6. Open-Source Tools for Validator Development

### 6.1 Resume / CV Parsers (open-source)

#### [OpenResume](https://github.com/xitanggg/open-resume)
- **Description:** Browser-based open-source resume builder with a privacy-friendly resume parser and ATS readability tooling. Good reference for client-side parsing and ATS-safe template constraints.
- **Language/Platform:** TypeScript / Next.js / browser
- **License:** AGPL-3.0
- **GitHub Stars:** ~8.5k
- **Last Active:** Code pushes around Oct 2024
- **How it helps the validator:** Useful for PDF import, basic ATS parse checks, and front-end UX patterns for showing users what an ATS-friendly resume looks like.
- **Limitations:** Focuses on PDF parsing and resume building, not deep structured extraction across messy enterprise resume formats.

#### [ResumeParser](https://github.com/OmkarPathak/ResumeParser)
- **Description:** A newer local-AI parser from the pyresparser author that uses Qwen2.5-1.5B via llama.cpp to extract structured fields and generate summary insights.
- **Language/Platform:** Python / Django / local LLM
- **License:** MIT
- **GitHub Stars:** ~325
- **Last Active:** Feb 2026
- **How it helps the validator:** Strong candidate for a local parsing microservice that converts resumes into strict JSON for downstream scoring and diagnostics.
- **Limitations:** Input is truncated to fit context; requires local model download and enough RAM; extraction quality depends on LLM prompting.

#### [pyresparser](https://github.com/OmkarPathak/pyresparser)
- **Description:** Widely used legacy Python parser built on spaCy / NLP heuristics for extracting names, emails, skills, education, and experience from resumes.
- **Language/Platform:** Python
- **License:** GPL-3.0
- **GitHub Stars:** ~955
- **Last Active:** Sep 2023
- **How it helps the validator:** Good baseline parser for benchmarking parseability and for understanding rule-based extraction patterns.
- **Limitations:** Maintenance is slower now; weaker on complex layouts, tables, and modern multi-column PDFs.

#### [job-hax/resume-parser](https://github.com/job-hax/resume-parser)
- **Description:** Lightweight Python parser targeting LinkedIn-style resumes and simple structured extraction workflows.
- **Language/Platform:** Python / Django REST style API
- **License:** MIT
- **GitHub Stars:** ~26
- **Last Active:** Feb 2024
- **How it helps the validator:** Useful as a narrow reference implementation for simple parsing pipelines and API wrapping.
- **Limitations:** Limited scope, small community, and less suitable for general-purpose enterprise resume parsing.

> **Affinda note:** Affinda offers strong resume parsing, but the parser itself is not open-source; only SDKs / APIs are publicly available, so it is better treated as a commercial benchmark rather than a validator foundation.

### 6.2 Resume Scoring / ATS Simulation Tools

#### [Resume Matcher](https://github.com/srbhr/Resume-Matcher)
- **Description:** The strongest open-source resume-vs-JD project found; combines parsing, keyword suggestions, and semantic matching with vector search.
- **Language/Platform:** TypeScript + Python
- **License:** Apache-2.0
- **GitHub Stars:** ~26.5k
- **Last Active:** Apr 2026
- **How it helps the validator:** Excellent foundation for job-description matching, missing-keyword reporting, and semantic score explanation.
- **Limitations:** More optimization-focused than ATS-fidelity-focused; not a true simulation of specific vendor parsers.

#### [ATS Screener](https://github.com/sunnypatell/ats-screener)
- **Description:** A very relevant new project that simulates six ATS profiles (Workday, Taleo, iCIMS, Greenhouse, Lever, SuccessFactors) with different weighting strategies.
- **Language/Platform:** SvelteKit / TypeScript
- **License:** MIT
- **GitHub Stars:** ~46
- **Last Active:** Mar 2026
- **How it helps the validator:** Great reference for multi-profile ATS scoring, formatting heuristics, and platform-specific explanation UX.
- **Limitations:** The repo explicitly states scores are approximations, not vendor-authenticated behavior; extracted text is sent to external LLMs for some analysis.

#### [AI-Resume-Analyzer](https://github.com/deepakpadhi986/AI-Resume-Analyzer)
- **Description:** Streamlit app that parses resumes, scores them, predicts likely role clusters, and provides recommendations and analytics.
- **Language/Platform:** Python / Streamlit
- **License:** MIT
- **GitHub Stars:** ~833
- **Last Active:** Apr 2024
- **How it helps the validator:** Useful reference for user-facing scorecards, admin analytics, recommendation flows, and pyresparser-based extraction.
- **Limitations:** Heavily project/demo oriented; older dependency stack; setup is more brittle than modern production tools.

#### [ATS-Scoring-System](https://github.com/miteshgupta07/ATS-Scoring-System)
- **Description:** Smaller open-source ATS scoring project centered on keyword relevance and resume ranking.
- **Language/Platform:** Python / notebooks
- **License:** MIT
- **GitHub Stars:** ~29
- **Last Active:** Jan 2026
- **How it helps the validator:** Good lightweight reference for deterministic keyword scoring and ranking logic that can be audited easily.
- **Limitations:** Notebook-first project with limited productization, modest community, and likely weaker handling of real-world resume formatting edge cases.

### 6.3 NLP Models for Resume Analysis

#### [AventIQ-AI/Resume-Parsing-NER-AI-Model](https://huggingface.co/AventIQ-AI/Resume-Parsing-NER-AI-Model)
- **Description:** BERT-based resume NER model for extracting names, email, phone, education, skills, company, and job title.
- **Language/Platform:** Hugging Face Transformers / Python
- **License:** Not clearly stated on the fetched model card
- **GitHub Stars:** n/a
- **Last Active:** Model card date not clearly exposed; available on Hugging Face as of Apr 2026
- **How it helps the validator:** Useful for section-level entity extraction after text extraction, especially for building structured parseability diagnostics.
- **Limitations:** Model card appears inconsistent in its training-details section; weak on handwritten/image resumes and non-standard layouts.
- **Training data / accuracy:** Custom annotated resume BIO dataset; reported accuracy/F1 ~0.98.

#### [yashpwr/resume-ner-bert-v2](https://huggingface.co/yashpwr/resume-ner-bert-v2)
- **Description:** Resume-specific BERT NER model covering 25 entity types across personal info, experience, education, and skills.
- **Language/Platform:** Hugging Face Transformers / Python
- **License:** Not clearly stated on the fetched model card
- **GitHub Stars:** n/a
- **Last Active:** Model card date not clearly exposed; available on Hugging Face as of Apr 2026
- **How it helps the validator:** Strong candidate for extracting normalized entities before matching against JD requirements and skills taxonomies.
- **Limitations:** Text-only NER; still needs a separate PDF/DOCX extraction and layout pipeline upstream.
- **Training data / accuracy:** Trained on 22,542 resume samples from multiple sources; reported F1 90.87%.

#### [ychafiqui/en_cv_info_extr](https://huggingface.co/ychafiqui/en_cv_info_extr)
- **Description:** spaCy-friendly transformer model for English CV information extraction including certifications, hard/soft skills, projects, and profile sections.
- **Language/Platform:** spaCy + Transformers / Python
- **License:** Not clearly stated on the fetched model card
- **GitHub Stars:** n/a
- **Last Active:** Model card date not clearly exposed; available on Hugging Face as of Apr 2026
- **How it helps the validator:** Easier to plug into a spaCy pipeline if the validator uses rule-based post-processing around NER spans.
- **Limitations:** English-only and section/entity coverage is narrower than a full document parser.
- **Training data / accuracy:** Resume/CV English NER dataset; reported F1 81.98%.

#### [venkatasagar/NER-roBERTa-finetuned](https://huggingface.co/venkatasagar/NER-roBERTa-finetuned)
- **Description:** RoBERTa-based NER model tuned for resume / career data, including GitHub, LinkedIn, project, degree, and date entities.
- **Language/Platform:** Hugging Face Transformers / Python
- **License:** Not clearly stated on the fetched model card
- **GitHub Stars:** n/a
- **Last Active:** Model card date not clearly exposed; available on Hugging Face as of Apr 2026
- **How it helps the validator:** Good complement when the validator needs richer professional-profile entities beyond basic contact + skill extraction.
- **Limitations:** No public benchmark metrics were exposed in the fetched model card; dataset access is not directly provided.
- **Training data / accuracy:** Custom-labeled resume dataset processed from txt/pdf/docx sources; no reliable public accuracy number on the fetched card.

> **Useful companion dataset:** [datasetmaster/resumes](https://huggingface.co/datasets/datasetmaster/resumes) is an MIT-licensed merged real + synthetic resume dataset that could help with evaluation or fine-tuning.

### 6.4 Skills Taxonomies and Dictionaries (open-source / open data)

#### [ESCO](https://esco.ec.europa.eu/en/use-esco/download)
- **Description:** The main open multilingual European skills / occupations taxonomy, with preferred labels, alternative labels, relationships, and occupation-skill links.
- **Language/Platform:** Dataset / API (CSV, RDF, ODS, XML, JSON-LD)
- **License:** CC BY 4.0
- **GitHub Stars:** n/a
- **Last Active:** Versioned releases; major updates noted through 2024 with delta files
- **How it helps the validator:** Excellent canonical skill dictionary for synonym mapping, skill normalization, and occupation-to-skill coverage checks.
- **Limitations:** EU-centric taxonomy; integration is heavier than a simple flat skill list.
- **Format / size / updates:** Multi-file download, language-specific packages, usually tens of MB per language; alt labels support synonym expansion.

#### [O*NET Database](https://www.onetcenter.org/database.html)
- **Description:** U.S. Department of Labor occupational database with skills, abilities, tasks, alternate titles, job zones, and technology skills.
- **Language/Platform:** Dataset / web services (CSV, Excel, SQL dumps)
- **License:** Creative Commons (current database releases)
- **GitHub Stars:** n/a
- **Last Active:** Quarterly updates
- **How it helps the validator:** Strong backbone for U.S.-oriented job-title normalization, required-skill weighting, and keyword synonym expansion.
- **Limitations:** U.S.-centric and occupation-centric; not a direct resume skill ontology out of the box.
- **Format / size / updates:** Full database roughly tens of MB zipped; includes alternate titles and dedicated skills files.

#### [Lightcast Open Skills](https://lightcast.io/open-skills)
- **Description:** Large contemporary skills taxonomy with 34k+ skills, frequent updates, API access, and practical relevance to labor-market data.
- **Language/Platform:** API / downloadable marketplace data
- **License:** Open terms of use (review carefully for commercial redistribution)
- **GitHub Stars:** n/a
- **Last Active:** Updated every ~2 weeks
- **How it helps the validator:** Very strong for modern skill synonym coverage and market-relevant normalization, especially for software / business roles.
- **Limitations:** Not as frictionless or purely open as ESCO / O*NET; commercial-use constraints should be reviewed before bundling.
- **Format / size / updates:** API-first access; large machine-readable skill graph rather than a tiny embedded dictionary.

#### [tabiya-esco-datasets-and-tools](https://github.com/tabiya-tech/tabiya-esco-datasets-and-tools)
- **Description:** Processed ESCO datasets plus tooling for downstream analytics and classifier pipelines.
- **Language/Platform:** JavaScript + data assets
- **License:** MIT
- **GitHub Stars:** ~5
- **Last Active:** Aug 2024
- **How it helps the validator:** Practical shortcut if the validator wants cleaned ESCO-derived files and utility tooling instead of raw ESCO packages.
- **Limitations:** Small community and derivative scope; still inherits ESCO’s complexity.
- **Format / size / updates:** Repo itself is ~44 MB and oriented around processed datasets / utilities.

#### [skills-ml / Open Skills Project](https://github.com/workforce-data-initiative/skills-ml)
- **Description:** Open-source library for skill extraction, job title normalization, and skills taxonomy processing from the Open Skills Project ecosystem.
- **Language/Platform:** Python / Jupyter / library tooling
- **License:** License is marked as “Other / NOASSERTION” in GitHub metadata; verify before shipping
- **GitHub Stars:** ~174
- **Last Active:** Dec 2024
- **How it helps the validator:** Useful for experimentation with skill extraction, feature engineering, and normalization workflows around job / resume text.
- **Limitations:** More of a toolkit than a turnkey taxonomy download; licensing needs verification.
- **Format / size / updates:** Small code repo with algorithms / utilities; expects external datasets for full production use.

### 6.5 Document Format Analysis Tools

#### [Docling](https://github.com/docling-project/docling)
- **Description:** Extremely active document-conversion and parsing toolkit with strong PDF understanding, table extraction, reading order, OCR support, and DOCX/PPTX/XLSX handling.
- **Language/Platform:** Python
- **License:** MIT
- **GitHub Stars:** ~57.5k
- **Last Active:** Apr 2026
- **How it helps the validator:** Best all-around foundation for ingestion; can detect structure loss, tables, OCR needs, and reading-order problems that break ATS parsing.
- **Limitations:** Broad framework with a bigger dependency / runtime footprint than lightweight parsers.

#### [Surya](https://github.com/datalab-to/surya)
- **Description:** OCR + layout analysis + reading-order + table-recognition toolkit covering 90+ languages.
- **Language/Platform:** Python
- **License:** GPL-3.0
- **GitHub Stars:** ~19.6k
- **Last Active:** Apr 2026
- **How it helps the validator:** Strong option for detecting multi-column PDFs, scanned documents, OCR confidence issues, and table-heavy resumes.
- **Limitations:** Heavier ML dependency stack; best used as a specialized analysis component rather than a tiny embedded library.

#### [Unstructured](https://github.com/Unstructured-IO/unstructured)
- **Description:** Very active open-source ETL / partitioning toolkit for PDFs, images, and Office documents with OCR and structured output support.
- **Language/Platform:** Python
- **License:** Apache-2.0
- **GitHub Stars:** ~14.4k
- **Last Active:** Apr 2026
- **How it helps the validator:** Good for breaking resumes into elements (title, narrative, table, list) before scoring parseability and format risk.
- **Limitations:** General-purpose document ETL, so resume-specific heuristics still need to be added on top.

#### [Layout Parser](https://github.com/Layout-Parser/layout-parser)
- **Description:** Deep-learning toolkit for document image analysis using Detectron2 / layout models for text blocks, figures, and tables.
- **Language/Platform:** Python
- **License:** Apache-2.0
- **GitHub Stars:** ~5.7k
- **Last Active:** Aug 2024
- **How it helps the validator:** Useful when you want custom CV-layout detectors for columns, text boxes, or section bounding boxes.
- **Limitations:** More of a CV/computer-vision toolkit than a plug-and-play ATS validator component; requires model/pipeline work.

#### [PyMuPDF4LLM](https://github.com/pymupdf/pymupdf4llm)
- **Description:** Lightweight extraction toolkit built around PyMuPDF with special support for logical text flow and multi-column handling.
- **Language/Platform:** Python
- **License:** AGPL-3.0
- **GitHub Stars:** ~1.5k
- **Last Active:** Apr 2026
- **How it helps the validator:** Attractive for fast PDF layout diagnostics such as column-order issues without deploying a full OCR / layout stack.
- **Limitations:** PDF-focused and narrower in scope than Docling / Unstructured.

### 6.6 Full Open-Source ATS Systems

#### [OpenCATS](https://github.com/opencats/OpenCATS)
- **Description:** The best-known open-source ATS; covers candidate records, job postings, pipeline stages, search, notes, and recruiter workflows.
- **Language/Platform:** PHP / MySQL
- **License:** Mozilla Public License 2.0 plus legacy CATS Public License components
- **GitHub Stars:** ~663
- **Last Active:** Apr 2026
- **How it helps the validator:** Useful as a reference for how classic ATSs store candidates, search resumes, and move applicants through stages.
- **Limitations:** Legacy architecture and older UX; not a modern parsing / ML reference by itself.

#### [YAWIK](https://github.com/cross-solution/YAWIK)
- **Description:** Open-source ATS / jobboard system for managing applications, forms, recruiter-applicant connections, and website integration.
- **Language/Platform:** PHP
- **License:** MIT
- **GitHub Stars:** ~130
- **Last Active:** Aug 2023
- **How it helps the validator:** Good for understanding ATS + jobboard workflows and applicant-form design choices.
- **Limitations:** README still labels it “alpha”; slower code activity than the strongest options.

#### [nueno](https://github.com/nueno-co/nueno)
- **Description:** Modern TypeScript open-source ATS with Dockerized dev setup and test workflow.
- **Language/Platform:** TypeScript / Node.js
- **License:** AGPL-3.0
- **GitHub Stars:** ~264
- **Last Active:** Jul 2022
- **How it helps the validator:** Useful modern-stack reference for ATS architecture and domain modeling.
- **Limitations:** Code activity appears limited; better as an architectural reference than as a dependency.

#### [SpotAxis](https://github.com/Assystant/SpotAxis)
- **Description:** Open-source ATS aimed at end users and SaaS builders, with job posting, career site, resume parsing, collaborative hiring, and custom pipelines.
- **Language/Platform:** Python / Django
- **License:** MIT
- **GitHub Stars:** ~29
- **Last Active:** Oct 2025
- **How it helps the validator:** Helpful for understanding candidate ratings, custom pipelines, and how parsing fits into a broader hiring workflow.
- **Limitations:** Older dependency stack (Python 2.7 / Django 1.9 era in README) creates modernization risk.

### Recommended Stack

For a practical ATS validator, the strongest open-source foundation is:

1. **Document ingestion / layout analysis:** **Docling** as the default parser, with **Surya** as the fallback for OCR-heavy or scanned resumes, and **PyMuPDF4LLM** for lightweight PDF column-order checks.
2. **Structured entity extraction:** **yashpwr/resume-ner-bert-v2** or **AventIQ-AI/Resume-Parsing-NER-AI-Model** after text extraction, with rule-based cleanup for dates, emails, and section headers.
3. **Resume-to-JD matching:** **Resume Matcher** for semantic similarity + missing keyword suggestions, plus a deterministic keyword scorer inspired by **ATS-Scoring-System**.
4. **Skills normalization:** **ESCO** + **O*NET** as the default canonical dictionaries; optionally add **Lightcast Open Skills** if licensing is acceptable and broader synonym coverage is needed.
5. **ATS behavior simulation:** Borrow heuristics and UX ideas from **ATS Screener** to score different ATS profiles (strict keyword ATS vs semantic ATS vs recruiter-reviewed ATS).
6. **Reference ATS internals:** Use **OpenCATS** for data-model / workflow study, not as a validator dependency.

**Suggested architecture:**
- **Stage 1:** File triage (native PDF / DOCX / scanned PDF / bad OCR)
- **Stage 2:** Layout-risk analysis (columns, tables, headers/footers, text boxes, images-only pages)
- **Stage 3:** Entity extraction + normalization
- **Stage 4:** JD matching (exact keywords + synonyms + semantic similarity)
- **Stage 5:** Explainable scoring with actionable fixes

That combination gives the validator both **ATS parseability checks** and **job-fit scoring**, without locking the product into a single brittle parser or a single ATS myth model.
