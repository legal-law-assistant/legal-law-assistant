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

const DIRECT_API_BASE =
  (process.env.NEXT_PUBLIC_API_URL || '').replace(/\/+$/, '') ||
  'https://legal-law-assistant-api.vercel.app';

export const API_BASE =
  typeof window !== 'undefined' &&
  window.location.hostname.endsWith('.vercel.app') &&
  window.location.hostname !== 'legal-law-assistant-web.vercel.app'
    ? '/backend-proxy'
    : DIRECT_API_BASE;
const TOKEN_KEY = 'legal_ai_access_token';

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
    document_id: c.document_id ?? null,
    version_id: c.version_id ?? null,
    chunk_id: c.chunk_id ?? null,
    document_name: c.document_name,
    document_number: c.document_number ?? null,
    article: c.article ?? null,
    clause: c.clause ?? null,
    point: c.point ?? null,
    issue_date: c.issue_date ?? null,
    effective_date: c.effective_date ?? null,
    evidence: c.excerpt || '',
    quoted_text: c.excerpt || null,
    source_url: c.url ?? null,
    validation_status: mapTeamCitationStatus(c.validation_status),
  }));
  const mappedStatus = mapTeamCitationStatus(res.citation_status);
  const actualMode = res.app_mode === 'live' ? 'live' : 'demo';
  const actualIsMock = typeof res.is_mock === 'boolean' ? res.is_mock : actualMode !== 'live';
  const actualAttempts = typeof res.self_correction_attempts === 'number' ? res.self_correction_attempts : 0;
  return {
    request_id: res.request_id,
    conversation_id: res.conversation_id ?? conversationId,
    question,
    as_of_date: res.as_of_date ?? null,
    answer: res.answer,
    conclusion: res.answer,
    explanation: '',
    limitations: res.limitations || [],
    analysis: [],
    citations: mappedCitations,
    citation_status: mappedStatus,
    verification_label: res.citation_status || 'NOT_VALIDATED',
    self_correction: {
      attempts: actualAttempts,
      performed: actualAttempts > 0,
      max_attempts: actualAttempts,
      steps: [],
    },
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
    is_mock: actualIsMock,
    app_mode: actualMode,
    processing_time_ms: elapsedMs,
  };
}

export type RuntimeHealthState = 'live' | 'degraded' | 'demo' | 'offline';

export function deriveRuntimeHealthState(
  status: SystemStatusResponse | null | undefined,
  backendOnline: boolean
): RuntimeHealthState {
  if (!backendOnline || !status) return 'offline';
  if (status.app_mode !== 'live') return 'demo';
  const dbOk = status.database?.status === 'online';
  const ragOk = status.rag?.status === 'online' || status.qdrant?.status === 'online';
  // Trên serverless worker mới khởi động, llm.status='configured' (chưa có lỗi) -> hợp lệ để hoạt động LIVE;
  // nếu LLM lỗi thật ('degraded' / 'not_configured') vẫn báo 'degraded' trung thực.
  const llmOk = status.llm?.status === 'online' || status.llm?.status === 'configured';
  if (dbOk && ragOk && llmOk) return 'live';
  return 'degraded';
}

function getStoredToken(): string {
  if (typeof window === 'undefined') return '';
  return window.localStorage.getItem(TOKEN_KEY) || '';
}

