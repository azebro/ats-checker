# ATS Technical Research: How Applicant Tracking Systems Work

> **Purpose**: Technical research notes for building ATS validator software.
> **Date**: 2025-07-18
> **Status**: Research complete

---

# TOPIC 1: How ATSs Work — General Mechanics

## 1.1 End-to-End Flow

The ATS pipeline from job posting to shortlisting follows these stages:

```
Job Posting → Application Submission → Document Ingestion → Parsing →
Data Normalization → Screening (Knock-outs) → Keyword Matching →
Scoring & Ranking → Shortlisting → Recruiter Review
```

### Stage Details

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

## 1.2 Resume/CV Parsing: Document Ingestion & Text Extraction

### File Format Handling

| Format | Extraction Method | Challenges |
|--------|-------------------|------------|
| **DOCX** | Parse underlying XML (Open XML format). Libraries: `python-docx`, Apache POI | Text in headers/footers/text boxes may be missed; embedded objects ignored |
| **PDF (text-based)** | Extract text streams from PDF objects. Libraries: `pdfminer.six`, `pdfplumber`, Apache PDFBox, Poppler | Multi-column layouts cause incorrect reading order; tables decompose into scattered text |
| **PDF (scanned/image)** | OCR required. Tools: Tesseract, Google Vision, Amazon Textract, Azure AI | 80-93% accuracy on clean scans; drops significantly on degraded documents |
| **TXT/RTF** | Direct text read; minimal parsing needed | Loss of structural information (no bold/headers) |
| **HTML** | DOM parsing, strip tags, preserve structure | Inconsistent HTML, inline styles |

### Text Extraction Pipeline

```
1. File → Detect format (magic bytes / extension)
2. Route to format-specific extractor
3. Extract raw text preserving logical order
4. Strip non-text elements (images, graphics, logos)
5. Detect encoding (UTF-8, Latin-1, etc.)
6. Output: plain text with preserved line breaks
```

### Critical Challenges

- **Multi-column layouts**: PDF text streams may interleave columns, producing "Column1-Line1 Column2-Line1 Column1-Line2..." instead of reading each column sequentially
- **Tables**: Table content becomes unstructured text fragments; cell boundaries are lost
- **Headers/Footers**: Page-repeated content (name, page numbers) gets mixed into body text
- **Text boxes**: Floating text boxes in DOCX/PDF are often extracted out of order or missed entirely
- **Graphics/Icons**: Icons used for contact info (phone icon, email icon) are invisible to text extractors — adjacent text may lose context
- **Fonts**: Custom/embedded fonts in PDFs may lack proper character mappings, producing garbled output (tofu characters)
- **Ligatures**: `fi`, `fl` ligatures can extract as single unrecognized characters

---

## 1.3 Parsing Engines and Technologies

### Commercial Resume Parsers

#### Sovren (now Textkernel)
- **Deployment**: Cloud-hosted (AWS), REST and SOAP APIs
- **Formats**: 60+ resume formats; output in JSON or XML
- **Performance**: Average parse time <3 seconds
- **Languages**: 29 languages with automatic locale detection
- **NLP**: Advanced NER for entity extraction; internal skills taxonomy for normalization
- **Key Feature**: Transaction-level configuration for custom field mapping

#### Textkernel
- **Deployment**: Cloud API (REST/SOAP), official .NET SDK on GitHub
- **NLP**: Combines semantic parsing + ML for skill identification and normalization
- **Taxonomy**: Maps to ESCO/O*NET external classification systems
- **Languages**: 29 languages
- **Key Feature**: Deep industry-specific skills tagging with continually updated ontology

#### DaXtra
- **Deployment**: Cloud-native or on-premises; REST/SOAP APIs
- **Fields**: 150+ data fields per document
- **Languages**: 40+ languages (industry leader)
- **Taxonomy**: Highly customizable native skills taxonomy with client-specific configurations
- **Key Feature**: Sector-specific skill tagging; strong Bullhorn integration

#### Affinda
- **Fields**: 100+ structured fields
- **NLP**: AI/ML with advanced NLP; image recognition for scanned docs
- **Key Feature**: Batch parsing support; highly accurate structured output
- **Trial**: Developer-friendly, 14-day free trial

