'use client';

import dynamic from 'next/dynamic';
import Link from 'next/link';
import { useCallback, useEffect, useRef, useState } from 'react';
import {
  Compass,
  Cpu,
  Database,
  Film,
  Globe,
  Map,
  MessageSquare,
  PlayCircle,
  Presentation,
  Scale,
  ShieldCheck,
  Sparkles,
  ZoomIn,
  ZoomOut,
} from 'lucide-react';
import {
  AI_GUIDE_TOPICS,
  LEGAL_DOMAINS,
  PRESENTATION_CHAPTERS,
  VIDEOS,
  ZONES,
  type AgentAnimationState,
  type VideoId,
  type ZoneId,
} from '../../data/worldData';
import { deriveRuntimeHealthState, legalApi, type RuntimeHealthState } from '../../services/api';
import type {
  CitationReportResponse,
  CitationStatus,
  LegalDocumentSummary,
  QuestionItem,
} from '../../types/legal';
import { LegalChatWorkspace } from '../chat/LegalChatWorkspace';
import { AiGuideHud } from './AiGuideHud';
import type { CameraRequest } from './CameraRig';
import { Campus2DFallback } from './Campus2DFallback';
import { PresentationOverlay } from './PresentationOverlay';
import { SourceDocumentModal } from './SourceDocumentModal';
import { VideoShowcaseModal } from './VideoShowcaseModal';
import { JusticeStoryIntro } from './JusticeStoryIntro';
import { ZoneInspectorDrawer } from './ZoneInspectorDrawer';

const LegalCampus3D = dynamic(
  () => import('./LegalCampus3D').then((mod) => mod.LegalCampus3D),
  { ssr: false }
);

type ExperienceMode = 'explore' | 'app' | 'presentation';

