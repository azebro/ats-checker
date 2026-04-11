# ATS Process: Technical Reference for Building ATS Validator Software

> **Purpose**: Comprehensive technical base for building ATS validator software. Combines market overview, recruiter tooling, ATS mechanics, implementation details, and CV ranking factors into a single reference document.
> **Date**: 2025-07-18
> **Status**: Assembled from research

---

## 1. Overview of Applicant Tracking Systems

### 1.1 What an ATS Is

An Applicant Tracking System (ATS) is software to manage the pre-hire workflow:

- **Requisition approval** → **posting jobs** → **collecting applications** → **parsing resumes** → **screening/ranking** → **interview coordination** → **offers** → **hiring records**
- System of record for candidates before they become employees; after hire, data is handed off to HRIS/HCM
- ATSs transform resumes into:
  - Raw text
  - Structured fields (name, email, titles, dates, skills)
  - Search/ranking tokens

### 1.2 Purpose

- Reduce recruiter time
- Standardize hiring stages
- Create audit trails for compliance
- Enable multi-user collaboration
- Distribute jobs to boards
- Support reporting (source-of-hire, time-to-fill, diversity metrics)

### 1.3 History

| Era | Development |
|-----|-------------|
| Pre-1970s | Paper era |
| 1970s–80s | Early databases |
| 1990s | Internet recruiting |
| 2000s | Job board integration |
| 2010s | Cloud/SaaS shift |
| Late 2010s+ | AI-assisted matching, CRM nurturing, conversational apply |

### 1.4 Market

- ~$2.7–3.0B in 2024/2025, forecast $4.1–5.7B by 2030–2034, ~7–8% CAGR
- Fortune 500 usage: ~94–99%
- SMB adoption: ~20–62%

### 1.5 HR Tech Stack Position

```
ATS (pre-hire) → Onboarding → HRIS/HCM (post-hire)
```

Integrates with: recruiting CRM, background check, assessment, scheduling tools.

### 1.6 Key Capabilities

- **Job posting distribution**: One-to-many syndication to job boards
- **Candidate tracking**: Pipeline stages, parsing, search
- **Compliance**: EEO/OFCCP, audit logs, retention rules
- **Collaboration**: Scorecards, permissions, approvals

### 1.7 Deployment

- Overwhelmingly cloud/SaaS now (61–88% new deployments)
- On-prem rare, mostly legacy/regulated environments

### 1.8 Job Board Integration

- XML feeds
- REST APIs
- Hosted apply flows (Indeed Apply, LinkedIn Easy Apply)
- Multiposting hubs (eQuest, Broadbean)
- Structured data (JobPosting schema)

---

## 2. Common Software Used by Recruiters

### 2.1 Enterprise Platforms

| Platform | Market Position | Key Differentiators | API | Pricing |
|---|---|---|---|---|
| Workday Recruiting | ~39% of Fortune 500 | Unified with HCM/Finance | REST + SOAP | Quote-based |
| Oracle Taleo | Legacy enterprise incumbent, declining | Deep enterprise workflow/compliance | Legacy SOAP/XML, some REST | Quote-based, high cost |
| SAP SuccessFactors | ~13.2% of Fortune 500 | Tight SAP ecosystem | OData/REST | Quote-based |
| iCIMS | Strong US enterprise/upper mid-market | Broad integration ecosystem | Documented APIs | Quote-based |

### 2.2 Mid-Market Platforms

| Platform | Market Position | Key Differentiators | API | Pricing |
|---|---|---|---|---|
| Greenhouse | Very common in tech/high-growth | Structured hiring, interview kits | Strong open APIs (Harvest, Job Board) | Tiered/quote |
| Lever | Strong startups/mid-market | ATS + CRM in one | Public APIs | Quote-based |
| JazzHR | Common SMB/lower mid-market | Low-cost, fast deployment | API + Zapier | ~$3,480/year |
| BambooHR | Popular bundled HRIS+ATS | SMB-focused suite | Open REST API | Quote-based |

### 2.3 SMB/Startup Platforms

| Platform | Market Position | Key Differentiators | API | Pricing |
|---|---|---|---|---|
| Breezy HR | Popular startups/small teams | Visual pipeline, unlimited users | Public REST API | Free to $439/mo |
| Recruitee | Popular collaborative SMB | Strong collaborative UX | Public API | Tiered/quote |
| Zoho Recruit | Budget-conscious SMBs/agencies | Zoho ecosystem, free tier | REST + bulk APIs | Free/$25/$50/$75 per recruiter/mo |

### 2.4 Free/Open-Source

- **OpenCATS** (self-hosted)
- **CandidATS** (fork of OpenCATS)
- **Odoo Recruitment**
- **ERPNext Recruitment**
- **OrangeHRM**

### 2.5 Most Commonly Encountered by Job Seekers

1. Workday
2. SAP SuccessFactors
3. Greenhouse
4. Lever
5. iCIMS
6. Oracle Taleo (legacy)
7. BambooHR / JazzHR / Breezy / Zoho (in SMB)

> **Note**: Parser engines are often not publicly disclosed. For validator software, design against generic ATS parsing behavior rather than vendor-specific assumptions.

---

## 3. How ATSs Work

### 3.1 End-to-End Flow

The ATS pipeline from job posting to shortlisting follows these stages:

```
Job Posting → Application Submission → Document Ingestion → Parsing →
Data Normalization → Screening (Knock-outs) → Keyword Matching →
Scoring & Ranking → Shortlisting → Recruiter Review
```

#### Stage Details

1. **Job Posting**: Recruiter creates a requisition with title, description, required/preferred qualifications, knock-out questions. The JD is itself parsed to extract required skills, experience thresholds, education requirements.

2. **Application Submission**: Candidate uploads resume (PDF/DOCX/TXT) and optionally fills structured form fields. Some systems accept LinkedIn profile imports or email-to-apply.

3. **Document Ingestion**: File type is detected. The system routes to the appropriate text extraction pipeline based on format (DOCX XML parser, PDF text stream extractor, OCR for image-based PDFs).

4. **Parsing**: Raw text is processed through section detection, entity extraction, and field mapping to produce a structured candidate record.

5. **Data Normalization**: Extracted data is normalized against taxonomies (skills → canonical skill IDs, job titles → standardized titles, education → degree levels).

6. **Screening (Knock-outs)**: Hard filters are applied first — e.g., "Must have 5+ years experience", "Must be authorized to work in US", "Must have specific certification". Candidates failing these are auto-rejected.

7. **Keyword Matching & Scoring**: Remaining candidates are scored against the JD using keyword matching, semantic similarity, and weighted criteria.

8. **Ranking**: Candidates are sorted by composite score. Top N are promoted to shortlist.

9. **Recruiter Review**: Human recruiter reviews shortlisted candidates, may run Boolean searches to further filter.

---

### 3.2 Resume/CV Parsing: Document Ingestion & Text Extraction

#### File Format Handling

| Format | Extraction Method | Challenges |
|--------|-------------------|------------|
| **DOCX** | Parse underlying XML (Open XML format). Libraries: `python-docx`, Apache POI | Text in headers/footers/text boxes may be missed; embedded objects ignored |
| **PDF (text-based)** | Extract text streams from PDF objects. Libraries: `pdfminer.six`, `pdfplumber`, Apache PDFBox, Poppler | Multi-column layouts cause incorrect reading order; tables decompose into scattered text |
| **PDF (scanned/image)** | OCR required. Tools: Tesseract, Google Vision, Amazon Textract, Azure AI | 80-93% accuracy on clean scans; drops significantly on degraded documents |
| **TXT/RTF** | Direct text read; minimal parsing needed | Loss of structural information (no bold/headers) |
| **HTML** | DOM parsing, strip tags, preserve structure | Inconsistent HTML, inline styles |

#### Text Extraction Pipeline

```
1. File → Detect format (magic bytes / extension)
2. Route to format-specific extractor
3. Extract raw text preserving logical order
4. Strip non-text elements (images, graphics, logos)
5. Detect encoding (UTF-8, Latin-1, etc.)
6. Output: plain text with preserved line breaks
```

#### Critical Challenges

