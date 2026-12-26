import type {
  AdminQueryDetailResponse,
  AdminQueryListItem,
  AgentAnalyzeResponse,
  ChatResponse,
  CitationReportResponse,
  CitationStatus,
  CitationValidateResponse,
  ConversationSummary,
  HistorySummary,
  LegalDocumentChunksResponse,
  LegalDocumentListResponse,
  LegalDocumentSummary,
  QuestionsResponse,
  RagSearchResponse,
  SystemStatusResponse,
  TeamAskResponse,
  TeamCitationStatus,
  TeamIntegrationStatus,
  UserProfile,
} from '../types/legal';

export const API_BASE =
  (process.env.NEXT_PUBLIC_API_URL || '').replace(/\/+$/, '') ||
  'https://legal-law-assistant-api.vercel.app';
const TOKEN_KEY = 'legal_ai_access_token';

function unsupportedFeature<T = never>(feature: string): Promise<T> {
  return Promise.reject(
    new Error(`Chức năng chưa được hỗ trợ trên Backend hiện tại: ${feature}`)
  );
}

function mapTeamCitationStatus(status?: TeamCitationStatus | string | null): CitationStatus {
  switch (String(status || '').toUpperCase()) {
    case 'VALID':
      return 'PASS';
    case 'INVALID':
      return 'FAIL';
    case 'PARTIALLY_VALID':
      return 'NEEDS_REVIEW';
    default:
      return 'UNVERIFIED';
  }
}

function mapTeamAskToChatResponse(
  res: TeamAskResponse,
  question: string,
  conversationId: string | null,
  elapsedMs: number
): ChatResponse {
  const mappedCitations = (res.citations || []).map((c) => ({
    document_name: c.document_name,
    document_number: c.document_number ?? null,
    article: c.article ?? null,
    clause: c.clause ?? null,
    point: c.point ?? null,
    evidence: c.excerpt || '',
    quoted_text: c.excerpt || null,
    source_url: c.url ?? null,
    validation_status: mapTeamCitationStatus(c.validation_status),
  }));
  const mappedStatus = mapTeamCitationStatus(res.citation_status);
  return {
    request_id: res.request_id,
    conversation_id: conversationId,
    question,
    answer: res.answer,
    conclusion: res.answer,
    explanation: '',
    limitations: [],
    analysis: [],
    citations: mappedCitations,
    citation_status: mappedStatus,
    verification_label: res.citation_status || 'NOT_VALIDATED',
    self_correction: { attempts: 0, performed: false, max_attempts: 0, steps: [] },
    processing_status: {
      current_step: 1,
      total_steps: 1,
      overall_state: mappedStatus === 'FAIL' ? 'completed_with_warnings' : 'completed',
      steps: [
        {
          step_number: 1,
          stage: 'ask_v1',
          label: 'POST /api/v1/ask',
          status: mappedStatus === 'FAIL' ? 'warning' : 'completed',
          detail: `citation_status=${res.citation_status || 'NOT_VALIDATED'}`,
          duration_ms: elapsedMs,
        },
      ],
    },
    disclaimer: 'Thông tin chỉ mang tính tham khảo; đối chiếu văn bản gốc khi áp dụng.',
    is_mock: false,
    app_mode: 'live',
    processing_time_ms: elapsedMs,
  };
}

function getStoredToken(): string {
  if (typeof window === 'undefined') return '';
  return window.localStorage.getItem(TOKEN_KEY) || '';
}

export function setAuthToken(token: string) {
  if (typeof window !== 'undefined') {
    window.localStorage.setItem(TOKEN_KEY, token);
  }
}

export function clearAuthToken() {
  if (typeof window !== 'undefined') {
    window.localStorage.removeItem(TOKEN_KEY);
  }
}

export async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const isFormData = typeof FormData !== 'undefined' && init?.body instanceof FormData;
  const token = getStoredToken();
  const baseHeaders: Record<string, string> = isFormData ? {} : { 'Content-Type': 'application/json' };
  if (token) baseHeaders['Authorization'] = `Bearer ${token}`;

  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: { ...baseHeaders, ...(init?.headers as Record<string, string> | undefined) },
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `API Error ${res.status}`);
  }
  return res.json();
}

