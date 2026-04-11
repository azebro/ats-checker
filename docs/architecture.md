# ATS CV Validator — Architecture Document

> **Status:** Draft — reviewed by GPT-5.4 and Goldeneye, findings incorporated
> **Approach:** Hybrid Compose (per `approach.md` §7)
> **Last updated:** 2026-04-10

---

## 1. System Context

The ATS CV Validator is a candidate-side tool that checks CVs for ATS compatibility and aligns them to job postings, focused on the UK and European markets. It is **not** an employer-side screening tool — this distinction is critical for EU AI Act classification.

```mermaid
C4Context
    title System Context — ATS CV Validator

    Person(candidate, "Job Seeker", "Uploads CV and optional JD for ATS compatibility check")
    System(ats_validator, "ATS CV Validator", "Analyses CV parseability, structure, and JD alignment; produces scored report with fix suggestions")

    System_Ext(ai_foundry, "Azure AI Foundry", "Multi-model LLM access (GPT-4o, Claude) for entity extraction and JD parsing")
    System_Ext(esco, "ESCO Taxonomy", "EU skills taxonomy — 13,890 skills, 28 languages, CC BY 4.0")
    System_Ext(uk_soc, "UK SOC 2020", "UK occupation classification — ONS Standard Occupational Classification")

    Rel(candidate, ats_validator, "Uploads CV + optional JD", "HTTPS")
    Rel(ats_validator, ai_foundry, "Entity extraction, JD parsing", "HTTPS/REST")
    Rel(ats_validator, esco, "Skill normalization, synonym lookup", "Local data / Azure AI Search")
    Rel(ats_validator, uk_soc, "Occupation normalization", "Local data / Azure AI Search")
```

### Key Actors

| Actor | Role |
|-------|------|
| **Job Seeker** | Primary user — uploads CV, receives ATS compatibility report |
| **Azure AI Foundry** | Cloud LLM provider — entity extraction, JD parsing, semantic analysis |
| **ESCO** | Skills taxonomy — canonical skill names, multilingual synonyms, skill relationships |
| **UK SOC 2020** | Occupation taxonomy — UK job title normalization, labour-market alignment |

---

## 2. Container Architecture

```mermaid
C4Container
    title Container Diagram — ATS CV Validator

    Person(candidate, "Job Seeker")

    Container_Boundary(azure, "Azure Cloud") {
        Container(frontend, "Frontend", "Next.js / React", "Upload UI, score visualization, gap analysis")
        Container(api, "API Server", "FastAPI / Python 3.13", "REST API — CV upload, job management, health checks")
        Container(worker, "Worker", "Python 3.13", "Queue-triggered CV processing pipeline")
        Container(gpu_worker, "GPU Worker", "Python 3.13 + CUDA", "OCR processing via Surya for scanned PDFs")

        ContainerDb(sql, "Azure SQL", "Relational", "Job status, results, user data, audit log")
        ContainerDb(search, "Azure AI Search", "Search Index", "ESCO/SOC taxonomy, skill synonyms")
        ContainerDb(blob, "Azure Blob Storage", "Object Store", "Uploaded CVs/JDs, OCR intermediates, short TTL")
        Container(queue, "Azure Service Bus", "Message Queue", "Async job dispatch")
        Container(keyvault, "Azure Key Vault", "Secrets", "API keys, connection strings")
    }

    System_Ext(ai_foundry, "Azure AI Foundry", "Cloud LLM")

    Rel(candidate, frontend, "Uploads CV", "HTTPS")
    Rel(frontend, api, "API calls", "HTTPS/JSON")
    Rel(api, queue, "Enqueue job", "AMQP")
    Rel(api, sql, "Job status, results", "TDS")
    Rel(api, blob, "Store upload", "HTTPS")
    Rel(worker, queue, "Dequeue job", "AMQP")
    Rel(worker, blob, "Read upload", "HTTPS")
    Rel(worker, sql, "Store results", "TDS")
    Rel(worker, search, "Skill/occupation lookup", "HTTPS")
    Rel(worker, ai_foundry, "Entity extraction", "HTTPS")
    Rel(worker, gpu_worker, "OCR request", "HTTP/gRPC")
    Rel(api, keyvault, "Secrets", "HTTPS")
```

### Container Responsibilities

| Container | Technology | Responsibility |
|-----------|-----------|----------------|
| **Frontend** | Next.js + TypeScript | CV upload, JD input, score visualization, gap analysis, market profile selector |
| **API Server** | FastAPI + Python 3.13 | Request validation, job dispatch, status polling, data deletion, health checks |
| **Worker** | Python 3.13 | 5-stage CV processing pipeline — triage, layout, extraction, matching, scoring |
| **GPU Worker** | Python 3.13 + CUDA | Surya OCR for scanned PDFs, local NER fallback |
| **Azure SQL** | SQL Database | Job queue state, score results, user data, audit log, ESCO/SOC relational data |
| **Azure AI Search** | Search service | Full-text + vector search over ESCO skills and UK SOC occupations |
| **Blob Storage** | Storage Account | Uploaded CV/JD files (short TTL, encrypted-at-rest), OCR intermediates, per-job blob URI |
| **Service Bus** | Message queue | Decouples API from long-running pipeline; retry/dead-letter support |
| **Key Vault** | Secret store | LLM API keys, database credentials, managed identity tokens |

---

## 3. Processing Pipeline

The core of the system is a 5-stage processing pipeline. Each stage has typed inputs and outputs, and is independently testable and swappable.