- **Multi-column layouts**: PDF text streams may interleave columns, producing "Column1-Line1 Column2-Line1 Column1-Line2..." instead of reading each column sequentially
- **Tables**: Table content becomes unstructured text fragments; cell boundaries are lost
- **Headers/Footers**: Page-repeated content (name, page numbers) gets mixed into body text
- **Text boxes**: Floating text boxes in DOCX/PDF are often extracted out of order or missed entirely
- **Graphics/Icons**: Icons used for contact info (phone icon, email icon) are invisible to text extractors — adjacent text may lose context
- **Fonts**: Custom/embedded fonts in PDFs may lack proper character mappings, producing garbled output (tofu characters)
- **Ligatures**: `fi`, `fl` ligatures can extract as single unrecognized characters

---

### 3.3 Parsing Engines and Technologies

#### Commercial Resume Parsers

##### Textkernel (formerly Sovren)
- **Deployment**: Cloud-hosted (AWS), REST and SOAP APIs; official .NET SDK on GitHub
- **Formats**: 60+ resume formats; output in JSON or XML
- **Performance**: Average parse time <3 seconds
- **Languages**: 29 languages with automatic locale detection
- **NLP**: Advanced NER for entity extraction; combines semantic parsing + ML for skill identification and normalization
- **Taxonomy**: Maps to ESCO/O*NET external classification systems; internal skills taxonomy for normalization
- **Key Features**: Transaction-level configuration for custom field mapping; deep industry-specific skills tagging with continually updated ontology

##### DaXtra
- **Deployment**: Cloud-native or on-premises; REST/SOAP APIs
- **Fields**: 150+ data fields per document
- **Languages**: 40+ languages (industry leader)
- **Taxonomy**: Highly customizable native skills taxonomy with client-specific configurations
- **Key Feature**: Sector-specific skill tagging; strong Bullhorn integration

##### Affinda
- **Fields**: 100+ structured fields
- **NLP**: AI/ML with advanced NLP; image recognition for scanned docs
- **Key Feature**: Batch parsing support; highly accurate structured output
- **Trial**: Developer-friendly, 14-day free trial

##### RChilli
- **Fields**: 140+ extracted fields
- **Languages**: 40+ languages
- **Key Feature**: Bias reduction with redaction of 57+ fields for anonymous screening
- **Onboarding**: API integration in as fast as 15 minutes; credits-based billing

##### HireAbility (ALEX Parser)
- **Fields**: 200+ fields per resume (most extensive)
- **Key Feature**: Excels at parsing complex/non-standard and international resume formats
- **NLP**: Deep ML and NLP with strong multi-platform sourcing

#### Parser Comparison Summary

| Parser | Fields | Languages | Taxonomy | Unique Strength |
|--------|--------|-----------|----------|-----------------|
| Sovren/Textkernel | 60+ formats | 29 | Standard/custom + ESCO/O*NET | Semantic parsing, enterprise SDK |
| DaXtra | 150+ | 40+ | Highly customizable | Language coverage, Bullhorn integration |
| Affinda | 100+ | Many | AI-driven | Developer-friendly, batch parsing |
| RChilli | 140+ | 40+ | Built-in enrichment | Bias reduction, fast onboarding |
| HireAbility | 200+ | Wide | AI-powered | Complex/non-standard formats |

---

### 3.4 Data Normalization: Parsed Data → Structured Fields

#### Standard Field Mapping

Parsers extract raw text and map it to normalized structured fields:

```
Candidate Record:
├── Contact Information
│   ├── full_name (first_name, last_name)
│   ├── email
│   ├── phone (with country code normalization)
│   ├── address (street, city, state, zip, country)
│   ├── linkedin_url
│   └── website
├── Summary / Objective
│   └── summary_text
├── Work Experience[] (array, ordered by recency)
│   ├── job_title (normalized to standard title)
│   ├── company_name
│   ├── location
│   ├── start_date
│   ├── end_date (or "Present")
│   ├── duration_months (calculated)
│   ├── description
│   └── extracted_skills[]
├── Education[] (array)
│   ├── degree_type (normalized: BS, MS, PhD, etc.)
│   ├── field_of_study
│   ├── institution_name
│   ├── graduation_date
│   └── gpa (if present)
├── Skills[] (array, deduplicated, normalized)
│   ├── skill_name (canonical)
│   ├── skill_category (technical, soft, tool, etc.)
│   └── proficiency_level (if detectable)
├── Certifications[]
│   ├── cert_name
│   ├── issuing_org
│   └── date
├── Languages[]
│   ├── language
│   └── proficiency
└── Total Experience
    ├── total_years
    └── total_months
```

#### Normalization Techniques

- **Job Titles**: "Sr. Software Dev" → "Senior Software Developer"; uses title ontologies and synonym dictionaries
- **Skills**: "JS" → "JavaScript", "React.js" → "React"; uses skill taxonomy mappings (O*NET, ESCO, Lightcast)
- **Dates**: "Mar '20" → "2020-03", "Present" → current date
- **Education**: "BS" / "B.S." / "Bachelor of Science" → standardized degree level code
- **Phone**: Strip formatting, normalize to E.164 format where possible
- **Location**: Geocode to city/state/country; normalize abbreviations ("NY" → "New York")

---

### 3.5 Keyword Matching

#### Exact Match
- Direct string comparison between JD keywords and resume text
- Implementation: Simple `string.contains()` or TF (term frequency) counting
- Optionally uses stemming (Porter/Snowball stemmer) or lemmatization to match word variants ("managing" → "manage")
- **Weakness**: Misses synonyms; rewards keyword stuffing

#### Fuzzy Match
- Handles typos, abbreviations, minor variations
- **Algorithms**:
  - Levenshtein distance (edit distance): "JavaScipt" matches "JavaScript" with distance=1
  - Jaro-Winkler similarity: good for short strings like names/acronyms
  - N-gram similarity: compare character-level n-grams between terms
- **Implementation**: Synonym lists ("JS" ↔ "JavaScript"), abbreviation expansion dictionaries

#### Synonym Expansion
- Skills taxonomy provides synonym relationships
- Example mappings: `{"React": ["React.js", "ReactJS"]}`, `{"AWS": ["Amazon Web Services"]}`
- Built from curated dictionaries or taxonomy APIs (Lightcast, O*NET)

#### Semantic Matching (Modern Systems)
- Uses NLP embeddings to compute meaning-based similarity
- **Technology**: Transformer models (BERT, Sentence-BERT, RoBERTa)
- **Process**:
  1. Encode JD requirements into vector embeddings
  2. Encode resume content into vector embeddings
  3. Compute cosine similarity between vectors
  4. High similarity = match, even if wording differs
- Can infer "project management" from "led a team of 8 engineers to deliver on schedule"
- **Libraries**: HuggingFace Transformers, sentence-transformers, spaCy with transformer pipeline

---

### 3.6 Boolean Search Capabilities

Recruiters use Boolean search to manually query the ATS candidate database:

#### Operators

| Operator | Function | Example |
|----------|----------|---------|
| `AND` | Require all terms | `Java AND Spring` |
| `OR` | Match any term | `developer OR programmer` |
| `NOT` | Exclude term | `Python NOT Java` |
| `" "` | Exact phrase | `"project manager"` |
| `( )` | Group logic | `(JavaScript OR Python) AND (React OR Angular)` |
| `*` | Wildcard | `develop*` matches developer, development |
| `NEAR/n` | Proximity (limited support) | `"engineer NEAR/3 Python"` |

#### Technical Implementation
- ATS parses Boolean query string into an AST (Abstract Syntax Tree)
- AST is translated to database query (SQL WHERE clause or Elasticsearch DSL)
- Example: `(Python OR Java) AND NOT intern` →
  ```sql
  WHERE (skills LIKE '%Python%' OR skills LIKE '%Java%')
  AND title NOT LIKE '%intern%'
  ```
- Full-text search engines (Elasticsearch, Apache Solr) provide native Boolean query support with scoring

#### Platform Variations
- Most ATS platforms support AND, OR, NOT, quotes, and parentheses
- Wildcard support varies (Dice: yes, LinkedIn: no)
- Proximity search (`NEAR/n`, `AROUND(n)`) is rare in ATS — more common in dedicated search engines