export function LegalAiWorldExperience() {
  const worldRootRef = useRef<HTMLDivElement | null>(null);

  const [mode, setMode] = useState<ExperienceMode>('explore');
  const [rendererMode, setRendererMode] = useState<'3d' | '2d'>('3d');
  const [activeZone, setActiveZone] = useState<ZoneId>('overview');
  const [drawerZone, setDrawerZone] = useState<ZoneId | null>(null);
  const [selectedDomainId, setSelectedDomainId] = useState<string>('lao-dong');

  // Camera & AI Guide state
  const [cameraRequest, setCameraRequest] = useState<CameraRequest>({
    position: ZONES.overview.cameraPos,
    target: ZONES.overview.target,
    nonce: 0,
  });
  const [zoomDeltaRequest, setZoomDeltaRequest] = useState<{ factor: number; nonce: number } | null>(null);

  const [guideOpen, setGuideOpen] = useState(true);
  const [guideTitle, setGuideTitle] = useState(AI_GUIDE_TOPICS.welcome.title);
  const [guideText, setGuideText] = useState(AI_GUIDE_TOPICS.welcome.text);
  const [agentAnim, setAgentAnim] = useState<AgentAnimationState>('greeting');
  const [agentTargetPos, setAgentTargetPos] = useState<[number, number, number]>(
    ZONES.overview.agentPos
  );
  const [agentLookTarget, setAgentLookTarget] = useState<[number, number, number]>(
    ZONES.overview.target
  );

  // Backend real data state
  const [isLoadingData, setIsLoadingData] = useState(true);
  const [backendOnline, setBackendOnline] = useState(false);
  const [appMode, setAppMode] = useState<'demo' | 'live'>('demo');
  const [runtimeHealth, setRuntimeHealth] = useState<RuntimeHealthState>('offline');
  const [documents, setDocuments] = useState<LegalDocumentSummary[]>([]);
  const [totalChunks, setTotalChunks] = useState(0);
  const [questions, setQuestions] = useState<QuestionItem[]>([]);
  const [totalQuestions, setTotalQuestions] = useState(0);
  const [citationReport, setCitationReport] = useState<CitationReportResponse | null>(null);
  const [validatorStatus, setValidatorStatus] = useState<CitationStatus>('UNVERIFIED');

  // Modals & App handoff state
  const [showStoryIntro, setShowStoryIntro] = useState(false);
  const [activeVideoId, setActiveVideoId] = useState<VideoId | null>(null);

  useEffect(() => {
    try {
      if (!window.sessionStorage.getItem('legal_ai_story_seen')) {
        setShowStoryIntro(true);
      }
    } catch {}
  }, []);
  const [sourceDocModal, setSourceDocModal] = useState<{
    docId: string;
    title: string;
    article?: string | null;
  } | null>(null);
  const [chatSeedQuestion, setChatSeedQuestion] = useState('');
  const [chatSeedDomain, setChatSeedDomain] = useState('');

  // Presentation Mode state
  const [presIndex, setPresIndex] = useState(0);
  const [presAutoPlay, setPresAutoPlay] = useState(false);
  const [presCountdown, setPresCountdown] = useState(PRESENTATION_CHAPTERS[0].durationSec);

  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    const retryDelays = [2000, 4000, 8000];
    let retryTimer: ReturnType<typeof setTimeout> | null = null;

    const sleepWithAbort = (ms: number) =>
      new Promise<boolean>((resolve) => {
        if (signal.aborted) {
          resolve(false);
          return;
        }
        retryTimer = setTimeout(() => {
          retryTimer = null;
          resolve(!signal.aborted);
        }, ms);
      });

    const bootstrap = async () => {
      setIsLoadingData(true);
      let statusData: Awaited<ReturnType<typeof legalApi.getStatus>> | null = null;

      // Giai đoạn 1: Kiểm tra /api/status trước với retry có giới hạn (2s, 4s, 8s) cho cold start
      for (let attempt = 0; attempt <= retryDelays.length; attempt++) {
        if (signal.aborted) return;
        try {
          statusData = await legalApi.getStatus(signal);
          break;
        } catch {
          if (signal.aborted) return;
          if (attempt < retryDelays.length) {
            const keepGoing = await sleepWithAbort(retryDelays[attempt]);
            if (!keepGoing) return;
          }
        }
      }

      if (signal.aborted) return;
      if (!statusData) {
        setBackendOnline(false);
        setRuntimeHealth('offline');
        setDocuments([]);
        setTotalChunks(0);
        setIsLoadingData(false);
        return;
      }

      const isLiveMode = statusData.app_mode === 'live';
      setBackendOnline(true);
      setAppMode(statusData.app_mode);
      setRuntimeHealth(deriveRuntimeHealthState(statusData, true));

      // Giai đoạn 2: Tải dữ liệu corpus Supabase (chỉ gọi local docs khi KHÔNG phải LIVE)
      const [summaryRes, qDocsRes, docsRes] = await Promise.allSettled([
        legalApi.getTeamDataSummary(),
        legalApi.getQdrantDocuments(),
        isLiveMode ? Promise.resolve(null) : legalApi.getLegalDocuments('', signal),
      ]);
      if (signal.aborted) return;

      const hasSupaDocs =
        qDocsRes.status === 'fulfilled' && Array.isArray(qDocsRes.value?.items) && qDocsRes.value.items.length > 0;
      const localDocs =
        !isLiveMode && docsRes.status === 'fulfilled' && docsRes.value ? docsRes.value.items || [] : [];
      const localChunks =
        !isLiveMode && docsRes.status === 'fulfilled' && docsRes.value ? docsRes.value.total_chunks || 0 : 0;

      if (hasSupaDocs && (isLiveMode || localDocs.length === 0)) {
        const mappedDocs: LegalDocumentSummary[] = qDocsRes.value.items.map((d: any, idx: number) => ({
          document_id: String(d.so_hieu || d.file_goc || `supa_${idx}`),
          title: String(d.ten_van_ban || d.file_goc || 'Văn bản pháp luật'),
          domain: d.linh_vuc || d.domain || null,
          document_number: d.so_hieu || null,
          document_type: d.loai_van_ban || null,
          issue_date: d.ngay_ban_hanh || null,
          status: 'active',
          source: 'supabase_pgvector',
          file_path: String(d.file_goc || ''),
          checksum: '',
          ingestion_date: String(d.ngay_ban_hanh || ''),
          chunk_count: Number(d.chunks_count || 0),
          qdrant_sync_status: 'synced',
          qdrant_synced_chunks: Number(d.chunks_count || 0),
          needs_review: false,
        }));
        setDocuments(mappedDocs);
        const supaChunks =
          summaryRes.status === 'fulfilled'
            ? Number(summaryRes.value?.qdrant_corpus?.total_chunks || 0)
            : mappedDocs.reduce((acc, item) => acc + (item.chunk_count || 0), 0);
        setTotalChunks(supaChunks);
      } else if (isLiveMode) {
        // Trong chế độ LIVE, tuyệt đối không fallback sang dữ liệu local/packaged nếu Supabase chưa phản hồi
        setDocuments([]);
        setTotalChunks(0);
      } else if (localDocs.length > 0) {
        setDocuments(localDocs);
        setTotalChunks(localChunks);
      }
      setIsLoadingData(false);

      // Giai đoạn 3: Lazy-load câu hỏi mẫu và báo cáo trích dẫn ở nền (không chặn UI)
      Promise.allSettled([
        legalApi.getAllQuestions(),
        legalApi.getCitationReport(signal),
        legalApi.getTeamEvalQuestions(),
      ]).then(([qRes, citRes, evalQRes]) => {
        if (signal.aborted) return;
        const localQs = qRes.status === 'fulfilled' ? qRes.value.items || [] : [];
        const localQTotal = qRes.status === 'fulfilled' ? qRes.value.total_questions || 0 : 0;
        if (localQs.length > 0) {
          setQuestions(localQs);
          setTotalQuestions(localQTotal);
        } else if (evalQRes.status === 'fulfilled' && Array.isArray(evalQRes.value?.items) && evalQRes.value.items.length > 0) {
          const mappedQs: QuestionItem[] = evalQRes.value.items.map((q: any, idx: number) => ({
            id: String(q.id || `eval_${idx}`),
            question_code: q.id ? String(q.id) : null,
            domain: String(q.domain || q.linh_vuc || 'tong_hop'),
            category_id: idx + 1,
            category_name: String(q.category || 'Pháp luật'),
            difficulty: String(q.category || 'Medium'),
            question: String(q.question || ''),
            source_file: 'eval_questions',
          }));
          setQuestions(mappedQs);
          setTotalQuestions(Number(evalQRes.value.total || mappedQs.length));
        } else if (summaryRes.status === 'fulfilled') {
          setTotalQuestions(Number(summaryRes.value?.agent_branch?.eval_questions_count || 0));
        }
        if (citRes.status === 'fulfilled') {
          setCitationReport(citRes.value);
        }
      });
    };

    bootstrap();

    return () => {
      controller.abort();
      if (retryTimer) clearTimeout(retryTimer);
    };
  }, []);

  const focusZone = useCallback(
    (zoneId: ZoneId, openDrawer = true) => {
      const z = ZONES[zoneId];
      setActiveZone(zoneId);
      setDrawerZone(openDrawer && zoneId !== 'overview' ? zoneId : null);
      setCameraRequest((prev) => ({
        position: z.cameraPos,
        target: z.target,
        nonce: prev.nonce + 1,
      }));
      setAgentTargetPos(z.agentPos);
      setAgentLookTarget(z.target);
      setAgentAnim(zoneId === 'overview' ? 'greeting' : 'pointing');
      setGuideTitle(`${z.code} · ${z.name}`);
      setGuideText(z.guideSpeech);
    },
    []
  );

  const handleSelectDomain = useCallback(
    (domainId: string, worldPos?: [number, number, number]) => {
      setSelectedDomainId(domainId);
      setActiveZone('discovery');
      setDrawerZone('discovery');
      const idx = LEGAL_DOMAINS.findIndex((d) => d.id === domainId);
      const dom = idx >= 0 ? LEGAL_DOMAINS[idx] : undefined;
      let resolvedWorldPos = worldPos;
      if (!resolvedWorldPos && idx >= 0) {
        const base = ZONES.discovery.position;
        const angle = (idx / LEGAL_DOMAINS.length) * Math.PI * 2 - Math.PI / 2;
        const radius = 4.65;
        resolvedWorldPos = [
          base[0] + Math.cos(angle) * radius,
          0,
          base[2] + Math.sin(angle) * radius,
        ];
      }
      if (resolvedWorldPos) {
        setCameraRequest((prev) => ({
          position: [resolvedWorldPos[0] - 5.5, 7.2, resolvedWorldPos[2] + 7.5],
          target: [resolvedWorldPos[0], 0.9, resolvedWorldPos[2]],
          nonce: prev.nonce + 1,
        }));
        setAgentTargetPos(ZONES.discovery.agentPos);
        setAgentLookTarget(resolvedWorldPos);
        setAgentAnim('pointing');
      }
      if (dom) {
        setGuideTitle(`Lĩnh vực · ${dom.name}`);
        setGuideText(`${dom.description} (${dom.corpusNote})`);
      }
    },
    []
  );

  const goToChapter = useCallback(
    (idx: number) => {
      const safe = ((idx % PRESENTATION_CHAPTERS.length) + PRESENTATION_CHAPTERS.length) % PRESENTATION_CHAPTERS.length;
      const ch = PRESENTATION_CHAPTERS[safe];
      setPresIndex(safe);
      setPresCountdown(ch.durationSec);
      const z = ZONES[ch.zoneId];
      setActiveZone(ch.zoneId);
      setCameraRequest((prev) => ({
        position: z.cameraPos,
        target: z.target,
        nonce: prev.nonce + 1,
      }));
      setAgentTargetPos(z.agentPos);
      setAgentLookTarget(z.target);
      setAgentAnim(ch.agentAnim);
    },
    []
  );

  useEffect(() => {
    if (mode !== 'presentation' || !presAutoPlay || activeVideoId !== null) return;
    const timer = setInterval(() => {
      setPresCountdown((c) => {
        if (c <= 1) {
          goToChapter(presIndex + 1);
          return PRESENTATION_CHAPTERS[(presIndex + 1) % PRESENTATION_CHAPTERS.length].durationSec;
        }
        return c - 1;
      });
    }, 1000);
    return () => clearInterval(timer);
  }, [mode, presAutoPlay, presIndex, activeVideoId, goToChapter]);

  useEffect(() => {
    if (mode !== 'presentation') return;
    function onKeyDown(e: KeyboardEvent) {
      if (activeVideoId !== null) {
        if (e.key === 'Escape') setActiveVideoId(null);
        return;
      }
      if (e.key === 'ArrowRight') {
        e.preventDefault();
        goToChapter(presIndex + 1);
      } else if (e.key === 'ArrowLeft') {
        e.preventDefault();
        goToChapter(presIndex - 1);
      } else if (e.key === ' ') {
        e.preventDefault();
        setPresAutoPlay((p) => !p);
      }
    }
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [mode, presIndex, activeVideoId, goToChapter]);

  function handleModeSwitch(next: ExperienceMode) {
    setMode(next);
    if (next !== 'presentation') {
      setPresAutoPlay(false);
    }
    if (next === 'presentation') {
      setDrawerZone(null);
      goToChapter(presIndex);
    } else if (next === 'app') {
      setDrawerZone(null);
    }
  }

  function handleStartLookup(seedQuestion: string, seedDomain = '') {
    setChatSeedQuestion(seedQuestion);
    setChatSeedDomain(seedDomain);
    handleModeSwitch('app');
  }

  if (mode === 'app') {
    return (
      <LegalChatWorkspace
        initialQuestion={chatSeedQuestion}
        initialDomain={chatSeedDomain}
        embeddedInWorld
        onSwitchMode={handleModeSwitch}
      />
    );
  }

  return (
    <div ref={worldRootRef} className="relative w-screen h-screen overflow-hidden world-backdrop text-slate-100">
      {/* 3D WebGL Canvas OR 2D Fallback */}
      <div className="absolute inset-0 z-0">
        {rendererMode === '3d' ? (
          <LegalCampus3D
            activeZone={activeZone}
            selectedDomainId={selectedDomainId}
            agentAnim={agentAnim}
            agentTargetPos={agentTargetPos}
            agentLookTarget={agentLookTarget}
            cameraRequest={cameraRequest}
            zoomDeltaRequest={zoomDeltaRequest}
            validatorStatus={validatorStatus}
            onSelectZone={(z) => focusZone(z, true)}
            onSelectDomain={(domId, pos) => handleSelectDomain(domId, pos)}
            onClickAgent={() => {
              setGuideOpen(true);
              setGuideTitle(AI_GUIDE_TOPICS.welcome.title);
              setGuideText(AI_GUIDE_TOPICS.welcome.text);
              setAgentAnim('greeting');
            }}
            onAgentAnimChange={setAgentAnim}
            onOpenVideo={(vid) => setActiveVideoId(vid)}
            onWebGLUnsupported={() => setRendererMode('2d')}
          />
        ) : (
          <Campus2DFallback
            activeZone={activeZone}
            selectedDomainId={selectedDomainId}
            onSelectZone={(z) => focusZone(z, true)}
            onSelectDomain={(domId) => handleSelectDomain(domId)}
            onOpenVideo={(vid) => setActiveVideoId(vid)}
            onOpenApp={() => handleModeSwitch('app')}
          />
        )}
      </div>

      {/* Top Glassmorphic Navigation Bar */}
      <header className="fixed top-0 inset-x-0 z-40 px-3 sm:px-5 py-2.5 pointer-events-none">
        <div className="max-w-[1600px] mx-auto glass-panel rounded-2xl px-3 sm:px-4 py-2 flex items-center justify-between gap-2 pointer-events-auto">
          {/* Brand */}
          <button
            type="button"
            onClick={() => focusZone('overview', false)}
            className="flex items-center gap-2.5 text-left min-w-0 shrink"
          >
            <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-[#0F2544] to-[#2563EB] border border-[#D4AF37]/60 text-[#D4AF37] flex items-center justify-center shrink-0 shadow-goldGlow">
              <Scale className="w-5 h-5" />
            </div>
            <div className="min-w-0">
              <div className="text-xs sm:text-sm font-extrabold tracking-tight text-white truncate">
                LEGAL AI ASSISTANT
              </div>
              <div className="text-[10px] text-[#22D3EE] truncate hidden xl:block">
                Immersive 3D Legal Knowledge World
              </div>
            </div>
          </button>

          {/* 3-Mode Switcher */}
          <div className="flex items-center gap-1 bg-[#040B1A]/90 p-1 rounded-xl border border-blue-400/25 shrink-0">
            <button
              type="button"
              onClick={() => handleModeSwitch('explore')}
              className={`px-2.5 sm:px-3 py-1.5 rounded-lg text-xs font-semibold flex items-center gap-1.5 transition ${
                mode === 'explore'
                  ? 'bg-[#2563EB]/30 text-[#22D3EE] border border-[#22D3EE]/55'
                  : 'text-slate-300 hover:text-white'
              }`}
            >
              <Globe className="w-3.5 h-3.5" />
              <span className="hidden sm:inline">3D Exploration</span>
            </button>
            <button
              type="button"
              onClick={() => handleModeSwitch('app')}
              className="px-2.5 sm:px-3 py-1.5 rounded-lg text-xs font-semibold text-slate-300 hover:text-white hover:bg-white/10 flex items-center gap-1.5 transition"
            >
              <MessageSquare className="w-3.5 h-3.5" />
              <span className="hidden sm:inline">Legal AI App</span>
            </button>
            <button
              type="button"
              onClick={() => handleModeSwitch('presentation')}
              className={`px-2.5 sm:px-3 py-1.5 rounded-lg text-xs font-semibold flex items-center gap-1.5 transition ${
                mode === 'presentation'
                  ? 'bg-[#D4AF37]/25 text-[#F3E5AB] border border-[#D4AF37]/60'
                  : 'text-slate-300 hover:text-white'
              }`}
            >
              <Presentation className="w-3.5 h-3.5" />
              <span className="hidden sm:inline">Presentation</span>
            </button>
          </div>

          {/* Right Utilities */}
          <div className="flex items-center gap-1.5 shrink-0">
            <span
              className={`hidden md:inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[10px] font-bold border ${
                runtimeHealth === 'live'
                  ? 'bg-emerald-500/20 text-emerald-300 border-emerald-400/40'
                  : isLoadingData
                    ? 'bg-cyan-500/20 text-cyan-200 border-cyan-400/40'
                    : runtimeHealth === 'degraded'
                      ? 'bg-amber-500/20 text-amber-200 border-amber-400/40'
                      : runtimeHealth === 'demo'
                        ? 'bg-blue-500/20 text-blue-200 border-blue-400/40'
                        : 'bg-rose-500/20 text-rose-200 border-rose-400/40'
              }`}
            >
              {isLoadingData
                ? 'ĐANG KẾT NỐI...'
                : runtimeHealth === 'live'
                  ? 'LIVE'
                  : runtimeHealth === 'degraded'
                    ? 'DEGRADED'
                    : runtimeHealth === 'demo'
                      ? 'DEMO'
                      : 'OFFLINE'}
            </span>

            <button
              type="button"
              onClick={() => setRendererMode((r) => (r === '3d' ? '2d' : '3d'))}
              className="px-2.5 py-1.5 rounded-xl text-[11px] font-semibold bg-[#0A1D42] hover:bg-[#1E3A8A] text-slate-100 border border-blue-400/30 flex items-center gap-1.5"
              title="Chuyển đổi 3D WebGL / Bản đồ 2D Fallback"
            >
              <Map className="w-3.5 h-3.5 text-[#22D3EE]" />
              <span className="hidden xl:inline">{rendererMode === '3d' ? 'Fallback 2D' : 'Chế độ 3D'}</span>
            </button>

            <button
              type="button"
              onClick={() => setShowStoryIntro(true)}
              className="px-2.5 py-1.5 rounded-xl text-[11px] font-semibold bg-violet-500/20 hover:bg-violet-500/30 text-violet-200 border border-violet-400/40 flex items-center gap-1.5"
              title="Xem câu chuyện — The Journey of Justice"
            >
              <PlayCircle className="w-3.5 h-3.5 text-[#35D9F2]" />
              <span className="hidden lg:inline">Xem câu chuyện</span>
            </button>

            <button
              type="button"
              onClick={() => setActiveVideoId('video-01')}
              aria-label="Xem danh sách video minh họa"
              title="Xem danh sách video minh họa"
              className="px-2.5 py-1.5 rounded-xl text-[11px] font-semibold bg-cyan-500/15 hover:bg-cyan-500/25 text-[#22D3EE] border border-cyan-400/40 flex items-center gap-1.5 shrink-0"
            >
              <Film className="w-3.5 h-3.5" />
              <span className="hidden lg:inline">{VIDEOS.length} Videos</span>
            </button>

            <Link
              href="/documents"
              className="hidden md:inline-flex px-2.5 py-1.5 rounded-xl text-[11px] font-semibold bg-white/10 hover:bg-white/20 text-slate-100 whitespace-nowrap shrink-0"
            >
              Văn bản
            </Link>
            <Link
              href="/admin"
              className="hidden md:inline-flex px-2.5 py-1.5 rounded-xl text-[11px] font-semibold bg-[#D4AF37]/20 hover:bg-[#D4AF37]/30 text-[#F3E5AB] border border-[#D4AF37]/40 whitespace-nowrap shrink-0"
            >
              Admin
            </Link>
          </div>
        </div>
      </header>

      {/* Exploration HUD */}
      {mode === 'explore' && (
        <>
          {/* Hero Card when at Overview */}
          {activeZone === 'overview' && !drawerZone && (
            <div className="fixed top-[76px] left-4 sm:left-6 z-20 max-w-md pointer-events-auto">
              <div className="glass-panel rounded-2xl p-4 sm:p-5 border border-[#22D3EE]/35 space-y-3">
                <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wider bg-[#D4AF37]/20 text-[#F3E5AB] border border-[#D4AF37]/45">
                  LEGAL AI WORLD · TRÌNH DIỄN CÔNG NGHỆ
                </div>
                <div>
                  <h1 className="text-xl sm:text-2xl font-extrabold tracking-tight text-white">
                    LEGAL AI ASSISTANT
                  </h1>
                  <p className="mt-1 text-xs sm:text-sm text-blue-100 font-medium leading-relaxed">
                    “Tra cứu pháp luật thông minh – Tìm kiếm chính xác – Trích dẫn có kiểm chứng.”
                  </p>
                </div>

                <div className="flex flex-wrap gap-1.5 text-[11px]">
                  <span className="glass-pill px-2.5 py-1 rounded-xl text-cyan-200 font-semibold">
                    {isLoadingData ? '...' : documents.length} Văn bản thật
                  </span>
                  <span className="glass-pill px-2.5 py-1 rounded-xl text-[#F3E5AB] font-semibold">
                    {isLoadingData ? '...' : totalChunks.toLocaleString('vi-VN')} Chunks
                  </span>
                  <span className="glass-pill px-2.5 py-1 rounded-xl text-blue-200 font-semibold">
                    {isLoadingData ? '...' : totalQuestions} Câu hỏi mẫu
                  </span>
                </div>

                <div className="flex flex-wrap items-center gap-2 pt-0.5">
                  <button
                    type="button"
                    onClick={() => handleModeSwitch('app')}
                    className="px-3.5 py-2 rounded-xl text-xs font-bold bg-gradient-to-r from-[#2563EB] to-[#06B6D4] text-white shadow-cyanGlow hover:brightness-110 flex items-center gap-1.5"
                  >
                    <Sparkles className="w-3.5 h-3.5" />
                    <span>Tra cứu pháp luật ngay</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => handleModeSwitch('presentation')}
                    className="px-3.5 py-2 rounded-xl text-xs font-semibold bg-[#0A1D42] hover:bg-[#1E3A8A] text-[#F3E5AB] border border-[#D4AF37]/45 flex items-center gap-1.5"
                  >
                    <PlayCircle className="w-3.5 h-3.5" />
                    <span>Presentation Mode</span>
                  </button>
                </div>
              </div>
            </div>
          )}

          {/* Bottom-Left AI Guide HUD */}
          <div className="fixed bottom-[76px] left-4 sm:left-6 z-20 pointer-events-auto">
            <AiGuideHud
              open={guideOpen}
              title={guideTitle}
              text={guideText}
              animation={agentAnim}
              onToggleOpen={setGuideOpen}
              onSelectTopic={(topicKey, targetZone) => {
                const t = AI_GUIDE_TOPICS[topicKey];
                setGuideTitle(t.title);
                setGuideText(t.text);
                setAgentAnim(t.anim);
                if (targetZone) {
                  const z = ZONES[targetZone];
                  setActiveZone(targetZone);
                  setAgentTargetPos(z.agentPos);
                  setAgentLookTarget(z.target);
                  setCameraRequest((prev) => ({
                    position: z.cameraPos,
                    target: z.target,
                    nonce: prev.nonce + 1,
                  }));
                }
              }}
              onPreviewAnimation={(anim) => {
                setAgentAnim(anim);
                if (anim === 'walking') {
                  setAgentTargetPos((prev) =>
                    prev[0] > 0 ? [-4.2, 0, 5.2] : [4.2, 0, 5.2]
                  );
                }
              }}
            />
          </div>

          {/* Bottom-Center Zone Quick Dock + Camera Zoom */}
          <div className="fixed bottom-3.5 left-1/2 -translate-x-1/2 z-20 max-w-[96vw] flex items-center gap-2 pointer-events-auto">
            <div className="glass-panel rounded-2xl p-1.5 flex items-center gap-1 overflow-x-auto border border-blue-400/30">
              {(
                [
                  { id: 'overview', label: 'Toàn cảnh', icon: Globe },
                  { id: 'discovery', label: '01 · Discovery', icon: Compass },
                  { id: 'rag', label: '02 · RAG Library', icon: Database },
                  { id: 'agent', label: '03 · AI Agent', icon: Cpu },
                  { id: 'validator', label: '04 · Validator', icon: ShieldCheck },
                  { id: 'arena', label: '05 · Demo Arena', icon: PlayCircle },
                ] as const
              ).map((item) => {
                const Icon = item.icon;
                const active = activeZone === item.id;
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => focusZone(item.id, item.id !== 'overview')}
                    className={`px-3 py-2 rounded-xl text-xs font-semibold flex items-center gap-1.5 whitespace-nowrap shrink-0 border transition ${
                      active
                        ? 'bg-[#2563EB]/35 border-[#22D3EE] text-white shadow-cyanGlow'
                        : 'border-transparent text-slate-300 hover:text-white hover:bg-white/10'
                    }`}
                  >
                    <Icon className={`w-3.5 h-3.5 ${active ? 'text-[#22D3EE]' : 'text-blue-300'}`} />
                    <span>{item.label}</span>
                  </button>
                );
              })}
            </div>

            {rendererMode === '3d' && (
              <div className="hidden sm:flex items-center gap-1 glass-panel rounded-2xl p-1.5 border border-blue-400/30 shrink-0">
                <button
                  type="button"
                  onClick={() =>
                    setZoomDeltaRequest((prev) => ({ factor: 0.78, nonce: (prev?.nonce || 0) + 1 }))
                  }
                  className="w-8 h-8 rounded-xl flex items-center justify-center text-slate-200 hover:text-[#22D3EE] hover:bg-white/10"
                  title="Phóng to"
                >
                  <ZoomIn className="w-4 h-4" />
                </button>
                <button
                  type="button"
                  onClick={() =>
                    setZoomDeltaRequest((prev) => ({ factor: 1.25, nonce: (prev?.nonce || 0) + 1 }))
                  }
                  className="w-8 h-8 rounded-xl flex items-center justify-center text-slate-200 hover:text-[#22D3EE] hover:bg-white/10"
                  title="Thu nhỏ"
                >
                  <ZoomOut className="w-4 h-4" />
                </button>
              </div>
            )}
          </div>

          <ZoneInspectorDrawer
            zoneId={drawerZone}
            selectedDomainId={selectedDomainId}
            backendOnline={backendOnline}
            appMode={appMode}
            documents={documents}
            questions={questions}
            citationReport={citationReport}
            onClose={() => setDrawerZone(null)}
            onSelectDomain={(domId) => handleSelectDomain(domId)}
            onOpenVideo={(vid) => setActiveVideoId(vid)}
            onOpenSourceDoc={(docId, title, article) =>
              setSourceDocModal({ docId, title, article })
            }
            onStartLookup={(q, domName) => handleStartLookup(q, domName)}
            onEnterPresentation={() => handleModeSwitch('presentation')}
            onValidatorStatusChange={setValidatorStatus}
          />
        </>
      )}

      {/* Presentation Mode Overlay */}
      {mode === 'presentation' && (
        <PresentationOverlay
          chapterIndex={presIndex}
          autoPlay={presAutoPlay}
          countdown={presCountdown}
          onPrev={() => goToChapter(presIndex - 1)}
          onNext={() => goToChapter(presIndex + 1)}
          onSelectChapter={goToChapter}
          onToggleAutoPlay={() => setPresAutoPlay((p) => !p)}
          onToggleFullscreen={() => {
            if (document.fullscreenElement) document.exitFullscreen?.();
            else worldRootRef.current?.requestFullscreen?.();
          }}
          onOpenVideo={(vid) => setActiveVideoId(vid)}
          onOpenLiveDemo={() => handleModeSwitch('app')}
          onExit={() => handleModeSwitch('explore')}
        />
      )}

      {showStoryIntro && (
        <JusticeStoryIntro
          onComplete={() => {
            try {
              window.sessionStorage.setItem('legal_ai_story_seen', '1');
            } catch {}
            setShowStoryIntro(false);
            focusZone('overview', false);
          }}
        />
      )}

      {/* Video Showcase Modal */}
      <VideoShowcaseModal
        videoId={activeVideoId}
        documentsCount={documents.length}
        totalChunks={totalChunks}
        onSelectVideo={(vid) => setActiveVideoId(vid)}
        onClose={() => setActiveVideoId(null)}
      />

      {/* Source Document Chunks Modal */}
      <SourceDocumentModal
        documentId={sourceDocModal?.docId || null}
        documentTitle={sourceDocModal?.title}
        articleFilter={sourceDocModal?.article}
        onClose={() => setSourceDocModal(null)}
      />
    </div>
  );
}
