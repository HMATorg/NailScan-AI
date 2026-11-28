export interface User {
  id: string;
  email: string;
  display_name: string;
  account_status: string;
  roles: string[];
  retain_screenings_default: boolean;
  allow_research_analytics: boolean;
  created_at: string;
}

export interface PredictionItem {
  class_index: number;
  class_label: string;
  display_name?: string;
  probability: number;
  ranking: number;
}

export interface QualityCheckItem {
  name: string;
  status: "PASS" | "WARNING" | "FAIL";
  measured: string | number;
  threshold: string | number;
  guidance?: string | null;
}

export interface QualityDetails {
  status: "ACCEPTED" | "WARNING" | "REJECTED";
  engine_version: string;
  width: number;
  height: number;
  mime_type: string;
  size_bytes: number;
  checks: QualityCheckItem[];
  guidance: string[];
  nail_presence_validated: boolean;
  limitation_note: string;
}

export interface ScreeningEventItem {
  id: string;
  stage: string;
  message: string;
  details?: Record<string, unknown> | null;
  created_at: string;
}

export interface ClassEducation {
  class_index?: number;
  class_label?: string;
  display_name: string;
  category_type: string;
  summary: string | null;
  visual_characteristics: string[];
  guidance: string;
  urgency_note?: string | null;
}

export interface ExplanationResult {
  method: string;
  target_class: string;
  target_layer: string;
  status: "PENDING" | "COMPLETED" | "FAILED";
  duration_ms: number | null;
  error_message?: string | null;
  heatmap_url: string | null;
  overlay_url: string | null;
  disclaimer: string;
}

export interface Screening {
  id: string;
  owner_id: string | null;
  status: string;
  outcome:
    | "PREDICTION_AVAILABLE"
    | "UNCERTAIN_PREDICTION"
    | "IMAGE_QUALITY_REJECTED"
    | "UNSUPPORTED_INPUT"
    | "ANALYSIS_FAILED"
    | null;
  predicted_class: string | null;
  predicted_display_name: string | null;
  calibrated_confidence: number | null;
  confidence_threshold: number | null;
  abstention_message: string | null;
  image_quality_status: "ACCEPTED" | "WARNING" | "REJECTED" | null;
  inference_duration_ms: number | null;
  body_site: string | null;
  user_notes: string | null;
  is_ephemeral: boolean;
  shared_for_review: boolean;
  error_message: string | null;
  model: {
    version: string;
    architecture: string;
  };
  has_image: boolean;
  image_url: string | null;
  predictions: PredictionItem[];
  education: ClassEducation | null;
  quality: {
    engine_version: string;
    status: string;
    details: QualityDetails;
  } | null;
  explanation: ExplanationResult | null;
  has_report: boolean;
  events: ScreeningEventItem[];
  created_at: string;
  completed_at: string | null;
  guest_token?: string;
}

export interface EvaluationData {
  champion_architecture: string;
  model_version: string;
  dataset: {
    source: string;
    seed: number;
    split_limitation: string;
    total_images: number;
    splits: Record<string, { total: number; per_class: Record<string, number> }>;
  };
  calibration: {
    temperature: number;
    confidence_threshold: number;
    validation_coverage: number;
    abstain_all: boolean;
  };
  validation_benchmark: Array<{
    model: string;
    val_macro_f1: number;
    parameters: number;
    is_champion: boolean;
  }>;
  internal_test_metrics: {
    accuracy: number;
    balanced_accuracy: number;
    macro_f1: number;
    macro_f1_image_bootstrap_95ci: [number, number];
    weighted_f1: number;
    macro_ovr_roc_auc: number;
    log_loss: number;
    multiclass_brier: number;
    ece_15_bins: number;
    coverage: number;
    selective_accuracy: number;
  } | null;
  external_validation_metrics: Record<string, unknown> | null;
  per_class_metrics: Array<{
    class_label: string;
    display_name: string;
    precision: number;
    recall: number;
    f1_score: number;
    support: number;
  }>;
  confusion_matrix: {
    labels: string[];
    matrix: number[][] | null;
  };
  training_histories: Record<
    string,
    Array<{ epoch: number; train_loss: number; val_loss: number; val_macro_f1: number }>
  >;
  artifacts_available: {
    confusion_matrix_png: boolean;
    gradcam_gallery_png: boolean;
  };
  disclosures: string[];
}