---

### 3.7 Scoring and Ranking Algorithms

#### Basic Scoring Formula

```
Score = (Matched_Required_Keywords / Total_Required_Keywords) × 100
```

#### Advanced Composite Scoring

```
Final_Score = w1 × Keyword_Match_Score
            + w2 × Skill_Match_Score
            + w3 × Experience_Score
            + w4 × Education_Score
            + w5 × Recency_Score
            + w6 × Formatting_Penalty
```

Where `w1..w6` are employer-configurable weights (typically summing to 1.0).

#### Scoring Components

1. **Keyword/Concept Presence** (typically highest weight, 30-40%)
   - Count of required skills matched / total required
   - Separate scoring for "required" vs "preferred" vs "bonus" skills
   - Weighted: required skills ×3, preferred ×2, bonus ×1

2. **Contextual Placement** (5-15%)
   - Skill mentioned in "Experience" section scores higher than in "Skills" list alone
   - Skill demonstrated with quantified achievements scores highest
   - Recent roles weighted more than older roles

3. **Experience Duration** (15-25%)
   - Total years of relevant experience vs. JD requirement
   - Penalty for under-qualification, diminishing returns for over-qualification
   - Recency weighting: last 5 years matter more than 10+ years ago

4. **Education** (10-20%)
   - Degree level match (exact or exceeds requirement)
   - Field of study relevance
   - Institution tier [NEEDS VERIFICATION — not all ATS use this]

5. **Certifications** (5-10%)
   - Exact match on required certifications
   - Relevance of additional certifications

6. **Format Quality** (negative scoring, -5 to -15%)
   - Penalty for parsing failures (empty sections, garbled text)
   - Some modern systems penalize keyword stuffing (unnaturally repeated terms, white-text hidden keywords)

#### Ranking Output
- Candidates sorted by composite score descending
- Typical ATS shows: score percentage, matched/missing skills, flag icons
- Top candidates (e.g., top 20 or score > threshold) promoted to recruiter queue

---

### 3.8 Knock-Out Questions and Auto-Disqualification

#### Types of Knock-Out Criteria

1. **Binary Questions** (Yes/No):
   - "Are you authorized to work in [country]?"
   - "Do you have [specific license]?"
   - "Are you willing to relocate?"

2. **Threshold Questions**:
   - "Years of experience with [technology]?" — fail if < N
   - "Salary expectations?" — fail if > budget

3. **Parsed Data Rules**:
   - Minimum degree level from parsed education
   - Minimum total experience from parsed work history dates
   - Required skill presence from parsed skills list

#### Implementation
- Knock-out questions evaluated BEFORE scoring (binary pass/fail gate)
- Candidates failing any knock-out are typically marked as "auto-rejected" with a disposition code
- Some systems allow configurable "deal-breaker" vs "strong preference" distinction
- Results stored for compliance/audit trail (especially for OFCCP reporting)

---

### 3.9 AI/ML Enhancements

#### NLP for Skill Extraction
- **Named Entity Recognition (NER)**: Models trained on resume corpora identify SKILL, JOB_TITLE, COMPANY, EDUCATION, DATE entities
- **Models**: spaCy custom NER pipelines, BERT-based models (e.g., `ychafiqui/en_cv_info_extr` on HuggingFace), fine-tuned RoBERTa
- **Training Data**: Annotated resume datasets with labeled skill spans

#### Experience Inference
- NLP analyzes bullet points to infer skills not explicitly listed
- Example: "Deployed microservices on Kubernetes" → infer: Docker, containerization, CI/CD, cloud infrastructure
- Uses skill co-occurrence graphs and knowledge graphs

#### Job Title Normalization
- Maps thousands of title variants to canonical codes
- Uses O*NET-SOC occupation codes or proprietary title ontologies
- ML classifiers trained on (title_text → occupation_code) pairs
- Handles seniority inference: "Sr.", "Lead", "Principal", "Junior", "Associate"

#### Semantic Matching (Modern AI)
- Replaces or augments keyword matching
- Sentence-BERT embeddings for resume sections vs. JD requirements
- Cosine similarity threshold for match determination
- Can capture transferable skills and adjacent experience

#### Emerging: LLM-Based Parsing
- Some newer systems use GPT-class models for end-to-end resume parsing
- Prompt-based extraction: "Extract all skills from this resume text"
- Higher accuracy on unstructured/creative formats
- Trade-offs: latency, cost, privacy concerns with cloud LLM APIs [NEEDS VERIFICATION — adoption rate among major ATS vendors is unclear]

---

## 4. Detailed Implementations

### 4.1 Resume Parsing Standards and Formats

#### HR-XML / HR Open Standards (HR-JSON)

- **Organization**: HR Open Standards Consortium
- **Formats**: Both XML and JSON schemas for HR data exchange
- **Coverage**: Employment history, education, skills, certifications, credentials, assessments
- **Latest Evolution**: Learning and Employment Record Resume Standard (LER-RS), evolving into Trusted Career Profile (TCP)
- **Use Case**: Enterprise ATS-to-ATS data exchange, job board integrations, verified credential transfer
- **Access**: Free schemas at hropenstandards.org/standards-downloads

#### JSON Resume

- **Schema Version**: v1.0.0 (stable)
- **Structure**:
  ```json
  {
    "basics": { "name", "email", "phone", "url", "summary", "location", "profiles" },
    "work": [{ "name", "position", "startDate", "endDate", "summary", "highlights" }],
    "education": [{ "institution", "area", "studyType", "startDate", "endDate" }],
    "skills": [{ "name", "level", "keywords" }],
    "languages": [{ "language", "fluency" }],
    "projects": [{ "name", "description", "highlights", "keywords", "startDate", "endDate" }],
    "certificates": [{ "name", "issuer", "date" }]
  }
  ```
- **Ecosystem**: Themes, CLI tools, validators; community-driven
- **Validation**: JSON Schema at jsonresume.org/schema/
- **Use Case**: Developer-focused, version-controllable resumes; rendering to multiple output formats

#### Schema Resume (JSON-LD-based)

- **Base**: Extends JSON Resume concepts with JSON-LD semantics
- **Features**: Schema.org mapping, strict ISO 8601 dates, extensibility for custom fields
- **Use Case**: Semantic web integration, AI-driven HR platforms, SEO-friendly resumes

#### Key Differences for Validator Software

| Standard | Complexity | Adoption | Best For |
|----------|-----------|----------|----------|
| HR-XML/HR-JSON | High (comprehensive) | Enterprise ATS | Full data fidelity, compliance |
| JSON Resume | Low (simple) | Developer community | Quick validation, open tooling |
| Schema Resume | Medium (JSON-LD) | Emerging | Semantic search, linked data |

---

### 4.2 OCR for Scanned Documents

#### Tesseract OCR

- **Engine**: Open-source, maintained by Google
- **Python Wrapper**: `pytesseract`
- **Accuracy**: 85-93% on clean, well-scanned printed text; 80-85% on noisy real-world scans without preprocessing
- **Optimal Input**: 300+ DPI, binarized, deskewed images

#### OCR Pipeline for Resume Parsing

```
1. Input: Scanned PDF / Image file
2. PDF → Image conversion (pdf2image / Poppler)
3. Preprocessing:
   a. Resize to 300 DPI minimum
   b. Convert to grayscale
   c. Adaptive binarization (Otsu's method or adaptive threshold)
   d. Deskew (Hough transform for angle detection)
   e. Noise removal (median filter, morphological operations)
   f. Border removal / crop
4. OCR: Tesseract with language model (--oem 3 for LSTM engine)
5. Post-processing:
   a. Spell-check correction
   b. Layout reconstruction
   c. Confidence scoring per word/line
6. Output: Raw text → feed into standard parsing pipeline
```

#### Preprocessing Libraries
- **OpenCV**: `cv2.threshold()`, `cv2.medianBlur()`, `cv2.getRotationMatrix2D()`
- **Pillow/PIL**: Basic image manipulation
- **pdf2image**: PDF page → PIL Image conversion

#### Enterprise OCR Alternatives