export function hasStoredToken(): boolean {
  return Boolean(getStoredToken());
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

export class ApiClientError extends Error {
  status?: number;
  isNetworkError?: boolean;
  isTimeout?: boolean;
  isAborted?: boolean;

  constructor(
    message: string,
    opts?: { status?: number; isNetworkError?: boolean; isTimeout?: boolean; isAborted?: boolean }
  ) {
    super(message);
    this.name = opts?.isAborted ? 'AbortError' : 'ApiClientError';
    this.status = opts?.status;
    this.isNetworkError = opts?.isNetworkError;
    this.isTimeout = opts?.isTimeout;
    this.isAborted = opts?.isAborted;
  }
}

export function extractErrorMessage(payload: unknown, status: number): string {
  const fallbackByStatus: Record<number, string> = {
    400: 'Yêu cầu không hợp lệ. Vui lòng kiểm tra lại thông tin đã nhập.',
    401: 'Phiên đăng nhập đã hết hạn hoặc bạn chưa đăng nhập. Vui lòng đăng nhập lại.',
    403: 'Bạn không có quyền thực hiện thao tác này.',
    404: 'Không tìm thấy dữ liệu hoặc văn bản pháp luật được yêu cầu.',
    422: 'Dữ liệu nhập không đúng định dạng (kiểm tra độ dài tối đa 2.000 ký tự hoặc ngày YYYY-MM-DD).',
    429: 'Hệ thống đang nhận quá nhiều yêu cầu. Vui lòng chờ vài giây rồi thử lại.',
    500: 'Lỗi xử lý nội bộ trên máy chủ. Vui lòng thử lại sau.',
    503: 'Dịch vụ tạm thời quá tải hoặc đang bảo trì. Vui lòng thử lại sau.',
  };

  if (payload && typeof payload === 'object') {
    const detail = (payload as Record<string, unknown>).detail;
    if (typeof detail === 'string' && detail.trim()) {
      return detail.trim();
    }
    if (Array.isArray(detail) && detail.length > 0) {
      const parts = detail
        .map((item) => {
          if (typeof item === 'string') return item;
          if (item && typeof item === 'object') {
            const msg = (item as Record<string, unknown>).msg;
            return typeof msg === 'string' ? msg : '';
          }
          return '';
        })
        .filter(Boolean);
      if (parts.length > 0) return parts.join('; ');
    }
    const msg = (payload as Record<string, unknown>).message;
    if (typeof msg === 'string' && msg.trim()) return msg.trim();
  }
  return fallbackByStatus[status] || `Lỗi máy chủ (HTTP ${status}). Vui lòng thử lại.`;
}

export async function apiFetch<T>(
  path: string,
  init?: RequestInit & { timeoutMs?: number; retries?: number }
): Promise<T> {
  const method = (init?.method || 'GET').toUpperCase();
  const maxRetries = method === 'GET' ? (init?.retries ?? 2) : 0;
  const retryDelays = [1500, 3500];

  for (let attempt = 0; attempt <= maxRetries; attempt++) {
    try {
      return await _apiFetchOnce<T>(path, init);
    } catch (err: any) {
      const isTransient =
        err instanceof ApiClientError &&
        !err.isAborted &&
        (err.isNetworkError || err.isTimeout || err.status === 502 || err.status === 503 || err.status === 504);
      if (!isTransient || attempt >= maxRetries || init?.signal?.aborted) {
        throw err;
      }
      const delayMs = retryDelays[Math.min(attempt, retryDelays.length - 1)];
      await new Promise<void>((resolve) => {
        const id = setTimeout(resolve, delayMs);
        if (init?.signal) {
          init.signal.addEventListener('abort', () => {
            clearTimeout(id);
            resolve();
          }, { once: true });
        }
      });
      if (init?.signal?.aborted) {
        throw new ApiClientError('Yêu cầu đã bị hủy.', { isAborted: true });
      }
    }
  }
  throw new ApiClientError('Không thể kết nối tới máy chủ tra cứu.', { isNetworkError: true });
}

async function _apiFetchOnce<T>(
  path: string,
  init?: RequestInit & { timeoutMs?: number }
): Promise<T> {
  const isFormData = typeof FormData !== 'undefined' && init?.body instanceof FormData;
  const token = getStoredToken();
  const baseHeaders: Record<string, string> = isFormData ? {} : { 'Content-Type': 'application/json' };
  if (token) {
    baseHeaders['Authorization'] = `Bearer ${token}`;
  } else if (typeof window !== 'undefined') {
    const gKey = 'legal_ai_guest_session_id';
    let guestId = window.sessionStorage.getItem(gKey);
    if (!guestId) {
      guestId =
        typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function'
          ? crypto.randomUUID()
          : `guest-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
      window.sessionStorage.setItem(gKey, guestId);
    }
    baseHeaders['X-Guest-Session'] = guestId;
  }

  const method = (init?.method || 'GET').toUpperCase();
  // Không hạ timeout xuống 10s (bảo toàn ngân sách exact_evidence >=12s cho Agent/Gemini)
  const timeoutMs = init?.timeoutMs ?? (method === 'POST' ? 90000 : 25000);
  const controller = new AbortController();
  let timedOut = false;

  const externalSignal = init?.signal;
  const onExternalAbort = () => controller.abort();
  if (externalSignal) {
    if (externalSignal.aborted) {
      throw new ApiClientError('Yêu cầu đã bị hủy.', { isAborted: true });
    }
    externalSignal.addEventListener('abort', onExternalAbort, { once: true });
  }

  const timer =
    typeof window !== 'undefined'
      ? window.setTimeout(() => {
          timedOut = true;
          controller.abort();
        }, timeoutMs)
      : null;

  try {
    const res = await fetch(`${API_BASE}${path}`, {
      ...init,
      signal: controller.signal,
      headers: { ...baseHeaders, ...(init?.headers as Record<string, string> | undefined) },
    });
    if (!res.ok) {
      const errBody = await res.json().catch(() => null);
      throw new ApiClientError(extractErrorMessage(errBody, res.status), { status: res.status });
    }
    return await res.json();
  } catch (err: any) {
    if (err instanceof ApiClientError) throw err;
    if (timedOut) {
      throw new ApiClientError(
        'Hết thời gian chờ phản hồi từ máy chủ. Bạn có thể bấm Thử lại.',
        { isTimeout: true }
      );
    }
    if (err?.name === 'AbortError' || externalSignal?.aborted) {
      throw new ApiClientError('Yêu cầu đã bị hủy.', { isAborted: true });
    }
    throw new ApiClientError(
      'Không thể kết nối tới máy chủ tra cứu (lỗi mạng). Vui lòng kiểm tra kết nối và thử lại.',
      { isNetworkError: true }
    );
  } finally {
    if (timer !== null) window.clearTimeout(timer);
    if (externalSignal) externalSignal.removeEventListener('abort', onExternalAbort);
  }
}

export const legalApi = {
  // Auth
  login: (identifier: string, password: string) =>
    apiFetch<{ access_token: string; user: UserProfile }>('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ identifier, password }),
    }),
  register: (payload: { username: string; email: string; full_name: string; password: string }) =>
    apiFetch<{ access_token: string; user: UserProfile }>('/api/auth/register', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  logout: () => apiFetch('/api/auth/logout', { method: 'POST' }),
  getMe: () => apiFetch<UserProfile>('/api/auth/me'),

  // System & Stats
  getStatus: (signal?: AbortSignal) => apiFetch<SystemStatusResponse>('/api/status', { signal }),
  getStatistics: () => apiFetch<any>('/api/statistics'),
  getAdminDashboard: () => apiFetch<any>('/api/admin/dashboard'),
  getAdminUsers: () => apiFetch<UserProfile[]>('/api/admin/users'),
  getAdminActivityLogs: (limit = 100) => apiFetch<any[]>(`/api/admin/activity-logs?limit=${limit}`),
  getAdminConfig: () => apiFetch<any>('/api/admin/system-config'),
  getAdminTestResults: () => apiFetch<any[]>('/api/admin/test-results'),
  getAdminQueries: (params = '') => apiFetch<AdminQueryListItem[]>(`/api/admin/queries${params}`),
  getAdminQueryDetail: (requestId: string) =>
    apiFetch<AdminQueryDetailResponse>(`/api/admin/queries/${encodeURIComponent(requestId)}`),

  // Chat qua endpoint thực tế POST /api/v1/ask (giữ nguyên Supabase FTS + CitationValidator + lưu lịch sử & as_of_date)
  chat: async (
    question: string,
    conversationId: string | null = null,
    _simulateSelfCorrection = false,
    asOfDate: string | null = null,
    signal?: AbortSignal,
    requestId?: string | null
  ): Promise<ChatResponse> => {
    const cleanDate = asOfDate?.trim() || null;
    if (cleanDate && !/^\d{4}-\d{2}-\d{2}$/.test(cleanDate)) {
      throw new Error('Ngày hiệu lực không hợp lệ. Vui lòng chọn đúng định dạng YYYY-MM-DD.');
    }
    const effectiveRequestId =
      requestId?.trim() ||
      (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function'
        ? crypto.randomUUID()
        : `req-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`);
    const started = typeof performance !== 'undefined' ? performance.now() : Date.now();
    const res = await apiFetch<TeamAskResponse>('/api/v1/ask', {
      method: 'POST',
      signal,
      body: JSON.stringify({
        question,
        conversation_id: conversationId || null,
        as_of_date: cleanDate,
        request_id: effectiveRequestId,
      }),
    });
    const elapsed = Math.round(
      (typeof performance !== 'undefined' ? performance.now() : Date.now()) - started
    );
    const mapped = mapTeamAskToChatResponse(res, question, res.conversation_id ?? conversationId, elapsed);
    if ((res as any).history_saved === false) {
      mapped.limitations = [
        ...(mapped.limitations || []),
        (res as any).history_save_error || 'Không thể lưu lịch sử vào cơ sở dữ liệu.',
      ];
    }
    return mapped;
  },
  getConversations: (search?: string) =>
    !getStoredToken()
      ? Promise.resolve([] as ConversationSummary[])
      : apiFetch<ConversationSummary[]>(
          `/api/chat/conversations${search ? `?search=${encodeURIComponent(search)}` : ''}`
        ),
  getConversationMessages: (conversationId: string) =>
    apiFetch<ChatResponse[]>(`/api/chat/conversations/${encodeURIComponent(conversationId)}`),
  deleteConversation: (conversationId: string) =>
    apiFetch(`/api/chat/conversations/${encodeURIComponent(conversationId)}`, { method: 'DELETE' }),
  getHistory: (search?: string) =>
    !getStoredToken()
      ? Promise.resolve([] as HistorySummary[])
      : apiFetch<HistorySummary[]>(`/api/history${search ? `?search=${encodeURIComponent(search)}` : ''}`),
  getHistoryDetail: (id: string) => apiFetch<ChatResponse>(`/api/history/${id}`),
  deleteHistory: (id: string) => apiFetch(`/api/history/${id}`, { method: 'DELETE' }),

  // Saved Items
  getSaved: (itemType?: string) =>
    apiFetch<any[]>(`/api/saved${itemType ? `?item_type=${itemType}` : ''}`),
  createSaved: (payload: any) =>
    apiFetch<any>('/api/saved', { method: 'POST', body: JSON.stringify(payload) }),
  deleteSaved: (id: string) => apiFetch(`/api/saved/${id}`, { method: 'DELETE' }),

  // Questions & Legal Documents
  getQuestions: (params = '', signal?: AbortSignal) =>
    apiFetch<QuestionsResponse>(`/api/questions${params}`, { signal }),
  getAllQuestions: async (signal?: AbortSignal): Promise<QuestionsResponse> => {
    const first = await apiFetch<QuestionsResponse>('/api/questions?page=1&page_size=100', { signal });
    const total = first.total_questions || first.items.length;
    if (first.items.length >= total || first.items.length === 0) {
      return first;
    }
    const totalPages = Math.ceil(total / 100);
    const restPages = Array.from({ length: Math.max(0, totalPages - 1) }, (_, idx) =>
      apiFetch<QuestionsResponse>(`/api/questions?page=${idx + 2}&page_size=100`, { signal })
    );
    const rest = await Promise.all(restPages);
    const allItems = [...first.items, ...rest.flatMap((r) => r.items || [])];
    return {
      ...first,
      page: 1,
      page_size: allItems.length,
      items: allItems,
    };
  },
  getCategories: () => apiFetch<any>('/api/questions/categories'),
  getDocuments: (params = '') => apiFetch<any>(`/api/documents${params}`),
  getLegalDocuments: (params = '', signal?: AbortSignal) =>
    apiFetch<LegalDocumentListResponse>(`/api/legal-documents${params}`, { signal }),
  getLegalDocumentDetail: (documentId: string) =>
    apiFetch<LegalDocumentSummary & { chunks: any[] }>(
      `/api/legal-documents/${encodeURIComponent(documentId)}`
    ),
  getLegalDocumentChunks: (documentId: string, params = '') => {
    const cleanParams = params.startsWith('?') ? params.slice(1) : params;
    const sp = new URLSearchParams(cleanParams);
    sp.set('document_id', documentId);
    return apiFetch<LegalDocumentChunksResponse>(`/api/legal-documents/chunks?${sp.toString()}`);
  },
  getLegalDocumentsStats: () => apiFetch<any>('/api/legal-documents/stats'),
  scanLegalDocuments: (autoIngest = true, allowUpdate = false) =>
    apiFetch<any>('/api/legal-documents/scan', {
      method: 'POST',
      body: JSON.stringify({ auto_ingest: autoIngest, allow_update: allowUpdate }),
    }),
  ingestLegalDocuments: (filePath: string | null = null, allowUpdate = false) =>
    apiFetch<any>('/api/legal-documents/ingest', {
      method: 'POST',
      body: JSON.stringify({ file_path: filePath, allow_update: allowUpdate }),
    }),
  uploadLegalFolder: (files: File[], allowUpdate = false) => {
    const fd = new FormData();
    files.forEach((f) => {
      const rel = (f as any).webkitRelativePath || f.name;
      fd.append('files', f, rel);
    });
    return apiFetch<any>(
      `/api/legal-documents/upload-folder?allow_update=${allowUpdate ? 'true' : 'false'}`,
      {
        method: 'POST',
        body: fd,
      }
    );
  },
  deleteLegalDocument: (documentId: string) =>
    apiFetch<any>(`/api/legal-documents/${encodeURIComponent(documentId)}`, { method: 'DELETE' }),

  // RAG, Agent, Citation, Evaluation
  ragSearch: (query: string, topK = 5, scoreThreshold = 0.2, asOfDate: string | null = null) =>
    apiFetch<RagSearchResponse>('/api/rag/search', {
      method: 'POST',
      body: JSON.stringify({
        query,
        top_k: topK,
        score_threshold: scoreThreshold,
        as_of_date: asOfDate || null,
      }),
    }),
  agentAnalyze: (question: string) =>
    apiFetch<AgentAnalyzeResponse>('/api/agent/analyze', {
      method: 'POST',
      body: JSON.stringify({ question }),
    }),
  getAgentStatus: () => apiFetch<any>('/api/agent/status'),
  getAgentLogs: () => apiFetch<any[]>('/api/agent/logs'),
  validateCitation: (payload: {
    claim: string;
    document_name?: string | null;
    document_number?: string | null;
    article?: string | null;
    clause?: string | null;
    evidence?: string | null;
  }) =>
    apiFetch<CitationValidateResponse>('/api/citations/validate', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  getCitations: (status?: string) =>
    apiFetch<any[]>(`/api/citations${status ? `?status=${status}` : ''}`),
  getCitationReport: (signal?: AbortSignal) =>
    apiFetch<CitationReportResponse>('/api/citations/report', { signal }),
  getEvaluationResults: () => apiFetch<any>('/api/evaluation/results'),
  runEvaluation: (sampleSize = 60) =>
    apiFetch<any>('/api/evaluation/run', {
      method: 'POST',
      body: JSON.stringify({ sample_size: sampleSize }),
    }),

  // Các endpoint chuẩn nhóm & health
  getHealth: () => apiFetch<{ status: string; service: string }>('/health'),
  askV1: (question: string, conversationId: string | null = null, asOfDate: string | null = null) =>
    apiFetch<TeamAskResponse>('/api/v1/ask', {
      method: 'POST',
      body: JSON.stringify({
        question,
        conversation_id: conversationId,
        as_of_date: asOfDate || null,
      }),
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