#### RChilli
- **Fields**: 140+ extracted fields
- **Languages**: 40+ languages
- **Key Feature**: Bias reduction with redaction of 57+ fields for anonymous screening
- **Onboarding**: API integration in as fast as 15 minutes; credits-based billing

#### HireAbility (ALEX Parser)
- **Fields**: 200+ fields per resume (most extensive)
- **Key Feature**: Excels at parsing complex/non-standard and international resume formats
- **NLP**: Deep ML and NLP with strong multi-platform sourcing

### Parser Comparison Summary

| Parser | Fields | Languages | Taxonomy | Unique Strength |
|--------|--------|-----------|----------|-----------------|
| Sovren/Textkernel | 60+ formats | 29 | Standard/custom + ESCO/O*NET | Semantic parsing, enterprise SDK |
| DaXtra | 150+ | 40+ | Highly customizable | Language coverage, Bullhorn integration |
| Affinda | 100+ | Many | AI-driven | Developer-friendly, batch parsing |
| RChilli | 140+ | 40+ | Built-in enrichment | Bias reduction, fast onboarding |
| HireAbility | 200+ | Wide | AI-powered | Complex/non-standard formats |

---

## 1.4 Data Normalization: Parsed Data → Structured Fields

### Standard Field Mapping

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

### Normalization Techniques

- **Job Titles**: "Sr. Software Dev" → "Senior Software Developer"; uses title ontologies and synonym dictionaries
- **Skills**: "JS" → "JavaScript", "React.js" → "React"; uses skill taxonomy mappings (O*NET, ESCO, Lightcast)
- **Dates**: "Mar '20" → "2020-03", "Present" → current date
- **Education**: "BS" / "B.S." / "Bachelor of Science" → standardized degree level code
- **Phone**: Strip formatting, normalize to E.164 format where possible
- **Location**: Geocode to city/state/country; normalize abbreviations ("NY" → "New York")

---

## 1.5 Keyword Matching

### Exact Match
- Direct string comparison between JD keywords and resume text
- Implementation: Simple `string.contains()` or TF (term frequency) counting
- Optionally uses stemming (Porter/Snowball stemmer) or lemmatization to match word variants ("managing" → "manage")
- **Weakness**: Misses synonyms; rewards keyword stuffing

### Fuzzy Match
- Handles typos, abbreviations, minor variations
- **Algorithms**:
  - Levenshtein distance (edit distance): "JavaScipt" matches "JavaScript" with distance=1
  - Jaro-Winkler similarity: good for short strings like names/acronyms
  - N-gram similarity: compare character-level n-grams between terms
- **Implementation**: Synonym lists ("JS" ↔ "JavaScript"), abbreviation expansion dictionaries

### Synonym Expansion
- Skills taxonomy provides synonym relationships
- Example mappings: `{"React": ["React.js", "ReactJS"]}`, `{"AWS": ["Amazon Web Services"]}`
- Built from curated dictionaries or taxonomy APIs (Lightcast, O*NET)

### Semantic Matching (Modern Systems)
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

## 1.6 Boolean Search Capabilities

Recruiters use Boolean search to manually query the ATS candidate database:

### Operators

| Operator | Function | Example |
|----------|----------|---------|
| `AND` | Require all terms | `Java AND Spring` |
| `OR` | Match any term | `developer OR programmer` |
| `NOT` | Exclude term | `Python NOT Java` |
| `" "` | Exact phrase | `"project manager"` |
| `( )` | Group logic | `(JavaScript OR Python) AND (React OR Angular)` |
| `*` | Wildcard | `develop*` matches developer, development |
| `NEAR/n` | Proximity (limited support) | `"engineer NEAR/3 Python"` |

### Technical Implementation
- ATS parses Boolean query string into an AST (Abstract Syntax Tree)
- AST is translated to database query (SQL WHERE clause or Elasticsearch DSL)
- Example: `(Python OR Java) AND NOT intern` →
  ```sql
  WHERE (skills LIKE '%Python%' OR skills LIKE '%Java%')
  AND title NOT LIKE '%intern%'
  ```
- Full-text search engines (Elasticsearch, Apache Solr) provide native Boolean query support with scoring

### Platform Variations
- Most ATS platforms support AND, OR, NOT, quotes, and parentheses
- Wildcard support varies (Dice: yes, LinkedIn: no)
- Proximity search (`NEAR/n`, `AROUND(n)`) is rare in ATS — more common in dedicated search engines