```mermaid
flowchart LR
    Upload([CV Upload]) --> S1

    subgraph Pipeline["Processing Pipeline"]
        direction LR
        S1["Stage 1\nFile Triage"]
        S2["Stage 2\nLayout Analysis"]
        S3["Stage 3\nEntity Extraction"]
        S4["Stage 4\nJD Matching"]
        S5["Stage 5\nScoring"]

        S1 -->|ParseResult| S2
        S2 -->|LayoutReport| S3
        S3 -->|CandidateRecord| S4
        S4 -->|MatchResult| S5
    end

    S5 -->|ScoreReport| Report([Score Report])

    JD([Job Description]) -.->|optional| S4

    style S1 fill:#4a90d9,color:#fff
    style S2 fill:#4a90d9,color:#fff
    style S3 fill:#7b68ee,color:#fff
    style S4 fill:#e67e22,color:#fff
    style S5 fill:#27ae60,color:#fff
```

### Stage Interface Contracts

```mermaid
classDiagram
    class FileInput {
        +bytes content
        +str filename
        +str content_type
        +MarketContext market_context
    }

    class MarketContext {
        +MarketProfile profile
        +str cv_language
        +str jd_language
        +bool europass_detected
    }

    class ParseResult {
        +str raw_text
        +str reading_order_text
        +FileFormat format
        +str encoding
        +int page_count
        +bool ocr_used
        +float ocr_confidence
        +dict metadata
    }

    class LayoutReport {
        +ParseResult parse_result
        +bool multi_column
        +bool has_tables
        +bool has_headers_footers
        +bool has_text_boxes
        +bool image_only_pages
        +bool hidden_text_detected
        +list~Section~ sections
        +list~LayoutRisk~ risks
    }

    class Section {
        +str heading
        +str canonical_name
        +int start_pos
        +int end_pos
        +str text
    }

    class LayoutRisk {
        +str risk_type
        +str severity
        +str description
        +int penalty_points
    }

    class CandidateRecord {
        +ContactInfo contact
        +str summary
        +list~WorkEntry~ experience
        +list~EducationEntry~ education
        +list~Skill~ skills
        +list~Certification~ certifications
        +list~Language~ languages
        +ExperienceSummary total_experience
        +UKFields uk_fields
        +ExtractionMetadata extraction_meta
    }

    class ExtractionMetadata {
        +str provider_id
        +str model_id
        +str prompt_hash
        +float confidence
        +bool fallback_used
        +int token_usage
        +float cost_usd
    }

    class ParsedJD {
        +str title
        +str department
        +list~str~ locations
        +str employment_type
        +Requirements required
        +Preferences preferred
        +list~str~ responsibilities
    }

    class MatchResult {
        +list~SkillMatch~ skill_matches
        +list~str~ missing_required
        +list~str~ missing_preferred
        +float experience_match_score
        +float education_match_score
        +float overall_match_pct
    }

    class SkillMatch {
        +str skill
        +str match_type
        +float confidence
        +str cv_location
        +str jd_requirement
    }

    class ScoringInput {
        +LayoutReport layout_report
        +CandidateRecord candidate
        +MatchResult match_result
        +MarketContext market_context
    }

    class ScoreReport {
        +int total_score
        +ScoringMode mode
        +DimensionBreakdown dimensions
        +list~Penalty~ penalties
        +list~BinaryCheck~ binary_checks
        +list~Recommendation~ recommendations
        +str interpretation_band
    }

    class DimensionBreakdown {
        +DimensionScore parseability
        +DimensionScore section_completeness
        +DimensionScore keyword_alignment
        +DimensionScore consistency
    }

    class DimensionScore {
        +str name
        +int score
        +int max_score
        +list~SubScore~ sub_scores
    }

    class BinaryCheck {
        +str name
        +bool passed
        +str severity
        +str message
    }

    class Recommendation {
        +str category
        +str severity
        +str message
        +str fix_suggestion
    }

    FileInput --> ParseResult : Stage 1
    ParseResult --> LayoutReport : Stage 2
    LayoutReport --> CandidateRecord : Stage 3
    CandidateRecord --> MatchResult : Stage 4
    ScoringInput --> ScoreReport : Stage 5
```

### Stage Details

| Stage | Input | Output | Components | Key Tools |
|-------|-------|--------|------------|-----------|
| **1. File Triage** | `FileInput` (raw file + market context) | `ParseResult` | C1, C2, C3, C4, C22 | Docling, Surya, PyMuPDF4LLM |
| **2. Layout Analysis** | `ParseResult` | `LayoutReport` (risks + sections) | C5, C6, C7 | Docling metadata, custom detectors |
| **3. Entity Extraction** | `LayoutReport` | `CandidateRecord` (with extraction metadata) | C8, C9, C10, C11 | Azure AI Foundry, BERT NER (fallback), regex |
| **4. JD Matching** | `CandidateRecord` + `ParsedJD` (optional) | `MatchResult` (or null in Standalone mode) | C14, C15, C16 | Resume Matcher, rapidfuzz, ESCO |
| **5. Scoring** | `ScoringInput` (all upstream outputs) | `ScoreReport` | C17, C20 | Custom scoring engine |

---

## 4. Domain Model

```mermaid
erDiagram
    CandidateRecord ||--|| ContactInfo : has
    CandidateRecord ||--o{ WorkEntry : contains
    CandidateRecord ||--o{ EducationEntry : contains
    CandidateRecord ||--o{ Skill : contains
    CandidateRecord ||--o{ Certification : contains
    CandidateRecord ||--o{ Language : contains
    CandidateRecord ||--o| UKFields : has

    ContactInfo {
        string full_name
        string email
        string phone
        string location
        string linkedin_url
        string github_url
    }

    WorkEntry {
        string job_title
        string company_name
        string location
        date start_date
        date end_date
        int duration_months
        string description
        list extracted_skills
    }

    EducationEntry {
        string degree_type
        string field_of_study
        string institution_name
        date graduation_date
        float gpa
    }

    Skill {
        string name
        string canonical_name
        string esco_uri
        string category
        string proficiency_level
    }

    Certification {
        string name
        string issuing_org
        date date_obtained
    }

    Language {
        string language
        string proficiency_cefr
    }

    UKFields {
        string right_to_work
        string notice_period
        string driving_licence
        string security_clearance
    }

    ParsedJD ||--|| Requirements : has
    ParsedJD ||--|| Preferences : has
    ParsedJD {
        string title
        string department
        list locations
        string employment_type
        list responsibilities
    }

    Requirements {
        list skills_with_years
        string education_level
        int experience_years
        list certifications
        list other
    }

    Preferences {
        list skills
        string education_level
        list nice_to_have
    }
```