| Engine | Accuracy | Notes |
|--------|----------|-------|
| Tesseract | 85-93% | Free, open-source; good for budget builds |
| Google Cloud Vision | 95-99% | Cloud API; excellent on complex layouts |
| Amazon Textract | 95-99% | AWS-native; strong table/form extraction |
| Azure AI Document Intelligence | 95-99% | Azure-native; prebuilt receipt/ID models |
| ABBYY FineReader | 97%+ | Commercial; industry standard for enterprise |

#### OCR Failure Modes
- Stylized/decorative fonts → garbled characters
- Low contrast backgrounds → missed text
- Handwriting → near-complete failure
- Watermarks/logos overlapping text → corrupted extraction
- Multi-column layouts → interleaved text without layout analysis
- `cl` → `d`, `rn` → `m` (common character confusion)

---

### 4.3 Parsing Challenges and Failure Modes

#### Common Parsing Failures

1. **Two-column layouts**: Parser reads left-right line-by-line instead of column-by-column, producing interleaved gibberish. Affects ~40% of "designer" resume templates.

2. **Tables for layout**: Resume content placed in HTML/DOCX tables. Parsers may extract cell content out of order.

3. **Text boxes (DOCX)**: Floating text boxes in Word are stored separately from the main document body in the XML. Many parsers skip them entirely.

4. **Headers/Footers**: Name/contact info in page headers — some parsers ignore header XML elements; this causes loss of critical contact data.

5. **PDF coordinate chaos**: PDF doesn't inherently encode reading order. Text objects have (x,y) coordinates; parser must infer reading order from positions. Complex layouts break this inference.

6. **Character encoding issues**: Non-Unicode PDFs, legacy encodings, or CID-keyed fonts produce unreadable output.

7. **Embedded fonts without ToUnicode maps**: PDF text looks correct visually but extracts as random characters.

8. **Image-only elements containing text**: Infographics, skill bars, timeline graphics — invisible to text extractors.

9. **White-text keyword stuffing**: Some candidates hide keywords in white text on white background. Some parsers extract this; creates noise.

10. **Non-standard section headers**: Creative headers like "Where I've Been" instead of "Work Experience" — rule-based section detection fails.

#### Failure Rate Estimates
- Simple, single-column text resumes: ~5% parsing error rate
- Standard formatted DOCX: ~10-15% error rate
- Creative/designed PDF templates: ~40-60% error rate
- Scanned image PDFs: ~15-40% error rate (varies with scan quality)
- Multi-column PDF layouts: ~50-85% significant data loss [NEEDS VERIFICATION — ranges vary widely by source]

---

### 4.4 File Format Technical Details

#### PDF Parsing

**Libraries (Python):**
- **pdfminer.six**: Low-level text extraction with position/font metadata. Best for layout analysis. Uses `LAParams` for layout algorithm configuration.
- **pdfplumber**: Built on pdfminer.six; user-friendly API. Excellent table extraction with `extract_table()`. Debug visualization with `.draw_rects()`.
- **PyMuPDF (fitz)**: Fast, C-based. Good text + image extraction. `page.get_text("blocks")` returns positioned text blocks.
- **camelot**: Specifically for PDF table extraction using lattice or stream detection.

**Libraries (Java):**
- **Apache PDFBox**: Robust, widely used. `PDFTextStripper` for text, `PDFTextStripperByArea` for region-based extraction.
- **iText**: Commercial; strong for PDF creation/manipulation.

**PDF Internal Structure:**
```
PDF File
├── Header (version)
├── Body (objects: pages, fonts, images, text streams)
│   ├── Page objects contain content streams
│   ├── Content streams contain text operators:
│   │   BT (begin text)
│   │   Tf (set font)
│   │   Td/Tm (set position)
│   │   Tj/TJ (show text string)
│   │   ET (end text)
│   └── No inherent "reading order" — just positioned glyphs
├── Cross-reference table
└── Trailer
```

#### DOCX Parsing

**Internal Structure (Open XML):**
```
.docx (ZIP archive)
├── [Content_Types].xml
├── _rels/.rels
├── word/
│   ├── document.xml      ← Main body text (paragraphs, runs, tables)
│   ├── styles.xml         ← Style definitions
│   ├── header1.xml        ← Header content (often contains name/contact!)
│   ├── footer1.xml        ← Footer content
│   ├── numbering.xml      ← List/bullet definitions
│   └── media/             ← Embedded images
└── docProps/
    └── core.xml           ← Document metadata
```

**Libraries:**
- **python-docx**: Access paragraphs via `doc.paragraphs`, tables via `doc.tables`. Headers: `doc.sections[0].header.paragraphs`.
- **Apache POI (Java)**: Full OOXML support including tracked changes.

**Key Implementation Note**: Must explicitly parse `header1.xml` and text boxes (`w:txbxContent` elements in `document.xml`) — these are commonly missed by naive parsers.

#### TXT/RTF
- Plain text: direct read, `chardet` for encoding detection
- RTF: strip control words, extract text content. Library: `striprtf`

### Format Support Matrix

| Format | Status | Notes |
|--------|--------|-------|
| `.docx` | ✅ Fully supported | Recommended primary format |
| `.pdf` (text-based) | ✅ Fully supported | Check for selectable text |
| `.pdf` (scanned/image) | ⚠️ Requires OCR | Accuracy depends on scan quality |
| `.txt` | ✅ Supported | Loses structural information |
| `.rtf` | ✅ Supported | Strip control words |
| `.html` | ⚠️ Partial | Strip tags, handle inline styles |
| `.doc` (legacy binary) | ⚠️ Limited | Use antiword/catdoc or convert to DOCX first |
| `.odt` (OpenDocument) | ⚠️ Limited | Common in Europe; use odfpy or convert |
| `.pages` (Apple) | ❌ Not supported | Reject with message to export as PDF/DOCX |
| Image files (PNG/JPG) | ❌ Not supported | Reject with message to submit document format |

---

### 4.5 Skill Taxonomy Databases and Ontologies

#### O*NET (US Department of Labor)

- **Structure**: 923 occupations (O*NET-SOC codes), each with associated knowledge, skills, abilities, tasks, work activities
- **Skills**: 35 core broad skills with importance/level ratings per occupation
- **Format**: Downloadable CSV, XML; REST API available
- **Update Frequency**: Periodic (multi-year cycles)
- **Strengths**: Standardized, well-documented, ideal for occupation code mapping and EEO/OFCCP compliance
- **Weaknesses**: Not granular enough for modern tech skills; slow to reflect emerging skills
- **API**: `https://services.onetcenter.org/ws/`
- **Coverage**: US-centric

#### ESCO (European Union)

- **Structure**: Three pillars — Occupations, Skills/Competences, Qualifications
- **Skills**: 13,000+ skills/competences linked to 3,000+ occupations
- **Format**: RDF/SKOS (semantic web standard), SPARQL endpoint, REST API, bulk downloads
- **Multilingual**: Full labels in all EU languages
- **Strengths**: Excellent for international/multilingual contexts; semantic web compatible
- **API**: `https://ec.europa.eu/esco/api`
- **Coverage**: Europe-focused, used by EURES

#### Lightcast (formerly EMSI)

- **Structure**: 33,000+ skills hierarchically grouped (Common Skills, Specialized Skills, Certifications, Software, Languages)
- **Data Source**: Crawls 40,000+ sources daily; updated monthly; human-expert validation
- **Features**:
  - Synonym/alias resolution with context-based disambiguation (e.g., "AWS" = "Amazon Web Services" vs "American Welding Society" based on surrounding context)
  - Standardized identifiers per skill
  - Skill co-occurrence data and associated job titles
  - Crosswalks to O*NET and ESCO
- **Format**: REST API, downloadable feeds
- **Strengths**: Most granular, most current; real-time detection of emerging skills
- **API**: `https://docs.lightcast.io/`
- **Coverage**: Global

#### Taxonomy Comparison

| Taxonomy | Skills Count | Update Freq | Multilingual | Format | Best For |
|----------|-------------|-------------|--------------|--------|----------|
| O*NET | ~35 core / 923 occupations | Years | English only | CSV/XML/API | Compliance, occupation mapping |
| ESCO | 13,000+ | Periodic | All EU languages | RDF/SKOS/API | International matching |
| Lightcast | 33,000+ | Monthly | English/Global | REST API | Real-time parsing, modern skills |

