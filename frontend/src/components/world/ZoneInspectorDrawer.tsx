'use client';

import { useState } from 'react';
import { motion } from 'framer-motion';
import {
  AlertTriangle,
  ArrowRight,
  BookOpen,
  CheckCircle2,
  Cpu,
  Database,
  FileSearch,
  Film,
  MessageSquare,
  Play,
  Presentation,
  ShieldAlert,
  ShieldCheck,
  X,
  XCircle,
} from 'lucide-react';
import {
  AGENT_FEATURED_SCENARIO,
  LEGAL_DOMAINS,
  ZONES,
  type VideoId,
  type ZoneId,
} from '../../data/worldData';
import { legalApi } from '../../services/api';
import type {
  AgentAnalyzeResponse,
  ChatResponse,
  CitationReportResponse,
  CitationStatus,
  CitationValidateResponse,
  LegalDocumentSummary,
  QuestionItem,
  RagSearchResponse,
} from '../../types/legal';

interface ZoneInspectorDrawerProps {
  zoneId: ZoneId | null;
  selectedDomainId: string;
  backendOnline: boolean;
  appMode: 'demo' | 'live';
  documents: LegalDocumentSummary[];
  questions: QuestionItem[];
  citationReport: CitationReportResponse | null;
  onClose: () => void;
  onSelectDomain: (domainId: string) => void;
  onOpenVideo: (videoId: VideoId) => void;
  onOpenSourceDoc: (docId: string, title: string, article?: string) => void;
  onStartLookup: (question: string, domainName?: string) => void;
  onEnterPresentation: () => void;
  onValidatorStatusChange: (status: CitationStatus) => void;
}