---

## 5. Scoring Model

The scoring engine implements a weighted composite score (0–100) with two operating modes, per `ats_process.md` §5.12.

```mermaid
flowchart TD
    subgraph Dimensions["Scoring Dimensions"]
        A["A: Parseability\n0–40 pts"]
        B["B: Section Completeness\n0–25 pts"]
        C["C: Keyword Alignment\n0–25 pts"]
        D["D: Consistency\n0–10 pts"]
        E["E: Penalties\n0 to −15 cap"]
    end

    subgraph A_Detail["Parseability Breakdown"]
        A1["File Format: 15"]
        A2["Text Extraction: 10"]
        A3["Layout Simplicity: 10"]
        A4["Header/Footer Safety: 5"]
    end

    subgraph B_Detail["Section Completeness Breakdown"]
        B1["Contact Info: 8"]
        B2["Experience: 10"]
        B3["Education: 4"]
        B4["Skills/Certs: 3"]
    end

    subgraph C_Detail["Keyword Alignment Breakdown"]
        C1["Required Exact-Match: 15"]
        C2["Synonyms: 5"]
        C3["Coverage Across Sections: 5"]
    end

    subgraph D_Detail["Consistency Breakdown"]
        D1["Date Formats: 4"]
        D2["Heading Standards: 3"]
        D3["Entry Schema: 3"]
    end

    subgraph E_Detail["Penalties (capped at −15)"]
        E1["Hidden Text: −15"]
        E2["Image-Only: −15"]
        E3["Header/Footer Info: −10"]
        E4["Columns/Tables: −8"]
        E5["Creative Headings: −4"]
        E6["Excessive Repetition: −4"]
    end

    A --> Score
    B --> Score
    C -.->|"Only in Full Score mode"| Score
    D --> Score
    E --> Score
    Score["Total Score\n0–100\n(floor at 0)"]

    Score --> Band{Score Band}
    Band -->|"90–100"| Strong["✅ Strong"]
    Band -->|"75–89"| Usable["👍 Usable"]
    Band -->|"60–74"| Moderate["⚠️ Moderate Risk"]
    Band -->|"< 60"| Issues["❌ Likely Issues"]
```

### Operating Modes

| Mode | When | Dimensions Used | Score Calculation |
|------|------|----------------|-------------------|
| **Standalone** | No JD provided | A + B + D (75 pts base) | Rescaled to 100: A×53% + B×33% + D×14% + penalties |
| **Full Score** | JD provided | A + B + C + D (100 pts base) | All dimensions at face value + penalties |

### Binary Checks (15 pass/fail checks)

| Check | Pass Condition | Fail Severity |
|-------|---------------|---------------|
| File format | DOCX or text-based PDF | Critical |
| Text extractable | >50 chars extracted | Critical |
| Name detected | Name in top 20 lines | Critical |
| Email detected | Valid email regex | Critical |
| Phone detected | Valid phone regex | Warning |
| Location detected | City/country found | Info |
| Work experience section | ≥1 entry | Critical |
| Education section | ≥1 entry | Warning |
| Skills section | Section detected or skills in experience | Warning |
| Dates present | ≥1 date range | Critical |
| No hidden text | No white/invisible text | Critical |
| No image-only content | Key sections extractable | Critical |
| Single column layout | No multi-column | Warning |
| Standard headings | All map to known synonyms | Info |
| File size | <5MB | Warning/Critical |

---

## 6. Infrastructure Architecture

```mermaid
flowchart TB
    subgraph Internet["Internet"]
        User([Job Seeker])
    end

    subgraph Azure["Azure Subscription"]
        subgraph VNet["Virtual Network"]
            subgraph ACA_Env["Container Apps Environment"]
                FE["Frontend\nNext.js"]
                API["API Server\nFastAPI"]
                Worker["Worker\nPipeline"]
            end

            subgraph GPU_Sub["GPU Subnet"]
                GPU["GPU Worker\nSurya OCR"]
            end

            subgraph Data_Sub["Data Subnet"]
                SQL[(Azure SQL\nDatabase)]
                Search[(Azure AI\nSearch)]
                Blob[(Blob\nStorage)]
            end

            SB[/"Service Bus\nQueue"/]
        end

        KV["Key Vault"]
        AI["Azure AI\nFoundry"]
        ACR["Container\nRegistry"]
        AppIns["Application\nInsights"]
        LAW["Log Analytics\nWorkspace"]
    end

    User -->|HTTPS| FE
    FE -->|HTTPS| API
    API -->|AMQP| SB
    API -->|HTTPS| Blob
    SB -->|trigger| Worker
    Worker -->|HTTPS| Blob
    Worker -->|TDS| SQL
    Worker -->|HTTPS| Search
    Worker -->|HTTPS| AI
    Worker -->|HTTP| GPU
    API -->|TDS| SQL
    API -->|HTTPS| KV

    Worker -.->|telemetry| AppIns
    API -.->|telemetry| AppIns
    AppIns -.->|logs| LAW

    style FE fill:#61dafb,color:#000
    style API fill:#009688,color:#fff
    style Worker fill:#009688,color:#fff
    style GPU fill:#ff9800,color:#fff
    style SQL fill:#1565c0,color:#fff
    style Search fill:#1565c0,color:#fff
    style Blob fill:#1565c0,color:#fff
    style AI fill:#7b1fa2,color:#fff
```

### Environment Sizing (Logical Parity)