#### For Validator Software
- Use **Lightcast** as primary skills taxonomy for matching and validation (most comprehensive, most current)
- Use **O*NET** for occupation code mapping and compliance validation
- Use **ESCO** for European/multilingual scenarios
- Implement taxonomy crosswalks between all three for maximum coverage

---

### 4.6 Job Description Requirements: Structure and Matching

#### How JDs Are Structured Internally

```
Job Description (Parsed):
├── Title (normalized)
├── Department
├── Location(s)
├── Employment Type (full-time, contract, etc.)
├── Required Qualifications
│   ├── skills[] (with min_years for each)
│   ├── education_level (minimum)
│   ├── total_experience_years (minimum)
│   ├── certifications[]
│   └── other_requirements[] (clearance, license, etc.)
├── Preferred Qualifications
│   ├── skills[]
│   ├── education_level (preferred)
│   └── nice_to_have[]
├── Responsibilities[] (used for semantic matching)
└── Compensation Range
```

#### Matching Algorithm

```python
def match_candidate_to_job(candidate, job):
    score = 0.0
    max_score = 0.0

    # Required skills (highest weight)
    for skill in job.required_skills:
        max_score += 3.0
        if exact_match(skill, candidate.skills):
            score += 3.0
        elif fuzzy_match(skill, candidate.skills):
            score += 2.5
        elif semantic_match(skill, candidate.experience_text):
            score += 2.0

    # Preferred skills
    for skill in job.preferred_skills:
        max_score += 1.5
        if any_match(skill, candidate.skills):
            score += 1.5

    # Experience threshold
    max_score += 2.0
    if candidate.total_years >= job.min_experience:
        score += 2.0
    elif candidate.total_years >= job.min_experience * 0.8:
        score += 1.0  # partial credit

    # Education
    max_score += 1.5
    if candidate.degree_level >= job.min_education:
        score += 1.5

    if max_score == 0:
        return 0.0
    return (score / max_score) * 100
```

---

### 4.7 Contact Information Extraction Patterns

#### Regex Patterns

```python
# Email
EMAIL_PATTERN = r'[\w\.\-\+]+@[\w\.\-]+\.\w{2,}'

# Phone (US formats)
PHONE_US = r'(?:\+?1[\s\-\.]?)?\(?\d{3}\)?[\s\-\.]?\d{3}[\s\-\.]?\d{4}'

# Phone (International, broad)
PHONE_INTL = r'\+?\d{1,3}[\s\-\.]?\(?\d{1,4}\)?[\s\-\.]?\d{2,4}[\s\-\.]?\d{2,4}(?:[\s\-\.]?\d{2,4})?'

# LinkedIn
LINKEDIN = r'(?:https?://)?(?:www\.)?linkedin\.com/in/[\w\-]+'

# GitHub
GITHUB = r'(?:https?://)?(?:www\.)?github\.com/[\w\-]+'

# URL (general)
URL = r'https?://[\w\.\-/\?\=\&\#]+'

# Address (US - loose pattern, typically NER is better)
# Regex is unreliable for addresses; prefer NER models

# Name extraction: Typically first non-email, non-phone line at top of document
# Or use NER with PERSON entity type
```

#### NER-Based Extraction

```python
import spacy
nlp = spacy.load("en_core_web_trf")  # transformer-based for accuracy

doc = nlp(resume_text[:500])  # typically contact info is in first 500 chars
for ent in doc.ents:
    if ent.label_ == "PERSON":
        candidate_name = ent.text
    elif ent.label_ == "GPE":
        candidate_location = ent.text
    elif ent.label_ == "ORG":
        # might be current employer or university
        pass
```

#### Hybrid Approach (Best Practice)
1. Run regex patterns first for structured data (email, phone, URLs)
2. Run NER on first 500 characters for name and location
3. Cross-validate: if NER finds a name that also matches email prefix, boost confidence
4. Fallback: First line of document is assumed to be the name

---

### 4.8 Section Detection Algorithms

#### Rule-Based Approach

```python
SECTION_HEADERS = {
    "experience": ["experience", "work experience", "employment history",
                   "professional experience", "work history", "career history"],
    "education": ["education", "academic background", "qualifications",
                  "academic qualifications", "educational background"],
    "skills": ["skills", "technical skills", "core competencies",
               "competencies", "areas of expertise", "proficiencies"],
    "summary": ["summary", "professional summary", "objective",
                "career objective", "profile", "about me", "about"],
    "certifications": ["certifications", "certificates", "licenses",
                       "professional certifications", "credentials"],
    "projects": ["projects", "personal projects", "key projects",
                 "notable projects"],
    "languages": ["languages", "language skills"],
    "publications": ["publications", "papers", "research"],
    "references": ["references"],
    "contact": ["contact", "contact information", "personal information"]
}

# Detection regex
SECTION_PATTERN = r'(?im)^\s*(?P<header>[A-Z][A-Za-z\s/&]+):?\s*$'
```

> **Note**: This pattern excludes digits and special characters. Headers like "SKILLS & TOOLS 2024" or "EXPERIENCE (10+ YEARS)" may not match. Widen the character class or rely on the ML fallback (section 4.8) for non-standard headers.

#### Section Detection Algorithm

```
1. Split text into lines
2. For each line:
   a. Check if line matches SECTION_PATTERN (all-caps or title-case, short, possibly followed by colon or separator)
   b. Check if normalized lowercase matches any key in SECTION_HEADERS
   c. Check for separator patterns: "====", "----", "____" on adjacent line
   d. Check for formatting cues: bold, larger font (from PDF metadata), underline
3. If match found: mark as section boundary
4. Assign all text between boundaries to that section
5. Fallback: if no sections detected, use ML classifier
```

#### ML-Based Section Classification
- Fine-tuned BERT model on labeled resume sections
- Input: line of text + surrounding context (2 lines before/after)
- Output: section label (EXPERIENCE, EDUCATION, SKILLS, OTHER)
- Advantage: handles non-standard headers like "Where I've Been" → EXPERIENCE
- Model: Can be trained on datasets like the Resume Entities dataset on HuggingFace

---

### 4.9 Date Parsing and Experience Duration Calculation

#### Date Formats Encountered in Resumes

```
"January 2020"        "Jan 2020"           "01/2020"
"2020-01"             "2020"               "1/2020"
"Jan. 2020"           "January, 2020"      "2020 January"
"March 2018 - Present"
"Mar 2018 – Jul 2022"
"2018-03 to 2022-07"
"Since 2016"
"03/2018 - 07/2022"
```

#### Date Parsing Implementation

```python
from dateutil.parser import parse as dateparse
from dateutil.relativedelta import relativedelta
from datetime import datetime
import re

PRESENT_TERMS = {"present", "current", "now", "ongoing", "today", "till date"}

def parse_resume_date(date_str: str) -> datetime:
    """Parse a resume date string, handling 'Present' and partial dates."""
    normalized = date_str.strip().lower()
    if normalized in PRESENT_TERMS:
        return datetime.now()
    try:
        return dateparse(date_str, fuzzy=True)
    except ValueError:
        # Try year-only
        year_match = re.search(r'\b(19|20)\d{2}\b', date_str)
        if year_match:
            return datetime(int(year_match.group()), 1, 1)
        raise

def calculate_duration(start_str: str, end_str: str) -> dict:
    """Calculate experience duration between two date strings."""
    start = parse_resume_date(start_str)
    end = parse_resume_date(end_str)
    delta = relativedelta(end, start)
    total_months = delta.years * 12 + delta.months
    return {
        "years": delta.years,
        "months": delta.months,
        "total_months": total_months
    }

def total_experience(date_ranges: list) -> dict:
    """Sum experience across multiple roles, handling overlaps."""
    # Convert to month-level intervals for overlap detection
    intervals = []
    for start_str, end_str in date_ranges:
        start = parse_resume_date(start_str)
        end = parse_resume_date(end_str)
        intervals.append((start, end))

    if not intervals:
        return {"years": 0, "months": 0, "total_months": 0}

    # Merge overlapping intervals
    intervals.sort(key=lambda x: x[0])
    merged = [intervals[0]]
    for current_start, current_end in intervals[1:]:
        last_start, last_end = merged[-1]
        if current_start <= last_end:
            merged[-1] = (last_start, max(last_end, current_end))
        else:
            merged.append((current_start, current_end))

    # Sum merged durations
    total_months = 0
    for start, end in merged:
        delta = relativedelta(end, start)
        total_months += delta.years * 12 + delta.months

    years, months = divmod(total_months, 12)
    return {"years": years, "months": months, "total_months": total_months}
```

