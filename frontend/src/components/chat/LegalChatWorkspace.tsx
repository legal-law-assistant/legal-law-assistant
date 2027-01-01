'use client';

import { useEffect, useRef, useState } from 'react';
import Link from 'next/link';
import {
  AlertTriangle,
  ArrowUp,
  BookOpen,
  Calendar,
  Check,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Copy,
  Globe,
  LogIn,
  LogOut,
  Menu,
  MessageSquarePlus,
  PanelLeftClose,
  PanelLeftOpen,
  Presentation,
  Scale,
  Search,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Trash2,
  User,
  X,
  XCircle,
} from 'lucide-react';
import {
  clearAuthToken,
  deriveRuntimeHealthState,
  hasStoredToken,
  legalApi,
  setAuthToken,
  type RuntimeHealthState,
} from '../../services/api';
import type {
  ChatResponse,
  ConversationSummary,
  QuestionItem,
  UserProfile,
} from '../../types/legal';
import { SourceDocumentModal } from '../world/SourceDocumentModal';

interface LegalChatWorkspaceProps {
  initialQuestion?: string;
  initialDomain?: string;
  initialResult?: ChatResponse | null;
  embeddedInWorld?: boolean;
  onSwitchMode?: (mode: 'explore' | 'app' | 'presentation') => void;
}

const STARTER_QUESTIONS = [
  'Uống rượu bia khi lái xe bị phạt bao nhiêu?',
  'Công ty nợ lương thì tôi phải làm gì?',
  'Nghỉ việc không báo trước có bị phạt không?',
  'Thử việc tối đa bao nhiêu ngày?',
  'Học sinh tiểu học trường công lập có phải đóng học phí không?',
  'Điều kiện kết hôn theo Luật Hôn nhân và gia đình là gì?',
];

function renderInlineBold(text: string) {
  const parts = text.split(/(\*\*[^*]+\*\*)/g);
  if (parts.length === 1) return text;
  return parts.map((part, idx) =>
    part.startsWith('**') && part.endsWith('**') && part.length > 4 ? (
      <strong key={idx} className="font-semibold text-slate-900">
        {part.slice(2, -2)}
      </strong>
    ) : (
      <span key={idx}>{part}</span>
    )
  );
}