| Resource | Dev | Test | Prod |
|----------|-----|------|------|
| Container Apps (API) | 0.25 vCPU / 0.5 Gi | 0.5 vCPU / 1 Gi | 1 vCPU / 2 Gi (auto-scale) |
| Container Apps (Worker) | 0.5 vCPU / 1 Gi | 1 vCPU / 2 Gi | 2 vCPU / 4 Gi (auto-scale) |
| Azure SQL | S0 (10 DTU) | S0 (10 DTU) | S1+ (20+ DTU) |
| AI Search | Free | Free | Basic |
| GPU | Shared on-demand ACI | Shared on-demand ACI | Dedicated NC-series VM |
| Service Bus | Basic | Basic | Standard |

### Bicep Module Dependency Graph

```mermaid
flowchart LR
    NET[networking] --> MI[managed-identity]
    MI --> KV[key-vault]
    NET --> LA[log-analytics]
    LA --> AI_INS[app-insights]
    MI --> ACR[container-registry]
    NET --> SQL[sql-database]
    NET --> SEARCH[ai-search]
    MI --> FOUNDRY[ai-foundry]
    NET --> SB[service-bus]
    NET --> BLOB[storage-account]
    NET --> GPU[gpu-compute]

    ACR --> CA[container-apps]
    SQL --> CA
    SEARCH --> CA
    SB --> CA
    BLOB --> CA
    KV --> CA
    AI_INS --> CA
    FOUNDRY --> CA
    GPU --> CA
```

---

## 7. Request Flow

### CV Validation — Async Job Flow

```mermaid
sequenceDiagram
    actor User as Job Seeker
    participant FE as Frontend
    participant API as API Server
    participant Blob as Blob Storage
    participant SB as Service Bus
    participant W as Worker
    participant SQL as Azure SQL
    participant AI as AI Foundry
    participant GPU as GPU Worker

    User->>FE: Upload CV + optional JD
    FE->>API: POST /api/v1/cv/validate
    API->>API: Validate file (type, size, MIME, macros)
    API->>Blob: Store upload (short TTL, encrypted)
    API->>SQL: Create job record (status: queued, blob_uri)
    API->>SB: Enqueue job message (job_id only)
    API-->>FE: 202 Accepted { job_id }

    FE->>API: GET /api/v1/jobs/{id} (poll with backoff)
    API->>SQL: Read job status
    API-->>FE: { status: "processing", stage: "extraction" }

    SB->>W: Deliver job message
    W->>SQL: Update status (processing, stage: triage)
    W->>Blob: Read upload bytes

    Note over W: Stage 1 — File Triage
    W->>W: Detect format, encoding, size
    alt Scanned PDF
        W->>GPU: OCR request (Surya)
        GPU-->>W: OCR text + confidence
    else Native PDF/DOCX
        W->>W: Docling text extraction
    end

    Note over W: Stage 2 — Layout Analysis
    W->>W: Multi-column, tables, hidden text, sections
    W->>SQL: Update status (processing, stage: extraction)

    Note over W: Stage 3 — Entity Extraction
    W->>W: Redact sensitive fields (DOB, photo, nationality)
    W->>AI: Structured extraction (CandidateRecord)
    alt LLM success
        AI-->>W: Extracted entities (JSON)
    else LLM failure
        W->>W: Retry with alternate model
        alt Retry fails
            W->>W: Fall back to local BERT NER
        end
    end

    Note over W: Stage 4 — JD Matching (if JD provided)
    W->>W: Keyword + fuzzy + semantic matching

    Note over W: Stage 5 — Scoring
    W->>W: Compute 0-100 score + recommendations
    W->>SQL: Store ScoreReport (status: completed)
    W->>Blob: Delete upload (or mark for TTL expiry)

    FE->>API: GET /api/v1/jobs/{id} (poll)
    API->>SQL: Read completed job
    API-->>FE: { status: "completed", result: ScoreReport }
    FE->>User: Display score, dimensions, recommendations
```

### Data Redaction Flow

```mermaid
flowchart LR
    CV[Raw CV Text] --> Redact["Redaction Pipeline"]
    Redact --> Clean["Redacted Text"]
    Clean --> LLM["Azure AI Foundry"]
    LLM --> Entities["Extracted Entities"]

    subgraph Redacted["Fields Stripped Before LLM"]
        R1["Photo / Image data"]
        R2["Date of birth"]
        R3["Nationality / Ethnicity"]
        R4["Marital status"]
        R5["Passport / ID numbers"]
    end

    Redact -.-> Redacted
```

---

## 8. Component Architecture

### Parser Adapters

```mermaid
classDiagram
    class BaseParser {
        <<abstract>>
        +parse(file: bytes, format: FileFormat) ParseResult
        +supports(format: FileFormat) bool
    }

    class DoclingAdapter {
        +parse(file, format) ParseResult
        +supports(format) bool
    }

    class SuryaAdapter {
        +parse(file, format) ParseResult
        +supports(format) bool
        -gpu_endpoint: str
    }

    class PyMuPDFAdapter {
        +parse(file, format) ParseResult
        +supports(format) bool
    }

    class ParserRouter {
        -parsers: list~BaseParser~
        +route(file: bytes, filename: str) ParseResult
        -detect_format(file, filename) FileFormat
    }

    BaseParser <|-- DoclingAdapter
    BaseParser <|-- SuryaAdapter
    BaseParser <|-- PyMuPDFAdapter
    ParserRouter o-- BaseParser
```

### LLM Provider Abstraction

Uses **capability-based interfaces** rather than a single monolithic provider, since structured output guarantees, token limits, and schema support vary significantly across models.