#### Date Range Extraction Regex

```python
DATE_RANGE_PATTERN = r'''
    (?P<start>
        (?:(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+)?
        (?:19|20)\d{2}
    )
    \s*(?:[-–—]|to)\s*
    (?P<end>
        (?:(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+)?
        (?:(?:19|20)\d{2}|[Pp]resent|[Cc]urrent|[Nn]ow)
    )
'''
```

---

### 4.10 Education Credential Parsing and Degree Equivalency

#### Degree Level Hierarchy

```python
DEGREE_LEVELS = {
    # Level 1: High School
    "high school diploma": 1, "ged": 1, "secondary education": 1,
    "hsd": 1,

    # Level 2: Associate
    "associate": 2, "aa": 2, "as": 2, "aas": 2,
    "associate's": 2, "associates": 2,

    # Level 3: Bachelor's
    "bachelor": 3, "ba": 3, "bs": 3, "bsc": 3, "beng": 3,
    "bachelor's": 3, "bachelors": 3, "bba": 3, "bfa": 3,
    "b.a.": 3, "b.s.": 3, "b.sc.": 3, "b.eng.": 3,
    "undergraduate": 3,

    # Level 4: Master's
    "master": 4, "ma": 4, "ms": 4, "msc": 4, "mba": 4,
    "meng": 4, "master's": 4, "masters": 4, "mfa": 4,
    "m.a.": 4, "m.s.": 4, "m.sc.": 4, "m.eng.": 4,
    "graduate": 4, "postgraduate": 4,

    # Level 5: Doctorate
    "phd": 5, "ph.d.": 5, "doctorate": 5, "doctoral": 5,
    "doctor": 5, "edd": 5, "ed.d.": 5, "dba": 5,
    "md": 5, "m.d.": 5, "jd": 5, "j.d.": 5,
}
```

#### Education Extraction Pattern

```python
DEGREE_PATTERN = r'''
    (?i)
    (?P<degree>
        (?:Ph\.?D|Ed\.?D|M\.?D|J\.?D|D\.?B\.?A|
        M\.?B\.?A|M\.?S\.?c?|M\.?A\.?|M\.?Eng|
        B\.?S\.?c?|B\.?A\.?|B\.?Eng|B\.?B\.?A|B\.?F\.?A|
        A\.?A\.?S?|
        [Bb]achelor'?s?|[Mm]aster'?s?|[Dd]octora?t?e?|
        [Aa]ssociate'?s?|[Pp]h\.?\s?[Dd])
    )
    (?:\s+(?:of|in)\s+)?
    (?P<field>[A-Za-z\s,]+?)?
    (?:\s*(?:from|at|-|,|–)\s*)?
    (?P<institution>[A-Z][A-Za-z\s']+(?:University|College|Institute|School))?
'''
```

> **Implementation note**: The lazy quantifier in `(?P<field>...)` may under-capture the field of study. For production use, prefer a two-pass approach: first match the degree token, then parse the following text with field-specific rules. The NER/rule-based hybrid approach described in section 4.7 is more robust for this task.

#### International Degree Equivalencies [NEEDS VERIFICATION — mappings vary by country]

| Country | Equivalent to US Bachelor's | Equivalent to US Master's |
|---------|---------------------------|--------------------------|
| UK | Bachelor's (Honours) | Master's (MA, MSc) |
| Germany | Bachelor | Master / Diplom |
| France | Licence | Master / Maîtrise |
| India | B.Tech / B.E. / B.A. / B.Sc. | M.Tech / M.E. / M.A. / M.Sc. |
| China | 学士 (Xueshi) | 硕士 (Shuoshi) |

---

### 4.11 ATS Database Schema Patterns

#### Core Entity-Relationship Model

```
┌─────────────┐     ┌──────────────┐     ┌─────────────┐
│  Candidates │     │ Applications │     │    Jobs      │
├─────────────┤     ├──────────────┤     ├─────────────┤
│ id (PK)     │◄────│ candidate_id │     │ id (PK)     │
│ first_name  │     │ job_id       │────►│ title       │
│ last_name   │     │ status       │     │ department  │
│ email       │     │ stage        │     │ location    │
│ phone       │     │ source       │     │ description │
│ location    │     │ score        │     │ requirements│
│ resume_url  │     │ created_at   │     │ status      │
│ linkedin    │     │ updated_at   │     │ created_at  │
│ created_at  │     │ rejection_   │     │ hiring_mgr  │
└─────────────┘     │   reason     │     └─────────────┘
       │            └──────────────┘            │
       │                   │                    │
       ▼                   ▼                    ▼
┌─────────────┐     ┌──────────────┐     ┌─────────────┐
│ Attachments │     │  Interviews  │     │ Job_Skills  │
├─────────────┤     ├──────────────┤     ├─────────────┤
│ id          │     │ id           │     │ job_id      │
│ candidate_id│     │ application_id│    │ skill_id    │
│ file_url    │     │ interviewer  │     │ required    │
│ file_type   │     │ scheduled_at │     │ min_years   │
│ parsed_data │     │ feedback     │     │ weight      │
└─────────────┘     │ score        │     └─────────────┘
                    └──────────────┘
       ┌─────────────┐     ┌──────────────┐
       │Cand_Skills  │     │  EEO_Data    │
       ├─────────────┤     ├──────────────┤
       │ candidate_id│     │ candidate_id │
       │ skill_id    │     │ gender       │
       │ years_exp   │     │ ethnicity    │
       │ source_sect │     │ veteran_stat │
       └─────────────┘     │ disability   │
                           │ (ENCRYPTED)  │
       ┌─────────────┐     └──────────────┘
       │ Cand_Educ   │
       ├─────────────┤
       │ candidate_id│
       │ degree_level│
       │ field       │
       │ institution │
       │ grad_date   │
       └─────────────┘
```

#### Key Schema Patterns by ATS Vendor

| Concept | Greenhouse | Lever | Workday |
|---------|-----------|-------|---------|
| Person | `candidate` | `contact` | `candidate` |
| Job Application | `application` | `opportunity` | `job_application` |
| Job | `job` | `posting` | `job_requisition` |
| Relationship | 1 candidate : N applications | 1 contact : N opportunities | 1 candidate : N applications |
| Stage Tracking | `application.current_stage` | `opportunity.stage` | `application.status` |

#### Key Design Principle
- **1:N relationship between candidate and applications** — a single person can apply to multiple jobs
- EEO/demographic data is stored separately and access-controlled (never visible to hiring managers)
- Parsed resume data is stored as both structured fields AND raw text (for full-text search)

---

### 4.12 API Structures of Major ATSs

#### Greenhouse (Harvest API)

```
Base URL: https://harvest.greenhouse.io/v1/

Endpoints:
  GET    /candidates                 # List/search candidates
  POST   /candidates                 # Create candidate
  GET    /candidates/{id}            # Get candidate detail
  PATCH  /candidates/{id}            # Update candidate
  GET    /applications               # List applications
  POST   /applications               # Create application
  PATCH  /applications/{id}          # Update application (stage change)
  GET    /jobs                       # List jobs
  GET    /jobs/{id}                  # Get job detail
  POST   /candidates/{id}/attachments # Upload resume

Auth: Basic auth (API key as username)
Format: JSON
Webhooks: candidate_hired, application_updated, etc.
Rate Limit: 50-75 requests/30 seconds (check X-RateLimit-Limit header)
```

#### Lever