---

## 1.7 Scoring and Ranking Algorithms

### Basic Scoring Formula

```
Score = (Matched_Required_Keywords / Total_Required_Keywords) × 100
```

### Advanced Composite Scoring

```
Final_Score = w1 × Keyword_Match_Score
            + w2 × Skill_Match_Score
            + w3 × Experience_Score
            + w4 × Education_Score
            + w5 × Recency_Score
            + w6 × Formatting_Penalty
```

Where `w1..w6` are employer-configurable weights (typically summing to 1.0).

### Scoring Components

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

### Ranking Output
- Candidates sorted by composite score descending
- Typical ATS shows: score percentage, matched/missing skills, flag icons
- Top candidates (e.g., top 20 or score > threshold) promoted to recruiter queue

---

## 1.8 Knock-Out Questions and Auto-Disqualification

### Types of Knock-Out Criteria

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

### Implementation
- Knock-out questions evaluated BEFORE scoring (binary pass/fail gate)
- Candidates failing any knock-out are typically marked as "auto-rejected" with a disposition code
- Some systems allow configurable "deal-breaker" vs "strong preference" distinction
- Results stored for compliance/audit trail (especially for OFCCP reporting)

---

## 1.9 AI/ML Enhancements

### NLP for Skill Extraction
- **Named Entity Recognition (NER)**: Models trained on resume corpora identify SKILL, JOB_TITLE, COMPANY, EDUCATION, DATE entities
- **Models**: spaCy custom NER pipelines, BERT-based models (e.g., `ychafiqui/en_cv_info_extr` on HuggingFace), fine-tuned RoBERTa
- **Training Data**: Annotated resume datasets with labeled skill spans

### Experience Inference
- NLP analyzes bullet points to infer skills not explicitly listed
- Example: "Deployed microservices on Kubernetes" → infer: Docker, containerization, CI/CD, cloud infrastructure
- Uses skill co-occurrence graphs and knowledge graphs

### Job Title Normalization
- Maps thousands of title variants to canonical codes
- Uses O*NET-SOC occupation codes or proprietary title ontologies
- ML classifiers trained on (title_text → occupation_code) pairs
- Handles seniority inference: "Sr.", "Lead", "Principal", "Junior", "Associate"

### Semantic Matching (Modern AI)
- Replaces or augments keyword matching
- Sentence-BERT embeddings for resume sections vs. JD requirements
- Cosine similarity threshold for match determination
- Can capture transferable skills and adjacent experience

### Emerging: LLM-Based Parsing
- Some newer systems use GPT-class models for end-to-end resume parsing
- Prompt-based extraction: "Extract all skills from this resume text"
- Higher accuracy on unstructured/creative formats
- Trade-offs: latency, cost, privacy concerns with cloud LLM APIs [NEEDS VERIFICATION — adoption rate among major ATS vendors is unclear]

---

# TOPIC 2: Detailed Technical Implementations

## 2.1 Resume Parsing Standards and Formats

### HR-XML / HR Open Standards (HR-JSON)

- **Organization**: HR Open Standards Consortium
- **Formats**: Both XML and JSON schemas for HR data exchange
- **Coverage**: Employment history, education, skills, certifications, credentials, assessments
- **Latest Evolution**: Learning and Employment Record Resume Standard (LER-RS), evolving into Trusted Career Profile (TCP)
- **Use Case**: Enterprise ATS-to-ATS data exchange, job board integrations, verified credential transfer
- **Access**: Free schemas at hropenstandards.org/standards-downloads

### JSON Resume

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

### Schema Resume (JSON-LD-based)

- **Base**: Extends JSON Resume concepts with JSON-LD semantics
- **Features**: Schema.org mapping, strict ISO 8601 dates, extensibility for custom fields
- **Use Case**: Semantic web integration, AI-driven HR platforms, SEO-friendly resumes

### Key Differences for Validator Software

| Standard | Complexity | Adoption | Best For |
|----------|-----------|----------|----------|
| HR-XML/HR-JSON | High (comprehensive) | Enterprise ATS | Full data fidelity, compliance |
| JSON Resume | Low (simple) | Developer community | Quick validation, open tooling |
| Schema Resume | Medium (JSON-LD) | Emerging | Semantic search, linked data |