```mermaid
classDiagram
    class StructuredExtractor {
        <<abstract>>
        +extract(text: str, schema: type) ExtractionResult~T~
    }

    class ExtractionResult~T~ {
        +T validated_output
        +str raw_response
        +list~str~ validation_errors
        +str model_id
        +str provider_id
        +int token_usage
        +float cost_usd
        +float confidence
        +bool fallback_used
    }

    class JDParser {
        <<abstract>>
        +parse(text: str) ExtractionResult~ParsedJD~
    }

    class ExplanationGenerator {
        <<abstract>>
        +explain(context: dict) str
    }

    class AzureFoundryExtractor {
        -endpoint: str
        -deployment: str
        +extract(text, schema) ExtractionResult~T~
    }

    class OpenAIExtractor {
        -api_key: str
        -model: str
        +extract(text, schema) ExtractionResult~T~
    }

    class AnthropicExtractor {
        -api_key: str
        -model: str
        +extract(text, schema) ExtractionResult~T~
    }

    class BERTFallbackExtractor {
        -model_path: str
        -tokenizer: AutoTokenizer
        +extract(text, schema) ExtractionResult~T~
        -chunk_text(text) list~str~
    }

    StructuredExtractor <|-- AzureFoundryExtractor
    StructuredExtractor <|-- OpenAIExtractor
    StructuredExtractor <|-- AnthropicExtractor
    StructuredExtractor <|-- BERTFallbackExtractor

    note for BERTFallbackExtractor "Local offline fallback\n512-token context window\nChunking for long CVs\nNot equivalent to LLM providers"
    note for ExtractionResult~T~ "Rich metadata enables\nprovider regression testing\nand cost tracking"
```

### Matching Pipeline

```mermaid
flowchart LR
    JD_Skills["JD Required Skills"] --> Expand["ESCO Synonym\nExpansion"]
    Expand --> Exact["Exact Match\n(weight: 3.0)"]
    Expand --> Fuzzy["Fuzzy Match\n(rapidfuzz)\n(weight: 2.5)"]
    Expand --> Semantic["Semantic Match\n(SBERT cosine)\n(weight: 2.0)"]

    CV_Skills["CV Skills\n(from CandidateRecord)"] --> Exact
    CV_Skills --> Fuzzy
    CV_Skills --> Semantic

    Exact --> Merge["Merge & Deduplicate\n(highest confidence wins)"]
    Fuzzy --> Merge
    Semantic --> Merge

    Merge --> Result["MatchResult\n• matched skills\n• missing required\n• missing preferred\n• match percentage"]
```

### Taxonomy Architecture

```mermaid
flowchart TB
    subgraph Sources["Taxonomy Data Sources"]
        ESCO_Data["ESCO CSV/RDF\n~13,890 skills\n28 languages"]
        SOC_Data["UK SOC 2020\nONS Classification"]
    end

    subgraph ETL["ETL Pipeline"]
        ESCO_ETL["ESCO ETL\nParse → Normalize → Load"]
        SOC_ETL["SOC ETL\nParse → Normalize → Load"]
        XWalk["Crosswalk Builder\nLLM-assisted mapping\n+ human review"]
    end

    subgraph Storage["Storage Layer"]
        SQL_Tax["Azure SQL\nRelational data\nSkill → Category\nSOC → Occupation"]
        AI_Search["Azure AI Search\nFull-text index\nVector embeddings\nSynonym maps"]
    end

    subgraph Query["Query Interface"]
        Norm["Skills Normalizer\nraw string → canonical skill"]
        Lookup["Occupation Lookup\njob title → SOC code"]
        Synonym["Synonym Expander\nskill → all variants"]
    end

    ESCO_Data --> ESCO_ETL
    SOC_Data --> SOC_ETL
    ESCO_ETL --> SQL_Tax
    ESCO_ETL --> AI_Search
    SOC_ETL --> SQL_Tax
    SOC_ETL --> AI_Search
    XWalk --> SQL_Tax

    SQL_Tax --> Norm
    AI_Search --> Norm
    SQL_Tax --> Lookup
    AI_Search --> Synonym
```

---

## 9. UK/EU Section Detection

The section heading detector uses a rule-based engine with UK/EU heading dictionaries, falling back to ML classification for non-standard headings.

```mermaid
flowchart TD
    Line["Input Line"] --> Pattern{"Matches\nSECTION_PATTERN?"}
    Pattern -->|Yes| Normalize["Normalize\nto lowercase"]
    Pattern -->|No| Separator{"Adjacent\nseparator line?\n(===, ---)"}
    Separator -->|Yes| Normalize
    Separator -->|No| Format{"Formatting cues?\n(bold, larger font)"}
    Format -->|Yes| Normalize
    Format -->|No| Skip["Not a heading"]

    Normalize --> Lookup{"In synonym\ndictionary?"}
    Lookup -->|Yes| Assign["Assign canonical\nsection name"]
    Lookup -->|No| ML["ML Classifier\n(BERT fallback)"]
    ML --> Assign
    ML -->|"Low confidence"| Creative["Flag as\ncreative heading"]
```

### Section Heading Dictionary

| Canonical Name | Known Synonyms (incl. UK-specific) |
|---------------|-----------------------------------|
| `experience` | work experience, employment history, professional experience, work history, **career history** |
| `education` | academic background, qualifications, academic qualifications, educational background |
| `skills` | technical skills, core competencies, competencies, **areas of expertise**, proficiencies, **key skills**, **core skills** |
| `summary` | professional summary, objective, career objective, **profile**, about me, **personal statement**, **personal profile** |
| `certifications` | certificates, licenses, professional certifications, credentials, **professional qualifications** |
| `projects` | personal projects, key projects, notable projects |
| `languages` | language skills |
| `publications` | papers, research |
| `references` | *(accepted but not required)* |
| `contact` | contact information, personal information |

---

## 10. CI/CD Pipeline