export function CitationBadge({ status }: { status: CitationStatus }) {
  if (status === 'PASS') {
    return (
      <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-bold bg-emerald-500/20 text-emerald-300 border border-emerald-400/45">
        <CheckCircle2 className="w-3.5 h-3.5" />
        PASS · Đã xác minh
      </span>
    );
  }
  if (status === 'FAIL') {
    return (
      <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-bold bg-rose-500/20 text-rose-300 border border-rose-400/45">
        <XCircle className="w-3.5 h-3.5" />
        FAIL · Không khớp / Mâu thuẫn
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-bold bg-amber-500/20 text-amber-200 border border-amber-400/45">
      <ShieldAlert className="w-3.5 h-3.5" />
      INSUFFICIENT EVIDENCE
    </span>
  );
}

export function ZoneInspectorDrawer({
  zoneId,
  selectedDomainId,
  backendOnline,
  appMode,
  documents,
  questions,
  citationReport,
  onClose,
  onSelectDomain,
  onOpenVideo,
  onOpenSourceDoc,
  onStartLookup,
  onEnterPresentation,
  onValidatorStatusChange,
}: ZoneInspectorDrawerProps) {
  // RAG Zone state
  const [ragQuery, setRagQuery] = useState('');
  const [ragLoading, setRagLoading] = useState(false);
  const [ragResult, setRagResult] = useState<RagSearchResponse | null>(null);
  const [ragError, setRagError] = useState<string | null>(null);

  // Agent Zone state
  const [agentQuestion, setAgentQuestion] = useState(AGENT_FEATURED_SCENARIO.question);
  const [agentLoading, setAgentLoading] = useState(false);
  const [agentResult, setAgentResult] = useState<AgentAnalyzeResponse | null>(null);
  const [agentError, setAgentError] = useState<string | null>(null);

  // Validator Zone state
  const [valClaim, setValClaim] = useState('');
  const [valDoc, setValDoc] = useState('');
  const [valDocNumber, setValDocNumber] = useState('');
  const [valArticle, setValArticle] = useState('');
  const [valEvidence, setValEvidence] = useState('');
  const [valLoading, setValLoading] = useState(false);
  const [valResult, setValResult] = useState<CitationValidateResponse | null>(null);
  const [valError, setValError] = useState<string | null>(null);

  // Arena Zone state
  const [arenaQuestion, setArenaQuestion] = useState('');
  const [arenaLoading, setArenaLoading] = useState(false);
  const [arenaResult, setArenaResult] = useState<ChatResponse | null>(null);
  const [arenaError, setArenaError] = useState<string | null>(null);

  if (!zoneId || zoneId === 'overview') return null;

  const zone = ZONES[zoneId];
  const selectedDomain = LEGAL_DOMAINS.find((d) => d.id === selectedDomainId) || LEGAL_DOMAINS[0];

  const matchedDocs = documents.filter((d) => {
    const title = d.title.toLowerCase();
    const docDomain = (d.domain || '').toLowerCase();
    if (
      selectedDomain.excludeDocKeywords &&
      selectedDomain.excludeDocKeywords.some((kw) => title.includes(kw.toLowerCase()))
    ) {
      return false;
    }
    if (selectedDomain.supabaseDomains && selectedDomain.supabaseDomains.length > 0 && docDomain) {
      if (selectedDomain.supabaseDomains.includes(docDomain)) {
        return true;
      }
      // For domains that strictly map to a Supabase domain (lao_dong, giao_duc, giao_thong), avoid cross-domain footnote false positives
      if (selectedDomain.id !== 'dat-dai-nha-o') {
        return false;
      }
    }
    return selectedDomain.docKeywords.some((kw) => title.includes(kw.toLowerCase()));
  });

  const matchedQuestions = questions.filter((q) => {
    if (!selectedDomain.questionDomain) return false;
    if (q.domain.toUpperCase() !== selectedDomain.questionDomain.toUpperCase()) return false;
    if (selectedDomain.id === 'bao-hiem') {
      const qText = `${q.question} ${q.category_name}`.toLowerCase();
      return /(bảo hiểm|bhxh|bhyt|bhtn|thai sản|hưu trí|ốm đau|trợ cấp thất nghiệp)/i.test(qText);
    }
    if (selectedDomain.questionCategories && selectedDomain.questionCategories.length > 0) {
      return selectedDomain.questionCategories.some((cat) =>
        q.category_name.toLowerCase().includes(cat.toLowerCase())
      );
    }
    return true;
  });

  async function handleRagSearch() {
    if (!ragQuery.trim() || ragLoading) return;
    setRagLoading(true);
    setRagError(null);
    try {
      const res = await legalApi.ragSearch(ragQuery.trim(), 5, 0.15);
      setRagResult(res);
    } catch (err: any) {
      setRagError(err.message || 'Không kết nối được /api/rag/search (Backend offline).');
    } finally {
      setRagLoading(false);
    }
  }

  async function handleAgentAnalyze(customQ?: string) {
    const q = (customQ ?? agentQuestion).trim();
    if (!q || agentLoading) return;
    if (customQ) setAgentQuestion(customQ);
    setAgentLoading(true);
    setAgentError(null);
    try {
      const res = await legalApi.agentAnalyze(q);
      setAgentResult(res);
    } catch (err: any) {
      setAgentError(err.message || 'Không kết nối được /api/agent/analyze (Backend offline).');
    } finally {
      setAgentLoading(false);
    }
  }

  async function handleValidateCitation() {
    if (!valClaim.trim() || valLoading) return;
    setValLoading(true);
    setValError(null);
    try {
      const res = await legalApi.validateCitation({
        claim: valClaim.trim(),
        document_name: valDoc.trim() || null,
        document_number: valDocNumber.trim() || null,
        article: valArticle.trim() || null,
        evidence: valEvidence.trim() || null,
      });
      setValResult(res);
      onValidatorStatusChange(res.validation_status);
    } catch (err: any) {
      setValError(err.message || 'Không kết nối được /api/citations/validate.');
    } finally {
      setValLoading(false);
    }
  }

  async function handleArenaRun(customQ?: string) {
    const q = (customQ ?? arenaQuestion).trim();
    if (!q || arenaLoading) return;
    if (customQ) setArenaQuestion(customQ);
    setArenaLoading(true);
    setArenaError(null);
    try {
      const res = await legalApi.chat(q, null, true);
      setArenaResult(res);
      onValidatorStatusChange(res.citation_status);
    } catch (err: any) {
      setArenaError(err.message || 'Không kết nối được /api/chat.');
    } finally {
      setArenaLoading(false);
    }
  }

  return (
    <motion.aside
      initial={{ x: 60, opacity: 0 }}
      animate={{ x: 0, opacity: 1 }}
      exit={{ x: 60, opacity: 0 }}
      transition={{ duration: 0.24 }}
      className="fixed top-[72px] bottom-[76px] right-3 sm:right-5 z-30 w-[440px] max-w-[calc(100vw-24px)] glass-panel rounded-2xl border border-[#22D3EE]/35 flex flex-col overflow-hidden"
    >
      {/* Header */}
      <div className="p-4 border-b border-blue-400/20 bg-[#050E22]/80 flex items-start justify-between gap-3 shrink-0">
        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-[#22D3EE]/15 text-[#22D3EE] border border-[#22D3EE]/40">
              {zone.code}
            </span>
            <span className="text-[10px] font-bold text-[#D4AF37] uppercase tracking-wider">
              {backendOnline ? (appMode === 'live' ? 'LIVE BACKEND' : 'BACKEND DEMO MODE') : 'DEMO (OFFLINE)'}
            </span>
          </div>
          <h2 className="text-base font-extrabold text-white mt-1 truncate">{zone.viTitle}</h2>
          <p className="text-[11px] text-slate-300 mt-0.5">{zone.subtitle}</p>
        </div>
        <button
          type="button"
          onClick={onClose}
          className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-white/10 transition shrink-0"
        >
          <X className="w-4 h-4" />
        </button>
      </div>

      {/* Body */}
      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        {/* =============================================================== */}
        {/* ZONE 01: LEGAL DISCOVERY (11 DOMAINS)                           */}
        {/* =============================================================== */}
        {zoneId === 'discovery' && (
          <>
            <div className="grid grid-cols-2 gap-1.5">
              {LEGAL_DOMAINS.map((dom) => {
                const active = dom.id === selectedDomain.id;
                return (
                  <button
                    key={dom.id}
                    type="button"
                    onClick={() => onSelectDomain(dom.id)}
                    className={`px-2.5 py-2 rounded-xl text-left text-[11px] font-semibold border transition flex items-center gap-2 ${
                      active
                        ? 'bg-[#2563EB]/30 border-[#22D3EE] text-white shadow-cyanGlow'
                        : 'bg-[#050E22]/75 border-blue-400/20 text-slate-300 hover:border-blue-400/50'
                    }`}
                  >
                    <span className="w-2 h-2 rounded-full shrink-0" style={{ backgroundColor: dom.color }} />
                    <span className="truncate">{dom.shortName}</span>
                  </button>
                );
              })}
            </div>

            <div className="rounded-2xl bg-[#050E22]/85 border border-blue-400/25 p-4 space-y-3">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="text-[10px] font-bold uppercase tracking-wider text-[#22D3EE]">
                    Giới thiệu lĩnh vực
                  </div>
                  <h3 className="text-sm font-extrabold text-white mt-0.5">{selectedDomain.name}</h3>
                </div>
                <button
                  type="button"
                  onClick={() => onOpenVideo('video-01')}
                  className="px-2.5 py-1 rounded-lg text-[10px] font-bold bg-cyan-500/15 text-[#22D3EE] border border-cyan-400/35 hover:bg-cyan-500/25 flex items-center gap-1 shrink-0"
                >
                  <Film className="w-3 h-3" /> Video 01
                </button>
              </div>

              <p className="text-xs text-slate-200 leading-relaxed">{selectedDomain.description}</p>

              <div className="rounded-xl bg-blue-950/60 border border-blue-400/20 px-3 py-2 text-[11px] text-blue-200">
                <strong className="text-[#D4AF37]">Độ phủ dữ liệu dự án:</strong> {selectedDomain.corpusNote}
              </div>

              <div>
                <div className="text-[11px] font-bold text-[#D4AF37] mb-1.5">Những vấn đề thường gặp</div>
                <ul className="space-y-1">
                  {selectedDomain.commonIssues.map((iss) => (
                    <li key={iss} className="text-xs text-slate-300 flex items-start gap-2">
                      <span className="text-[#22D3EE] mt-0.5">•</span>
                      <span>{iss}</span>
                    </li>
                  ))}
                </ul>
              </div>

              {/* Matched real documents */}
              <div>
                <div className="text-[11px] font-bold text-[#22D3EE] mb-1.5">
                  Văn bản trong kho dữ liệu ({matchedDocs.length})
                </div>
                {matchedDocs.length === 0 ? (
                  <div className="text-[11px] text-amber-200/90 bg-amber-500/10 border border-amber-400/30 rounded-xl p-2.5">
                    Chưa có văn bản chuyên ngành này trong kho dự án. Hệ thống không tự tạo nội dung thay thế.
                  </div>
                ) : (
                  <div className="space-y-1.5 max-h-48 overflow-y-auto pr-1">
                    {matchedDocs.map((d) => (
                      <button
                        key={d.document_id}
                        type="button"
                        onClick={() => onOpenSourceDoc(d.document_id, d.title)}
                        className="w-full text-left px-2.5 py-2 rounded-xl bg-white/5 hover:bg-cyan-500/15 border border-white/10 text-[11px] flex items-center justify-between gap-2"
                      >
                        <span className="truncate text-white font-medium">{d.title}</span>
                        <span className="text-[10px] text-[#22D3EE] shrink-0">{d.chunk_count} chunks</span>
                      </button>
                    ))}
                  </div>
                )}
              </div>

              {/* Real sample questions from Backend */}
              <div>
                <div className="text-[11px] font-bold text-[#22D3EE] mb-1.5">
                  Câu hỏi mẫu từ dữ liệu dự án ({matchedQuestions.length})
                </div>
                {matchedQuestions.length === 0 ? (
                  <div className="text-[11px] text-slate-400">
                    {backendOnline
                      ? 'Không có câu hỏi mẫu riêng trong bộ câu hỏi cho lĩnh vực này.'
                      : 'Backend đang offline (DEMO). Khởi động FastAPI để tải bộ câu hỏi thật.'}
                  </div>
                ) : (
                  <div className="space-y-1.5 max-h-40 overflow-y-auto pr-1">
                    {matchedQuestions.slice(0, 4).map((q) => (
                      <button
                        key={q.id}
                        type="button"
                        onClick={() => onStartLookup(q.question, selectedDomain.name)}
                        className="w-full text-left px-3 py-2 rounded-xl bg-[#0A1D42]/80 hover:bg-[#2563EB]/30 border border-blue-400/20 text-[11px] text-slate-100 transition flex items-center justify-between gap-2"
                      >
                        <span className="line-clamp-2">{q.question}</span>
                        <ArrowRight className="w-3.5 h-3.5 text-[#22D3EE] shrink-0" />
                      </button>
                    ))}
                  </div>
                )}
              </div>

              <button
                type="button"
                onClick={() => onStartLookup('', selectedDomain.name)}
                className="w-full py-2.5 rounded-xl text-xs font-bold bg-gradient-to-r from-[#2563EB] to-[#06B6D4] text-white shadow-cyanGlow hover:brightness-110 transition flex items-center justify-center gap-2"
              >
                <MessageSquare className="w-4 h-4" />
                <span>Bắt đầu tra cứu lĩnh vực {selectedDomain.shortName}</span>
              </button>
            </div>
          </>
        )}

        {/* =============================================================== */}
        {/* ZONE 02: RAG LIBRARY                                            */}
        {/* =============================================================== */}
        {zoneId === 'rag' && (
          <>
            <div className="rounded-2xl bg-[#050E22]/85 border border-[#22D3EE]/30 p-3.5 space-y-2.5">
              <div className="flex items-center justify-between">
                <span className="text-[11px] font-bold uppercase tracking-wider text-[#22D3EE]">
                  Quy trình RAG (Vector Search)
                </span>
                <button
                  type="button"
                  onClick={() => onOpenVideo('video-02')}
                  className="text-[11px] font-semibold text-[#22D3EE] hover:underline flex items-center gap-1"
                >
                  <Film className="w-3.5 h-3.5" /> Video 02 · RAG
                </button>
              </div>
              <div className="flex flex-wrap items-center gap-1.5 text-[10px] font-semibold">
                {[
                  'User Question',
                  'Query Processing',
                  'Embedding',
                  'Supabase Vector / FTS',
                  'Retrieved Legal Chunks',
                ].map((stage, i, arr) => (
                  <div key={stage} className="flex items-center gap-1">
                    <span className="px-2 py-1 rounded-lg bg-[#2563EB]/20 border border-[#22D3EE]/35 text-cyan-100">
                      {stage}
                    </span>
                    {i < arr.length - 1 && <span className="text-[#22D3EE]">→</span>}
                  </div>
                ))}
              </div>
              <p className="text-[11px] text-slate-300 leading-relaxed">
                Văn bản pháp luật được tách theo cấu trúc Điều/Khoản/Điểm gắn metadata số hiệu, ngày hiệu lực và phiên bản ACTIVE, sau đó tìm kiếm ngữ nghĩa & toàn văn trên Supabase pgvector/FTS.
              </p>
            </div>

            <div className="rounded-2xl bg-[#050E22]/85 border border-blue-400/25 p-3.5 space-y-2.5">
              <div className="text-xs font-bold text-white flex items-center gap-1.5">
                <FileSearch className="w-4 h-4 text-[#22D3EE]" />
                <span>Truy xuất thử trên Supabase RAG (POST /api/rag/search)</span>
              </div>
              <div className="flex gap-2">
                <input
                  value={ragQuery}
                  onChange={(e) => setRagQuery(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter') handleRagSearch();
                  }}
                  placeholder="Nhập câu hỏi hoặc từ khóa điều luật..."
                  className="flex-1 px-3 py-2 rounded-xl text-xs bg-[#040B1A] border border-blue-400/25 text-white placeholder-slate-400 focus:outline-none focus:border-[#22D3EE]"
                />
                <button
                  type="button"
                  onClick={handleRagSearch}
                  disabled={ragLoading}
                  className="px-3.5 py-2 rounded-xl text-xs font-bold bg-[#22D3EE] text-[#050E22] hover:bg-cyan-300 disabled:opacity-50"
                >
                  {ragLoading ? '...' : 'Truy xuất'}
                </button>
              </div>
              <div className="flex flex-wrap gap-1.5">
                {[
                  'điều kiện kết hôn',
                  'quyền sử dụng đất ở',
                  'bảo hiểm xã hội một lần',
                ].map((sample) => (
                  <button
                    key={sample}
                    type="button"
                    onClick={async () => {
                      setRagQuery(sample);
                      setRagLoading(true);
                      setRagError(null);
                      try {
                        const res = await legalApi.ragSearch(sample, 5, 0.15);
                        setRagResult(res);
                      } catch (err: any) {
                        setRagError(err.message || 'Không kết nối được /api/rag/search.');
                      } finally {
                        setRagLoading(false);
                      }
                    }}
                    className="px-2 py-1 rounded-lg text-[10px] font-medium bg-[#0A1D42]/80 hover:bg-[#2563EB]/30 text-cyan-200 border border-blue-400/20"
                  >
                    Thử: {sample}
                  </button>
                ))}
              </div>

              {ragError && (
                <div className="p-2.5 rounded-xl bg-amber-500/15 border border-amber-400/35 text-[11px] text-amber-200">
                  {ragError}
                </div>
              )}

              {ragResult && (
                <div className="space-y-2 pt-2 border-t border-blue-400/20">
                  <div className="flex items-center justify-between text-[11px]">
                    <span className="text-slate-300">
                      Kết quả: <strong className="text-[#22D3EE]">{ragResult.total_hits}</strong> đoạn
                    </span>
                    <span className="text-[10px] text-slate-400 truncate max-w-[220px]">{ragResult.detail}</span>
                  </div>
                  {ragResult.hits.map((h, i) => (
                    <div
                      key={`${h.chunk_id || i}`}
                      className="rounded-xl bg-[#0A1D42]/70 border border-cyan-400/25 p-2.5 space-y-1.5"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div className="text-xs font-bold text-cyan-200">
                          {i + 1}. {h.document_name}
                        </div>
                        <span className="px-1.5 py-0.5 rounded text-[10px] font-bold bg-cyan-500/20 text-[#22D3EE] shrink-0">
                          {h.relevance_score.toFixed(2)}
                        </span>
                      </div>
                      <div className="flex flex-wrap gap-1 text-[10px]">
                        {h.document_number && (
                          <span className="px-1.5 py-0.5 rounded bg-white/10 text-slate-200">
                            {h.document_number}
                          </span>
                        )}
                        {h.article && (
                          <span className="px-1.5 py-0.5 rounded bg-[#D4AF37]/20 text-[#F3E5AB]">
                            {h.article}
                          </span>
                        )}
                        {h.clause && (
                          <span className="px-1.5 py-0.5 rounded bg-blue-500/20 text-blue-200">{h.clause}</span>
                        )}
                        {h.effective_date && (
                          <span className="px-1.5 py-0.5 rounded bg-white/5 text-slate-300">
                            Hiệu lực: {h.effective_date}
                          </span>
                        )}
                      </div>
                      <p className="text-[11px] text-slate-200 line-clamp-4 leading-relaxed">{h.content}</p>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="rounded-2xl bg-[#050E22]/85 border border-blue-400/25 p-3.5 space-y-2">
              <div className="text-xs font-bold text-white flex items-center gap-1.5">
                <Database className="w-4 h-4 text-[#22D3EE]" />
                <span>Kho văn bản pháp luật ({documents.length} văn bản)</span>
              </div>
              {documents.length === 0 ? (
                <div className="text-[11px] text-slate-400">
                  {backendOnline ? 'Chưa có văn bản nào được nạp.' : 'Kết nối Backend FastAPI để xem danh sách văn bản thật.'}
                </div>
              ) : (
                <div className="max-h-52 overflow-y-auto space-y-1.5 pr-1">
                  {documents.map((d) => (
                    <button
                      key={d.document_id}
                      type="button"
                      onClick={() => onOpenSourceDoc(d.document_id, d.title)}
                      className="w-full text-left px-3 py-2 rounded-xl bg-white/5 hover:bg-cyan-500/15 border border-white/10 flex items-center justify-between gap-2"
                    >
                      <div className="min-w-0">
                        <div className="text-xs font-semibold text-white truncate">{d.title}</div>
                        <div className="text-[10px] text-slate-400 truncate">
                          {d.document_number || d.document_type || 'Văn bản'} · {d.chunk_count} chunks
                        </div>
                      </div>
                      <span className="text-[10px] font-semibold text-[#22D3EE] shrink-0">Xem chunk</span>
                    </button>
                  ))}
                </div>
              )}
            </div>
          </>
        )}

        {/* =============================================================== */}
        {/* ZONE 03: AI AGENT CENTER                                        */}
        {/* =============================================================== */}
        {zoneId === 'agent' && (
          <>
            <div className="rounded-2xl bg-[#050E22]/85 border border-blue-400/30 p-3.5 space-y-2.5">
              <div className="flex items-center justify-between gap-2">
                <span className="text-[11px] font-bold uppercase tracking-wider text-[#38BDF8]">
                  Tình huống minh họa phân rã 4 nhánh
                </span>
                <button
                  type="button"
                  onClick={() => onOpenVideo('video-03')}
                  className="text-[11px] font-semibold text-[#22D3EE] hover:underline flex items-center gap-1"
                >
                  <Film className="w-3.5 h-3.5" /> Video 03 · Agent
                </button>
              </div>
              <div className="rounded-xl bg-[#0A1D42]/90 border border-[#22D3EE]/30 p-2.5 text-xs font-semibold text-white">
                “{AGENT_FEATURED_SCENARIO.question}”
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                {AGENT_FEATURED_SCENARIO.branches.map((br, idx) => (
                  <div key={br.id} className="rounded-xl bg-[#040B1A]/90 border border-white/10 p-2.5 space-y-1">
                    <div className="flex items-center gap-1.5">
                      <span
                        className="w-5 h-5 rounded-md text-[10px] font-bold text-[#050E22] flex items-center justify-center shrink-0"
                        style={{ backgroundColor: br.color }}
                      >
                        {idx + 1}
                      </span>
                      <span className="text-xs font-bold text-white leading-tight">{br.title}</span>
                    </div>
                    <p className="text-[11px] text-slate-300 leading-snug">{br.detail}</p>
                  </div>
                ))}
              </div>
              <button
                type="button"
                onClick={() => handleAgentAnalyze(AGENT_FEATURED_SCENARIO.question)}
                className="w-full py-2 rounded-xl text-xs font-bold bg-[#2563EB]/30 hover:bg-[#2563EB]/45 text-cyan-100 border border-[#22D3EE]/40 transition"
              >
                Phân tích tình huống mẫu này qua API thật
              </button>
            </div>

            <div className="rounded-2xl bg-[#050E22]/85 border border-blue-400/25 p-3.5 space-y-2.5">
              <div className="text-xs font-bold text-white flex items-center gap-1.5">
                <Cpu className="w-4 h-4 text-[#38BDF8]" />
                <span>Kiểm thử Phân tích Câu hỏi (POST /api/agent/analyze)</span>
              </div>
              <textarea
                rows={3}
                value={agentQuestion}
                onChange={(e) => setAgentQuestion(e.target.value)}
                placeholder="Nhập câu hỏi pháp luật phức tạp bất kỳ để AI Agent phân rã..."
                className="w-full px-3 py-2 rounded-xl text-xs bg-[#040B1A] border border-blue-400/25 text-white placeholder-slate-400 focus:outline-none focus:border-[#22D3EE]"
              />
              <button
                type="button"
                onClick={() => handleAgentAnalyze()}
                disabled={agentLoading}
                className="w-full py-2 rounded-xl text-xs font-bold bg-[#2563EB] hover:bg-blue-500 text-white transition disabled:opacity-50"
              >
                {agentLoading ? 'Đang phân tích...' : 'Chạy Agent Analyze'}
              </button>

              {agentError && (
                <div className="p-2.5 rounded-xl bg-amber-500/15 border border-amber-400/35 text-[11px] text-amber-200">
                  {agentError}
                </div>
              )}

              {agentResult && (
                <div className="pt-2 border-t border-blue-400/20 space-y-2">
                  <div className="flex flex-wrap gap-1.5 text-[10px]">
                    <span className="px-2 py-0.5 rounded-full bg-blue-500/20 text-blue-200 border border-blue-400/35 font-bold">
                      Lĩnh vực: {agentResult.detected_domain}
                    </span>
                    <span className="px-2 py-0.5 rounded-full bg-cyan-500/20 text-[#22D3EE] border border-cyan-400/35 font-bold">
                      {agentResult.needs_multi_document ? 'Truy xuất đa văn bản' : 'Truy xuất tập trung'}
                    </span>
                  </div>
                  {agentResult.issues.map((iss, idx) => (
                    <div key={idx} className="rounded-xl bg-[#040B1A] border border-blue-400/20 p-2.5 text-xs">
                      <div className="font-bold text-cyan-200">
                        Nhánh {idx + 1}: {iss.issue}
                      </div>
                      {iss.sub_query && (
                        <div className="text-[11px] text-slate-400 mt-1">Sub-query: {iss.sub_query}</div>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          </>
        )}

        {/* =============================================================== */}
        {/* ZONE 04: CITATION VALIDATOR                                     */}
        {/* =============================================================== */}
        {zoneId === 'validator' && (
          <>
            <div className="rounded-2xl bg-[#050E22]/85 border border-[#D4AF37]/40 p-3.5 space-y-2.5">
              <div className="flex items-center justify-between gap-2">
                <span className="text-[11px] font-bold uppercase tracking-wider text-[#D4AF37]">
                  Quy trình Kiểm chứng Trích dẫn
                </span>
                <button
                  type="button"
                  onClick={() => onOpenVideo('video-04')}
                  className="text-[11px] font-semibold text-[#D4AF37] hover:underline flex items-center gap-1"
                >
                  <Film className="w-3.5 h-3.5" /> Video 04 · Validator
                </button>
              </div>
              <div className="flex flex-wrap items-center gap-1 text-[10px] font-semibold">
                {[
                  'AI Generated Answer',
                  'Extract Legal Claims',
                  'Match Legal Evidence',
                  'Validate Citations',
                  'Validation Result',
                ].map((stage, i, arr) => (
                  <div key={stage} className="flex items-center gap-1">
                    <span className="px-2 py-1 rounded-lg bg-[#D4AF37]/15 border border-[#D4AF37]/35 text-[#F3E5AB]">
                      {stage}
                    </span>
                    {i < arr.length - 1 && <span className="text-[#D4AF37]">→</span>}
                  </div>
                ))}
              </div>
              <div className="flex flex-wrap gap-1.5 text-[10px] font-bold">
                <span className="px-2 py-0.5 rounded-full bg-emerald-500/20 text-emerald-300 border border-emerald-400/35">
                  PASS: {citationReport?.valid_count ?? 0}
                </span>
                <span className="px-2 py-0.5 rounded-full bg-rose-500/20 text-rose-300 border border-rose-400/35">
                  FAIL: {citationReport?.invalid_count ?? 0}
                </span>
                <span className="px-2 py-0.5 rounded-full bg-amber-500/20 text-amber-200 border border-amber-400/35">
                  INSUFFICIENT EVIDENCE:{' '}
                  {(citationReport?.insufficient_count ?? 0) + (citationReport?.needs_review_count ?? 0)}
                </span>
              </div>
            </div>

            <div className="rounded-2xl bg-[#050E22]/85 border border-blue-400/25 p-3.5 space-y-2.5">
              <div className="flex items-center justify-between">
                <div className="text-xs font-bold text-white flex items-center gap-1.5">
                  <ShieldCheck className="w-4 h-4 text-[#D4AF37]" />
                  <span>Đối chiếu Trích dẫn Thực tế (POST /api/citations/validate)</span>
                </div>
              </div>
              <div className="rounded-xl bg-amber-500/10 border border-amber-400/30 px-2.5 py-1.5 text-[10px] text-amber-200">
                Hệ thống kiểm tra 6 tiêu chí trên cơ sở dữ liệu gốc và tuyệt đối không tạo kết quả PASS giả.
              </div>

              <div className="flex flex-wrap gap-1.5">
                {[
                  {
                    label: 'Mẫu khớp DB (Hôn nhân & GĐ)',
                    claim: 'Nam từ đủ 20 tuổi trở lên, nữ từ đủ 18 tuổi trở lên được kết hôn theo quy định.',
                    doc: 'LUẬT HÔN NHÂN VÀ GIA ĐÌNH',
                    docNumber: '52/2014/QH13',
                    article: 'Điều 8',
                    evidence: '',
                  },
                  {
                    label: 'Mẫu sai số hiệu (Test FAIL)',
                    claim: 'Người lao động làm việc theo hợp đồng không xác định thời hạn phải báo trước ít nhất 45 ngày.',
                    doc: 'BỘ LUẬT LAO ĐỘNG',
                    docNumber: '999/2099/QH99',
                    article: 'Điều 35',
                    evidence: 'Số hiệu giả định không tồn tại trong văn bản.',
                  },
                  {
                    label: 'Mẫu ngoài kho (Test INSUFFICIENT)',
                    claim: 'Mức thuế suất thuế thu nhập cá nhân áp dụng cho thu nhập từ tiền lương.',
                    doc: '',
                    docNumber: '',
                    article: '',
                    evidence: '',
                  },
                ].map((preset) => (
                  <button
                    key={preset.label}
                    type="button"
                    onClick={() => {
                      setValClaim(preset.claim);
                      setValDoc(preset.doc);
                      setValDocNumber(preset.docNumber);
                      setValArticle(preset.article);
                      setValEvidence(preset.evidence);
                    }}
                    className="px-2 py-1 rounded-lg text-[10px] font-medium bg-[#0A1D42]/80 hover:bg-[#D4AF37]/20 text-[#F3E5AB] border border-[#D4AF37]/30"
                  >
                    {preset.label}
                  </button>
                ))}
              </div>

              <textarea
                rows={2}
                value={valClaim}
                onChange={(e) => setValClaim(e.target.value)}
                placeholder="Nhập nhận định pháp lý (Legal Claim) cần kiểm chứng..."
                className="w-full px-3 py-2 rounded-xl text-xs bg-[#040B1A] border border-blue-400/25 text-white placeholder-slate-400 focus:outline-none focus:border-[#D4AF37]"
              />
              <div className="grid grid-cols-2 gap-2">
                <input
                  value={valDoc}
                  onChange={(e) => setValDoc(e.target.value)}
                  placeholder="Tên văn bản (tùy chọn)"
                  className="px-3 py-1.5 rounded-xl text-xs bg-[#040B1A] border border-blue-400/25 text-white placeholder-slate-400 focus:outline-none focus:border-[#D4AF37]"
                />
                <input
                  value={valArticle}
                  onChange={(e) => setValArticle(e.target.value)}
                  placeholder="Điều / Khoản (tùy chọn)"
                  className="px-3 py-1.5 rounded-xl text-xs bg-[#040B1A] border border-blue-400/25 text-white placeholder-slate-400 focus:outline-none focus:border-[#D4AF37]"
                />
              </div>
              <textarea
                rows={2}
                value={valEvidence}
                onChange={(e) => setValEvidence(e.target.value)}
                placeholder="Đoạn bằng chứng đối chiếu (để trống để đối chiếu tự động trong DB nếu có)..."
                className="w-full px-3 py-2 rounded-xl text-xs bg-[#040B1A] border border-blue-400/25 text-white placeholder-slate-400 focus:outline-none focus:border-[#D4AF37]"
              />
              <button
                type="button"
                onClick={handleValidateCitation}
                disabled={valLoading}
                className="w-full py-2 rounded-xl text-xs font-bold bg-[#D4AF37] hover:bg-amber-400 text-[#050E22] transition disabled:opacity-50"
              >
                {valLoading ? 'Đang đối chiếu...' : 'Kiểm chứng ngay'}
              </button>

              {valError && (
                <div className="p-2.5 rounded-xl bg-amber-500/15 border border-amber-400/35 text-[11px] text-amber-200 flex items-start gap-2">
                  <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                  <span>{valError} — Không thể giả mạo trạng thái PASS khi Backend offline.</span>
                </div>
              )}

              {valResult && (
                <div className="pt-3 border-t border-blue-400/20 space-y-2.5">
                  <div className="flex items-center justify-between gap-2">
                    <CitationBadge status={valResult.validation_status} />
                    <span className="text-[11px] text-slate-300">
                      Độ khớp: <strong className="text-white">{Math.round(valResult.overlap_ratio * 100)}%</strong>
                    </span>
                  </div>
                  <div className="rounded-xl bg-[#040B1A] border border-white/10 p-2.5 text-xs text-slate-200">
                    <div className="text-[10px] font-bold uppercase text-slate-400 mb-1">
                      Lý do xác minh từ Backend
                    </div>
                    {valResult.reason}
                  </div>
                  <div className="grid grid-cols-2 gap-1.5 text-[10px]">
                    {[
                      ['Tồn tại văn bản', valResult.checks.document_exists],
                      ['Số hiệu hợp lệ', valResult.checks.number_valid],
                      ['Đúng Điều/Khoản', valResult.checks.structure_exists],
                      ['Khớp trích đoạn', valResult.checks.quote_matches],
                      ['Hỗ trợ Claim', valResult.checks.supports_claim],
                      ['Xác minh hiệu lực', valResult.checks.validity_verified],
                    ].map(([label, ok]) => (
                      <div
                        key={String(label)}
                        className={`px-2 py-1 rounded-lg border flex items-center justify-between ${
                          ok === true
                            ? 'bg-emerald-500/15 border-emerald-400/30 text-emerald-200'
                            : ok === false
                            ? 'bg-rose-500/15 border-rose-400/30 text-rose-200'
                            : 'bg-slate-800/70 border-white/10 text-slate-400'
                        }`}
                      >
                        <span>{label}</span>
                        <strong>{ok === true ? '✓' : ok === false ? '✕' : '—'}</strong>
                      </div>
                    ))}
                  </div>
                  {valResult.matched_evidence && (
                    <div className="rounded-xl bg-cyan-950/50 border border-cyan-400/25 p-2.5 text-[11px] text-cyan-100">
                      <div className="text-[10px] font-bold uppercase text-[#22D3EE] mb-1">
                        Bằng chứng tìm thấy trong văn bản gốc
                      </div>
                      {valResult.matched_evidence.slice(0, 320)}
                      {valResult.matched_evidence.length > 320 ? '…' : ''}
                    </div>
                  )}
                </div>
              )}
            </div>
          </>
        )}

        {/* =============================================================== */}
        {/* ZONE 05: DEMO ARENA                                             */}
        {/* =============================================================== */}
        {zoneId === 'arena' && (
          <>
            <div className="grid grid-cols-2 gap-2">
              <button
                type="button"
                onClick={onEnterPresentation}
                className="py-2.5 px-3 rounded-xl text-xs font-bold bg-[#D4AF37] hover:bg-amber-400 text-[#050E22] transition flex items-center justify-center gap-1.5"
              >
                <Presentation className="w-4 h-4" />
                <span>Presentation Mode</span>
              </button>
              <button
                type="button"
                onClick={() => onStartLookup(arenaQuestion)}
                className="py-2.5 px-3 rounded-xl text-xs font-bold bg-gradient-to-r from-[#2563EB] to-[#06B6D4] text-white transition flex items-center justify-center gap-1.5"
              >
                <MessageSquare className="w-4 h-4" />
                <span>Mở Tra cứu Thật</span>
              </button>
            </div>

            <div className="grid grid-cols-2 gap-2">
              <button
                type="button"
                onClick={() => onOpenVideo('video-01')}
                className="py-2 px-3 rounded-xl text-[11px] font-semibold bg-[#0A1D42] hover:bg-[#1E3A8A]/60 text-cyan-200 border border-cyan-400/30 flex items-center justify-center gap-1.5"
              >
                <Film className="w-3.5 h-3.5" /> Video 01 · Giới thiệu
              </button>
              <button
                type="button"
                onClick={() => onOpenVideo('video-05')}
                className="py-2 px-3 rounded-xl text-[11px] font-semibold bg-[#0A1D42] hover:bg-[#1E3A8A]/60 text-[#F3E5AB] border border-[#D4AF37]/35 flex items-center justify-center gap-1.5"
              >
                <Film className="w-3.5 h-3.5" /> Video 05 · Full Demo
              </button>
            </div>

            <div className="rounded-2xl bg-[#050E22]/85 border border-[#22D3EE]/30 p-3.5 space-y-2.5">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold text-white flex items-center gap-1.5">
                  <Play className="w-4 h-4 text-[#22D3EE]" />
                  <span>Chạy Demo Trực tiếp Toàn Pipeline</span>
                </span>
                <span className="text-[10px] px-2 py-0.5 rounded-full bg-cyan-500/15 text-[#22D3EE] border border-cyan-400/30">
                  POST /api/v1/ask
                </span>
              </div>

              <div className="flex gap-2">
                <input
                  value={arenaQuestion}
                  onChange={(e) => setArenaQuestion(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter') handleArenaRun();
                  }}
                  placeholder="Nhập câu hỏi hoặc chọn tình huống mẫu..."
                  className="flex-1 px-3 py-2 rounded-xl text-xs bg-[#040B1A] border border-blue-400/25 text-white placeholder-slate-400 focus:outline-none focus:border-[#22D3EE]"
                />
                <button
                  type="button"
                  onClick={() => handleArenaRun()}
                  disabled={arenaLoading}
                  className="px-3.5 py-2 rounded-xl text-xs font-bold bg-[#22D3EE] text-[#050E22] hover:bg-cyan-300 disabled:opacity-50"
                >
                  {arenaLoading ? '...' : 'Chạy'}
                </button>
              </div>

              {questions.length > 0 && (
                <div className="space-y-1">
                  <div className="text-[10px] font-bold uppercase text-slate-400">
                    Tình huống pháp luật mẫu (dữ liệu thật)
                  </div>
                  {questions.slice(0, 3).map((q) => (
                    <button
                      key={q.id}
                      type="button"
                      onClick={() => handleArenaRun(q.question)}
                      className="w-full text-left px-2.5 py-1.5 rounded-lg bg-white/5 hover:bg-cyan-500/15 border border-white/10 text-[11px] text-slate-200 truncate"
                    >
                      ▶ {q.question}
                    </button>
                  ))}
                </div>
              )}

              {arenaError && (
                <div className="p-2.5 rounded-xl bg-amber-500/15 border border-amber-400/35 text-[11px] text-amber-200">
                  {arenaError}
                </div>
              )}

              {arenaResult && (
                <div className="pt-2 border-t border-blue-400/20 space-y-2">
                  <div className="flex items-center justify-between gap-2">
                    <CitationBadge status={arenaResult.citation_status} />
                    <span className="text-[10px] text-slate-300">
                      {arenaResult.processing_time_ms} ms · {arenaResult.is_mock ? 'DEMO' : 'LIVE'}
                    </span>
                  </div>
                  <div className="space-y-1">
                    {arenaResult.processing_status.steps.map((st) => (
                      <div
                        key={st.step_number}
                        className="flex items-center justify-between gap-2 text-[11px] px-2.5 py-1 rounded-lg bg-[#040B1A] border border-white/10"
                      >
                        <span className="text-slate-200 truncate">
                          {st.step_number}. {st.label}
                        </span>
                        <span
                          className={`text-[9px] font-bold uppercase shrink-0 ${
                            st.status === 'completed' ? 'text-emerald-300' : 'text-amber-300'
                          }`}
                        >
                          {st.status}
                        </span>
                      </div>
                    ))}
                  </div>
                  <button
                    type="button"
                    onClick={() => onStartLookup(arenaResult.question)}
                    className="w-full py-2 rounded-xl text-xs font-bold bg-cyan-500/20 hover:bg-cyan-500/30 text-cyan-100 border border-cyan-400/40 flex items-center justify-center gap-1.5"
                  >
                    <BookOpen className="w-3.5 h-3.5" />
                    <span>Xem chi tiết 5 phần trong AI Chat Workspace</span>
                  </button>
                </div>
              )}
            </div>
          </>
        )}
      </div>
    </motion.aside>
  );
}