---

## 2.2 OCR for Scanned Documents

### Tesseract OCR

- **Engine**: Open-source, maintained by Google
- **Python Wrapper**: `pytesseract`
- **Accuracy**: 85-93% on clean, well-scanned printed text; 80-85% on noisy real-world scans without preprocessing
- **Optimal Input**: 300+ DPI, binarized, deskewed images

### OCR Pipeline for Resume Parsing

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

### Preprocessing Libraries
- **OpenCV**: `cv2.threshold()`, `cv2.medianBlur()`, `cv2.getRotationMatrix2D()`
- **Pillow/PIL**: Basic image manipulation
- **pdf2image**: PDF page → PIL Image conversion

### Enterprise OCR Alternatives

| Engine | Accuracy | Notes |
|--------|----------|-------|
| Tesseract | 85-93% | Free, open-source; good for budget builds |
| Google Cloud Vision | 95-99% | Cloud API; excellent on complex layouts |
| Amazon Textract | 95-99% | AWS-native; strong table/form extraction |
| Azure AI Document Intelligence | 95-99% | Azure-native; prebuilt receipt/ID models |
| ABBYY FineReader | 97%+ | Commercial; industry standard for enterprise |

### OCR Failure Modes
- Stylized/decorative fonts → garbled characters
- Low contrast backgrounds → missed text
- Handwriting → near-complete failure
- Watermarks/logos overlapping text → corrupted extraction
- Multi-column layouts → interleaved text without layout analysis
- `cl` → `d`, `rn` → `m` (common character confusion)

---

## 2.3 Parsing Challenges and Failure Modes

### Common Parsing Failures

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

### Failure Rate Estimates
- Simple, single-column text resumes: ~5% parsing error rate
- Standard formatted DOCX: ~10-15% error rate
- Creative/designed PDF templates: ~40-60% error rate
- Scanned image PDFs: ~15-40% error rate (varies with scan quality)
- Multi-column PDF layouts: ~50-85% significant data loss [NEEDS VERIFICATION — ranges vary widely by source]

---

## 2.4 File Format Technical Details

### PDF Parsing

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

### DOCX Parsing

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

### TXT/RTF
- Plain text: direct read, `chardet` for encoding detection
- RTF: strip control words, extract text content. Library: `striprtf`

---

## 2.5 Skill Taxonomy Databases and Ontologies

### O*NET (US Department of Labor)

- **Structure**: 923 occupations (O*NET-SOC codes), each with associated knowledge, skills, abilities, tasks, work activities
- **Skills**: 35 core broad skills with importance/level ratings per occupation
- **Format**: Downloadable CSV, XML; REST API available
- **Update Frequency**: Periodic (multi-year cycles)
- **Strengths**: Standardized, well-documented, ideal for occupation code mapping and EEO/OFCCP compliance
- **Weaknesses**: Not granular enough for modern tech skills; slow to reflect emerging skills
- **API**: `https://services.onetcenter.org/ws/`
- **Coverage**: US-centric

### ESCO (European Union)

- **Structure**: Three pillars — Occupations, Skills/Competences, Qualifications
- **Skills**: 13,000+ skills/competences linked to 3,000+ occupations
- **Format**: RDF/SKOS (semantic web standard), SPARQL endpoint, REST API, bulk downloads
- **Multilingual**: Full labels in all EU languages
- **Strengths**: Excellent for international/multilingual contexts; semantic web compatible
- **API**: `https://ec.europa.eu/esco/api`
- **Coverage**: Europe-focused, used by EURES

### Lightcast (formerly EMSI)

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

### Taxonomy Comparison

| Taxonomy | Skills Count | Update Freq | Multilingual | Format | Best For |
|----------|-------------|-------------|--------------|--------|----------|
| O*NET | ~35 core / 923 occupations | Years | English only | CSV/XML/API | Compliance, occupation mapping |
| ESCO | 13,000+ | Periodic | All EU languages | RDF/SKOS/API | International matching |
| Lightcast | 33,000+ | Monthly | English/Global | REST API | Real-time parsing, modern skills |

### For Validator Software
- Use **Lightcast** as primary skills taxonomy for matching and validation (most comprehensive, most current)
- Use **O*NET** for occupation code mapping and compliance validation
- Use **ESCO** for European/multilingual scenarios
- Implement taxonomy crosswalks between all three for maximum coverage