```mermaid
flowchart LR
    subgraph PR["Pull Request"]
        Lint["ruff check\nruff format"]
        Type["mypy --strict"]
        Unit["pytest\nunit + security\n+ privacy"]
        Cov["Coverage\n≥ 85%"]
        Build["Docker\nbuild"]

        Lint --> Type --> Unit --> Cov --> Build
    end

    subgraph Dev["Push to main"]
        BuildDev["Build + Push\nto ACR"]
        DeployDev["Deploy to\ndev Container Apps"]
        Smoke["Smoke\ntest"]

        BuildDev --> DeployDev --> Smoke
    end

    subgraph Test["Manual Trigger"]
        DeployTest["Deploy to\ntest"]
        IntTest["Integration\ntests"]
        Bakeoff["Bake-off\ntests"]

        DeployTest --> IntTest --> Bakeoff
    end

    subgraph Prod["Manual + Approval"]
        DeployProd["Deploy to\nprod"]
        Health["Health\ncheck"]

        DeployProd --> Health
    end

    PR -->|merge| Dev
    Dev -->|promote| Test
    Test -->|approve| Prod
```

---

## 11. Data Flow Summary

```mermaid
flowchart TB
    subgraph Input["Input"]
        CV["CV File\n(PDF/DOCX)"]
        JD["Job Description\n(text, optional)"]
    end

    subgraph Triage["Stage 1: File Triage"]
        FMT["Format Detection\n(magic bytes)"]
        ENC["Encoding Detection\n(chardet)"]
        SIZE["Size Validation\n(<5MB)"]
        PARSE["Text Extraction\n(Docling / Surya / PyMuPDF)"]
    end

    subgraph Layout["Stage 2: Layout Analysis"]
        COL["Multi-column\nDetector"]
        TBL["Table/TextBox\nDetector"]
        HDR["Header/Footer\nDetector"]
        HID["Hidden Text\nDetector"]
        SEC["Section Heading\nDetector"]
    end

    subgraph Extract["Stage 3: Entity Extraction"]
        RED["Redaction\nPipeline"]
        LLM["Cloud LLM\n(Azure AI Foundry)"]
        CONTACT["Contact\nExtractor"]
        DATE["Date\nExtractor"]
        EDU["Education\nExtractor"]
    end

    subgraph Match["Stage 4: JD Matching"]
        JD_PARSE["JD Parser"]
        EXACT["Exact Match"]
        FUZZ["Fuzzy Match\n(rapidfuzz)"]
        SEM["Semantic Match\n(SBERT)"]
        ESCO_Q["ESCO\nSynonym Expansion"]
    end

    subgraph Score["Stage 5: Scoring"]
        DIM["Dimension\nScoring (A-D)"]
        PEN["Penalty\nCalculation (E)"]
        BIN["Binary\nChecks (15)"]
        REC["Recommendation\nGenerator"]
    end

    subgraph Output["Output"]
        REPORT["ScoreReport\n• Total score (0-100)\n• Per-dimension breakdown\n• Binary check results\n• Fix recommendations\n• Gap analysis"]
    end

    CV --> FMT --> ENC --> SIZE --> PARSE
    PARSE --> COL & TBL & HDR & HID & SEC
    SEC --> RED --> LLM
    LLM --> CONTACT & DATE & EDU
    JD --> JD_PARSE
    JD_PARSE --> ESCO_Q --> EXACT & FUZZ & SEM
    EDU --> DIM
    CONTACT --> DIM
    EXACT --> DIM
    FUZZ --> DIM
    SEM --> DIM
    HID --> PEN
    COL --> PEN
    DIM --> REPORT
    PEN --> REPORT
    BIN --> REPORT
    REC --> REPORT
```

---

## 12. Technology Stack

### Build vs Off-the-Shelf

```mermaid
pie title Component Origin
    "Custom-Built" : 12
    "Off-the-Shelf" : 10
```

| Custom-Built | Off-the-Shelf |
|-------------|---------------|
| File triage router | **Docling** — document parsing (MIT) |
| Hidden text detector | **Surya** — OCR + layout detection (GPL-3.0) |
| Section heading detection (UK/EU dicts) | **PyMuPDF4LLM** — PDF column handling (AGPL-3.0) |
| Contact extraction regex (UK patterns) | **Azure AI Foundry** — entity extraction, JD parsing |
| Education parsing (UK/EU qualifications) | **BERT NER** — offline fallback (HF) |
| Skills normalization pipeline | **ESCO** — skills taxonomy (CC BY 4.0) |
| UK SOC ↔ ESCO crosswalk | **Resume Matcher** — semantic matching core (Apache-2.0) |
| Deterministic keyword scorer | **rapidfuzz** — fuzzy string matching (MIT) |
| Scoring engine (§5.12 model) | **python-dateutil** — date parsing (Apache-2.0) |
| ATS profile simulation | **FastAPI** / **Click** — API/CLI framework (MIT/BSD) |
| Cover letter module | |
| Reporting / explainable output | |

### Full Stack

| Layer | Technology | Version/License |
|-------|-----------|----------------|
| **Language** | Python | 3.13 |
| **Package Manager** | uv | Latest |
| **API Framework** | FastAPI | MIT |
| **CLI Framework** | Click | BSD |
| **Frontend** | Next.js + React + TypeScript | MIT |
| **Database** | Azure SQL Database | PaaS |
| **Search** | Azure AI Search | PaaS |
| **Queue** | Azure Service Bus | PaaS |
| **Object Storage** | Azure Blob Storage | PaaS |
| **LLM** | Azure AI Foundry (multi-model) | PaaS |
| **Hosting** | Azure Container Apps | PaaS |
| **IaC** | Bicep | Azure-native |
| **CI/CD** | GitHub Actions | SaaS |
| **Container Registry** | Azure Container Registry | PaaS |
| **Observability** | Azure Monitor + Application Insights | PaaS |
| **Secrets** | Azure Key Vault | PaaS |
| **Testing** | pytest + Playwright | MIT |
| **Linting** | ruff | MIT |
| **Type Checking** | mypy (strict mode) | MIT |

---

## 13. Security & Privacy Architecture