export const legalApi = {
  // Auth (Backend hiện chưa hỗ trợ trên Vercel)
  login: (_identifier: string, _password: string) =>
    unsupportedFeature<{ access_token: string; user: UserProfile }>('Đăng nhập (/api/auth/login)'),
  register: (_payload: { username: string; email: string; full_name: string; password: string }) =>
    unsupportedFeature<{ access_token: string; user: UserProfile }>('Đăng ký (/api/auth/register)'),
  logout: () => unsupportedFeature('Đăng xuất (/api/auth/logout)'),
  getMe: () => unsupportedFeature<UserProfile>('Thông tin tài khoản (/api/auth/me)'),

  // System & Stats (Backend hiện chưa hỗ trợ các endpoint quản trị chi tiết)
  getStatus: () => unsupportedFeature<SystemStatusResponse>('Trạng thái hệ thống (/api/status)'),
  getStatistics: () => unsupportedFeature<any>('Thống kê hệ thống (/api/statistics)'),
  getAdminDashboard: () => unsupportedFeature<any>('Admin Dashboard (/api/admin/dashboard)'),
  getAdminUsers: () => unsupportedFeature<UserProfile[]>('Quản lý người dùng (/api/admin/users)'),
  getAdminActivityLogs: (_limit = 100) =>
    unsupportedFeature<any[]>('Nhật ký hoạt động (/api/admin/activity-logs)'),
  getAdminConfig: () => unsupportedFeature<any>('Cấu hình hệ thống (/api/admin/system-config)'),
  getAdminTestResults: () => unsupportedFeature<any[]>('Kết quả test (/api/admin/test-results)'),
  getAdminQueries: (_params = '') =>
    unsupportedFeature<AdminQueryListItem[]>('Danh sách truy vấn (/api/admin/queries)'),
  getAdminQueryDetail: (_requestId: string) =>
    unsupportedFeature<AdminQueryDetailResponse>('Chi tiết truy vấn (/api/admin/queries/{id})'),

  // Chat qua endpoint thực tế POST /api/v1/ask
  chat: async (
    question: string,
    conversationId: string | null = null,
    _simulateSelfCorrection = false,
    _asOfDate: string | null = null
  ): Promise<ChatResponse> => {
    const started = typeof performance !== 'undefined' ? performance.now() : Date.now();
    const res = await apiFetch<TeamAskResponse>('/api/v1/ask', {
      method: 'POST',
      body: JSON.stringify({
        question,
        conversation_id: conversationId || null,
      }),
    });
    const elapsed = Math.round(
      (typeof performance !== 'undefined' ? performance.now() : Date.now()) - started
    );
    return mapTeamAskToChatResponse(res, question, conversationId, elapsed);
  },
  getConversations: (_search?: string) =>
    unsupportedFeature<ConversationSummary[]>('Lịch sử hội thoại (/api/chat/conversations)'),
  getConversationMessages: (_conversationId: string) =>
    unsupportedFeature<ChatResponse[]>('Chi tiết hội thoại (/api/chat/conversations/{id})'),
  deleteConversation: (_conversationId: string) =>
    unsupportedFeature('Xóa hội thoại (/api/chat/conversations/{id})'),
  getHistory: (_search?: string) =>
    unsupportedFeature<HistorySummary[]>('Lịch sử tra cứu (/api/history)'),
  getHistoryDetail: (_id: string) =>
    unsupportedFeature<ChatResponse>('Chi tiết lịch sử (/api/history/{id})'),
  deleteHistory: (_id: string) => unsupportedFeature('Xóa lịch sử (/api/history/{id})'),

  // Saved Items (chưa hỗ trợ)
  getSaved: (_itemType?: string) => unsupportedFeature<any[]>('Mục đã lưu (/api/saved)'),
  createSaved: (_payload: any) => unsupportedFeature<any>('Lưu mục (/api/saved)'),
  deleteSaved: (_id: string) => unsupportedFeature('Xóa mục đã lưu (/api/saved/{id})'),

  // Questions & Legal Documents (chưa hỗ trợ trên Vercel)
  getQuestions: (_params = '') =>
    unsupportedFeature<QuestionsResponse>('Ngân hàng câu hỏi (/api/questions)'),
  getAllQuestions: () =>
    unsupportedFeature<QuestionsResponse>('Ngân hàng câu hỏi (/api/questions)'),
  getCategories: () => unsupportedFeature<any>('Danh mục câu hỏi (/api/questions/categories)'),
  getDocuments: (_params = '') => unsupportedFeature<any>('Tài liệu (/api/documents)'),
  getLegalDocuments: (_params = '') =>
    unsupportedFeature<LegalDocumentListResponse>('Văn bản pháp luật (/api/legal-documents)'),
  getLegalDocumentDetail: (_documentId: string) =>
    unsupportedFeature<LegalDocumentSummary & { chunks: any[] }>(
      'Chi tiết văn bản (/api/legal-documents/{id})'
    ),
  getLegalDocumentChunks: (_documentId: string, _params = '') =>
    unsupportedFeature<LegalDocumentChunksResponse>(
      'Chunks văn bản (/api/legal-documents/{id}/chunks)'
    ),
  getLegalDocumentsStats: () =>
    unsupportedFeature<any>('Thống kê văn bản (/api/legal-documents/stats)'),
  scanLegalDocuments: (_autoIngest = true, _allowUpdate = false) =>
    unsupportedFeature<any>('Quét văn bản (/api/legal-documents/scan)'),
  ingestLegalDocuments: (_filePath: string | null = null, _allowUpdate = false) =>
    unsupportedFeature<any>('Nạp văn bản (/api/legal-documents/ingest)'),
  uploadLegalFolder: (_files: File[], _allowUpdate = false) =>
    unsupportedFeature<any>('Tải thư mục văn bản (/api/legal-documents/upload-folder)'),
  deleteLegalDocument: (_documentId: string) =>
    unsupportedFeature<any>('Xóa văn bản (/api/legal-documents/{id})'),

  // RAG, Agent, Citation, Evaluation (chưa hỗ trợ endpoint lẻ trên Vercel)
  ragSearch: (_query: string, _topK = 5, _scoreThreshold = 0.2, _asOfDate: string | null = null) =>
    unsupportedFeature<RagSearchResponse>('Tìm kiếm RAG (/api/rag/search)'),
  agentAnalyze: (_question: string) =>
    unsupportedFeature<AgentAnalyzeResponse>('Phân tích Agent (/api/agent/analyze)'),
  getAgentStatus: () => unsupportedFeature<any>('Trạng thái Agent (/api/agent/status)'),
  getAgentLogs: () => unsupportedFeature<any[]>('Nhật ký Agent (/api/agent/logs)'),
  validateCitation: (_payload: {
    claim: string;
    document_name?: string | null;
    document_number?: string | null;
    article?: string | null;
    clause?: string | null;
    evidence?: string | null;
  }) => unsupportedFeature<CitationValidateResponse>('Kiểm tra trích dẫn (/api/citations/validate)'),
  getCitations: (_status?: string) => unsupportedFeature<any[]>('Danh sách trích dẫn (/api/citations)'),
  getCitationReport: () =>
    unsupportedFeature<CitationReportResponse>('Báo cáo trích dẫn (/api/citations/report)'),
  getEvaluationResults: () =>
    unsupportedFeature<any>('Kết quả đánh giá (/api/evaluation/results)'),
  runEvaluation: (_sampleSize = 60) =>
    unsupportedFeature<any>('Chạy đánh giá (/api/evaluation/run)'),

  // Các endpoint THẬT đang tồn tại trên Vercel OpenAPI
  getHealth: () => apiFetch<{ status: string; service: string }>('/health'),
  askV1: (question: string, conversationId: string | null = null) =>
    apiFetch<TeamAskResponse>('/api/v1/ask', {
      method: 'POST',
      body: JSON.stringify({ question, conversation_id: conversationId }),
    }),
  getIntegrationStatus: () => apiFetch<TeamIntegrationStatus>('/api/v1/integration-status'),
  getQdrantDocuments: (domain?: string) =>
    apiFetch<any>(
      `/api/v1/qdrant/documents${domain ? `?domain=${encodeURIComponent(domain)}` : ''}`
    ),
  getTeamDataSummary: () => apiFetch<any>('/api/v1/team-data/summary'),
  getTeamCatalog: () => apiFetch<{ total: number; items: any[] }>('/api/v1/team-data/catalog'),
  getTeamEvalQuestions: (category?: string, domain?: string) => {
    const qs = new URLSearchParams();
    if (category) qs.set('category', category);
    if (domain) qs.set('domain', domain);
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return apiFetch<{ total: number; items: any[] }>(`/api/v1/team-data/eval-questions${suffix}`);
  },
};
