export type SeverityLevel = "info" | "warning" | "critical";

export type ScoringMode = "standalone" | "full_score";

export type JobStatus =
  | "queued"
  | "leased"
  | "processing"
  | "completed"
  | "failed"
  | "retrying"
  | "expired"
  | "deleted"
  | "dead_lettered";

export type JobStage = "triage" | "layout" | "extraction" | "matching" | "scoring";

export interface SubScore {
  name: string;
  score: number;
  max_score: number;
  details: string | null;
}

export interface DimensionScore {
  name: string;
  score: number;
  max_score: number;
  sub_scores: SubScore[];
}

export interface DimensionBreakdown {
  parseability: DimensionScore;
  section_completeness: DimensionScore;
  keyword_alignment: DimensionScore;
  consistency: DimensionScore;
}

export interface Penalty {
  name: string;
  points: number;
  reason: string;
  severity: SeverityLevel;
}

export interface BinaryCheck {
  name: string;
  passed: boolean;
  severity: SeverityLevel;
  message: string;
}

export interface Recommendation {
  category: string;
  severity: SeverityLevel;
  message: string;
  fix_suggestion: string;
}

export interface GapItem {
  category: string;
  skill: string;
  gap_type: string;
  suggestion: string;
  match_confidence: number;
}

export interface ScoreComparison {
  standalone_total?: number;
  full_total?: number;
  standalone_band?: string;
  full_band?: string;
  keyword_alignment_impact?: number;
  score_delta?: number;
  dimensions?: Record<string, Record<string, number>>;
}

export interface ScoreReport {
  total_score: number;
  mode: ScoringMode;
  dimensions: DimensionBreakdown;
  penalties: Penalty[];
  binary_checks: BinaryCheck[];
  recommendations: Recommendation[];
  interpretation_band: string;
  gap_analysis: GapItem[];
  score_comparison: ScoreComparison;
}

export interface MarketProfile {
  profile_id: string;
  name: string;
  max_pages: number;
  photo_policy: string;
  date_format: string;
  languages: string[];
  validation_rules: Record<string, unknown>;
  heading_synonyms: Record<string, string[]>;
}

export interface JobError {
  code: string;
  message: string;
  details: Record<string, unknown>;
  transient: boolean;
}

export interface JobResponse {
  job_id: string;
  status: JobStatus;
  current_stage: JobStage | null;
  blob_uri: string;
  market_profile: MarketProfile;
  created_at: string;
  updated_at: string;
  completed_at: string | null;
  retry_count: number;
  error: JobError | null;
  result: ScoreReport | null;
  pipeline_version: string;
  model_id: string | null;
  prompt_hash: string | null;
  taxonomy_version: string | null;
  stage_timings: Record<string, number>;
  fallback_used: boolean;
  cost_usd: number;
}

export interface ValidateResponse {
  job_id: string;
  access_token: string;
  status: JobStatus;
  result?: ScoreReport;
}

export interface ProfilesResponse {
  profiles: MarketProfile[];
}

export interface PrivacyPolicy {
  data_collected: string[];
  processing_purposes: string[];
  retention_period: string;
  third_party_processors: Array<{
    name: string;
    purpose: string;
    data_sent: string;
  }>;
  data_subject_rights: string[];
  automated_decision_making: string;
  pii_handling: string;
}

export interface ApiErrorPayload {
  error?: {
    code?: string;
    message?: string;
    details?: Record<string, unknown>;
  };
  request_id?: string;
}