function formatDirectAnswerContent(text: string) {
  const lines = text.split('\n');
  const blocks: JSX.Element[] = [];
  let i = 0;

  while (i < lines.length) {
    const line = lines[i];
    if (line.trim().startsWith('|') && i + 1 < lines.length && lines[i + 1].trim().startsWith('|')) {
      const tableLines: string[] = [];
      while (i < lines.length && lines[i].trim().startsWith('|')) {
        tableLines.push(lines[i].trim());
        i += 1;
      }
      const rows = tableLines
        .filter((l) => !/^\|[\s:-]+\|/.test(l))
        .map((l) =>
          l
            .replace(/^\|/, '')
            .replace(/\|$/, '')
            .split('|')
            .map((cell) => cell.trim())
        );
      if (rows.length > 0) {
        const [header, ...bodyRows] = rows;
        blocks.push(
          <div key={`tbl-${i}`} className="overflow-x-auto my-2 rounded-xl border border-slate-200">
            <table className="w-full text-left text-xs sm:text-sm border-collapse">
              <thead className="bg-slate-100 text-[#0F2544] font-semibold">
                <tr>
                  {header.map((h, idx) => (
                    <th key={idx} className="px-3 py-2 border-b border-slate-200">
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {bodyRows.map((r, rIdx) => (
                  <tr key={rIdx} className="border-b border-slate-100 last:border-b-0">
                    {r.map((cell, cIdx) => (
                      <td key={cIdx} className="px-3 py-2 text-slate-700">
                        {cell}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        );
        continue;
      }
    }

    if (line.trim() === '') {
      blocks.push(<div key={`sp-${i}`} className="h-2" />);
    } else {
      blocks.push(
        <p key={`p-${i}`} className="text-[14px] sm:text-[15px] text-slate-800 leading-relaxed">
          {renderInlineBold(line)}
        </p>
      );
    }
    i += 1;
  }

  return blocks;
}

function alcoholQuestionHint(value: string): string {
  const q = value.normalize('NFC').toLowerCase();
  if (!/(rượu|bia|nồng độ cồn)/.test(q) ||
      !/(lái xe|điều khiển|xe máy|mô tô|ô tô|xe đạp|giao thông|nồng độ cồn)/.test(q)) return '';
  const missing: string[] = [];
  if (!/(xe máy|mô tô|ô tô|xe đạp|xe gắn máy|xe hơi|xe tải)/.test(q)) missing.push('loại xe');
  if (!/\d+(?:[.,]\d+)?\s*(?:mg|miligam|g\/)/.test(q)) missing.push('kết quả đo kèm đơn vị');
  return missing.length ? 'Bạn có thể bổ sung ' + missing.join(' và ') +
    ' để tra cứu sát hơn. Nếu chưa biết, chọn Gửi để hỏi tổng quát.' : '';
}

export function LegalChatWorkspace({
  initialQuestion = '',
  initialDomain = '',
  initialResult = null,
  embeddedInWorld = false,
  onSwitchMode,
}: LegalChatWorkspaceProps) {
  const [question, setQuestion] = useState(initialQuestion);
  const alcoholHint = alcoholQuestionHint(question);
  const [asOfDate, setAsOfDate] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [messages, setMessages] = useState<ChatResponse[]>(initialResult ? [initialResult] : []);
  const [conversationId, setConversationId] = useState<string | null>(
    initialResult?.conversation_id || null
  );
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [historySearch, setHistorySearch] = useState('');

  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [mobileDrawerOpen, setMobileDrawerOpen] = useState(false);

  const [sampleQuestions, setSampleQuestions] = useState<QuestionItem[]>([]);
  const [appMode, setAppMode] = useState<'demo' | 'live'>('live');
  const [backendOnline, setBackendOnline] = useState(true);
  const [runtimeHealth, setRuntimeHealth] = useState<RuntimeHealthState>('live');
  const [statusLoaded, setStatusLoaded] = useState(false);
  const [statusNote, setStatusNote] = useState<string>('');

  const [expandedSources, setExpandedSources] = useState<Record<string, boolean>>({});
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [sourceDocModal, setSourceDocModal] = useState<{
    docId: string;
    title: string;
    versionId?: string | null;
    chunkId?: string | null;
    article?: string | null;
    highlightText?: string | null;
  } | null>(null);

  // User Auth Modal state
  const [currentUser, setCurrentUser] = useState<UserProfile | null>(null);
  const [authModalOpen, setAuthModalOpen] = useState(false);
  const [authMode, setAuthMode] = useState<'login' | 'register'>('login');
  const [authIdentifier, setAuthIdentifier] = useState('');
  const [authPassword, setAuthPassword] = useState('');
  const [authUsername, setAuthUsername] = useState('');
  const [authFullName, setAuthFullName] = useState('');
  const [authError, setAuthError] = useState<string | null>(null);
  const [authLoading, setAuthLoading] = useState(false);

  const textareaRef = useRef<HTMLTextAreaElement | null>(null);
  const bottomRef = useRef<HTMLDivElement | null>(null);
  const activeAbortRef = useRef<AbortController | null>(null);
  const convEpochRef = useRef<number>(0);
  const inFlightRef = useRef<boolean>(false);
  const pendingRequestRef = useRef<{ requestId: string; fingerprint: string } | null>(null);

  useEffect(() => {
    if (!authModalOpen) return;
    function onKeyDown(e: KeyboardEvent) {
      if (e.key === 'Escape') setAuthModalOpen(false);
    }
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [authModalOpen]);

  const ACTIVE_CONV_STORAGE_KEY = 'legal_ai_active_conversation_id';

  function persistActiveConvId(cid: string | null) {
    if (typeof window === 'undefined') return;
    if (cid) {
      window.sessionStorage.setItem(ACTIVE_CONV_STORAGE_KEY, cid);
    } else {
      window.sessionStorage.removeItem(ACTIVE_CONV_STORAGE_KEY);
    }
  }

  function cancelActiveRequest() {
    if (activeAbortRef.current) {
      activeAbortRef.current.abort();
      activeAbortRef.current = null;
    }
    setLoading(false);
  }

  useEffect(() => {
    if (initialQuestion) {
      setQuestion(initialDomain ? `[${initialDomain}] ${initialQuestion}` : initialQuestion);
    }
  }, [initialQuestion, initialDomain]);

  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = 'auto';
    el.style.height = `${Math.min(el.scrollHeight, 180)}px`;
  }, [question]);

  async function refreshUserAndConversations(searchVal = historySearch, signal?: AbortSignal) {
    const authenticated = hasStoredToken();
    const [statusRes, meRes, convRes] = await Promise.allSettled([
      legalApi.getStatus(signal),
      authenticated ? legalApi.getMe() : Promise.resolve(null),
      authenticated ? legalApi.getConversations(searchVal || undefined) : Promise.resolve([]),
    ]);

    if (signal?.aborted) return;

    if (statusRes.status === 'fulfilled') {
      const st = statusRes.value;
      setBackendOnline(true);
      setAppMode(st.app_mode);
      const nextHealth = deriveRuntimeHealthState(st, true);
      setRuntimeHealth(nextHealth);
      setStatusLoaded(true);
      if (nextHealth === 'degraded') {
        const missing: string[] = [];
        if (st.llm?.status !== 'online') missing.push(st.llm?.detail || 'LLM chưa cấu hình');
        if (st.rag?.status !== 'online' && st.qdrant?.status !== 'online') missing.push('RAG/Vector chưa sẵn sàng');
        if (st.database?.status !== 'online') missing.push('Database offline');
        setStatusNote(missing.join(' · '));
      } else {
        setStatusNote('');
      }
    } else if (!signal?.aborted) {
      setBackendOnline(false);
      setRuntimeHealth('offline');
      setStatusNote('');
    }

    if (meRes.status === 'fulfilled' && meRes.value) {
      setCurrentUser(meRes.value);
    } else {
      setCurrentUser(null);
    }

    if (convRes.status === 'fulfilled') {
      setConversations(convRes.value);
    }

    // Lazy-load câu hỏi gợi ý thứ cấp sau khi khung chat đã sẵn sàng (không chặn tương tác)
    if (sampleQuestions.length === 0) {
      legalApi
        .getQuestions('?page=1&page_size=10', signal)
        .then((qRes) => {
          if (!signal?.aborted) setSampleQuestions(qRes.items || []);
        })
        .catch(() => {});
    }
  }

  useEffect(() => {
    const mountController = new AbortController();
    refreshUserAndConversations(historySearch, mountController.signal).then(() => {
      if (mountController.signal.aborted || typeof window === 'undefined' || initialResult) return;
      const savedCid = window.sessionStorage.getItem(ACTIVE_CONV_STORAGE_KEY);
      if (savedCid && hasStoredToken()) {
        handleLoadConversation(savedCid);
      }
    });
    return () => {
      mountController.abort();
      if (activeAbortRef.current) {
        activeAbortRef.current.abort();
      }
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function handleSubmit(overrideQuestion?: string) {
    const raw = (overrideQuestion ?? question).trim();
    if (!raw || loading || inFlightRef.current) return;
    if (raw.length > 2000) {
      setError('Câu hỏi vượt quá giới hạn tối đa 2.000 ký tự. Vui lòng rút gọn và thử lại.');
      return;
    }

    inFlightRef.current = true;
    const requestEpoch = convEpochRef.current;
    const targetConvId = conversationId;
    const fingerprint = `${targetConvId || ''}|${asOfDate || ''}|${raw}`;
    let requestId: string;
    if (pendingRequestRef.current && pendingRequestRef.current.fingerprint === fingerprint) {
      // Giữ nguyên request_id khi retry cùng một yêu cầu
      requestId = pendingRequestRef.current.requestId;
    } else {
      requestId =
        typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function'
          ? crypto.randomUUID()
          : `req-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
      pendingRequestRef.current = { requestId, fingerprint };
    }
    const controller = new AbortController();
    activeAbortRef.current = controller;

    setLoading(true);
    setError(null);
    try {
      const res = await legalApi.chat(raw, targetConvId, false, asOfDate || null, controller.signal, requestId);
      // Bỏ qua phản hồi nếu người dùng đã chuyển hội thoại hoặc đăng xuất trong khi chờ
      if (convEpochRef.current !== requestEpoch) return;
      pendingRequestRef.current = null;
      const resolvedCid = res.conversation_id || targetConvId;
      setConversationId(resolvedCid);
      persistActiveConvId(resolvedCid);
      setMessages((prev) => [...prev, res]);
      if (!overrideQuestion) setQuestion('');
      // Chỉ cập nhật danh sách hội thoại (không gọi lại /api/status và /api/auth/me sau mỗi tin nhắn)
      if (hasStoredToken()) {
        legalApi.getConversations(historySearch || undefined).then(setConversations).catch(() => {});
      }
      setTimeout(() => bottomRef.current?.scrollIntoView({ behavior: 'smooth' }), 80);
    } catch (err: any) {
      if (convEpochRef.current !== requestEpoch) return;
      if (err?.name === 'AbortError' || err?.isAborted) {
        setError('Đã hủy yêu cầu tra cứu theo yêu cầu của bạn.');
        return;
      }
      setError(
        err.message ||
          'Không kết nối được máy chủ tra cứu. Vui lòng kiểm tra Backend FastAPI.'
      );
      if (err?.isNetworkError || (err?.status && err.status >= 500)) {
        setBackendOnline(false);
        setRuntimeHealth('offline');
      }
    } finally {
      inFlightRef.current = false;
      if (activeAbortRef.current === controller) {
        activeAbortRef.current = null;
      }
      if (convEpochRef.current === requestEpoch) {
        setLoading(false);
      }
    }
  }

  async function handleLoadConversation(cid: string) {
    convEpochRef.current += 1;
    cancelActiveRequest();
    try {
      const msgs = await legalApi.getConversationMessages(cid);
      setConversationId(cid);
      persistActiveConvId(cid);
      setMessages(msgs);
      setMobileDrawerOpen(false);
      setError(null);
      setTimeout(() => bottomRef.current?.scrollIntoView({ behavior: 'smooth' }), 80);
    } catch (err: any) {
      persistActiveConvId(null);
      setError(err.message || 'Không tải được cuộc hội thoại.');
    }
  }

  async function handleDeleteConversation(cid: string) {
    try {
      await legalApi.deleteConversation(cid);
      setConversations((prev) => prev.filter((c) => c.conversation_id !== cid));
      if (conversationId === cid) {
        convEpochRef.current += 1;
        cancelActiveRequest();
        setConversationId(null);
        persistActiveConvId(null);
        setMessages([]);
      }
    } catch (err: any) {
      setError(err.message || 'Không xóa được cuộc hội thoại.');
    }
  }

  async function handleAuthSubmit(e: React.FormEvent) {
    e.preventDefault();
    setAuthError(null);
    setAuthLoading(true);
    try {
      if (authMode === 'login') {
        const res = await legalApi.login(authIdentifier.trim(), authPassword);
        setAuthToken(res.access_token);
        setCurrentUser(res.user);
      } else {
        const res = await legalApi.register({
          username: authUsername.trim(),
          email: authIdentifier.trim(),
          full_name: authFullName.trim(),
          password: authPassword,
        });
        setAuthToken(res.access_token);
        setCurrentUser(res.user);
      }
      setAuthModalOpen(false);
      setAuthPassword('');
      convEpochRef.current += 1;
      cancelActiveRequest();
      setMessages([]);
      setConversationId(null);
      persistActiveConvId(null);
      await refreshUserAndConversations('');
    } catch (err: any) {
      setAuthError(err.message || 'Xác thực thất bại.');
    } finally {
      setAuthLoading(false);
    }
  }

  async function handleLogout() {
    convEpochRef.current += 1;
    cancelActiveRequest();
    try {
      await legalApi.logout();
    } catch {
      // ignore if token already expired
    }
    clearAuthToken();
    setCurrentUser(null);
    setMessages([]);
    setConversationId(null);
    setConversations([]);
    persistActiveConvId(null);
    await refreshUserAndConversations('');
  }

  const sidebarContent = (
    <div className="h-full flex flex-col bg-[#F7F8FA] border-r border-slate-200 text-slate-800">
      <div className="p-3 border-b border-slate-200 flex items-center justify-between gap-2">
        <button
          type="button"
          onClick={() => {
            convEpochRef.current += 1;
            cancelActiveRequest();
            setMessages([]);
            setConversationId(null);
            persistActiveConvId(null);
            setError(null);
            setMobileDrawerOpen(false);
          }}
          className="flex-1 py-2.5 px-3 rounded-xl text-xs font-semibold bg-white hover:bg-slate-100 text-[#0F2544] border border-slate-200 shadow-sm flex items-center gap-2 transition"
        >
          <MessageSquarePlus className="w-4 h-4 text-[#0F2544]" />
          <span>Cuộc trò chuyện mới</span>
        </button>
        <button
          type="button"
          onClick={() => setSidebarOpen(false)}
          className="hidden md:inline-flex p-2 rounded-xl text-slate-500 hover:bg-slate-200/70"
          title="Thu gọn thanh bên"
        >
          <PanelLeftClose className="w-4 h-4" />
        </button>
        <button
          type="button"
          onClick={() => setMobileDrawerOpen(false)}
          className="md:hidden p-2 rounded-xl text-slate-500 hover:bg-slate-200/70"
          title="Đóng"
        >
          <X className="w-4 h-4" />
        </button>
      </div>

      <div className="p-3 pb-2">
        <div className="relative">
          <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            value={historySearch}
            onChange={(e) => setHistorySearch(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') refreshUserAndConversations(historySearch);
            }}
            placeholder="Tìm hội thoại của bạn..."
            className="w-full pl-8 pr-3 py-2 rounded-xl text-xs bg-white border border-slate-200 text-slate-800 placeholder-slate-400 focus:outline-none focus:border-[#0F2544]"
          />
        </div>
      </div>

      <div className="flex-1 overflow-y-auto px-3 py-1 space-y-1">
        <div className="px-2 py-1 text-[11px] font-semibold text-slate-500">
          Lịch sử trò chuyện ({conversations.length})
        </div>
        {conversations.length === 0 ? (
          <div className="px-2 py-4 text-xs text-slate-400">
            Chưa có hội thoại nào được lưu.
          </div>
        ) : (
          conversations.map((c) => {
            const active = c.conversation_id === conversationId;
            return (
              <div
                key={c.conversation_id}
                className={`group flex items-center justify-between gap-2 px-3 py-2.5 rounded-xl text-xs transition ${
                  active
                    ? 'bg-white border border-slate-200 shadow-sm text-[#0F2544] font-semibold'
                    : 'text-slate-700 hover:bg-slate-200/60'
                }`}
              >
                <button
                  type="button"
                  onClick={() => handleLoadConversation(c.conversation_id)}
                  className="flex-1 text-left min-w-0"
                >
                  <div className="truncate">{c.title}</div>
                  <div className="text-[10px] text-slate-400 mt-0.5">
                    {c.message_count} lượt hỏi đáp
                  </div>
                </button>
                <button
                  type="button"
                  onClick={() => handleDeleteConversation(c.conversation_id)}
                  className="opacity-70 md:opacity-0 md:group-hover:opacity-100 p-1 rounded-lg text-slate-400 hover:text-rose-600 transition"
                  title="Xóa hội thoại"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                </button>
              </div>
            );
          })
        )}
      </div>

      {/* User Account Footer (Never exposes Admin to regular User) */}
      <div className="p-3 border-t border-slate-200 bg-white/70 space-y-2">
        {currentUser ? (
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2 min-w-0">
              <div className="w-8 h-8 rounded-full bg-[#0F2544] text-white flex items-center justify-center text-xs font-bold shrink-0">
                {currentUser.full_name.charAt(0).toUpperCase()}
              </div>
              <div className="min-w-0">
                <div className="text-xs font-semibold text-slate-800 truncate">
                  {currentUser.full_name}
                </div>
                <div className="text-[10px] text-slate-500 truncate">{currentUser.email}</div>
              </div>
            </div>
            <button
              type="button"
              onClick={handleLogout}
              className="p-1.5 rounded-lg text-slate-500 hover:text-rose-600 hover:bg-slate-100"
              title="Đăng xuất"
            >
              <LogOut className="w-4 h-4" />
            </button>
          </div>
        ) : (
          <button
            type="button"
            onClick={() => setAuthModalOpen(true)}
            className="w-full py-2 px-3 rounded-xl text-xs font-semibold bg-[#0F2544] hover:bg-[#1E3A5F] text-white flex items-center justify-center gap-2 transition"
          >
            <LogIn className="w-3.5 h-3.5" />
            <span>Đăng nhập để lưu lịch sử</span>
          </button>
        )}

        {currentUser?.role === 'admin' && (
          <Link
            href="/admin"
            className="w-full py-1.5 px-3 rounded-lg text-[11px] font-semibold bg-slate-100 hover:bg-slate-200 text-[#0F2544] flex items-center justify-center gap-1.5"
          >
            <ShieldCheck className="w-3.5 h-3.5" />
            <span>Mở Admin Portal</span>
          </Link>
        )}
      </div>
    </div>
  );

  return (
    <div className="h-[100dvh] w-full flex bg-white text-slate-900 overflow-hidden">
      {/* Desktop Collapsible Sidebar */}
      {sidebarOpen && <aside className="hidden md:block w-72 shrink-0">{sidebarContent}</aside>}

      {/* Mobile Drawer Sidebar */}
      {mobileDrawerOpen && (
        <div
          className="fixed inset-0 z-50 bg-slate-900/40 md:hidden flex"
          onClick={(e) => {
            if (e.target === e.currentTarget) setMobileDrawerOpen(false);
          }}
        >
          <aside className="w-72 max-w-[85vw] h-full shadow-2xl">{sidebarContent}</aside>
        </div>
      )}

      {/* Main Conversation Column */}
      <div className="flex-1 flex flex-col min-w-0 bg-white">
        {/* Clean Minimal Top Header */}
        <header className="h-14 px-3 sm:px-5 border-b border-slate-200/80 flex items-center justify-between gap-2 shrink-0 bg-white">
          <div className="flex items-center gap-2 min-w-0">
            <button
              type="button"
              onClick={() => setMobileDrawerOpen(true)}
              className="md:hidden p-2 rounded-xl text-slate-600 hover:bg-slate-100"
              aria-label="Mở lịch sử"
            >
              <Menu className="w-5 h-5" />
            </button>
            {!sidebarOpen && (
              <button
                type="button"
                onClick={() => setSidebarOpen(true)}
                className="hidden md:inline-flex p-2 rounded-xl text-slate-600 hover:bg-slate-100"
                title="Mở thanh bên"
              >
                <PanelLeftOpen className="w-4 h-4" />
              </button>
            )}
            <div className="flex items-center gap-2 min-w-0">
              <div className="w-8 h-8 rounded-xl bg-[#0F2544] text-white flex items-center justify-center shrink-0">
                <Scale className="w-4 h-4" />
              </div>
              <div className="flex items-center gap-2 shrink-0">
                <span className="text-sm font-bold text-[#0F2544] whitespace-nowrap">
                  Trợ lý Pháp luật AI
                </span>
                <span
                  className={`inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-bold border ${
                    runtimeHealth === 'live'
                      ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                      : runtimeHealth === 'degraded'
                        ? 'bg-amber-50 text-amber-800 border-amber-300'
                        : runtimeHealth === 'demo'
                          ? 'bg-slate-100 text-slate-700 border-slate-300'
                          : 'bg-rose-50 text-rose-700 border-rose-200'
                  }`}
                  title={statusNote || `Trạng thái hệ thống: ${runtimeHealth.toUpperCase()}`}
                >
                  {runtimeHealth.toUpperCase()}
                </span>
              </div>
            </div>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <label className="flex items-center gap-1.5 px-2 sm:px-2.5 py-1 rounded-xl bg-slate-50 border border-slate-200 text-[11px] text-slate-600">
              <Calendar className="w-3.5 h-3.5 text-[#0F2544] shrink-0" />
              <span className="hidden lg:inline">Ngày hiệu lực:</span>
              <input
                type="date"
                aria-label="Ngày hiệu lực văn bản"
                value={asOfDate}
                onChange={(e) => setAsOfDate(e.target.value)}
                className="bg-transparent text-xs text-slate-800 focus:outline-none w-[112px] sm:w-auto"
              />
              {asOfDate && (
                <button
                  type="button"
                  onClick={() => setAsOfDate('')}
                  aria-label="Xóa ngày hiệu lực"
                  className="text-slate-400 hover:text-slate-700"
                >
                  <X className="w-3 h-3" />
                </button>
              )}
            </label>

            {embeddedInWorld && onSwitchMode ? (
              <div className="flex items-center gap-1 bg-slate-100 p-1 rounded-xl">
                <button
                  type="button"
                  onClick={() => onSwitchMode('explore')}
                  className="px-2.5 py-1 rounded-lg text-xs font-medium text-slate-600 hover:text-slate-900 flex items-center gap-1"
                >
                  <Globe className="w-3.5 h-3.5" />
                  <span className="hidden sm:inline">3D World</span>
                </button>
                <button
                  type="button"
                  onClick={() => onSwitchMode('app')}
                  className="px-2.5 py-1 rounded-lg text-xs font-semibold bg-white text-[#0F2544] shadow-sm flex items-center gap-1"
                >
                  <Sparkles className="w-3.5 h-3.5" />
                  <span className="hidden sm:inline">Chatbot</span>
                </button>
                <button
                  type="button"
                  onClick={() => onSwitchMode('presentation')}
                  className="px-2.5 py-1 rounded-lg text-xs font-medium text-slate-600 hover:text-slate-900 flex items-center gap-1"
                >
                  <Presentation className="w-3.5 h-3.5" />
                  <span className="hidden sm:inline">Trình diễn</span>
                </button>
              </div>
            ) : (
              <Link
                href="/"
                className="px-3 py-1.5 rounded-xl text-xs font-semibold bg-slate-100 hover:bg-slate-200 text-[#0F2544] flex items-center gap-1.5 transition"
              >
                <Globe className="w-3.5 h-3.5" />
                <span className="hidden sm:inline">Thế giới 3D</span>
              </Link>
            )}
          </div>
        </header>

        {/* Chat Thread */}
        <div className="flex-1 overflow-y-auto px-3 sm:px-6 py-6">
          <div className="max-w-3xl mx-auto space-y-6">
            {!backendOnline && (
              <div className="rounded-2xl bg-amber-50 border border-amber-200 p-3.5 text-xs text-amber-900 flex items-start gap-2.5">
                <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
                <div>
                  Không kết nối được Backend FastAPI. Vui lòng khởi chạy máy chủ để tra cứu dữ liệu pháp luật.
                </div>
              </div>
            )}

            {runtimeHealth === 'degraded' && backendOnline && (
              <div className="rounded-2xl bg-amber-950/80 border border-amber-400/50 px-4 py-2.5 text-xs text-amber-100 flex items-center gap-2">
                <AlertTriangle className="w-4 h-4 text-amber-300 shrink-0" />
                <span>
                  Hệ thống đang ở trạng thái <strong>DEGRADED</strong>: {statusNote || 'Một thành phần AI/CSDL chưa sẵn sàng đầy đủ.'}
                </span>
              </div>
            )}

            {statusLoaded && runtimeHealth === 'demo' && backendOnline && messages.length === 0 && (
              <div className="rounded-2xl bg-slate-50 border border-slate-200 px-4 py-2.5 text-xs text-slate-600 flex items-center gap-2">
                <ShieldAlert className="w-4 h-4 text-amber-600 shrink-0" />
                <span>
                  Hệ thống đang chạy ở chế độ <strong>DEMO</strong>: mọi câu trả lời chưa xác minh trên Supabase/LLM sẽ hiển thị cảnh báo chưa đủ bằng chứng, không gán PASS giả.
                </span>
              </div>
            )}

            {error && (
              <div className="rounded-2xl bg-red-50 border border-red-200 p-3.5 text-xs font-medium text-red-800 flex flex-wrap items-center justify-between gap-2">
                <span>{error}</span>
                {question.trim() && !loading && (
                  <button
                    type="button"
                    onClick={() => handleSubmit()}
                    className="px-2.5 py-1 rounded-lg bg-red-700 text-white text-[11px] font-semibold hover:bg-red-800 shrink-0"
                  >
                    Thử lại
                  </button>
                )}
              </div>
            )}

            {messages.length === 0 && !loading ? (
              <div className="pt-8 pb-24 sm:pt-14 sm:pb-24 space-y-8">
                <div className="text-center space-y-3">
                  <div className="w-12 h-12 rounded-2xl bg-[#0F2544] text-white flex items-center justify-center mx-auto shadow-sm">
                    <Scale className="w-6 h-6" />
                  </div>
                  <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-[#0F2544]">
                    Tôi có thể giúp gì về pháp luật cho bạn?
                  </h1>
                  <p className="text-sm text-slate-500 max-w-xl mx-auto leading-relaxed">
                    Hỏi bằng ngôn ngữ tự nhiên như đang trò chuyện. Tôi sẽ trả lời trực tiếp, giải thích dễ hiểu và đính kèm căn cứ pháp lý đã kiểm chứng.
                  </p>
                </div>

                {/* Starter Suggested Questions (Part I.4) */}
                <div className="space-y-2.5">
                  <div className="text-xs font-semibold text-slate-500 text-center">
                    Câu hỏi gợi ý để bắt đầu
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                    {STARTER_QUESTIONS.map((sq) => (
                      <button
                        key={sq}
                        type="button"
                        onClick={() => {
                          if (!alcoholQuestionHint(sq)) return void handleSubmit(sq);
                          if (question.trim() || loading) {
                            textareaRef.current?.focus();
                            return;
                          }
                          setQuestion(sq);
                          textareaRef.current?.focus();
                        }}
                        className="text-left px-4 py-3 rounded-2xl border border-slate-200 bg-white hover:bg-slate-50 hover:border-[#0F2544]/40 text-xs sm:text-sm font-medium text-slate-700 transition shadow-sm"
                      >
                        {sq}
                      </button>
                    ))}
                  </div>
                </div>

                {sampleQuestions.length > 0 && (
                  <div className="space-y-2">
                    <div className="text-xs font-semibold text-slate-400 text-center">
                      Tình huống từ Bộ câu hỏi pháp luật
                    </div>
                    <div className="flex flex-wrap justify-center gap-2">
                      {sampleQuestions.slice(0, 4).map((q) => (
                        <button
                          key={q.id}
                          type="button"
                          onClick={() => handleSubmit(q.question)}
                          className="px-3 py-1.5 rounded-full border border-slate-200 bg-slate-50 hover:bg-slate-100 text-xs text-slate-600 transition max-w-full truncate"
                        >
                          {q.question}
                        </button>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            ) : (
              messages.map((m) => {
                const isVerifiedPass = m.citation_status === 'PASS' && !m.is_mock;
                const isFail = m.citation_status === 'FAIL';
                const sourcesOpen = Boolean(expandedSources[m.request_id]);

                const directAnswer =
                  m.conclusion?.trim() ||
                  m.structured_sections?.conclusion?.trim() ||
                  m.answer;
                const friendlyExplanation =
                  m.explanation?.trim() ||
                  m.structured_sections?.analysis_explanation?.trim() ||
                  '';

                return (
                  <div key={m.request_id} className="space-y-4">
                    {/* User Message Bubble */}
                    <div className="flex justify-end">
                      <div className="max-w-[88%] sm:max-w-[75%] rounded-3xl rounded-tr-md bg-[#0F2544] text-white px-4 py-3 text-[14px] sm:text-[15px] leading-relaxed shadow-sm break-words">
                        {m.question}
                      </div>
                    </div>

                    {/* Assistant Response (Strict A -> B -> C -> D without technical internal logs) */}
                    <div className="flex items-start gap-3">
                      <div className="w-8 h-8 rounded-full bg-slate-100 border border-slate-200 text-[#0F2544] flex items-center justify-center shrink-0 mt-0.5">
                        <Scale className="w-4 h-4" />
                      </div>
                      <div className="flex-1 min-w-0 space-y-3.5">
                        {/* A. Trả lời trực tiếp */}
                        <div className="space-y-1.5">
                          <div className="flex items-center justify-between gap-2">
                            <div className="text-[11px] font-bold uppercase tracking-wider text-[#0F2544]">
                              A. Trả lời trực tiếp
                            </div>
                            <button
                              type="button"
                              aria-label="Sao chép câu trả lời"
                              onClick={() => {
                                navigator.clipboard?.writeText(directAnswer);
                                setCopiedId(m.request_id);
                                setTimeout(() => setCopiedId((prev) => (prev === m.request_id ? null : prev)), 2000);
                              }}
                              className="inline-flex items-center gap-1 px-2 py-0.5 rounded-lg text-[11px] font-medium text-slate-500 hover:text-[#0F2544] hover:bg-slate-100 transition"
                            >
                              {copiedId === m.request_id ? (
                                <>
                                  <Check className="w-3.5 h-3.5 text-emerald-400" />
                                  <span>Đã chép</span>
                                </>
                              ) : (
                                <>
                                  <Copy className="w-3.5 h-3.5" />
                                  <span>Sao chép</span>
                                </>
                              )}
                            </button>
                          </div>
                          <div className="space-y-1">{formatDirectAnswerContent(directAnswer)}</div>
                        </div>

                        {/* B. Giải thích dễ hiểu */}
                        {friendlyExplanation && (
                          <div className="rounded-2xl bg-[#F7F8FA] border border-slate-200/80 p-4 space-y-1.5">
                            <div className="text-[11px] font-bold uppercase tracking-wider text-slate-600">
                              B. Giải thích dễ hiểu
                            </div>
                            <div className="text-[14px] text-slate-700 leading-relaxed whitespace-pre-line">
                              {friendlyExplanation}
                            </div>
                          </div>
                        )}

                        {/* C. Căn cứ pháp lý (Collapsible) */}
                        <div className="rounded-2xl border border-slate-200 bg-white overflow-hidden">
                          <button
                            type="button"
                            onClick={() =>
                              setExpandedSources((prev) => ({
                                ...prev,
                                [m.request_id]: !prev[m.request_id],
                              }))
                            }
                            className="w-full px-4 py-3 flex items-center justify-between gap-2 text-left hover:bg-slate-50 transition"
                          >
                            <div className="flex items-center gap-2">
                              <BookOpen className="w-4 h-4 text-[#0F2544]" />
                              <span className="text-xs font-bold uppercase tracking-wider text-[#0F2544]">
                                C. Căn cứ pháp lý ({m.citations.length} nguồn)
                              </span>
                            </div>
                            <span className="text-xs font-medium text-slate-500 flex items-center gap-1">
                              <span>{sourcesOpen ? 'Thu gọn' : 'Mở rộng'}</span>
                              {sourcesOpen ? (
                                <ChevronUp className="w-4 h-4" />
                              ) : (
                                <ChevronDown className="w-4 h-4" />
                              )}
                            </span>
                          </button>

                          {sourcesOpen && (
                            <div className="px-4 pb-4 pt-1 border-t border-slate-100 space-y-2.5">
                              {m.citations.length === 0 ? (
                                <p className="text-xs text-slate-500 py-2">
                                  Chưa tìm thấy văn bản pháp luật xác thực phù hợp cho câu hỏi này.
                                </p>
                              ) : (
                                m.citations.map((c, idx) => (
                                  <div
                                    key={idx}
                                    className="rounded-xl bg-slate-50 border border-slate-200 p-3 space-y-1.5"
                                  >
                                    <div className="flex flex-wrap items-center justify-between gap-2">
                                      <div className="text-xs font-bold text-[#0F2544]">
                                        {idx + 1}. {c.document_title || c.document_name}
                                        {c.document_number ? ` (${c.document_number})` : ''}
                                      </div>
                                      <div className="flex items-center gap-2">
                                        {(c.document_id || c.document_number) && (
                                          <button
                                            type="button"
                                            onClick={() =>
                                              setSourceDocModal({
                                                docId: (c.document_id || c.document_number)!,
                                                title: c.document_title || c.document_name,
                                                versionId: c.version_id ?? null,
                                                chunkId: c.chunk_id ?? null,
                                                article: c.article,
                                                highlightText: c.quoted_text || c.evidence,
                                              })
                                            }
                                            className="text-xs font-semibold text-[#2563EB] hover:underline"
                                          >
                                            Xem nguyên văn
                                          </button>
                                        )}
                                        {c.source_url && /^https?:\/\//i.test(c.source_url) && (
                                          <a
                                            href={c.source_url}
                                            target="_blank"
                                            rel="noopener noreferrer"
                                            className="text-xs font-medium text-slate-500 hover:text-[#0F2544] underline"
                                          >
                                            Nguồn gốc
                                          </a>
                                        )}
                                      </div>
                                    </div>
                                    <div className="flex flex-wrap gap-1.5 text-[11px] text-slate-600">
                                      {c.article && (
                                        <span className="px-2 py-0.5 rounded bg-white border border-slate-200 font-medium">
                                          {c.article}
                                        </span>
                                      )}
                                      {c.clause && (
                                        <span className="px-2 py-0.5 rounded bg-white border border-slate-200">
                                          {c.clause}
                                        </span>
                                      )}
                                      {c.point && (
                                        <span className="px-2 py-0.5 rounded bg-white border border-slate-200">
                                          {c.point}
                                        </span>
                                      )}
                                      {c.effective_date && (
                                        <span className="px-2 py-0.5 rounded bg-white border border-slate-200">
                                          Hiệu lực: {c.effective_date}
                                        </span>
                                      )}
                                    </div>
                                    <p className="text-xs text-slate-700 leading-relaxed">{c.evidence}</p>
                                  </div>
                                ))
                              )}
                            </div>
                          )}
                        </div>

                        {/* D. Trạng thái kiểm chứng */}
                        <div className="flex flex-wrap items-center justify-between gap-2 pt-0.5">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="text-[11px] font-bold uppercase tracking-wider text-slate-500">
                              D. Kiểm chứng:
                            </span>
                            {isVerifiedPass ? (
                              <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
                                <CheckCircle2 className="w-3.5 h-3.5" />
                                VALID · Đã xác minh căn cứ
                              </span>
                            ) : m.citation_status === 'NEEDS_REVIEW' ? (
                              <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-amber-50 text-amber-800 border border-amber-200">
                                <ShieldAlert className="w-3.5 h-3.5" />
                                PARTIALLY_VALID · Xác minh một phần
                              </span>
                            ) : isFail ? (
                              <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-rose-50 text-rose-700 border border-rose-200">
                                <XCircle className="w-3.5 h-3.5" />
                                INVALID · Không đạt kiểm chứng
                              </span>
                            ) : (
                              <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-slate-100 text-slate-700 border border-slate-300">
                                <ShieldAlert className="w-3.5 h-3.5" />
                                NOT_VALIDATED · Chưa đủ bằng chứng{m.is_mock ? ' (Chế độ DEMO)' : ''}
                              </span>
                            )}
                            {m.as_of_date && (
                              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] bg-blue-50 text-blue-700 border border-blue-200">
                                <Calendar className="w-3 h-3" />
                                Hiệu lực: {m.as_of_date}
                              </span>
                            )}
                          </div>
                        </div>
                        {m.limitations && m.limitations.length > 0 && (
                          <div className="rounded-xl bg-amber-50/70 border border-amber-200/80 px-3 py-2 text-[11px] text-amber-900 space-y-0.5">
                            {m.limitations.map((lim, i) => (
                              <div key={i}>• {lim}</div>
                            ))}
                          </div>
                        )}
                        <p className="text-[11px] text-slate-400 leading-snug">{m.disclaimer}</p>
                      </div>
                    </div>
                  </div>
                );
              })
            )}

            {loading && (
              <div className="flex items-start gap-3">
                <div className="w-8 h-8 rounded-full bg-slate-100 border border-slate-200 text-[#0F2544] flex items-center justify-center shrink-0">
                  <Scale className="w-4 h-4 animate-pulse" />
                </div>
                <div className="px-4 py-3 rounded-2xl bg-[#F7F8FA] border border-slate-200 text-xs sm:text-sm text-slate-600 flex items-center gap-3">
                  <span className="w-4 h-4 rounded-full border-2 border-[#0F2544] border-t-transparent animate-spin shrink-0" />
                  <span>Đang tra cứu văn bản và kiểm chứng trích dẫn pháp lý...</span>
                  <button
                    type="button"
                    onClick={cancelActiveRequest}
                    className="px-2.5 py-1 rounded-lg text-xs font-semibold bg-white border border-slate-300 text-slate-700 hover:bg-slate-100 shrink-0"
                  >
                    Hủy
                  </button>
                </div>
              </div>
            )}

            <div ref={bottomRef} />
          </div>
        </div>

        {/* ChatGPT-Style Bottom Input Composer */}
        <div className="px-3 sm:px-6 pb-4 pt-2 bg-white border-t border-slate-100 shrink-0">
          <div className="max-w-3xl mx-auto">
            {alcoholHint && !loading && (
              <p role="status" className="mb-2 rounded-lg bg-sky-50 p-2 text-sm text-sky-950">
                {alcoholHint}
              </p>
            )}
            <div className="flex items-end gap-2 rounded-3xl border border-slate-300 bg-[#F7F8FA] px-4 py-2.5 shadow-sm focus-within:border-[#0F2544] focus-within:bg-white transition">
              <textarea
                ref={textareaRef}
                rows={1}
                maxLength={2000}
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault();
                    handleSubmit();
                  }
                }}
                placeholder="Nhập câu hỏi pháp luật của bạn (tối đa 2.000 ký tự)..."
                className="flex-1 bg-transparent text-[14px] sm:text-[15px] text-slate-900 placeholder-slate-400 focus:outline-none resize-none py-1.5 leading-relaxed max-h-[180px]"
              />
              <button
                type="button"
                onClick={() => handleSubmit()}
                disabled={loading || !question.trim() || question.trim().length > 2000}
                aria-label="Gửi câu hỏi"
                className="w-9 h-9 rounded-full bg-[#0F2544] hover:bg-[#1E3A5F] text-white flex items-center justify-center shrink-0 disabled:opacity-35 transition"
              >
                <ArrowUp className="w-4 h-4" />
              </button>
            </div>
            <div className="flex items-center justify-between gap-2 text-[11px] text-slate-400 mt-1.5 px-1">
              <span>Thông tin mang tính tham khảo tra cứu pháp luật Việt Nam, không thay thế tư vấn pháp lý chính thức.</span>
              <span className={question.length > 1900 ? 'text-amber-600 font-semibold shrink-0' : 'shrink-0'}>
                {question.length}/2000
              </span>
            </div>
          </div>
        </div>
      </div>

      {/* User Login / Register Modal */}
      {authModalOpen && (
        <div
          className="fixed inset-0 z-50 bg-slate-900/50 backdrop-blur-sm flex items-center justify-center p-4"
          onClick={(e) => {
            if (e.target === e.currentTarget) setAuthModalOpen(false);
          }}
        >
          <div
            role="dialog"
            aria-modal="true"
            aria-label={authMode === 'login' ? 'Đăng nhập tài khoản' : 'Đăng ký tài khoản mới'}
            className="w-full max-w-md rounded-2xl bg-white border border-slate-200 p-6 shadow-2xl space-y-4 text-slate-900"
          >
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <User className="w-5 h-5 text-[#0F2544]" />
                <h2 className="text-base font-bold text-[#0F2544]">
                  {authMode === 'login' ? 'Đăng nhập tài khoản' : 'Đăng ký tài khoản mới'}
                </h2>
              </div>
              <button
                type="button"
                aria-label="Đóng"
                onClick={() => setAuthModalOpen(false)}
                className="p-1 rounded-lg text-slate-400 hover:text-slate-700"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {authError && (
              <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-xs text-rose-700">
                {authError}
              </div>
            )}

            <form onSubmit={handleAuthSubmit} className="space-y-3">
              {authMode === 'register' && (
                <>
                  <input
                    required
                    value={authUsername}
                    onChange={(e) => setAuthUsername(e.target.value)}
                    placeholder="Tên đăng nhập"
                    className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm focus:outline-none focus:border-[#0F2544]"
                  />
                  <input
                    required
                    value={authFullName}
                    onChange={(e) => setAuthFullName(e.target.value)}
                    placeholder="Họ và tên"
                    className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm focus:outline-none focus:border-[#0F2544]"
                  />
                </>
              )}
              <input
                required
                value={authIdentifier}
                onChange={(e) => setAuthIdentifier(e.target.value)}
                placeholder={authMode === 'login' ? 'Email hoặc tên đăng nhập' : 'Email'}
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm focus:outline-none focus:border-[#0F2544]"
              />
              <input
                required
                type="password"
                value={authPassword}
                onChange={(e) => setAuthPassword(e.target.value)}
                placeholder="Mật khẩu"
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm focus:outline-none focus:border-[#0F2544]"
              />
              <button
                type="submit"
                disabled={authLoading}
                className="w-full py-2.5 rounded-xl bg-[#0F2544] hover:bg-[#1E3A5F] text-white text-sm font-semibold disabled:opacity-50"
              >
                {authLoading ? 'Đang xử lý...' : authMode === 'login' ? 'Đăng nhập' : 'Đăng ký'}
              </button>
            </form>

            <div className="text-center text-xs text-slate-500">
              {authMode === 'login' ? (
                <>
                  Chưa có tài khoản?{' '}
                  <button
                    type="button"
                    onClick={() => {
                      setAuthMode('register');
                      setAuthError(null);
                    }}
                    className="text-[#0F2544] font-semibold hover:underline"
                  >
                    Đăng ký ngay
                  </button>
                </>
              ) : (
                <>
                  Đã có tài khoản?{' '}
                  <button
                    type="button"
                    onClick={() => {
                      setAuthMode('login');
                      setAuthError(null);
                    }}
                    className="text-[#0F2544] font-semibold hover:underline"
                  >
                    Đăng nhập
                  </button>
                </>
              )}
            </div>
          </div>
        </div>
      )}

      <SourceDocumentModal
        documentId={sourceDocModal?.docId || null}
        documentTitle={sourceDocModal?.title}
        versionId={sourceDocModal?.versionId}
        chunkId={sourceDocModal?.chunkId}
        articleFilter={sourceDocModal?.article}
        highlightText={sourceDocModal?.highlightText}
        onClose={() => setSourceDocModal(null)}
      />
    </div>
  );
}