```mermaid
flowchart TB
    subgraph Ingress["Ingress Security"]
        WAF["MIME Sniffing\nFile-bomb Detection\nMacro Rejection\nSize Limits"]
    end

    subgraph Transit["Data in Transit"]
        TLS["TLS 1.2+\nAll connections"]
    end

    subgraph Processing["Processing Security"]
        REDACT["Redaction Pipeline\n(before LLM calls)"]
        EPHEMERAL["Ephemeral Processing\n(default — no CV storage)"]
        AUDIT["Audit Logging\n(all data operations)"]
    end

    subgraph Storage["Data at Rest"]
        ENCRYPT["Azure SQL TDE\n(transparent encryption)"]
        KV_SEC["Key Vault\n(secrets management)"]
        MI["Managed Identity\n(no credentials in code)"]
    end

    subgraph Network["Network Security"]
        VNET["VNet Isolation"]
        PE["Private Endpoints\n(SQL, ACR, AI Foundry,\nSearch, Service Bus,\nKey Vault, Blob Storage)"]
        NSG["Network Security Groups"]
    end

    Ingress --> Transit --> Processing --> Storage
    Network -.->|"protects"| Storage
    Network -.->|"protects"| Processing
```

### Privacy-by-Design Principles

| Principle | Implementation |
|-----------|---------------|
| **Data minimization** | Extract only what's needed; strip photos, DOB, nationality before LLM |
| **Ephemeral default** | Uploads stored in Blob Storage with short TTL (24h default); deleted after processing unless user opts in |
| **Transparency** | Processor inventory documenting Azure AI Foundry as sub-processor |
| **Right to erasure** | `DELETE /api/v1/jobs/{id}` — cascade across SQL, Blob Storage, caches, derived artifacts |
| **Audit trail** | All data access and processing operations logged |
| **No demographic inference** | Explicit ban on emotion recognition, demographic inference, social scoring |

---

## 14. Job Lifecycle

### Job State Machine

```mermaid
stateDiagram-v2
    [*] --> queued : API creates job
    queued --> leased : Worker picks up from Service Bus
    leased --> processing : Worker starts pipeline

    state processing {
        [*] --> triage
        triage --> layout
        layout --> extraction
        extraction --> matching
        matching --> scoring
        scoring --> [*]
    }

    processing --> completed : All stages succeed
    processing --> retrying : Transient failure (LLM timeout, GPU unavailable)
    retrying --> leased : Service Bus redelivery (max 3 retries)
    retrying --> failed : Max retries exceeded
    processing --> failed : Non-transient failure (corrupt file, critical parse error)

    completed --> deleted : User or TTL deletion
    failed --> deleted : User or TTL deletion
    failed --> dead_lettered : Moved to DLQ for investigation

    queued --> expired : TTL exceeded without pickup
    expired --> deleted : Cleanup

    deleted --> [*]
```

### Job Record Schema

```
ValidationJob:
  job_id: UUID (idempotency key)
  status: queued | leased | processing | completed | failed | expired | deleted
  current_stage: triage | layout | extraction | matching | scoring | null
  blob_uri: str (reference to uploaded CV/JD in Blob Storage)
  market_profile: MarketProfile
  created_at, updated_at, completed_at: datetime
  retry_count: int (max 3)
  error: JobError | null
  result: ScoreReport | null (stored in SQL after completion)

  # Traceability metadata
  pipeline_version: str
  model_id: str (LLM model used)
  prompt_hash: str (extraction prompt version)
  taxonomy_version: str (ESCO/SOC data version)
  stage_timings: dict[stage -> duration_ms]
  fallback_used: bool
  cost_usd: float
```

### Retry & Dead-Letter Policy

| Scenario | Behaviour |
|----------|-----------|
| LLM timeout / rate limit | Retry with exponential backoff (3 attempts, 30s/60s/120s) |
| LLM invalid JSON response | Retry with prompt repair (1 attempt), then fallback to alternate model |
| GPU worker unavailable | Retry with backoff (3 attempts); if OCR not critical, proceed with degraded score |
| Blob Storage read failure | Retry (3 attempts); fail job if persistent |
| Non-transient error (corrupt file) | Fail immediately, no retry |
| Max retries exceeded | Move to Service Bus dead-letter queue; mark job as `failed` |
| Job not picked up within 1 hour | Expire job; notify user |

---

## 15. Operational Data Model

The domain model (§4) covers CV/JD content. This section covers the **platform entities** needed for job orchestration, audit, and data management.

```mermaid
erDiagram
    ValidationJob ||--o| ScoreReport : produces
    ValidationJob ||--o{ JobArtifact : has
    ValidationJob ||--o{ AuditEvent : generates
    ValidationJob ||--|| MarketProfile : uses

    ValidationJob {
        uuid job_id PK
        string status
        string current_stage
        string blob_uri
        datetime created_at
        datetime completed_at
        int retry_count
        string pipeline_version
        string model_id
        string prompt_hash
        string taxonomy_version
        float cost_usd
    }

    JobArtifact {
        uuid artifact_id PK
        uuid job_id FK
        string artifact_type
        string blob_uri
        datetime created_at
        datetime expires_at
    }

    AuditEvent {
        uuid event_id PK
        uuid job_id FK
        string event_type
        string actor
        datetime timestamp
        string details
    }

    MarketProfile {
        string profile_id PK
        string name
        int max_pages
        string photo_policy
        string date_format
        json heading_synonyms
    }

    CrosswalkMapping {
        string soc_code PK
        string esco_uri PK
        string relation_type
        float confidence
        string provenance
        string reviewer_status
        string version
    }

    TaxonomyVersion {
        string version_id PK
        string taxonomy_type
        datetime loaded_at
        int record_count
        string checksum
    }
```

### Data Lifecycle

