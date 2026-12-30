export type CitationStatus = 'PASS' | 'FAIL' | 'NEEDS_REVIEW' | 'UNVERIFIED';
export type AppMode = 'demo' | 'live';
export type UserRole = 'user' | 'admin';

export interface UserProfile {
  id: string;
  username: string;
  email: string;
  full_name: string;
  role: UserRole;
  is_active: boolean;
  created_at: string;
  last_login_at?: string | null;
}

export interface LegalIssueItem {
  issue: string;
  legal_domain?: string | null;
  sub_query?: string | null;
}

export interface CitationChecks {
  document_exists?: boolean | null;
  number_valid?: boolean | null;
  structure_exists?: boolean | null;
  quote_matches?: boolean | null;
  supports_claim?: boolean | null;
  validity_verified?: boolean | null;
}

export interface CitationItem {
  claim?: string | null;
  chunk_id?: string | null;
  document_id?: string | null;
  version_id?: string | null;
  version_number?: number | null;
  document_name: string;
  document_title?: string | null;
  document_number?: string | null;
  issuing_authority?: string | null;
  issue_date?: string | null;
  chapter?: string | null;
  article?: string | null;
  clause?: string | null;
  point?: string | null;
  evidence: string;
  quoted_text?: string | null;
  source?: string | null;
  source_url?: string | null;
  effective_date?: string | null;
  expiry_date?: string | null;
  validity_status?: string | null;
  relevance_score?: number | null;
  validation_status: CitationStatus;
  support_status?: 'SUPPORTED' | 'UNSUPPORTED' | 'CONTRADICTED' | 'INSUFFICIENT_EVIDENCE';
  validation_reason?: string | null;
  checks?: CitationChecks | null;
}

export interface ValidationDetailItem {
  citation_index: number;
  document_title: string;
  document_number?: string | null;
  version_label?: string | null;
  location: string;
  validation_status: CitationStatus;
  support_status: string;
  validity_status: string;
  reason: string;
  checks: CitationChecks;
}

export interface ProcessingStepItem {
  step_number: number;
  stage: string;
  label: string;
  status: 'completed' | 'warning' | 'error' | 'pending';
  detail: string;
  duration_ms?: number | null;
}

export interface ProcessingStatusInfo {
  current_step: number;
  total_steps: number;
  overall_state: 'completed' | 'completed_with_warnings' | 'insufficient_evidence' | 'error';
  steps: ProcessingStepItem[];
}

export interface PipelineTraceStep {
  stage: string;
  label: string;
  status: 'done' | 'warning' | 'skipped' | 'error';
  detail: string;
  duration_ms?: number | null;
}

export interface SelfCorrectionStep {
  attempt: number;
  initial_status: CitationStatus;
  action: string;
  resulting_status: CitationStatus;
  detail: string;
}

export interface SelfCorrectionInfo {
  attempts: number;
  performed: boolean;
  max_attempts: number;
  steps: SelfCorrectionStep[];
}

export interface StructuredAnswerSections {
  issue_summary: string;
  legal_basis_summary: string;
  analysis_explanation: string;
  conclusion: string;
  reference_sources_note: string;
  citation_status_summary: string;
}

export interface ChatResponse {
  request_id: string;
  conversation_id?: string | null;
  question: string;
  as_of_date?: string | null;
  answer: string;
  conclusion: string;
  explanation: string;
  structured_sections?: StructuredAnswerSections;
  limitations: string[];
  analysis: LegalIssueItem[];
  citations: CitationItem[];
  citation_status: CitationStatus;
  verification_label: string;
  validation_details?: ValidationDetailItem[];
  self_correction: SelfCorrectionInfo;
  pipeline_trace?: PipelineTraceStep[];
  processing_status: ProcessingStatusInfo;
  disclaimer: string;
  is_mock: boolean;
  app_mode: AppMode;
  processing_time_ms: number;
  created_at?: string | null;
}

export interface HistorySummary {
  id: string;
  conversation_id?: string | null;
  question: string;
  answer_preview: string;
  citation_status: CitationStatus;
  citations_count: number;
  self_correction_performed: boolean;
  is_mock: boolean;
  app_mode: string;
  processing_time_ms: number;
  created_at: string;
}

export interface LegalChunkItem {
  chunk_id: string;
  document_id?: string | null;
  document_number?: string | null;
  document_title?: string | null;
  part?: string | null;
  chapter?: string | null;
  section?: string | null;
  article?: string | null;
  clause?: string | null;
  point?: string | null;
  content: string;
  source?: string | null;
  page_number?: number | null;
  effective_date?: string | null;
  chunk_index: number;
  needs_review: boolean;
}

export interface LegalDocumentSummary {
  document_id: string;
  title: string;
  domain?: string | null;
  document_number?: string | null;
  document_type?: string | null;
  issuing_authority?: string | null;
  issue_date?: string | null;
  effective_date?: string | null;
  expiry_date?: string | null;
  status?: string | null;
  source?: string | null;
  file_path: string;
  checksum: string;
  ingestion_date: string;
  updated_at?: string | null;
  current_version_id?: string | null;
  current_version_number?: number;
  version_count?: number;
  chunk_count: number;
  qdrant_sync_status: string;
  qdrant_synced_chunks: number;
  embedding_model?: string | null;
  qdrant_collection?: string | null;
  needs_review: boolean;
  review_note?: string | null;
  last_error?: string | null;
}

export interface LegalDocumentListResponse {
  loaded: boolean;
  total_documents: number;
  total_versions?: number;
  total_chunks: number;
  synced_documents: number;
  failed_documents: number;
  pending_files_in_dir: number;
  document_types: string[];
  issuing_authorities: string[];
  statuses?: string[];
  items: LegalDocumentSummary[];
  note: string;
}