```
Base URL: https://api.lever.co/v1/

Endpoints:
  GET    /opportunities              # List opportunities (applications)
  POST   /opportunities              # Create opportunity
  GET    /opportunities/{id}         # Get opportunity detail
  GET    /candidates                 # List candidates (contacts)
  GET    /postings                   # List job postings

Auth: OAuth 2.0 or API key (Basic)
Format: JSON
Webhooks: Supported
```

#### Unified ATS APIs

Modern integration platforms abstract vendor differences:
- **Apideck**: `/ats/applicants`, `/ats/jobs`, `/ats/applications`
- **Knit**: `/candidates`, `/jobs`, `/applications`
- **Merge.dev**: Unified ATS API covering 40+ ATS platforms

Common normalized response:
```json
{
  "candidate": {
    "id": "abc123",
    "first_name": "Jane",
    "last_name": "Doe",
    "email": "jane@example.com",
    "applications": [
      {
        "id": "app456",
        "job_id": "job789",
        "status": "interview",
        "stage": "Technical Screen",
        "applied_at": "2025-01-15T10:00:00Z"
      }
    ]
  }
}
```

---

### 4.13 Compliance and Bias Considerations

#### Regulatory Framework

1. **EEOC (Equal Employment Opportunity Commission)**
   - Title VII of Civil Rights Act: Prohibits discrimination based on race, color, religion, sex, national origin
   - Applies to any employer using automated screening tools
   - **Uniform Guidelines on Employee Selection Procedures (UGESP)**: 29 CFR Part 1607

2. **OFCCP (Office of Federal Contract Compliance Programs)**
   - Federal contractors ($50K+ contracts, 50+ employees) must maintain Affirmative Action Programs
   - Requires detailed applicant flow logs and annual adverse impact analysis

3. **NYC Local Law 144 (AEDT Law)**
   - Automated Employment Decision Tools must undergo annual bias audit
   - Results must be publicly posted
   - Intersectional analysis required (race × gender)

4. **EU AI Act**
   - AI-based hiring tools classified as "high-risk"
   - Requires conformity assessments, transparency, human oversight

#### Four-Fifths (80%) Rule — Adverse Impact Analysis

```python
def adverse_impact_analysis(selection_rates: dict) -> dict:
    """
    selection_rates: {"group_name": (selected, total)}
    Returns: impact ratios and flagged groups
    """
    rates = {}
    for group, (selected, total) in selection_rates.items():
        rates[group] = selected / total if total > 0 else 0

    max_rate = max(rates.values())
    results = {}
    for group, rate in rates.items():
        ratio = rate / max_rate if max_rate > 0 else 0
        results[group] = {
            "selection_rate": rate,
            "impact_ratio": ratio,
            "adverse_impact": ratio < 0.80  # Four-fifths rule
        }
    return results

# Example usage:
selection_rates = {
    "Group_A": (80, 200),   # 40% selection rate
    "Group_B": (60, 200),   # 30% selection rate
    "Group_C": (50, 200),   # 25% selection rate
}
# Group_C impact ratio = 0.25/0.40 = 0.625 < 0.80 → ADVERSE IMPACT FLAGGED
```

#### Bias Mitigation in ATS Design

1. **Blind Screening**: Remove name, gender, age, photo, ethnicity from candidate view (RChilli supports 57+ field redaction)
2. **Structured Evaluation**: Score all candidates against same criteria with same weights
3. **Regular Audits**: Run adverse impact analysis at every pipeline stage (screen, interview, offer)
4. **Validated Assessments**: Any screening criteria must be job-related and validated per UGESP
5. **Transparency**: Log all automated decisions with reasoning for auditability
6. **Human Override**: Always allow recruiter to override automated decisions

#### Compliance Data Requirements for ATS

- Store EEO data in encrypted, access-controlled separate table
- EEO data collection must be voluntary with clear opt-out
- Maintain complete applicant flow log: timestamp, stage, disposition, decision-maker
- Retain records for minimum 2 years (EEOC) or 3 years (OFCCP)
- Export-ready for regulatory audit at any time

---

### Appendix: Technology Stack Summary for Validator Software

#### Recommended Libraries (Python)

| Purpose | Library | Notes |
|---------|---------|-------|
| PDF text extraction | `pdfplumber`, `pdfminer.six`, `PyMuPDF` | pdfplumber best for tables |
| DOCX parsing | `python-docx` | Must explicitly handle headers/text boxes |
| OCR | `pytesseract` + `opencv-python` + `Pillow` | Preprocess for 300+ DPI |
| NLP/NER | `spacy` (en_core_web_trf), `transformers` | For entity extraction |
| Date parsing | `python-dateutil` | `fuzzy=True` for embedded dates |
| Encoding detection | `chardet` or `charset-normalizer` | For unknown file encodings |
| Fuzzy matching | `rapidfuzz` or `fuzzywuzzy` | Levenshtein-based string matching |
| Embeddings | `sentence-transformers` | For semantic matching |
| Skills taxonomy | Lightcast API, O*NET downloads | For skill normalization |
| JSON Schema | `jsonschema` | For validating JSON Resume format |

#### Key Algorithms to Implement

1. **Text extraction pipeline** (format detection → extraction → encoding normalization)
2. **Section detector** (rule-based + ML fallback)
3. **Contact info extractor** (regex + NER hybrid)
4. **Skill extractor** (NER + taxonomy lookup + synonym expansion)
5. **Date range parser** (regex + dateutil + overlap merging)
6. **Experience calculator** (interval merging, duration summing)
7. **Education parser** (degree pattern matching + level hierarchy)
8. **Keyword matcher** (exact + fuzzy + semantic)
9. **Scoring engine** (weighted composite with configurable weights)
10. **Format quality analyzer** (detect parsing failures, empty sections, garbled text)

---

## 5. Key Components of CVs That Rank Highly

### 5.1 File Format and Structure

- **DOCX** is the safest default (exposes text/structure directly); text-based PDF acceptable; TXT fallback only
- **Single-column** is safest; multi-column causes reading order failures
- **Safe fonts**: Arial, Calibri, Times New Roman, Helvetica, Georgia, Verdana
- **Headers/footers** are often skipped by parsers — critical content must be in body
- **Tables, text boxes, graphics, icons, logos, skill bars** are high-risk elements
- **File size**: info >1MB, warning >2MB, critical >5MB

### 5.2 Content Sections and Weight (Validator Heuristic Priority)

1. Parseability / contact extraction
2. Work experience
3. Hard skills
4. Required certifications / licenses
5. Education
6. Summary
7. Soft skills / extras

### 5.3 Contact Information

- **Required**: full name, email, phone, location
- **Useful**: LinkedIn, GitHub
- Name should appear near top 20 lines
- Contact must be in body, not header/footer
- **Missing email/phone/name = critical**

### 5.4 Work Experience

- **Reverse chronological** is safest format
- Functional resumes are risky (dates/titles hard to associate)
- Each entry needs: employer, title, start date, end date/Present, description
- **Missing dates/title/employer = critical**

### 5.5 Education

- Standard degree forms (Bachelor of Science / B.S. / BS)
- **Missing degree/institution = warning**

### 5.6 Skills

- Hard skills map to taxonomies; soft skills are harder to validate
- Detect overlap with JD terms
- **Missing required JD hard skills = critical/warning**

### 5.7 Certifications

- Standard heading, known cert names, match JD requirements
- **Missing required cert = critical**

### 5.8 Section Headings

- **Safe**: Summary, Work Experience, Education, Skills, Certifications
- **Risky**: My Journey, Toolbox, Superpowers
- Map to known synonym set for normalization

### 5.9 Keyword Optimization

- **Extract and rank from JD**: titles, required skills, certs, degrees, years-of-experience, domain terms, methodologies, regulatory terms
- Exact matches for required hard skills/certs/titles; semantic variants secondary
- Include both full term + acronym (e.g., "Search Engine Optimization (SEO)")
- No universal ideal density; detect stuffing (invisible text, white text, zero-size fonts, excessive repetition)
- Score phrase matches above unigram matches
- Support industry-specific taxonomies
- Action verbs = quality signal, not ATS ranking factor

### 5.10 Formatting Rules

