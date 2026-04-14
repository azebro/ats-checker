import type { DimensionBreakdown, JobResponse, MarketProfile, ScoreReport } from "@/lib/types";

export const sampleProfiles: MarketProfile[] = [
  {
    profile_id: "uk",
    name: "United Kingdom",
    max_pages: 2,
    photo_policy: "discouraged",
    date_format: "Month YYYY",
    languages: ["en"],
    validation_rules: {},
    heading_synonyms: {}
  },
  {
    profile_id: "europass",
    name: "Europass",
    max_pages: 3,
    photo_policy: "country-specific",
    date_format: "DD/MM/YYYY",
    languages: ["en", "fr"],
    validation_rules: {},
    heading_synonyms: {}
  }
];

export const sampleDimensions: DimensionBreakdown = {
  parseability: {
    name: "parseability",
    score: 34,
    max_score: 40,
    sub_scores: [
      {
        name: "file_format",
        score: 8,
        max_score: 10,
        details: "PDF text layer detected."
      },
      {
        name: "contact_details",
        score: 9,
        max_score: 10,
        details: "Name, email, and phone number were found."
      }
    ]
  },
  section_completeness: {
    name: "section_completeness",
    score: 21,
    max_score: 25,
    sub_scores: [
      {
        name: "experience",
        score: 10,
        max_score: 10,
        details: "Work history is clearly labelled."
      }
    ]
  },
  keyword_alignment: {
    name: "keyword_alignment",
    score: 18,
    max_score: 25,
    sub_scores: [
      {
        name: "skill_python",
        score: 9,
        max_score: 10,
        details: "exact match (91%), placement: skills section, effective weight: 1.2"
      },
      {
        name: "skill_stakeholder_management",
        score: 7,
        max_score: 10,
        details: "synonym match (83%), placement: experience section, effective weight: 1.0"
      }
    ]
  },
  consistency: {
    name: "consistency",
    score: 8,
    max_score: 10,
    sub_scores: [
      {
        name: "date_format",
        score: 4,
        max_score: 5,
        details: "Dates mostly follow Month YYYY."
      }
    ]
  }
};

export const sampleReport: ScoreReport = {
  total_score: 81,
  mode: "full_score",
  dimensions: sampleDimensions,
  penalties: [],
  binary_checks: [
    {
      name: "No photo included",
      passed: true,
      severity: "info",
      message: "No profile photo detected."
    },
    {
      name: "Contact details present",
      passed: true,
      severity: "warning",
      message: "Email and phone number were found."
    },
    {
      name: "Tables avoided",
      passed: false,
      severity: "critical",
      message: "A table layout may confuse ATS parsing."
    }
  ],
  recommendations: [
    {
      category: "Structure",
      severity: "critical",
      message: "Replace table-based layout",
      fix_suggestion: "Use single-column sections with plain text headings."
    },
    {
      category: "Content",
      severity: "warning",
      message: "Add stronger quantified achievements",
      fix_suggestion: "Include metrics for your latest role."
    }
  ],
  interpretation_band: "Strong",
  gap_analysis: [
    {
      category: "Technical",
      skill: "Azure",
      gap_type: "missing_required",
      suggestion: "Mention Azure deployment or monitoring experience where relevant.",
      match_confidence: 0
    },
    {
      category: "Soft Skills",
      skill: "Leadership",
      gap_type: "missing_preferred",
      suggestion: "Show team leadership or mentoring examples.",
      match_confidence: 0.42
    }
  ],
  score_comparison: {
    standalone_total: 74,
    full_total: 81,
    score_delta: 7
  }
};

export function createJobResponse(overrides: Partial<JobResponse> = {}): JobResponse {
  const { result: resultOverride, error: errorOverride, ...rest } = overrides;
  const hasResultOverride = Object.prototype.hasOwnProperty.call(overrides, "result");
  const hasErrorOverride = Object.prototype.hasOwnProperty.call(overrides, "error");

  return {
    job_id: "job-123",
    status: "completed",
    current_stage: "scoring",
    blob_uri: "https://example.test/cv.pdf",
    market_profile: rest.market_profile ?? sampleProfiles[0],
    created_at: "2026-01-01T09:00:00Z",
    updated_at: "2026-01-01T09:05:00Z",
    completed_at: "2026-01-01T09:05:00Z",
    retry_count: 0,
    error: hasErrorOverride ? (errorOverride ?? null) : null,
    result: hasResultOverride ? (resultOverride ?? null) : sampleReport,
    pipeline_version: "1.0.0",
    model_id: "claude",
    prompt_hash: "hash",
    taxonomy_version: "2025.1",
    stage_timings: {
      triage: 120
    },
    fallback_used: false,
    cost_usd: 0.12,
    ...rest
  };
}