export interface ChapterSummary {
  name: string;
  chunk_count: number;
}

export interface LegalDocumentChunksResponse {
  document_id: string;
  version_id?: string | null;
  version_number?: number | null;
  document_title: string;
  document_number?: string | null;
  total_chunks: number;
  page?: number;
  page_size?: number;
  has_more?: boolean;
  chapters?: ChapterSummary[];
  data_source?: string;
  is_fallback?: boolean;
  fallback_warning?: string | null;
  needs_review: boolean;
  items: LegalChunkItem[];
}

export interface RagSearchHit {
  chunk_id?: string | null;
  document_id?: string | null;
  version_id?: string | null;
  version_number?: number | null;
  document_name: string;
  document_number?: string | null;
  issuing_authority?: string | null;
  issue_date?: string | null;
  chapter?: string | null;
  article?: string | null;
  clause?: string | null;
  point?: string | null;
  content: string;
  relevance_score: number;
  effective_date?: string | null;
  expiry_date?: string | null;
  validity_status: string;
}

export interface RagSearchResponse {
  query: string;
  as_of_date?: string | null;
  qdrant_available: boolean;
  detail: string;
  total_hits: number;
  hits: RagSearchHit[];
}

export interface AgentAnalyzeResponse {
  question: string;
  detected_domain: string;
  issues: LegalIssueItem[];
  retrieval_queries: string[];
  needs_multi_document: boolean;
}

export interface CitationValidateResponse {
  claim: string;
  validation_status: CitationStatus;
  support_status: string;
  reason: string;
  overlap_ratio: number;
  checks: CitationChecks;
  matched_document_id?: string | null;
  matched_chunk_id?: string | null;
  matched_evidence?: string | null;
}

export interface CitationReportResponse {
  total_checked: number;
  valid_count: number;
  invalid_count: number;
  insufficient_count: number;
  needs_review_count: number;
  self_correction_runs: number;
  total_self_correction_attempts: number;
  pass_rate?: number | null;
  mock_count: number;
  live_count: number;
}

export interface QuestionItem {
  id: string;
  question_code?: string | null;
  domain: string;
  category_id: number;
  category_name: string;
  difficulty: string;
  question: string;
  source_file: string;
}

export interface QuestionCategory {
  id: number;
  name: string;
  domain: string;
  question_count: number;
}

export interface QuestionsResponse {
  loaded: boolean;
  source_file?: string | null;
  expected_categories: number;
  total_domains: number;
  total_categories: number;
  total_questions: number;
  domains: string[];
  difficulties: string[];
  page: number;
  page_size: number;
  items: QuestionItem[];
  note: string;
}

export interface ServiceHealthItem {
  name: string;
  status: 'online' | 'configured' | 'degraded' | 'offline' | 'not_configured' | 'demo';
  detail: string;
}

export interface SystemStatusResponse {
  app_name: string;
  software_version: string;
  app_mode: AppMode;
  database: ServiceHealthItem;
  qdrant: ServiceHealthItem;
  llm: ServiceHealthItem;
  rag: ServiceHealthItem;
  agent: ServiceHealthItem;
  citation_validator: ServiceHealthItem;
  question_bank_loaded: boolean;
  legal_corpus_loaded: boolean;
}

export interface ConversationSummary {
  conversation_id: string;
  title: string;
  last_question: string;
  last_answer_preview: string;
  message_count: number;
  latest_citation_status: CitationStatus;
  is_mock: boolean;
  updated_at: string;
}

export interface AdminQueryListItem {
  id: string;
  conversation_id?: string | null;
  user_id?: string | null;
  username?: string | null;
  question: string;
  answer_preview: string;
  citation_status: CitationStatus;
  citations_count: number;
  self_correction_performed: boolean;
  self_correction_attempts: number;
  overall_status: string;
  llm_model: string;
  error_message?: string | null;
  is_mock: boolean;
  app_mode: string;
  processing_time_ms: number;
  created_at: string;
}

export interface AdminQueryDetailResponse {
  request_id: string;
  user_id?: string | null;
  username?: string | null;
  llm_model: string;
  llm_status: string;
  error_message?: string | null;
  agent_overall_status: string;
  chat: ChatResponse;
  citation_records: any[];
}

// Hợp đồng API chuẩn nhóm (POST /api/v1/ask — khớp backend/schemas.py & agent/schemas.py)
export type TeamCitationStatus = 'NOT_VALIDATED' | 'VALID' | 'INVALID' | 'PARTIALLY_VALID';

export interface TeamAskCitation {
  document_id?: string | null;
  version_id?: string | null;
  chunk_id?: string | null;
  document_name: string;
  document_number?: string | null;
  article?: string | null;
  clause?: string | null;
  point?: string | null;
  url?: string | null;
  issue_date?: string | null;
  effective_date?: string | null;
  excerpt: string;
  validation_status: TeamCitationStatus;
}

export interface TeamAskResponse {
  answer: string;
  citations: TeamAskCitation[];
  citation_status: TeamCitationStatus;
  request_id: string;
  conversation_id?: string | null;
  as_of_date?: string | null;
  app_mode?: 'live' | 'demo' | 'degraded' | null;
  is_mock?: boolean | null;
  self_correction_attempts?: number;
  limitations?: string[];
}

export interface TeamIntegrationStatus {
  rag_module_connected: boolean;
  agent_langgraph_connected: boolean;
  hien_chunks_jsonl_count: number;
}