```mermaid
flowchart LR
    Upload["CV/JD Upload"] --> Blob["Blob Storage\n(encrypted, 24h TTL)"]
    Blob --> Worker["Pipeline\nProcessing"]
    Worker --> SQL["Azure SQL\n(ScoreReport + Job metadata)"]
    Worker --> Search["Azure AI Search\n(taxonomy queries only)"]

    SQL --> Export["Data Export\n(on user request)"]
    SQL --> Delete["Cascade Delete\n(user or TTL)"]
    Blob --> Delete
    Delete --> Audit["Audit Log\n(deletion recorded)"]

    style Blob fill:#ff9800,color:#fff
    style Delete fill:#e74c3c,color:#fff
```

---

## 16. Failure & Resilience Model

### Per-Stage Failure Handling

| Stage | Failure Scenario | Handling | User Impact |
|-------|-----------------|----------|-------------|
| **1. Triage** | Corrupt/unreadable file | Fail job immediately | "Unable to read your file — please re-upload" |
| **1. Triage** | Password-protected PDF | Fail job immediately | "Password-protected files are not supported" |
| **1. Triage** | Unsupported format | Fail job immediately | "Please upload PDF or DOCX" |
| **1. Triage** | OCR confidence < 50% | Proceed with warning | Score includes degraded-OCR warning |
| **2. Layout** | Multi-column detected | Proceed with penalty | Penalty applied; recommendation to use single column |
| **3. Extraction** | LLM timeout | Retry (3x); fallback to alternate model; then BERT | Transparent to user; `fallback_used` logged |
| **3. Extraction** | LLM returns invalid JSON | Retry with prompt repair (1x); fallback | Transparent to user |
| **3. Extraction** | All extractors fail | Fail job | "Unable to extract information — please try a different format" |
| **4. Matching** | ESCO/Search unavailable | Proceed without taxonomy enrichment | Reduced match quality; recommendation flagged |
| **4. Matching** | No JD provided | Skip stage entirely | Standalone mode scoring |
| **5. Scoring** | Scoring logic error | Fail job | "Internal error — please retry" |

### Provider Fallback Chain

```mermaid
flowchart LR
    Primary["Azure AI Foundry\n(primary model)"] -->|timeout/error| Alt["Azure AI Foundry\n(alternate model)"]
    Alt -->|timeout/error| BERT["Local BERT NER\n(offline fallback)"]
    BERT -->|failure| Fail["Job Failed\n(non-recoverable)"]

    Primary -->|success| OK["ExtractionResult\nfallback_used: false"]
    Alt -->|success| OK2["ExtractionResult\nfallback_used: true"]
    BERT -->|success| OK3["ExtractionResult\nfallback_used: true\nconfidence: reduced"]
```

---

## 17. Cross-Reference to Design Documents

| Topic | Primary Document | Section |
|-------|-----------------|---------|
| ATS mechanics and parsing | `docs/ats_process.md` | §1–4 |
| Scoring model specification | `docs/ats_process.md` | §5.12 |
| Binary checks | `docs/ats_process.md` | §5.12 |
| Pipeline stage contracts | `docs/ats_process.md` | §6.7 |
| Section detection rules | `docs/ats_process.md` | §4.8, §5.8 |
| Matching algorithm | `docs/ats_process.md` | §4.6 |
| Architecture decisions | `docs/approach.md` | §3, §7 |
| Technology stack rationale | `docs/approach.md` | §7.2 |
| Component inventory (C1–C22) | `docs/build-analysis.md` | §1 |
| UK/EU CV conventions | `docs/uk-eu-research.md` | §1–2 |
| EU AI Act compliance | `docs/uk-eu-research.md` | §4 |
| GDPR requirements | `docs/uk-eu-research.md` | §3 |
| Open-source tool evaluation | `docs/opensource-tools-research.md` | §6 |
| Implementation phases | `plans/00-overview.md` | Full document |

---

## Appendix: Architecture Review Findings

This document was reviewed by two independent models: **GPT-5.4** and **Goldeneye**. Key consensus findings and actions taken:

| # | Finding (both models agreed) | Action |
|---|------------------------------|--------|
| 1 | Stage contracts incomplete — `ParsedJD` missing, Stage 5 inputs vague | ✅ Added `ParsedJD`, `ScoringInput`, `MarketContext`, `ExtractionMetadata`, all sub-types to contract diagram |
| 2 | Missing Blob Storage for async upload handling | ✅ Added Azure Blob Storage throughout (container diagram, sequence diagram, infra, data lifecycle) |
| 3 | Job state machine undefined | ✅ Added §14 with full state machine, job record schema, retry/DLQ policy |
| 4 | No failure/resilience model | ✅ Added §16 with per-stage failure handling table and provider fallback chain |
| 5 | Operational data model missing (jobs, artifacts, audit) | ✅ Added §15 with operational ERD and data lifecycle diagram |
| 6 | LLM abstraction too monolithic | ✅ Replaced with capability-based interfaces (`StructuredExtractor`, `JDParser`, `ExplanationGenerator`) with rich `ExtractionResult` metadata |
| 7 | Private endpoints incomplete | ✅ Extended to cover SQL, ACR, AI Foundry, Search, Service Bus, Key Vault, Blob Storage |
| 8 | Taxonomy crosswalk data model missing | ✅ Added `CrosswalkMapping` entity with confidence, provenance, reviewer status, version |
| 9 | No traceability for testing/regression | ✅ Added `pipeline_version`, `model_id`, `prompt_hash`, `taxonomy_version`, `stage_timings` to job record |
| 10 | UK/EU market context not first-class | ✅ Added `MarketContext` to `FileInput` and `ScoringInput` contracts |

### Findings noted but deferred

| Finding | Reason for deferral |
|---------|-------------------|
| WAF / Front Door explicit in infra diagram | Will be added when infra Bicep modules are implemented (Phase 0) |
| SSE as polling alternative | Documented as future upgrade; polling with backoff is adequate for MVP |
| ATS profile subsystem architecture | Deferred to Phase 4 detailed design |
| Full GDPR consent/retention object model | Phase 3 scope; minimum baseline (redaction, TTL, delete) is in place |