- Standard bullets (`-`, `*`, `•`) only
- Safe date formats: MM/YYYY, Month YYYY, Mon YYYY
- Abbreviations: full term + acronym on first use
- Avoid emoji, private-use icons, decorative separators
- Consistent formatting across all entries

### 5.11 Common Pitfalls

| Pitfall | Severity |
|---------|----------|
| Invisible/white text | Critical |
| Image-only content (key info) | Critical |
| Complex formatting (columns, tables, text boxes) | Warning → Critical |
| Non-standard headings | Warning |
| Missing/malformed contact info | Critical |
| Employment gaps | Warning only |

---

### 5.12 Scoring Criteria for Validator Software

#### Binary Checks (Pass/Fail with Severity Levels)

| Check | Pass Condition | Fail Severity |
|-------|---------------|---------------|
| File format | DOCX or text-based PDF | Warning (TXT) / Critical (image-only PDF) |
| Text extractable | >50 chars extracted | Critical |
| Name detected | Name found in top 20 lines | Critical |
| Email detected | Valid email regex match | Critical |
| Phone detected | Valid phone regex match | Warning |
| Location detected | City/state/country found | Info |
| Work experience section | Section detected with ≥1 entry | Critical |
| Education section | Section detected with ≥1 entry | Warning |
| Skills section | Section detected OR skills in experience | Warning |
| Dates present | ≥1 date range in experience | Critical |
| No hidden text | No white/invisible text detected | Critical |
| No image-only content | Key sections have extractable text | Critical |
| Single column layout | No multi-column detected | Warning |
| Standard headings | All headings map to known synonyms | Info |
| File size | <5MB | Warning (2-5MB) / Critical (>5MB) |

#### Suggested 0-100 Scored Model

**A. Parseability (0-40 points):**
- File format: 15
- Text extraction: 10
- Layout simplicity: 10
- Header/footer safety: 5

**B. Section Completeness (0-25 points):**
- Contact: 8
- Experience: 10
- Education: 4
- Skills/certs: 3

**C. Keyword Alignment (0-25 points):**
- Required exact-match: 15
- Synonyms: 5
- Coverage across sections: 5

**D. Consistency/Normalization (0-10 points):**
- Dates: 4
- Headings: 3
- Entry schema: 3

**E. Risk Penalties (0 to -15 points):**
- Hidden text: -15
- Image-only: -15
- Header/footer info: -10
- Columns/tables: -8
- Creative headings: -4
- Excessive repetition: -4

> **Note**: Penalties are applied independently but **capped at -15 total**. The final score has a floor of 0.

#### Score Interpretation

| Score | Interpretation |
|-------|---------------|
| 90-100 | Strong — high confidence of successful ATS parsing |
| 75-89 | Usable — likely passes most ATS systems |
| 60-74 | Moderate risk — may lose data in some systems |
| <60 | Likely issues — significant parsing failures expected |

#### Operating Modes

The validator must support two scoring modes:

**Mode 1: JD-Provided (Full Score)**
- All 100 points + penalties apply as described above
- Keyword Alignment section (25 points) scored against provided job description

**Mode 2: Standalone (No JD)**
- Keyword Alignment section is excluded
- Remaining categories rescaled: Parseability 53%, Section Completeness 33%, Consistency 14%
- Or equivalently: Parseability 40, Section Completeness 25, Consistency 10 → total 75, rescaled to 100
- Risk penalties still apply with same cap (-15) and floor (0)
- Cover letter keyword overlap check is skipped

---

### 5.13 Prioritized Validator Checklist

#### Tier 1 — Highest Priority (Critical Impact)

- [ ] File opens and text is extractable (not image-only/corrupted)
- [ ] Name, email, phone detected correctly
- [ ] Work experience section found with employer, title, dates
- [ ] No hidden/invisible text detected
- [ ] No image-only sections containing critical info
- [ ] Required JD skills appear in resume (if JD provided)
- [ ] Required certifications present (if JD specifies)

#### Tier 2 — Medium Priority (Important for Ranking)

- [ ] Single-column layout detected
- [ ] Standard section headings used
- [ ] Dates are parseable and in consistent format
- [ ] Education section present with degree and institution
- [ ] Skills section present with hard skills
- [ ] No content in headers/footers
- [ ] File size under 2MB
- [ ] Both full terms and acronyms included for key skills

#### Tier 3 — Low Priority (Quality Signals)

- [ ] Safe font used throughout
- [ ] Standard bullet characters only
- [ ] No tables or text boxes for layout
- [ ] No emoji or decorative characters
- [ ] Consistent date formatting across all entries
- [ ] LinkedIn URL present
- [ ] Summary/objective section present
- [ ] Action verbs used in experience descriptions

---

### 5.14 Implementation Notes

#### Useful Extraction Outputs
- Plain text
- Reading-order text
- Section map
- Structured entities

#### Recommended Detectors

1. **Scanned PDF detector** — check if PDF contains text streams vs. images only
2. **Multi-column detector** — analyze text block x-coordinates for column patterns
3. **Header/footer detector** — identify repeated content across pages
4. **Table/text-box detector** — check for table structures and floating text boxes
5. **Hidden text detector** — compare rendered vs. extracted text; check for white-on-white, zero-size fonts
6. **Section heading classifier** — rule-based + ML for non-standard headings
7. **Date normalizer** — parse all date variants to ISO format
8. **JD keyword matcher** — extract JD terms and match against resume
9. **Acronym expansion** — map acronyms to full forms and vice versa

---

### 5.15 Cover Letter Handling

The original scope includes cover letters alongside CVs. ATS systems handle cover letters differently from resumes.

#### How ATSs Handle Cover Letters
- Cover letters are typically stored as a **secondary attachment** alongside the resume
- Most ATSs do **not** parse cover letters into structured fields the way they parse resumes
- Some systems perform **keyword extraction** on cover letter text and index it for search
- Cover letters are rarely used for automated scoring/ranking — they primarily serve recruiter review
- A few modern ATS platforms (Greenhouse, Lever) treat the cover letter as searchable text but do not weight it in candidate scoring

#### Cover Letter Structure for ATS Compatibility
- **File format**: Same rules as resume — DOCX preferred, text-based PDF acceptable
- **Structure**: Greeting → Opening paragraph → Body (1-2 paragraphs) → Closing → Signature
- **Length**: 250-400 words is typical; ATSs do not penalize length but recruiters prefer concise
- **Formatting**: Single column, no tables/graphics, standard fonts, no headers/footers for critical content

#### Validator Checks for Cover Letters
| Check | Severity | Notes |
|-------|----------|-------|
| Text extractable from file | Critical | Same as resume |
| Contains addressee/greeting | Info | Not always required |
| Contains candidate name | Warning | Should match resume |
| Word count within range (100-600) | Info | Too short may indicate placeholder |
| Keyword overlap with JD | Info | Should contain some JD-relevant terms |
| No hidden/invisible text | Critical | Same stuffing rules as resume |
| File format supported | Critical | DOCX or text-based PDF |
| Contact info present | Warning | Should match resume contact info |

#### Cover Letter Scoring (optional, 0-30 scale)
- **Parseability** (0-10): file format, text extraction, encoding
- **Content relevance** (0-10): keyword overlap with JD, role/company mention
- **Structure** (0-5): greeting, body, closing detected
- **Consistency** (0-5): name/contact matches resume, no conflicting information

> **Note for validator design**: Cover letter validation should be an optional module. Many applications do not include cover letters. The validator should not penalize a submission for lacking one unless the JD explicitly requires it.

---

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
- **Limitations:** Small community and derivative scope; still inherits ESCO's complexity.
- **Format / size / updates:** Repo itself is ~44 MB and oriented around processed datasets / utilities.

#### [skills-ml / Open Skills Project](https://github.com/workforce-data-initiative/skills-ml)
- **Description:** Open-source library for skill extraction, job title normalization, and skills taxonomy processing from the Open Skills Project ecosystem.
- **Language/Platform:** Python / Jupyter / library tooling
- **License:** License is marked as "Other / NOASSERTION" in GitHub metadata; verify before shipping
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
- **Limitations:** README still labels it "alpha"; slower code activity than the strongest options.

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

### 6.7 Recommended Stack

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

---

*End of document.*