// Phase II — Multi-Agent Contracts
export interface SymptomQuestionnaire {
  symptom_duration?: string | null;
  pain?: boolean | null;
  swelling?: boolean | null;
  bleeding?: boolean | null;
  discharge?: boolean | null;
  recent_injury?: boolean | null;
  rapid_changes?: boolean | null;
  fever?: boolean | null;
  relevant_medical_history?: string | null;
}

export interface AgentEventStreamItem {
  event_id: string;
  screening_id: string;
  workflow_run_id: string;
  execution_id?: string | null;
  trace_id?: string | null;
  sequence_number: number;
  agent_id: string;
  agent_name: string;
  event_type: string;
  status: string;
  message: string;
  duration_ms?: number | null;
  timestamp: string;
  safe_public_metadata?: Record<string, unknown>;
}

export interface CitationItem {
  source_id: string;
  title: string;
  organization: string;
  source_url: string;
  publication_date?: string | null;
  content_version: string;
  review_status: string;
}

export interface KnowledgeAgentOutput {
  knowledge_status: "AVAILABLE" | "KNOWLEDGE_UNAVAILABLE" | "UNCERTAIN_SUPPRESSED";
  condition_name?: string | null;
  canonical_class?: string | null;
  educational_summary?: string | null;
  possible_causes: string[];
  common_symptoms: string[];
  risk_factors: string[];
  general_precautions: string[];
  consultation_guidance?: string | null;
  citations: CitationItem[];
  retrieved_excerpts: string[];
  evidence_version: string;
  review_status: string;
  limitations: string;
}

export interface ScreeningGuidanceOutput {
  guidance_status: "GUIDANCE_AVAILABLE" | "INSUFFICIENT_INFORMATION" | "RESEARCH_FALLBACK";
  consultation_recommendation: string;
  attention_category:
    | "GENERAL_PROFESSIONAL_REVIEW"
    | "PROMPT_PROFESSIONAL_REVIEW"
    | "URGENT_MEDICAL_ATTENTION"
    | "INSUFFICIENT_INFORMATION"
    | "RETAKE_REQUIRED";
  rule_ids_applied: string[];
  evidence_references: string[];
  reported_symptoms_considered: string[];
  missing_information: string[];
  safety_warnings: string[];
  uncertainty_disclosure?: string | null;
  screening_rule_version: string;
}

export interface ReportAgentOutput {
  report_status: "READY" | "PARTIAL" | "FAILED";
  report_id?: string | null;
  report_version: string;
  pdf_reference?: string | null;
  json_reference?: string | null;
  report_checksum?: string | null;
  included_sections: string[];
  unavailable_sections: string[];
  generation_duration_ms: number;
}

export interface WorkflowAgentRecord {
  execution_id: string;
  agent_key: string;
  agent_name: string;
  agent_version: string;
  status: string;
  duration_ms: number | null;
  retry_count: number;
  error_code?: string | null;
  warnings: string[];
  errors: string[];
  evidence_references: string[];
  output?: Record<string, unknown> | null;
  started_at?: string | null;
  completed_at?: string | null;
}

export interface WorkflowDetail {
  workflow_run_id: string;
  screening_id: string;
  workflow_version: string;
  status: string;
  trace_id: string;
  started_at?: string | null;
  completed_at?: string | null;
  duration_ms?: number | null;
  retry_count: number;
  checkpoint_version: number;
  state?: {
    quality_result?: Record<string, unknown> | null;
    classification_result?: Record<string, unknown> | null;
    explainability_result?: Record<string, unknown> | null;
    knowledge_result?: KnowledgeAgentOutput | null;
    screening_guidance_result?: ScreeningGuidanceOutput | null;
    report_result?: ReportAgentOutput | null;
    completed_agents?: string[];
    skipped_agents?: string[];
    failed_agents?: string[];
    warnings?: string[];
  } | null;
  agents: WorkflowAgentRecord[];
}