---

## 2.6 Job Description Requirements: Structure and Matching

### How JDs Are Structured Internally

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

### Matching Algorithm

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

    return (score / max_score) * 100
```

---

## 2.7 Contact Information Extraction Patterns

### Regex Patterns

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

### NER-Based Extraction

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

### Hybrid Approach (Best Practice)
1. Run regex patterns first for structured data (email, phone, URLs)
2. Run NER on first 500 characters for name and location
3. Cross-validate: if NER finds a name that also matches email prefix, boost confidence
4. Fallback: First line of document is assumed to be the name

---

## 2.8 Section Detection Algorithms

### Rule-Based Approach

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

### Section Detection Algorithm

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

### ML-Based Section Classification
- Fine-tuned BERT model on labeled resume sections
- Input: line of text + surrounding context (2 lines before/after)
- Output: section label (EXPERIENCE, EDUCATION, SKILLS, OTHER)
- Advantage: handles non-standard headers like "Where I've Been" → EXPERIENCE
- Model: Can be trained on datasets like the Resume Entities dataset on HuggingFace

---

## 2.9 Date Parsing and Experience Duration Calculation

### Date Formats Encountered in Resumes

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

### Date Parsing Implementation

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

### Date Range Extraction Regex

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

## 2.10 Education Credential Parsing and Degree Equivalency

### Degree Level Hierarchy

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

### Education Extraction Pattern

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

### International Degree Equivalencies [NEEDS VERIFICATION — mappings vary by country]

| Country | Equivalent to US Bachelor's | Equivalent to US Master's |
|---------|---------------------------|--------------------------|
| UK | Bachelor's (Honours) | Master's (MA, MSc) |
| Germany | Bachelor | Master / Diplom |
| France | Licence | Master / Maîtrise |
| India | B.Tech / B.E. / B.A. / B.Sc. | M.Tech / M.E. / M.A. / M.Sc. |
| China | 学士 (Xueshi) | 硕士 (Shuoshi) |

---

## 2.11 ATS Database Schema Patterns

### Core Entity-Relationship Model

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

### Key Schema Patterns by ATS Vendor

| Concept | Greenhouse | Lever | Workday |
|---------|-----------|-------|---------|
| Person | `candidate` | `contact` | `candidate` |
| Job Application | `application` | `opportunity` | `job_application` |
| Job | `job` | `posting` | `job_requisition` |
| Relationship | 1 candidate : N applications | 1 contact : N opportunities | 1 candidate : N applications |
| Stage Tracking | `application.current_stage` | `opportunity.stage` | `application.status` |

### Key Design Principle
- **1:N relationship between candidate and applications** — a single person can apply to multiple jobs
- EEO/demographic data is stored separately and access-controlled (never visible to hiring managers)
- Parsed resume data is stored as both structured fields AND raw text (for full-text search)

---

## 2.12 API Structures of Major ATSs

### Greenhouse (Harvest API)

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
Rate Limit: 50 requests/10 seconds
```

### Lever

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

### Unified ATS APIs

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

## 2.13 Compliance and Bias Considerations

### Regulatory Framework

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

### Four-Fifths (80%) Rule — Adverse Impact Analysis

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

### Bias Mitigation in ATS Design

1. **Blind Screening**: Remove name, gender, age, photo, ethnicity from candidate view (RChilli supports 57+ field redaction)
2. **Structured Evaluation**: Score all candidates against same criteria with same weights
3. **Regular Audits**: Run adverse impact analysis at every pipeline stage (screen, interview, offer)
4. **Validated Assessments**: Any screening criteria must be job-related and validated per UGESP
5. **Transparency**: Log all automated decisions with reasoning for auditability
6. **Human Override**: Always allow recruiter to override automated decisions

### Compliance Data Requirements for ATS

- Store EEO data in encrypted, access-controlled separate table
- EEO data collection must be voluntary with clear opt-out
- Maintain complete applicant flow log: timestamp, stage, disposition, decision-maker
- Retain records for minimum 2 years (EEOC) or 3 years (OFCCP)
- Export-ready for regulatory audit at any time

---

## Appendix: Technology Stack Summary for Validator Software

### Recommended Libraries (Python)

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

### Key Algorithms to Implement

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

*End of research document.*
