/**
 * Shared TypeScript contracts mirroring the FastAPI `/api/v1` schemas.
 */

export type EscalationLevel = "none" | "clinician_review" | "emergency";
export type UserRole = "health_worker" | "clinical_admin";

export interface AuthUser {
  email: string;
  full_name: string;
  role: UserRole;
}

export interface AuthSession {
  access_token: string;
  token_type: string;
  user: AuthUser;
}

export interface ActiveProviders {
  llm: string;
  embedding: string;
  asr: string;
  tts: string;
  asr_client_side: boolean;
  tts_client_side: boolean;
}

export interface ApiEnvelope<T> {
  status: "success" | "error";
  message: string;
  data: T | null;
}

export interface HealthData {
  app_name: string;
  version: string;
  environment: string;
  providers: ActiveProviders;
}

export interface GuidelineDocumentSummary {
  document_id: string;
  guideline_title: string;
  chunk_count: number;
  page_count: number;
}

export interface IngestResult {
  document_id: string;
  guideline_title: string;
  pages_processed: number;
  chunks_created: number;
}

export interface Citation {
  label: string;
  chunk_id: string;
  document_id: string;
  guideline_title: string;
  page_number: number;
  section: string;
  excerpt: string;
}

export interface SafetyAssessment {
  requires_escalation: boolean;
  level: EscalationLevel;
  banner_title: string | null;
  banner_message: string | null;
  matched_triggers: string[];
}

export interface DecisionSupportResponse {
  question: string;
  answer: string;
  citations: Citation[];
  grounded: boolean;
  refused: boolean;
  safety: SafetyAssessment;
  transcript_warning: string | null;
  provider: string | null;
  model: string | null;
}

export interface CachedGuidanceEntry {
  id: string;
  cachedAt: string;
  response: DecisionSupportResponse;
}
