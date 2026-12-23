// ============================================================================
// LEGAL AI WORLD — Main Interactive UI Controller
// Connects 3D Scene + 2D Isometric Fallback + Real FastAPI Backend APIs +
// 5 Zone Inspectors + 5-Video Cinema + AI Chat Workspace + Presentation Mode
// ============================================================================

import { LegalWorldScene } from './world-scene.js';

const { ZONES, LEGAL_DOMAINS, VIDEOS, AGENT_FEATURED_SCENARIO, DEMO_SCENARIOS, PRESENTATION_CHAPTERS, AI_GUIDE_TOPICS } =
  window.LegalWorldData;

const esc = (v) => (window.LegalApp && window.LegalApp.esc ? window.LegalApp.esc(v) : String(v ?? ''));
const portalHref = (role) =>
  window.LegalApp && window.LegalApp.isStaticPreview && window.LegalApp.isStaticPreview()
    ? `./portal.html#${role}`
    : `/${role}`;

const state = {
  mode: 'explore', // 'explore' | 'app' | 'presentation'
  rendererMode: '3d', // '3d' | '2d'
  scene3D: null,
  activeZone: 'overview',
  selectedDomainId: 'lao-dong',
  guideOpen: true,
  guideAnim: 'greeting',
  guideTitle: AI_GUIDE_TOPICS.welcome.title,
  guideText: ZONES.overview.guideSpeech,

  // Real Backend data cache
  systemStatus: null,
  docsList: [],
  docsStats: null,
  questionsCache: [],
  questionCategories: [],
  citationReport: null,
  recentCitations: [],
  agentStatus: null,
  agentLogs: [],
  historyList: [],

  // Zone live results
  ragSearchResult: null,
  ragSearching: false,
  agentAnalyzeResult: null,
  agentAnalyzing: false,
  validatorResult: null,
  validatorLoading: false,
  arenaDemoResult: null,
  arenaDemoRunning: false,

  // App Mode (AI Chat Workspace)
  appDomain: '',
  appAsOfDate: '',
  appSimulateSelfCorrection: false,
  appConversationId: null,
  appMessages: [],
  appLoading: false,

  // Video Modal
  activeVideoId: null,
  videoPlaying: false,
  videoShowSubs: true,
  videoSimProgress: 0,
  videoSimTimer: null,

  // Presentation Mode
  presIndex: 0,
  presAutoPlay: false,
  presTimer: null,
  presCountdown: 0,
};

// ----------------------------------------------------------------------------
// API Helpers (Uses shared LegalApp.api so works on localhost FastAPI & static)
// ----------------------------------------------------------------------------
async function apiCall(path, opts = {}) {
  const prepared = { ...opts };
  if (prepared.body && typeof prepared.body !== 'string' && !(prepared.body instanceof FormData)) {
    prepared.body = JSON.stringify(prepared.body);
  }
  if (window.LegalApp && typeof window.LegalApp.api === 'function') {
    return await window.LegalApp.api(path, prepared);
  }
  const resp = await fetch(path, {
    method: prepared.method || 'GET',
    headers: { 'Content-Type': 'application/json', ...(prepared.headers || {}) },
    body: prepared.body,
  });
  if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
  return await resp.json();
}

function showToast(msg, type = 'info') {
  const el = document.getElementById('worldToast');
  if (!el) return;
  const palette = {
    success: 'border-emerald-400/50 bg-emerald-950/90 text-emerald-100',
    error: 'border-rose-400/50 bg-rose-950/90 text-rose-100',
    warn: 'border-amber-400/50 bg-amber-950/90 text-amber-100',
    info: 'border-cyan-400/40 bg-slate-900/95 text-cyan-50',
  };
  el.className = `fixed bottom-5 right-5 z-[90] max-w-md rounded-xl px-4 py-3 text-xs sm:text-sm font-medium shadow-2xl border backdrop-blur-xl transition-all ${palette[type] || palette.info}`;
  el.textContent = msg;
  el.classList.remove('hidden');
  clearTimeout(showToast._timer);
  showToast._timer = setTimeout(() => el.classList.add('hidden'), 4200);
}

function refreshIcons() {
  if (window.lucide && typeof window.lucide.createIcons === 'function') {
    window.lucide.createIcons();
  }
}

function citationBadgeHtml(status) {
  const s = String(status || 'UNVERIFIED').toUpperCase();
  if (s === 'PASS') {
    return `<span class="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-emerald-500/20 text-emerald-300 border border-emerald-400/40">● PASS — Đã xác minh</span>`;
  }
  if (s === 'FAIL') {
    return `<span class="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-rose-500/20 text-rose-300 border border-rose-400/40">● FAIL — Không khớp/Mâu thuẫn</span>`;
  }
  if (s === 'NEEDS_REVIEW') {
    return `<span class="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-amber-500/20 text-amber-200 border border-amber-400/40">● NEEDS REVIEW — Cần rà soát</span>`;
  }
  return `<span class="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-amber-500/15 text-amber-200 border border-amber-400/35">● INSUFFICIENT EVIDENCE (UNVERIFIED)</span>`;
}

// ----------------------------------------------------------------------------
// INITIALIZATION
// ----------------------------------------------------------------------------
async function bootstrap() {
  setLoadingProgress(20, 'Đang khởi tạo không gian 3D Legal AI World...');

  // Initialize 3D Scene (with automatic 2D Isometric fallback if WebGL unavailable)
  const canvasHost = document.getElementById('worldCanvasContainer');
  const labelsHost = document.getElementById('labelsOverlay');

  if (LegalWorldScene.isWebGLSupported()) {
    try {
      state.scene3D = new LegalWorldScene(canvasHost, labelsHost, {
        onSelectZone: (zoneId) => selectZone(zoneId, { openDrawer: zoneId !== 'overview' }),
        onSelectDomain: (domainId) => {
          state.selectedDomainId = domainId;
          selectZone('discovery', { openDrawer: true });
        },
        onOpenVideo: (videoId) => openVideoModal(videoId),
        onClickAgent: () => {
          state.guideOpen = true;
          setGuideMessage(AI_GUIDE_TOPICS.welcome.title, AI_GUIDE_TOPICS.welcome.text, 'greeting');
        },
        onHover: (label, x, y) => updateHoverTooltip(label, x, y),
        onAgentAnimChange: (anim) => {
          state.guideAnim = anim;
          renderGuideHUD();
        },
      });
      state.scene3D.init();
      state.rendererMode = '3d';
    } catch (err) {
      console.warn('3D WebGL fallback to 2D:', err);
      switchRenderer('2d', true);
    }
  } else {
    switchRenderer('2d', true);
  }

  setLoadingProgress(60, 'Đang đồng bộ dữ liệu thực tế từ Backend FastAPI...');

  // Fetch real live data in parallel
  await loadBackendBootstrapData();

  setLoadingProgress(100, 'Sẵn sàng khám phá LEGAL AI WORLD!');
  renderHeaderStats();
  renderZoneDock();
  renderGuideHUD();
  render2DFallbackMap();
  renderAppMode();

  // Hide loading curtain smoothly
  setTimeout(() => {
    const loader = document.getElementById('loadingCurtain');
    if (loader) {
      loader.classList.add('opacity-0', 'pointer-events-none');
      setTimeout(() => loader.remove(), 450);
    }
  }, 320);

  // URL hash deep-linking (?mode=app or ?mode=presentation or ?zone=validator)
  const qs = new URLSearchParams(window.location.search);
  const qMode = qs.get('mode');
  const qZone = qs.get('zone');
  if (qMode === 'app') setMode('app');
  else if (qMode === 'presentation') setMode('presentation');
  else if (qZone && ZONES[qZone]) selectZone(qZone, { openDrawer: true });

  refreshIcons();
}

function setLoadingProgress(pct, label) {
  const bar = document.getElementById('loadingBar');
  const txt = document.getElementById('loadingStatusText');
  if (bar) bar.style.width = `${pct}%`;
  if (txt) txt.textContent = label;
}

async function loadBackendBootstrapData() {
  const results = await Promise.allSettled([
    apiCall('/api/status'),
    apiCall('/api/legal-documents'),
    apiCall('/api/legal-documents/stats'),
    apiCall('/api/questions?page=1&page_size=100'),
    apiCall('/api/questions/categories'),
    apiCall('/api/citations/report'),
    apiCall('/api/agent/status'),
    apiCall('/api/history?limit=30'),
  ]);

  if (results[0].status === 'fulfilled') state.systemStatus = results[0].value;
  if (results[1].status === 'fulfilled') state.docsList = results[1].value?.items || [];
  if (results[2].status === 'fulfilled') state.docsStats = results[2].value;
  if (results[3].status === 'fulfilled') state.questionsCache = results[3].value?.items || [];
  if (results[4].status === 'fulfilled') state.questionCategories = results[4].value?.items || [];
  if (results[5].status === 'fulfilled') state.citationReport = results[5].value;
  if (results[6].status === 'fulfilled') state.agentStatus = results[6].value;
  if (results[7].status === 'fulfilled') state.historyList = results[7].value || [];
}

// ----------------------------------------------------------------------------
// MODE SWITCHING (3D Exploration | Legal AI Application | Presentation Mode)
// ----------------------------------------------------------------------------
function setMode(nextMode) {
  if (state.mode === 'presentation' && nextMode !== 'presentation') {
    stopPresentationAutoPlay();
  }
  state.mode = nextMode;

  const appOverlay = document.getElementById('appModeOverlay');
  const presOverlay = document.getElementById('presentationOverlay');
  const exploreHUD = document.getElementById('exploreHUD');
  const drawer = document.getElementById('zoneDrawer');

  if (nextMode === 'explore') {
    appOverlay?.classList.add('hidden');
    presOverlay?.classList.add('hidden');
    exploreHUD?.classList.remove('hidden');
    if (state.scene3D) state.scene3D.setPaused(false);
  } else if (nextMode === 'app') {
    appOverlay?.classList.remove('hidden');
    presOverlay?.classList.add('hidden');
    exploreHUD?.classList.add('hidden');
    closeZoneDrawer();
    if (state.scene3D) state.scene3D.setPaused(true);
    renderAppMode();
  } else if (nextMode === 'presentation') {
    appOverlay?.classList.add('hidden');
    exploreHUD?.classList.add('hidden');
    closeZoneDrawer();
    presOverlay?.classList.remove('hidden');
    if (state.scene3D) state.scene3D.setPaused(false);
    goToPresentationChapter(state.presIndex || 0);
  }

  // Sync top mode buttons
  document.querySelectorAll('[data-mode-btn]').forEach((btn) => {
    const active = btn.dataset.modeBtn === nextMode;
    btn.className = active
      ? 'px-3 py-1.5 rounded-lg text-xs font-semibold bg-cyan-400/20 text-cyan-200 border border-cyan-400/45 shadow-[0_0_16px_rgba(34,211,238,0.22)] transition flex items-center gap-1.5'
      : 'px-3 py-1.5 rounded-lg text-xs font-medium text-slate-300 hover:text-white hover:bg-white/10 border border-transparent transition flex items-center gap-1.5';
  });

  refreshIcons();
}

function switchRenderer(mode, silent = false) {
  state.rendererMode = mode;
  const c3d = document.getElementById('worldCanvasContainer');
  const labels = document.getElementById('labelsOverlay');
  const c2d = document.getElementById('fallback2DContainer');
  const btn = document.getElementById('rendererToggleBtn');

  if (mode === '2d') {
    c3d?.classList.add('hidden');
    labels?.classList.add('hidden');
    c2d?.classList.remove('hidden');
    if (state.scene3D) state.scene3D.setPaused(true);
    if (btn) btn.innerHTML = `<i data-lucide="box" class="w-3.5 h-3.5"></i><span>Chế độ 3D</span>`;
    if (!silent) showToast('Đã chuyển sang Chế độ Bản đồ 2D Isometric (tối ưu máy cấu hình nhẹ).', 'info');
  } else {
    if (!LegalWorldScene.isWebGLSupported()) {
      showToast('Thiết bị hiện không hỗ trợ WebGL 3D — giữ chế độ 2D Fallback.', 'warn');
      return;
    }
    c2d?.classList.add('hidden');
    c3d?.classList.remove('hidden');
    labels?.classList.remove('hidden');
    if (state.scene3D) state.scene3D.setPaused(false);
    if (btn) btn.innerHTML = `<i data-lucide="map" class="w-3.5 h-3.5"></i><span>Fallback 2D</span>`;
    if (!silent) showToast('Đã kích hoạt không gian 3D WebGL.', 'success');
  }
  render2DFallbackMap();
  refreshIcons();
}

// ----------------------------------------------------------------------------
// 3D ZONE SELECTION & AI GUIDE
// ----------------------------------------------------------------------------
function selectZone(zoneId, { openDrawer = true } = {}) {
  const zone = ZONES[zoneId];
  if (!zone) return;
  state.activeZone = zoneId;

  if (state.scene3D && state.rendererMode === '3d') {
    state.scene3D.focusZone(zoneId);
  }
  setGuideMessage(`${zone.code} · ${zone.name}`, zone.guideSpeech, zoneId === 'overview' ? 'greeting' : 'pointing');
  renderZoneDock();
  render2DFallbackMap();

  // Toggle Hero Banner visibility (show compactly on overview)
  const hero = document.getElementById('overviewHeroCard');
  if (hero) {
    hero.classList.toggle('opacity-0', zoneId !== 'overview');
    hero.classList.toggle('pointer-events-none', zoneId !== 'overview');
  }

  if (openDrawer && zoneId !== 'overview') {
    openZoneDrawer(zoneId);
  } else {
    closeZoneDrawer();
  }
}

function setGuideMessage(title, text, anim = 'explaining') {
  state.guideTitle = title;
  state.guideText = text;
  if (state.scene3D && state.rendererMode === '3d' && anim) {
    state.scene3D.setAgentAnimation(anim);
  } else {
    state.guideAnim = anim;
  }
  renderGuideHUD();
}

function updateHoverTooltip(label, x, y) {
  const tip = document.getElementById('hoverTooltip');
  if (!tip) return;
  if (!label) {
    tip.classList.add('hidden');
    return;
  }
  tip.textContent = label;
  tip.style.left = `${x + 14}px`;
  tip.style.top = `${y - 12}px`;
  tip.classList.remove('hidden');
}

function renderHeaderStats() {
  const modePill = document.getElementById('backendStatusPill');
  const appMode = state.systemStatus?.app_mode || 'demo';
  const isLive = appMode === 'live';

  if (modePill) {
    modePill.className = isLive
      ? 'inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-bold bg-emerald-500/20 text-emerald-300 border border-emerald-400/40'
      : 'inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-bold bg-amber-500/20 text-amber-200 border border-amber-400/40';
    modePill.innerHTML = `<span class="w-1.5 h-1.5 rounded-full ${isLive ? 'bg-emerald-400 animate-pulse' : 'bg-amber-400'}"></span><span>${isLive ? 'LIVE MODE' : 'DEMO MODE'}</span>`;
  }

  const totalDocs = state.docsStats?.total_documents ?? state.docsList.length;
  const totalChunks = state.docsStats?.total_chunks ?? state.docsList.reduce((acc, d) => acc + (d.chunk_count || 0), 0);
  const totalQuestions = state.questionCategories.reduce((acc, c) => acc + (c.question_count || 0), 0) || 269;

  const kpiHost = document.getElementById('overviewKpiChips');
  if (kpiHost) {
    kpiHost.innerHTML = `
      <div class="glass-pill px-3 py-1.5 rounded-xl text-xs flex items-center gap-2">
        <span class="text-cyan-300 font-bold">${totalDocs}</span>
        <span class="text-slate-300">Văn bản thật</span>
      </div>
      <div class="glass-pill px-3 py-1.5 rounded-xl text-xs flex items-center gap-2">
        <span class="text-amber-300 font-bold">${Number(totalChunks).toLocaleString('vi-VN')}</span>
        <span class="text-slate-300">Chunks Điều/Khoản</span>
      </div>
      <div class="glass-pill px-3 py-1.5 rounded-xl text-xs flex items-center gap-2">
        <span class="text-emerald-300 font-bold">${totalQuestions}</span>
        <span class="text-slate-300">Câu hỏi kiểm thử</span>
      </div>
    `;
  }
}

function renderZoneDock() {
  const dock = document.getElementById('zoneQuickDock');
  if (!dock) return;
  const order = [
    { id: 'overview', label: 'Toàn cảnh', icon: 'globe' },
    { id: 'discovery', label: '01 · Discovery', icon: 'compass' },
    { id: 'rag', label: '02 · RAG Library', icon: 'database' },
    { id: 'agent', label: '03 · AI Agent', icon: 'cpu' },
    { id: 'validator', label: '04 · Validator', icon: 'shield-check' },
    { id: 'arena', label: '05 · Demo Arena', icon: 'play-circle' },
  ];
  dock.innerHTML = order
    .map((item) => {
      const active = state.activeZone === item.id;
      return `
        <button type="button" onclick="window.LegalWorld.selectZone('${item.id}')"
          class="px-3 py-2 rounded-xl text-xs font-semibold transition flex items-center gap-1.5 whitespace-nowrap ${
            active
              ? 'bg-gradient-to-r from-cyan-500/30 to-blue-600/35 text-white border border-cyan-300/60 shadow-[0_0_20px_rgba(34,211,238,0.28)]'
              : 'text-slate-300 hover:text-white hover:bg-white/10 border border-transparent'
          }">
          <i data-lucide="${item.icon}" class="w-3.5 h-3.5 ${active ? 'text-cyan-300' : 'text-slate-400'}"></i>
          <span>${item.label}</span>
        </button>
      `;
    })
    .join('');
  refreshIcons();
}

function renderGuideHUD() {
  const host = document.getElementById('aiGuideHUD');
  if (!host) return;

  const animLabels = {
    idle: 'Idle · Sẵn sàng',
    greeting: 'Greeting · Chào đón',
    pointing: 'Pointing · Chỉ dẫn',
    walking: 'Walking · Đang di chuyển',
    explaining: 'Explaining · Đang giải thích',
  };

  if (!state.guideOpen) {
    host.innerHTML = `
      <button type="button" onclick="window.LegalWorld.toggleGuide(true)"
        class="glass-panel px-3.5 py-2.5 rounded-2xl flex items-center gap-2.5 text-xs font-semibold text-cyan-100 hover:border-cyan-300/60 transition shadow-xl">
        <span class="w-7 h-7 rounded-full bg-gradient-to-br from-cyan-400 to-blue-600 text-slate-950 flex items-center justify-center font-bold">AI</span>
        <span>Mở Trợ lý Hướng dẫn 3D</span>
      </button>
    `;
    return;
  }

  host.innerHTML = `
    <div class="glass-panel rounded-2xl p-3.5 w-[330px] sm:w-[370px] max-w-[92vw] shadow-2xl border border-cyan-400/30">
      <div class="flex items-start justify-between gap-2">
        <div class="flex items-center gap-2.5 min-w-0">
          <div class="w-9 h-9 rounded-xl bg-gradient-to-br from-cyan-400 via-sky-500 to-blue-700 text-slate-950 flex items-center justify-center shrink-0 shadow-[0_0_15px_rgba(34,211,238,0.45)]">
            <i data-lucide="bot" class="w-5 h-5"></i>
          </div>
          <div class="min-w-0">
            <div class="flex items-center gap-1.5">
              <span class="text-xs font-bold text-white truncate">${esc(state.guideTitle)}</span>
            </div>
            <span class="inline-flex items-center gap-1 text-[10px] font-semibold text-cyan-300">
              <span class="w-1.5 h-1.5 rounded-full bg-cyan-400 animate-pulse"></span>
              ${esc(animLabels[state.guideAnim] || state.guideAnim)}
            </span>
          </div>
        </div>
        <button type="button" onclick="window.LegalWorld.toggleGuide(false)" class="p-1 rounded-lg text-slate-400 hover:text-white hover:bg-white/10" title="Thu gọn">
          <i data-lucide="chevron-down" class="w-4 h-4"></i>
        </button>
      </div>
      <p class="mt-2.5 text-xs leading-relaxed text-slate-200">${esc(state.guideText)}</p>
      <div class="mt-2.5 flex flex-wrap gap-1.5">
        <button type="button" onclick="window.LegalWorld.guideExplain('rag')" class="px-2 py-1 rounded-lg text-[11px] font-medium bg-white/8 hover:bg-cyan-400/20 text-cyan-200 border border-white/10 transition">Giải thích RAG</button>
        <button type="button" onclick="window.LegalWorld.guideExplain('agent')" class="px-2 py-1 rounded-lg text-[11px] font-medium bg-white/8 hover:bg-blue-400/20 text-blue-200 border border-white/10 transition">Vai trò Agent</button>
        <button type="button" onclick="window.LegalWorld.guideExplain('validator')" class="px-2 py-1 rounded-lg text-[11px] font-medium bg-white/8 hover:bg-amber-400/20 text-amber-200 border border-white/10 transition">Citation Validator</button>
      </div>
      <div class="mt-2 pt-2 border-t border-white/10 text-[10px] text-slate-400 leading-snug">
        * Nhân vật AI 3D chỉ hướng dẫn tham quan & giải thích kiến trúc, không đưa ra kết luận pháp luật thay hệ thống tra cứu thực tế.
      </div>
    </div>
  `;
  refreshIcons();
}

// ----------------------------------------------------------------------------
// 2D ISOMETRIC FALLBACK MAP (For low-end devices / WebGL disabled)
// ----------------------------------------------------------------------------
function render2DFallbackMap() {
  const host = document.getElementById('fallback2DContainer');
  if (!host || state.rendererMode !== '2d') return;

  const nodes = [
    { id: 'arena', x: 50, y: 18, code: '05', title: 'Demo Arena', color: '#34D399' },
    { id: 'discovery', x: 22, y: 36, code: '01', title: 'Legal Discovery', color: '#38BDF8' },
    { id: 'rag', x: 78, y: 36, code: '02', title: 'RAG Library', color: '#22D3EE' },
    { id: 'overview', x: 50, y: 50, code: '★', title: 'Legal AI Citadel', color: '#F59E0B' },
    { id: 'validator', x: 24, y: 74, code: '04', title: 'Citation Validator', color: '#F59E0B' },
    { id: 'agent', x: 76, y: 74, code: '03', title: 'AI Agent Center', color: '#60A5FA' },
  ];

  host.innerHTML = `
    <div class="w-full h-full flex items-center justify-center p-6 pt-20 pb-28">
      <div class="relative w-full max-w-4xl aspect-[16/10] rounded-3xl glass-panel border border-cyan-400/30 overflow-hidden shadow-2xl">
        <svg viewBox="0 0 100 100" preserveAspectRatio="none" class="absolute inset-0 w-full h-full opacity-55">
          <defs>
            <linearGradient id="lineGlow" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0%" stop-color="#22D3EE"/>
              <stop offset="100%" stop-color="#F59E0B"/>
            </linearGradient>
          </defs>
          <line x1="50" y1="50" x2="50" y2="18" stroke="url(#lineGlow)" stroke-width="0.6" stroke-dasharray="1.8 1.2"/>
          <line x1="50" y1="50" x2="22" y2="36" stroke="#38BDF8" stroke-width="0.6" stroke-dasharray="1.8 1.2"/>
          <line x1="50" y1="50" x2="78" y2="36" stroke="#22D3EE" stroke-width="0.6" stroke-dasharray="1.8 1.2"/>
          <line x1="50" y1="50" x2="76" y2="74" stroke="#60A5FA" stroke-width="0.6" stroke-dasharray="1.8 1.2"/>
          <line x1="50" y1="50" x2="24" y2="74" stroke="#F59E0B" stroke-width="0.6" stroke-dasharray="1.8 1.2"/>
          <line x1="78" y1="36" x2="76" y2="74" stroke="#22D3EE" stroke-width="0.45" opacity="0.7"/>
          <line x1="76" y1="74" x2="24" y2="74" stroke="#F59E0B" stroke-width="0.45" opacity="0.7"/>
        </svg>

        <div class="absolute top-3 left-4 text-[11px] font-semibold text-cyan-300 bg-slate-900/80 px-3 py-1 rounded-full border border-cyan-400/30">
          Chế độ Fallback 2D Isometric — Đầy đủ tính năng tương tác
        </div>

        ${nodes
          .map((n) => {
            const active = state.activeZone === n.id;
            return `
              <button type="button" onclick="window.LegalWorld.selectZone('${n.id}')"
                style="left:${n.x}%;top:${n.y}%;border-color:${active ? n.color : 'rgba(148,163,184,0.35)'};"
                class="absolute -translate-x-1/2 -translate-y-1/2 px-4 py-3 rounded-2xl bg-slate-900/90 hover:bg-slate-800/95 border-2 transition-all text-left min-w-[148px] shadow-xl ${
                  active ? 'scale-105 shadow-[0_0_25px_rgba(34,211,238,0.4)]' : 'hover:scale-105'
                }">
                <div class="flex items-center gap-2">
                  <span class="w-6 h-6 rounded-lg flex items-center justify-center text-xs font-bold text-slate-950" style="background:${n.color}">${n.code}</span>
                  <div>
                    <div class="text-xs font-bold text-white leading-tight">${n.title}</div>
                    <div class="text-[10px] text-slate-400">Nhấn để mở</div>
                  </div>
                </div>
              </button>
            `;
          })
          .join('')}
      </div>
    </div>
  `;
}

// ----------------------------------------------------------------------------
// ZONE INSPECTOR DRAWER (All 5 Core Zones with Real Backend Integration)
// ----------------------------------------------------------------------------
function openZoneDrawer(zoneId) {
  const drawer = document.getElementById('zoneDrawer');
  const header = document.getElementById('zoneDrawerHeader');
  const body = document.getElementById('zoneDrawerBody');
  const zone = ZONES[zoneId];
  if (!drawer || !header || !body || !zone) return;

  header.innerHTML = `
    <div class="flex items-start justify-between gap-3">
      <div class="min-w-0">
        <div class="flex items-center gap-2">
          <span class="px-2 py-0.5 rounded-md text-[10px] font-bold tracking-wider uppercase text-slate-950" style="background:${zone.color}">${esc(zone.code)}</span>
          <span class="text-xs text-slate-300 truncate">${esc(zone.name)}</span>
        </div>
        <h2 class="mt-1 text-base sm:text-lg font-bold text-white leading-snug">${esc(zone.viTitle)}</h2>
        <p class="text-xs text-slate-300 mt-0.5">${esc(zone.subtitle)}</p>
      </div>
      <div class="flex items-center gap-1.5 shrink-0">
        <button type="button" onclick="window.LegalWorld.openVideoModal('${zone.videoId}')"
          class="px-2.5 py-1.5 rounded-lg text-[11px] font-semibold bg-cyan-400/15 hover:bg-cyan-400/25 text-cyan-200 border border-cyan-400/35 flex items-center gap-1">
          <i data-lucide="play" class="w-3.5 h-3.5"></i><span>Video</span>
        </button>
        <button type="button" onclick="window.LegalWorld.closeZoneDrawer()"
          class="p-1.5 rounded-lg text-slate-300 hover:text-white hover:bg-white/10" title="Đóng bảng">
          <i data-lucide="x" class="w-4 h-4"></i>
        </button>
      </div>
    </div>
  `;

  if (zoneId === 'discovery') renderZoneDiscovery(body);
  else if (zoneId === 'rag') renderZoneRag(body);
  else if (zoneId === 'agent') renderZoneAgent(body);
  else if (zoneId === 'validator') renderZoneValidator(body);
  else if (zoneId === 'arena') renderZoneArena(body);

  drawer.classList.remove('translate-x-[120%]', 'opacity-0', 'pointer-events-none');
  refreshIcons();
}

function closeZoneDrawer() {
  document.getElementById('zoneDrawer')?.classList.add('translate-x-[120%]', 'opacity-0', 'pointer-events-none');
}

// ---- ZONE 01: LEGAL DISCOVERY ----
function getDomainMatchedDocs(domain) {
  if (!domain.docKeywords || !domain.docKeywords.length) return [];
  return state.docsList.filter((doc) => {
    const hay = `${doc.title || ''} ${doc.file_path || ''}`.toLowerCase();
    return domain.docKeywords.some((kw) => hay.includes(kw.toLowerCase()));
  });
}

function getDomainMatchedQuestions(domain) {
  if (!domain.questionDomain) return [];
  return state.questionsCache
    .filter((q) => {
      if (q.domain !== domain.questionDomain) return false;
      if (domain.questionCategories && domain.questionCategories.length) {
        return domain.questionCategories.includes(q.category_name);
      }
      return true;
    })
    .slice(0, 5);
}

function renderZoneDiscovery(body) {
  const selected = LEGAL_DOMAINS.find((d) => d.id === state.selectedDomainId) || LEGAL_DOMAINS[0];
  const matchedDocs = getDomainMatchedDocs(selected);
  const matchedQuestions = getDomainMatchedQuestions(selected);
  const hasRealCorpus = matchedDocs.length > 0;

  body.innerHTML = `
    <div class="space-y-4">
      <div>
        <div class="text-[11px] font-bold uppercase tracking-wider text-cyan-300 mb-2">11 Lĩnh vực pháp luật trên Quảng trường 3D</div>
        <div class="grid grid-cols-2 gap-1.5">
          ${LEGAL_DOMAINS.map((d) => {
            const active = d.id === selected.id;
            const dDocs = getDomainMatchedDocs(d);
            return `
              <button type="button" onclick="window.LegalWorld.selectDomain('${d.id}')"
                class="px-2.5 py-2 rounded-xl text-left border transition flex items-center gap-2 ${
                  active
                    ? 'bg-cyan-400/20 border-cyan-300/60 text-white shadow-[0_0_12px_rgba(34,211,238,0.2)]'
                    : 'bg-white/5 border-white/10 text-slate-300 hover:bg-white/10 hover:text-white'
                }">
                <span class="w-2 h-2 rounded-full shrink-0" style="background:${d.color}"></span>
                <div class="min-w-0">
                  <div class="text-[11px] font-semibold truncate">${esc(d.shortName)}</div>
                  <div class="text-[9px] ${dDocs.length ? 'text-emerald-300' : 'text-amber-300/80'}">${dDocs.length ? `${dDocs.length} văn bản` : 'Chưa nạp VB'}</div>
                </div>
              </button>
            `;
          }).join('')}
        </div>
      </div>

      <!-- Selected Domain Detail Card -->
      <div class="rounded-2xl bg-slate-900/75 border border-white/12 p-4 space-y-3.5">
        <div class="flex items-start justify-between gap-2">
          <div>
            <h3 class="text-sm font-bold text-white flex items-center gap-2">
              <span class="w-2.5 h-2.5 rounded-full" style="background:${selected.color}"></span>
              ${esc(selected.name)}
            </h3>
            <p class="mt-1 text-xs text-slate-300 leading-relaxed">${esc(selected.description)}</p>
          </div>
          ${
            hasRealCorpus
              ? `<span class="shrink-0 px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-500/20 text-emerald-300 border border-emerald-400/40">Có ${matchedDocs.length} văn bản thật</span>`
              : `<span class="shrink-0 px-2 py-0.5 rounded-full text-[10px] font-bold bg-amber-500/15 text-amber-200 border border-amber-400/35">Chưa nạp VB · DEMO</span>`
          }
        </div>

        <div>
          <div class="text-[11px] font-bold uppercase tracking-wider text-slate-400 mb-1.5">Những vấn đề thường gặp</div>
          <ul class="space-y-1">
            ${selected.commonIssues
              .map(
                (iss) => `<li class="text-xs text-slate-200 flex items-start gap-2">
                  <span class="text-cyan-400 mt-0.5">▸</span><span>${esc(iss)}</span>
                </li>`
              )
              .join('')}
          </ul>
        </div>

        <div>
          <div class="text-[11px] font-bold uppercase tracking-wider text-slate-400 mb-1.5">Văn bản thực tế trong kho dự án</div>
          ${
            matchedDocs.length
              ? `<div class="space-y-1.5">
                  ${matchedDocs
                    .slice(0, 4)
                    .map(
                      (doc) => `
                        <button type="button" onclick="window.LegalWorld.viewDocChunks('${esc(doc.document_id)}', '${esc(doc.title)}')"
                          class="w-full text-left px-3 py-2 rounded-xl bg-white/5 hover:bg-cyan-400/15 border border-white/10 transition flex items-center justify-between gap-2">
                          <div class="min-w-0">
                            <div class="text-xs font-semibold text-white truncate">${esc(doc.title)}</div>
                            <div class="text-[10px] text-slate-400">${esc(doc.document_type || 'Văn bản')} · ${doc.chunk_count || 0} chunks</div>
                          </div>
                          <span class="text-[10px] font-semibold text-cyan-300 shrink-0">Xem gốc →</span>
                        </button>
                      `
                    )
                    .join('')}
                </div>`
              : `<div class="rounded-xl bg-amber-500/10 border border-amber-400/25 p-3 text-xs text-amber-100 leading-relaxed">
                  Hiện kho dữ liệu dự án chưa nạp văn bản quy phạm thuộc lĩnh vực <strong>${esc(selected.name)}</strong>. Hệ thống tuyệt đối không tự tạo nội dung pháp luật ngoài kho dữ liệu. Bạn có thể bổ sung văn bản tại <a href="${portalHref('admin')}" class="underline text-cyan-300 font-semibold">Admin Portal</a>.
                </div>`
          }
        </div>

        <div>
          <div class="text-[11px] font-bold uppercase tracking-wider text-slate-400 mb-1.5">Câu hỏi mẫu từ Bộ câu hỏi dự án</div>
          ${
            matchedQuestions.length
              ? `<div class="space-y-1.5">
                  ${matchedQuestions
                    .map(
                      (q) => `
                        <button type="button" onclick="window.LegalWorld.startLookupWithQuestion(${JSON.stringify(q.question).replace(/"/g, '&quot;')}, '${esc(selected.name)}')"
                          class="w-full text-left px-3 py-2 rounded-xl bg-blue-500/10 hover:bg-blue-500/20 border border-blue-400/25 text-xs text-blue-100 transition">
                          “${esc(q.question)}”
                          <span class="block text-[10px] text-cyan-300/80 mt-0.5">${esc(q.category_name)} · Độ khó: ${esc(q.difficulty)}</span>
                        </button>
                      `
                    )
                    .join('')}
                </div>`
              : `<p class="text-xs text-slate-400 italic">Chưa có câu hỏi mẫu gắn riêng lĩnh vực này trong questions_dataset.json.</p>`
          }
        </div>

        <button type="button"
          onclick="window.LegalWorld.startLookupWithQuestion(${JSON.stringify(matchedQuestions[0]?.question || '').replace(/"/g, '&quot;')}, '${esc(selected.name)}')"
          class="w-full py-2.5 px-4 rounded-xl text-xs font-bold bg-gradient-to-r from-cyan-500 to-blue-600 hover:from-cyan-400 hover:to-blue-500 text-white shadow-lg shadow-cyan-500/25 transition flex items-center justify-center gap-2">
          <i data-lucide="sparkles" class="w-4 h-4"></i>
          <span>Bắt đầu tra cứu lĩnh vực ${esc(selected.shortName)}</span>
        </button>
      </div>
    </div>
  `;
}

// ---- ZONE 02: RAG LIBRARY ----
function renderZoneRag(body) {
  const steps = [
    'User Question',
    'Query Processing',
    'Embedding',
    'Qdrant Vector Search',
    'Retrieved Legal Chunks',
  ];
  const stats = state.docsStats;
  const ragRes = state.ragSearchResult;
  const totalChunks = stats?.total_chunks ?? state.docsList.reduce((acc, d) => acc + (d.chunk_count || 0), 0);

  body.innerHTML = `
    <div class="space-y-4">
      <!-- Visual 5-Stage RAG Pipeline -->
      <div class="rounded-2xl bg-slate-900/75 border border-cyan-400/25 p-3.5">
        <div class="flex items-center justify-between mb-2">
          <span class="text-[11px] font-bold uppercase tracking-wider text-cyan-300">Quy trình RAG Pipeline</span>
          <span class="text-[10px] px-2 py-0.5 rounded-full bg-cyan-400/15 text-cyan-200 border border-cyan-400/30">
            ${stats?.qdrant_connected ? 'Qdrant Online' : 'Corpus Active'} · ${Number(totalChunks).toLocaleString('vi-VN')} chunks
          </span>
        </div>
        <div class="flex flex-wrap items-center gap-1.5">
          ${steps
            .map(
              (st, idx) => `
                <div class="px-2 py-1 rounded-lg text-[10px] font-semibold bg-cyan-500/15 text-cyan-100 border border-cyan-400/30">${idx + 1}. ${st}</div>
                ${idx < steps.length - 1 ? '<span class="text-cyan-400 text-xs">→</span>' : ''}
              `
            )
            .join('')}
        </div>
      </div>

      <!-- Live RAG Vector Search Form -->
      <div class="rounded-2xl bg-slate-900/75 border border-white/12 p-3.5 space-y-2.5">
        <div class="text-xs font-bold text-white flex items-center gap-1.5">
          <i data-lucide="search" class="w-3.5 h-3.5 text-cyan-300"></i>
          <span>Truy xuất thực tế qua POST /api/rag/search</span>
        </div>
        <div class="flex gap-2">
          <input id="ragQueryInput" type="text"
            value="${esc(ragRes?.query || 'quyền và nghĩa vụ người sử dụng đất khi chuyển nhượng')}"
            placeholder="Nhập từ khóa hoặc câu hỏi pháp luật..."
            class="flex-1 px-3 py-2 rounded-xl text-xs bg-slate-950/80 border border-white/15 text-white placeholder-slate-400 focus:outline-none focus:border-cyan-400" />
          <button type="button" onclick="window.LegalWorld.runLiveRagSearch()" ${state.ragSearching ? 'disabled' : ''}
            class="px-3.5 py-2 rounded-xl text-xs font-bold bg-cyan-500 hover:bg-cyan-400 text-slate-950 transition shrink-0 disabled:opacity-50">
            ${state.ragSearching ? 'Đang tìm...' : 'Truy xuất'}
          </button>
        </div>

        ${
          ragRes
            ? `<div class="pt-2 space-y-2">
                <div class="flex items-center justify-between text-[11px] text-slate-300">
                  <span>Kết quả: <strong class="text-cyan-300">${ragRes.total_hits} đoạn</strong></span>
                  <span class="truncate max-w-[230px] text-slate-400">${esc(ragRes.detail)}</span>
                </div>
                ${
                  ragRes.hits && ragRes.hits.length
                    ? ragRes.hits
                        .map(
                          (h, idx) => `
                            <div class="rounded-xl bg-slate-950/80 border border-cyan-400/20 p-3 space-y-1.5">
                              <div class="flex items-start justify-between gap-2">
                                <div class="text-xs font-bold text-cyan-200">${idx + 1}. ${esc(h.document_name)}</div>
                                <span class="px-2 py-0.5 rounded text-[10px] font-bold bg-cyan-500/20 text-cyan-200 shrink-0">Score: ${Number(h.relevance_score || 0).toFixed(2)}</span>
                              </div>
                              <div class="flex flex-wrap gap-1.5 text-[10px] text-amber-200/90">
                                ${h.article ? `<span class="px-1.5 py-0.5 rounded bg-amber-500/15 border border-amber-400/25">${esc(h.article)}</span>` : ''}
                                ${h.clause ? `<span class="px-1.5 py-0.5 rounded bg-white/8">${esc(h.clause)}</span>` : ''}
                                ${h.document_number ? `<span class="px-1.5 py-0.5 rounded bg-white/8">Số: ${esc(h.document_number)}</span>` : ''}
                                ${h.version_number ? `<span class="px-1.5 py-0.5 rounded bg-emerald-500/15 text-emerald-300">v${h.version_number} ACTIVE</span>` : ''}
                              </div>
                              <p class="text-[11px] text-slate-200 leading-relaxed line-clamp-4">${esc(h.content)}</p>
                            </div>
                          `
                        )
                        .join('')
                    : `<div class="rounded-xl bg-amber-500/10 border border-amber-400/25 p-3 text-xs text-amber-100">
                        Không tìm thấy đoạn văn bản vượt ngưỡng tương đồng trong kho Qdrant hiện tại. (${esc(ragRes.detail)})
                      </div>`
                }
              </div>`
            : `<p class="text-[11px] text-slate-400">Nhấn <strong>Truy xuất</strong> để chạy Vector Search thực tế trên kho văn bản pháp luật của dự án.</p>`
        }
      </div>

      <!-- Real Legal Corpus Explorer -->
      <div class="rounded-2xl bg-slate-900/75 border border-white/12 p-3.5 space-y-2">
        <div class="flex items-center justify-between">
          <span class="text-xs font-bold text-white">Kho văn bản pháp luật thật (${state.docsList.length} văn bản)</span>
          <button type="button" onclick="window.LegalWorld.openVideoModal('video-02')"
            class="text-[11px] font-semibold text-cyan-300 hover:underline flex items-center gap-1">
            <i data-lucide="film" class="w-3.5 h-3.5"></i> Video RAG
          </button>
        </div>
        <div class="max-h-56 overflow-y-auto space-y-1.5 pr-1">
          ${state.docsList
            .map(
              (d) => `
                <button type="button" onclick="window.LegalWorld.viewDocChunks('${esc(d.document_id)}', '${esc(d.title)}')"
                  class="w-full text-left px-3 py-2 rounded-xl bg-white/5 hover:bg-cyan-400/15 border border-white/10 transition flex items-center justify-between gap-2">
                  <div class="min-w-0">
                    <div class="text-xs font-semibold text-white truncate">${esc(d.title)}</div>
                    <div class="text-[10px] text-slate-400 truncate">${esc(d.document_number || d.document_type || 'Văn bản')} · ${d.chunk_count || 0} chunks</div>
                  </div>
                  <span class="text-[10px] text-cyan-300 shrink-0">Xem chunk</span>
                </button>
              `
            )
            .join('')}
        </div>
      </div>
    </div>
  `;
}

// ---- ZONE 03: AI AGENT CENTER ----
function renderZoneAgent(body) {
  const analysis = state.agentAnalyzeResult;
  const st = state.agentStatus;

  body.innerHTML = `
    <div class="space-y-4">
      <!-- Featured 4-Branch Multi-Issue Decomposition Network -->
      <div class="rounded-2xl bg-slate-900/75 border border-blue-400/30 p-3.5 space-y-2.5">
        <div class="flex items-center justify-between gap-2">
          <span class="text-[11px] font-bold uppercase tracking-wider text-blue-300">Mô hình Phân rã Đa vấn đề (Featured Case)</span>
          <span class="text-[10px] px-2 py-0.5 rounded-full bg-blue-500/20 text-blue-200 border border-blue-400/30">LangGraph Agent</span>
        </div>
        <div class="rounded-xl bg-blue-950/60 border border-blue-400/30 px-3 py-2 text-xs font-semibold text-white">
          “${esc(AGENT_FEATURED_SCENARIO.question)}”
        </div>
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-2">
          ${AGENT_FEATURED_SCENARIO.branches
            .map(
              (br, i) => `
                <div class="rounded-xl bg-slate-950/80 border border-white/10 p-2.5 space-y-1">
                  <div class="flex items-center gap-1.5">
                    <span class="w-5 h-5 rounded-md text-[10px] font-bold text-slate-950 flex items-center justify-center shrink-0" style="background:${br.color}">${i + 1}</span>
                    <span class="text-xs font-bold text-white leading-tight">${esc(br.title)}</span>
                  </div>
                  <p class="text-[11px] text-slate-300 leading-snug">${esc(br.detail)}</p>
                </div>
              `
            )
            .join('')}
        </div>
        <button type="button" onclick="window.LegalWorld.runLiveAgentAnalyze(${JSON.stringify(AGENT_FEATURED_SCENARIO.question).replace(/"/g, '&quot;')})"
          class="w-full py-2 rounded-xl text-xs font-bold bg-blue-500/25 hover:bg-blue-500/35 text-blue-100 border border-blue-400/40 transition">
          Phân tích tình huống này bằng Backend /api/agent/analyze
        </button>
      </div>

      <!-- Live Agent Analyzer -->
      <div class="rounded-2xl bg-slate-900/75 border border-white/12 p-3.5 space-y-2.5">
        <div class="text-xs font-bold text-white flex items-center gap-1.5">
          <i data-lucide="cpu" class="w-3.5 h-3.5 text-blue-300"></i>
          <span>Kiểm thử Phân tích Câu hỏi (POST /api/agent/analyze)</span>
        </div>
        <textarea id="agentQuestionInput" rows="2"
          placeholder="Nhập tình huống pháp luật phức tạp nhiều khía cạnh..."
          class="w-full px-3 py-2 rounded-xl text-xs bg-slate-950/80 border border-white/15 text-white placeholder-slate-400 focus:outline-none focus:border-blue-400">${esc(analysis?.question || AGENT_FEATURED_SCENARIO.question)}</textarea>
        <div class="flex items-center justify-between gap-2">
          <button type="button" onclick="window.LegalWorld.openVideoModal('video-03')"
            class="text-[11px] font-semibold text-cyan-300 hover:underline flex items-center gap-1">
            <i data-lucide="play-circle" class="w-3.5 h-3.5"></i> Xem Video 03 · Agent
          </button>
          <button type="button" onclick="window.LegalWorld.runLiveAgentAnalyze()" ${state.agentAnalyzing ? 'disabled' : ''}
            class="px-4 py-2 rounded-xl text-xs font-bold bg-blue-500 hover:bg-blue-400 text-white transition disabled:opacity-50">
            ${state.agentAnalyzing ? 'Đang phân tích...' : 'Chạy Agent Analyze'}
          </button>
        </div>

        ${
          analysis
            ? `<div class="pt-2 space-y-2 border-t border-white/10">
                <div class="flex flex-wrap items-center gap-2 text-[11px]">
                  <span class="px-2 py-0.5 rounded-full bg-blue-500/20 text-blue-200 border border-blue-400/35 font-semibold">Lĩnh vực: ${esc(analysis.detected_domain)}</span>
                  <span class="px-2 py-0.5 rounded-full ${analysis.needs_multi_document ? 'bg-amber-500/20 text-amber-200 border-amber-400/35' : 'bg-slate-700 text-slate-200 border-slate-500'} border font-semibold">
                    ${analysis.needs_multi_document ? 'Cần truy xuất đa văn bản' : 'Truy xuất tập trung'}
                  </span>
                </div>
                <div class="space-y-1.5">
                  ${(analysis.issues || [])
                    .map(
                      (iss, idx) => `
                        <div class="rounded-xl bg-slate-950/80 border border-blue-400/20 p-2.5 text-xs">
                          <div class="font-bold text-cyan-200">Nhánh ${idx + 1}: ${esc(iss.issue)}</div>
                          ${iss.sub_query ? `<div class="text-[11px] text-slate-400 mt-0.5">Sub-query: ${esc(iss.sub_query)}</div>` : ''}
                        </div>
                      `
                    )
                    .join('')}
                </div>
              </div>`
            : ''
        }
      </div>

      <!-- Real Agent Telemetry -->
      ${
        st
          ? `<div class="rounded-2xl bg-slate-900/75 border border-white/12 p-3.5 grid grid-cols-3 gap-2 text-center">
              <div class="rounded-xl bg-white/5 p-2">
                <div class="text-sm font-bold text-white">${st.total_runs ?? 0}</div>
                <div class="text-[10px] text-slate-400">Lượt chạy thật</div>
              </div>
              <div class="rounded-xl bg-white/5 p-2">
                <div class="text-sm font-bold text-amber-300">${st.self_correction_runs ?? 0}</div>
                <div class="text-[10px] text-slate-400">Self-Correction</div>
              </div>
              <div class="rounded-xl bg-white/5 p-2">
                <div class="text-sm font-bold text-cyan-300">${st.max_self_correction_attempts ?? 2}</div>
                <div class="text-[10px] text-slate-400">Lượt sửa tối đa</div>
              </div>
            </div>`
          : ''
      }
    </div>
  `;
}

// ---- ZONE 04: CITATION VALIDATOR (Hero Zone) ----
function renderZoneValidator(body) {
  const rep = state.citationReport;
  const val = state.validatorResult;
  const stages = [
    'AI Generated Answer',
    'Extract Legal Claims',
    'Match Legal Evidence',
    'Validate Citations',
    'Validation Result',
  ];

  body.innerHTML = `
    <div class="space-y-4">
      <!-- Core Verification Pipeline -->
      <div class="rounded-2xl bg-slate-900/75 border border-amber-400/35 p-3.5 space-y-2">
        <div class="flex items-center justify-between">
          <span class="text-[11px] font-bold uppercase tracking-wider text-amber-300">Kiến trúc Kiểm chứng Trích dẫn (Trọng tâm)</span>
          <span class="text-[10px] px-2 py-0.5 rounded-full bg-amber-500/20 text-amber-200 border border-amber-400/35">Không giả mạo PASS</span>
        </div>
        <div class="flex flex-wrap items-center gap-1.5">
          ${stages
            .map(
              (s, i) => `
                <div class="px-2 py-1 rounded-lg text-[10px] font-semibold bg-amber-500/15 text-amber-100 border border-amber-400/30">${i + 1}. ${s}</div>
                ${i < stages.length - 1 ? '<span class="text-amber-400 text-xs">→</span>' : ''}
              `
            )
            .join('')}
        </div>
        <div class="flex flex-wrap gap-1.5 pt-1 text-[10px]">
          <span class="px-2 py-0.5 rounded-full bg-emerald-500/20 text-emerald-300 border border-emerald-400/30 font-bold">PASS: ${rep?.valid_count ?? 0}</span>
          <span class="px-2 py-0.5 rounded-full bg-rose-500/20 text-rose-300 border border-rose-400/30 font-bold">FAIL: ${rep?.invalid_count ?? 0}</span>
          <span class="px-2 py-0.5 rounded-full bg-amber-500/20 text-amber-200 border border-amber-400/30 font-bold">INSUFFICIENT EVIDENCE: ${rep?.insufficient_count ?? 0}</span>
        </div>
      </div>

      <!-- Real Live Validator Tester -->
      <div class="rounded-2xl bg-slate-900/75 border border-white/12 p-3.5 space-y-2.5">
        <div class="text-xs font-bold text-white flex items-center gap-1.5">
          <i data-lucide="shield-check" class="w-4 h-4 text-amber-300"></i>
          <span>Kiểm chứng Trích dẫn Thực tế (POST /api/citations/validate)</span>
        </div>

        <div class="flex flex-wrap gap-1.5">
          <button type="button" onclick="window.LegalWorld.fillValidatorPreset('valid')"
            class="px-2.5 py-1 rounded-lg text-[10px] font-semibold bg-emerald-500/15 hover:bg-emerald-500/25 text-emerald-200 border border-emerald-400/30">
            Mẫu khớp điều luật
          </button>
          <button type="button" onclick="window.LegalWorld.fillValidatorPreset('conflict')"
            class="px-2.5 py-1 rounded-lg text-[10px] font-semibold bg-rose-500/15 hover:bg-rose-500/25 text-rose-200 border border-rose-400/30">
            Mẫu mâu thuẫn (FAIL)
          </button>
          <button type="button" onclick="window.LegalWorld.fillValidatorPreset('missing')"
            class="px-2.5 py-1 rounded-lg text-[10px] font-semibold bg-amber-500/15 hover:bg-amber-500/25 text-amber-200 border border-amber-400/30">
            Mẫu thiếu bằng chứng
          </button>
        </div>

        <textarea id="valClaimInput" rows="2" placeholder="Nhập nhận định pháp lý (Legal Claim) cần kiểm chứng..."
          class="w-full px-3 py-2 rounded-xl text-xs bg-slate-950/80 border border-white/15 text-white placeholder-slate-400 focus:outline-none focus:border-amber-400">${esc(
            val?.claim || 'Người sử dụng đất có quyền chuyển nhượng quyền sử dụng đất khi đáp ứng đủ điều kiện theo luật định.'
          )}</textarea>

        <div class="grid grid-cols-2 gap-2">
          <input id="valDocInput" type="text" placeholder="Tên văn bản (tùy chọn)" value="${esc(document.getElementById('valDocInput')?.value || 'LUẬT ĐẤT ĐAI')}"
            class="px-3 py-1.5 rounded-xl text-xs bg-slate-950/80 border border-white/15 text-white placeholder-slate-400 focus:outline-none focus:border-amber-400" />
          <input id="valArticleInput" type="text" placeholder="Điều (tùy chọn, VD: Điều 45)" value="${esc(document.getElementById('valArticleInput')?.value || '')}"
            class="px-3 py-1.5 rounded-xl text-xs bg-slate-950/80 border border-white/15 text-white placeholder-slate-400 focus:outline-none focus:border-amber-400" />
        </div>

        <textarea id="valEvidenceInput" rows="2" placeholder="Bằng chứng đối chiếu (để trống để Backend tự tìm trong kho văn bản thật)..."
          class="w-full px-3 py-2 rounded-xl text-xs bg-slate-950/80 border border-white/15 text-white placeholder-slate-400 focus:outline-none focus:border-amber-400">${esc(
            document.getElementById('valEvidenceInput')?.value || ''
          )}</textarea>

        <div class="flex items-center justify-between gap-2">
          <button type="button" onclick="window.LegalWorld.openVideoModal('video-04')"
            class="text-[11px] font-semibold text-amber-300 hover:underline flex items-center gap-1">
            <i data-lucide="play-circle" class="w-3.5 h-3.5"></i> Xem Video 04 · Validator
          </button>
          <button type="button" onclick="window.LegalWorld.runLiveCitationValidate()" ${state.validatorLoading ? 'disabled' : ''}
            class="px-4 py-2 rounded-xl text-xs font-bold bg-amber-500 hover:bg-amber-400 text-slate-950 transition disabled:opacity-50">
            ${state.validatorLoading ? 'Đang đối chiếu...' : 'Kiểm chứng ngay'}
          </button>
        </div>

        ${
          val
            ? `<div class="pt-3 border-t border-white/10 space-y-2.5">
                <div class="flex items-center justify-between gap-2">
                  ${citationBadgeHtml(val.validation_status)}
                  <span class="text-[11px] text-slate-300">Độ khớp từ khóa: <strong class="text-white">${Math.round((val.overlap_ratio || 0) * 100)}%</strong></span>
                </div>
                <div class="rounded-xl bg-slate-950/90 border border-white/10 p-2.5 text-xs text-slate-200 leading-relaxed">
                  <div class="text-[10px] font-bold uppercase text-slate-400 mb-1">Lý do xác minh từ Backend</div>
                  ${esc(val.reason)}
                </div>
                ${
                  val.checks
                    ? `<div class="grid grid-cols-2 gap-1.5 text-[10px]">
                        ${renderCheckPill('Tồn tại văn bản', val.checks.document_exists)}
                        ${renderCheckPill('Số hiệu hợp lệ', val.checks.number_valid)}
                        ${renderCheckPill('Đúng Điều/Khoản', val.checks.structure_exists)}
                        ${renderCheckPill('Khớp trích đoạn', val.checks.quote_matches)}
                        ${renderCheckPill('Hỗ trợ Claim', val.checks.supports_claim)}
                        ${renderCheckPill('Xác minh hiệu lực', val.checks.validity_verified)}
                      </div>`
                    : ''
                }
                ${
                  val.matched_evidence
                    ? `<div class="rounded-xl bg-cyan-950/50 border border-cyan-400/25 p-2.5 text-[11px] text-cyan-100 leading-relaxed">
                        <div class="text-[10px] font-bold uppercase text-cyan-300 mb-1">Bằng chứng đối chiếu tìm thấy</div>
                        ${esc(val.matched_evidence.slice(0, 320))}${val.matched_evidence.length > 320 ? '…' : ''}
                      </div>`
                    : ''
                }
              </div>`
            : `<p class="text-[11px] text-slate-400">Nhấn <strong>Kiểm chứng ngay</strong> để đối chiếu nhận định với kho văn bản thật; đèn báo trên tòa nhà 3D sẽ đổi màu theo kết quả thật!</p>`
        }
      </div>
    </div>
  `;
}

function renderCheckPill(label, val) {
  if (val === true) {
    return `<div class="px-2 py-1 rounded-lg bg-emerald-500/15 border border-emerald-400/30 text-emerald-200 flex items-center justify-between"><span>${label}</span><strong>✓</strong></div>`;
  }
  if (val === false) {
    return `<div class="px-2 py-1 rounded-lg bg-rose-500/15 border border-rose-400/30 text-rose-200 flex items-center justify-between"><span>${label}</span><strong>✕</strong></div>`;
  }
  return `<div class="px-2 py-1 rounded-lg bg-slate-800/80 border border-white/10 text-slate-400 flex items-center justify-between"><span>${label}</span><strong>—</strong></div>`;
}

// ---- ZONE 05: DEMO ARENA ----
function renderZoneArena(body) {
  const demoRes = state.arenaDemoResult;

  body.innerHTML = `
    <div class="space-y-4">
      <!-- Quick Launch Actions -->
      <div class="grid grid-cols-2 gap-2">
        <button type="button" onclick="window.LegalWorld.setMode('presentation')"
          class="py-2.5 px-3 rounded-xl text-xs font-bold bg-gradient-to-r from-amber-500 to-orange-500 text-slate-950 shadow-lg shadow-amber-500/20 hover:brightness-110 transition flex items-center justify-center gap-1.5">
          <i data-lucide="presentation" class="w-4 h-4"></i>
          <span>Presentation Mode</span>
        </button>
        <button type="button" onclick="window.LegalWorld.setMode('app')"
          class="py-2.5 px-3 rounded-xl text-xs font-bold bg-gradient-to-r from-cyan-500 to-blue-600 text-white shadow-lg shadow-cyan-500/20 hover:brightness-110 transition flex items-center justify-center gap-1.5">
          <i data-lucide="message-square" class="w-4 h-4"></i>
          <span>Mở Tra cứu Thật</span>
        </button>
      </div>

      <!-- Live End-to-End Demo Runner -->
      <div class="rounded-2xl bg-slate-900/75 border border-emerald-400/30 p-3.5 space-y-2.5">
        <div class="flex items-center justify-between">
          <span class="text-xs font-bold text-white flex items-center gap-1.5">
            <i data-lucide="zap" class="w-4 h-4 text-emerald-300"></i>
            Chạy Demo Trực tiếp Toàn Quy trình
          </span>
          <span class="text-[10px] px-2 py-0.5 rounded-full bg-emerald-500/20 text-emerald-300 border border-emerald-400/30">POST /api/chat</span>
        </div>

        <div class="space-y-1.5">
          ${DEMO_SCENARIOS.map(
            (sc) => `
              <button type="button" onclick="window.LegalWorld.runArenaLiveDemo(${JSON.stringify(sc.question).replace(/"/g, '&quot;')})"
                ${state.arenaDemoRunning ? 'disabled' : ''}
                class="w-full text-left px-3 py-2 rounded-xl bg-white/5 hover:bg-emerald-500/15 border border-white/10 hover:border-emerald-400/40 transition disabled:opacity-50">
                <div class="flex items-center justify-between gap-2">
                  <span class="text-xs font-bold text-white">${esc(sc.title)}</span>
                  <span class="text-[10px] text-emerald-300 font-semibold shrink-0">Chạy ▶</span>
                </div>
                <div class="text-[10px] text-slate-400 mt-0.5">${esc(sc.domain)} · ${esc(sc.highlight)}</div>
              </button>
            `
          ).join('')}
        </div>

        ${
          state.arenaDemoRunning
            ? `<div class="rounded-xl bg-cyan-500/15 border border-cyan-400/35 p-3 text-xs text-cyan-100 flex items-center gap-2">
                <span class="w-3 h-3 rounded-full bg-cyan-400 animate-ping"></span>
                <span>Đang chạy RAG → Multi-Agent → Citation Validator trên Backend...</span>
              </div>`
            : ''
        }

        ${
          demoRes && !state.arenaDemoRunning
            ? `<div class="pt-2 border-t border-white/10 space-y-2.5">
                <div class="flex flex-wrap items-center justify-between gap-2">
                  ${citationBadgeHtml(demoRes.citation_status)}
                  <span class="text-[10px] text-slate-300">${demoRes.processing_time_ms || 0} ms · ${demoRes.is_mock ? 'DEMO MODE' : 'LIVE MODE'}</span>
                </div>
                <div class="space-y-1">
                  ${(demoRes.processing_status?.steps || [])
                    .map(
                      (st) => `
                        <div class="flex items-center justify-between gap-2 text-[11px] px-2.5 py-1 rounded-lg bg-slate-950/75 border border-white/8">
                          <span class="text-slate-200 truncate">${st.step_number}. ${esc(st.label)}</span>
                          <span class="${st.status === 'completed' ? 'text-emerald-300' : 'text-amber-300'} font-bold uppercase text-[9px] shrink-0">${esc(st.status)}</span>
                        </div>
                      `
                    )
                    .join('')}
                </div>
                <div class="rounded-xl bg-slate-950/85 border border-white/10 p-3 text-xs text-slate-200 leading-relaxed">
                  ${esc(demoRes.conclusion || demoRes.answer || '').slice(0, 360)}${(demoRes.conclusion || demoRes.answer || '').length > 360 ? '…' : ''}
                </div>
                <button type="button" onclick="window.LegalWorld.openDemoResultInApp()"
                  class="w-full py-2 rounded-xl text-xs font-bold bg-cyan-500/20 hover:bg-cyan-500/30 text-cyan-200 border border-cyan-400/40 transition">
                  Mở đầy đủ kết quả & căn cứ pháp lý trong Ứng dụng Tra cứu →
                </button>
              </div>`
            : ''
        }
      </div>

      <!-- 5 Showcase Videos Gallery -->
      <div class="rounded-2xl bg-slate-900/75 border border-white/12 p-3.5 space-y-2.5">
        <div class="text-xs font-bold text-white flex items-center gap-1.5">
          <i data-lucide="film" class="w-4 h-4 text-cyan-300"></i>
          <span>Hệ thống 5 Video Minh họa Dự án</span>
        </div>
        <div class="space-y-2">
          ${VIDEOS.map(
            (v) => `
              <button type="button" onclick="window.LegalWorld.openVideoModal('${v.id}')"
                class="w-full text-left p-2.5 rounded-xl bg-white/5 hover:bg-white/10 border border-white/10 hover:border-cyan-400/40 transition flex items-center gap-3">
                <div class="w-16 h-11 rounded-lg shrink-0 flex items-center justify-center relative overflow-hidden border border-white/15"
                  style="background:linear-gradient(135deg,${v.accentFrom},${v.accentTo})">
                  <i data-lucide="play" class="w-4 h-4 text-white"></i>
                  <span class="absolute bottom-0.5 right-1 text-[8px] font-bold text-white/90">${v.duration}</span>
                </div>
                <div class="min-w-0 flex-1">
                  <div class="flex items-center gap-1.5">
                    <span class="text-[10px] font-bold text-cyan-300">${v.code}</span>
                    <span class="text-[9px] px-1.5 py-0.2 rounded bg-amber-500/20 text-amber-200 border border-amber-400/30 font-semibold">${v.src ? 'HD MP4' : v.badge}</span>
                  </div>
                  <div class="text-xs font-semibold text-white truncate mt-0.5">${esc(v.title)}</div>
                </div>
              </button>
            `
          ).join('')}
        </div>
      </div>
    </div>
  `;
}

// ----------------------------------------------------------------------------
// LIVE API ACTIONS FOR ZONES 02, 03, 04, 05
// ----------------------------------------------------------------------------
async function runLiveRagSearch() {
  const input = document.getElementById('ragQueryInput');
  const query = (input?.value || '').trim();
  if (!query) return showToast('Vui lòng nhập từ khóa truy xuất.', 'warn');
  state.ragSearching = true;
  openZoneDrawer('rag');
  try {
    state.ragSearchResult = await apiCall('/api/rag/search', {
      method: 'POST',
      body: { query, top_k: 5, score_threshold: 0.15 },
    });
    setGuideMessage('RAG Library · Truy xuất hoàn tất', `Hệ thống vừa truy xuất được ${state.ragSearchResult.total_hits} đoạn văn bản liên quan cho truy vấn "${query}".`, 'explaining');
  } catch (err) {
    showToast(`Lỗi gọi /api/rag/search: ${err.message}`, 'error');
  } finally {
    state.ragSearching = false;
    openZoneDrawer('rag');
  }
}

async function runLiveAgentAnalyze(presetQuestion) {
  const input = document.getElementById('agentQuestionInput');
  const question = (presetQuestion || input?.value || '').trim();
  if (!question) return showToast('Vui lòng nhập câu hỏi cần phân tích.', 'warn');
  state.agentAnalyzing = true;
  openZoneDrawer('agent');
  try {
    state.agentAnalyzeResult = await apiCall('/api/agent/analyze', {
      method: 'POST',
      body: { question },
    });
    setGuideMessage(
      'AI Agent Center · Phân rã hoàn tất',
      `Agent xác định lĩnh vực "${state.agentAnalyzeResult.detected_domain}" và phân tách thành ${(state.agentAnalyzeResult.issues || []).length} vấn đề pháp lý con.`,
      'explaining'
    );
  } catch (err) {
    showToast(`Lỗi gọi /api/agent/analyze: ${err.message}`, 'error');
  } finally {
    state.agentAnalyzing = false;
    openZoneDrawer('agent');
  }
}

function fillValidatorPreset(kind) {
  const cEl = document.getElementById('valClaimInput');
  const dEl = document.getElementById('valDocInput');
  const aEl = document.getElementById('valArticleInput');
  const eEl = document.getElementById('valEvidenceInput');
  if (!cEl || !dEl || !aEl || !eEl) return;

  if (kind === 'valid') {
    cEl.value = 'Người sử dụng đất được thực hiện quyền chuyển nhượng quyền sử dụng đất khi đáp ứng điều kiện theo quy định pháp luật.';
    dEl.value = 'LUẬT ĐẤT ĐAI';
    aEl.value = '';
    eEl.value = '';
  } else if (kind === 'conflict') {
    cEl.value = 'Người điều khiển phương tiện được phép lái xe khi trong máu có nồng độ cồn vượt mức.';
    dEl.value = 'LUẬT TRẬT TỰ, AN TOÀN GIAO THÔNG ĐƯỜNG BỘ';
    aEl.value = '';
    eEl.value = 'Nghiêm cấm người điều khiển phương tiện tham gia giao thông đường bộ mà trong máu hoặc hơi thở có nồng độ cồn.';
  } else {
    cEl.value = 'Mức thuế suất thuế thu nhập cá nhân đặc biệt cho tài sản số là 5% theo Luật Tài sản số 2030.';
    dEl.value = 'Luật Tài sản số 2030';
    aEl.value = 'Điều 99';
    eEl.value = '';
  }
}

async function runLiveCitationValidate() {
  const claim = (document.getElementById('valClaimInput')?.value || '').trim();
  const document_name = (document.getElementById('valDocInput')?.value || '').trim() || null;
  const article = (document.getElementById('valArticleInput')?.value || '').trim() || null;
  const evidence = (document.getElementById('valEvidenceInput')?.value || '').trim() || null;

  if (!claim) return showToast('Vui lòng nhập Legal Claim cần kiểm chứng.', 'warn');
  state.validatorLoading = true;
  openZoneDrawer('validator');
  try {
    state.validatorResult = await apiCall('/api/citations/validate', {
      method: 'POST',
      body: { claim, document_name, article, evidence },
    });
    if (state.scene3D) {
      state.scene3D.setValidatorStatus(state.validatorResult.validation_status);
    }
    setGuideMessage(
      `Citation Validator · ${state.validatorResult.validation_status}`,
      state.validatorResult.reason,
      'pointing'
    );
    // Refresh report counts
    try {
      state.citationReport = await apiCall('/api/citations/report');
    } catch {}
  } catch (err) {
    showToast(`Lỗi kiểm chứng trích dẫn: ${err.message}`, 'error');
  } finally {
    state.validatorLoading = false;
    openZoneDrawer('validator');
  }
}

async function runArenaLiveDemo(question) {
  state.arenaDemoRunning = true;
  openZoneDrawer('arena');
  setGuideMessage('Demo Arena · Đang chạy thực tế', `Đang xử lý tình huống: "${question}" qua toàn bộ hệ thống RAG → Agent → Citation Validator...`, 'explaining');
  try {
    const res = await apiCall('/api/chat', {
      method: 'POST',
      body: { question, conversation_id: null, simulate_self_correction: true },
    });
    state.arenaDemoResult = res;
    if (state.scene3D) {
      state.scene3D.setValidatorStatus(res.citation_status);
    }
    // Also refresh history
    try {
      state.historyList = await apiCall('/api/history?limit=30');
    } catch {}
    showToast(`Demo hoàn tất (${res.processing_time_ms || 0} ms) — Trạng thái: ${res.citation_status}`, 'success');
  } catch (err) {
    showToast(`Lỗi chạy Demo /api/chat: ${err.message}`, 'error');
  } finally {
    state.arenaDemoRunning = false;
    openZoneDrawer('arena');
  }
}

function openDemoResultInApp() {
  if (state.arenaDemoResult) {
    state.appMessages = [state.arenaDemoResult];
    state.appConversationId = state.arenaDemoResult.conversation_id || null;
  }
  setMode('app');
}

// ----------------------------------------------------------------------------
// SOURCE DOCUMENT CHUNKS VIEWER MODAL (Real /api/legal-documents/{id}/chunks)
// ----------------------------------------------------------------------------
async function viewDocChunks(docId, title = 'Văn bản pháp luật gốc', articleFilter = '') {
  const modal = document.getElementById('sourceDocModal');
  const titleEl = document.getElementById('sourceDocModalTitle');
  const bodyEl = document.getElementById('sourceDocModalBody');
  if (!modal || !bodyEl) return;

  if (titleEl) titleEl.textContent = title;
  bodyEl.innerHTML = `<div class="py-10 text-center text-xs text-cyan-200">Đang tải nội dung Điều/Khoản gốc từ cơ sở dữ liệu...</div>`;
  modal.classList.remove('hidden');

  try {
    const qs = articleFilter ? `?article=${encodeURIComponent(articleFilter)}` : '';
    const data = await apiCall(`/api/legal-documents/${encodeURIComponent(docId)}/chunks${qs}`);
    const chunks = (data.chunks || []).slice(0, 40);
    bodyEl.innerHTML = `
      <div class="space-y-3">
        <div class="flex flex-wrap items-center justify-between gap-2 pb-2 border-b border-white/10 text-xs text-slate-300">
          <span>Tổng cộng: <strong class="text-cyan-300">${data.total_chunks ?? chunks.length}</strong> chunks (hiển thị tối đa 40 đoạn đầu)</span>
          ${data.document_number ? `<span class="px-2 py-0.5 rounded bg-white/10 text-white">Số hiệu: ${esc(data.document_number)}</span>` : ''}
        </div>
        ${
          chunks.length
            ? chunks
                .map(
                  (ch) => `
                    <div class="rounded-xl bg-slate-950/80 border border-white/10 p-3 space-y-1">
                      <div class="flex flex-wrap gap-1.5 text-[10px] font-semibold">
                        ${ch.chapter ? `<span class="px-2 py-0.5 rounded bg-blue-500/20 text-blue-200">${esc(ch.chapter)}</span>` : ''}
                        ${ch.article ? `<span class="px-2 py-0.5 rounded bg-amber-500/20 text-amber-200">${esc(ch.article)}</span>` : ''}
                        ${ch.clause ? `<span class="px-2 py-0.5 rounded bg-white/10 text-slate-200">${esc(ch.clause)}</span>` : ''}
                      </div>
                      <p class="text-xs text-slate-200 leading-relaxed whitespace-pre-wrap">${esc(ch.content)}</p>
                    </div>
                  `
                )
                .join('')
            : `<p class="text-xs text-slate-400">Không tìm thấy đoạn văn bản phù hợp.</p>`
        }
      </div>
    `;
  } catch (err) {
    bodyEl.innerHTML = `<div class="p-4 rounded-xl bg-rose-500/15 border border-rose-400/30 text-xs text-rose-200">Không tải được văn bản gốc: ${esc(err.message)}</div>`;
  }
}

function closeSourceDocModal() {
  document.getElementById('sourceDocModal')?.classList.add('hidden');
}

// ----------------------------------------------------------------------------
// 5-VIDEO CINEMA MODAL (Honest VIDEO COMING SOON + Interactive Subtitles + Fullscreen)
// ----------------------------------------------------------------------------
function openVideoModal(videoId) {
  const vid = VIDEOS.find((v) => v.id === videoId) || VIDEOS[0];
  state.activeVideoId = vid.id;
  state.videoPlaying = false;
  state.videoSimProgress = 0;
  clearInterval(state.videoSimTimer);

  const modal = document.getElementById('videoModal');
  if (!modal) return;
  modal.classList.remove('hidden');
  renderVideoModal();
}

function closeVideoModal() {
  state.videoPlaying = false;
  clearInterval(state.videoSimTimer);
  const realVid = document.getElementById('realHtml5Video');
  if (realVid && typeof realVid.pause === 'function') realVid.pause();
  document.getElementById('videoModal')?.classList.add('hidden');
}

function renderVideoModal() {
  const vid = VIDEOS.find((v) => v.id === state.activeVideoId) || VIDEOS[0];
  const host = document.getElementById('videoModalContent');
  if (!host) return;

  const subIndex = Math.min(
    vid.subtitles.length - 1,
    Math.floor((state.videoSimProgress / 100) * vid.subtitles.length)
  );
  const currentSub = vid.subtitles[subIndex]?.text || '';

  host.innerHTML = `
    <div class="flex items-center justify-between px-5 py-3.5 border-b border-white/10 bg-slate-950/90">
      <div class="min-w-0">
        <div class="flex items-center gap-2">
          <span class="px-2 py-0.5 rounded text-[10px] font-bold bg-cyan-400/20 text-cyan-200 border border-cyan-400/35">${vid.code}</span>
          <span class="px-2 py-0.5 rounded text-[10px] font-bold bg-amber-500/20 text-amber-200 border border-amber-400/35">${vid.src ? 'FULL HD MP4' : 'VIDEO COMING SOON'}</span>
          <span class="text-[11px] text-slate-400">${vid.duration}</span>
        </div>
        <h3 class="text-sm sm:text-base font-bold text-white truncate mt-1">${esc(vid.title)}</h3>
      </div>
      <button type="button" onclick="window.LegalWorld.closeVideoModal()" class="p-1.5 rounded-lg text-slate-300 hover:text-white hover:bg-white/10">
        <i data-lucide="x" class="w-5 h-5"></i>
      </button>
    </div>

    <!-- Video Screen Stage -->
    <div id="videoStageBox" class="relative aspect-video bg-slate-950 overflow-hidden flex items-center justify-center"
      style="background:radial-gradient(circle at 30% 25%, ${vid.accentTo}, ${vid.accentFrom} 62%, #020617 100%)">
      ${
        vid.src
          ? `<video id="realHtml5Video" class="w-full h-full object-contain" controls playsinline src="${esc(vid.src)}">
              ${vid.subtitleSrc ? `<track kind="subtitles" srclang="vi" label="Tiếng Việt" src="${esc(vid.subtitleSrc)}" default />` : ''}
            </video>`
          : `<div class="w-full h-full flex flex-col items-center justify-center p-6 text-center relative">
              <div class="absolute inset-0 opacity-20" style="background-image:radial-gradient(rgba(34,211,238,0.45) 1px, transparent 1px);background-size:24px 24px;"></div>
              <div class="relative z-10 max-w-xl space-y-3">
                <div class="inline-flex items-center gap-2 px-3.5 py-1 rounded-full bg-amber-500/20 border border-amber-400/50 text-amber-200 text-xs font-bold tracking-wider">
                  <i data-lucide="film" class="w-3.5 h-3.5"></i>
                  <span>VIDEO COMING SOON — CHỜ GẮN TỆP MP4 THỰC TẾ</span>
                </div>
                <div class="text-xl sm:text-2xl font-bold text-white leading-tight">${esc(vid.title)}</div>
                <p class="text-xs sm:text-sm text-blue-100/90 leading-relaxed">${esc(vid.summary)}</p>
                <div class="pt-2">
                  <button type="button" onclick="window.LegalWorld.toggleVideoPlay()"
                    class="inline-flex items-center gap-2 px-5 py-2.5 rounded-full text-xs font-bold bg-cyan-400 hover:bg-cyan-300 text-slate-950 shadow-xl shadow-cyan-500/30 transition">
                    <i data-lucide="${state.videoPlaying ? 'pause' : 'play'}" class="w-4 h-4"></i>
                    <span>${state.videoPlaying ? 'Tạm dừng xem kịch bản phụ đề' : 'Phát bản xem trước kịch bản & phụ đề VI'}</span>
                  </button>
                </div>
              </div>

              <!-- Vietnamese Subtitle Overlay -->
              ${
                state.videoShowSubs
                  ? `<div id="videoSubtitleBar" class="absolute bottom-14 left-1/2 -translate-x-1/2 max-w-[90%] px-4 py-2 rounded-xl bg-slate-950/85 border border-cyan-400/30 text-xs sm:text-sm text-white font-medium shadow-2xl backdrop-blur-md">
                      ${esc(currentSub)}
                    </div>`
                  : ''
              }

              <!-- Custom Player Controls Bar -->
              <div class="absolute bottom-0 inset-x-0 px-4 py-2.5 bg-gradient-to-t from-slate-950 via-slate-950/90 to-transparent flex items-center gap-3">
                <button type="button" onclick="window.LegalWorld.toggleVideoPlay()" class="p-1.5 rounded-lg bg-white/10 hover:bg-white/20 text-white">
                  <i data-lucide="${state.videoPlaying ? 'pause' : 'play'}" class="w-4 h-4"></i>
                </button>
                <input type="range" min="0" max="100" value="${Math.round(state.videoSimProgress)}"
                  oninput="window.LegalWorld.seekVideoPreview(this.value)"
                  class="flex-1 accent-cyan-400 cursor-pointer" />
                <button type="button" onclick="window.LegalWorld.toggleVideoSubtitles()"
                  class="px-2 py-1 rounded-md text-[11px] font-bold border ${state.videoShowSubs ? 'bg-cyan-400/25 border-cyan-300 text-cyan-100' : 'bg-white/10 border-white/15 text-slate-400'}">
                  CC · VI
                </button>
                <button type="button" onclick="window.LegalWorld.fullscreenVideo()" class="p-1.5 rounded-lg bg-white/10 hover:bg-white/20 text-white" title="Toàn màn hình">
                  <i data-lucide="maximize" class="w-4 h-4"></i>
                </button>
              </div>
            </div>`
      }
    </div>

    <!-- 5 Video Thumbnails Switcher -->
    <div class="p-4 bg-slate-950/95 border-t border-white/10">
      <div class="grid grid-cols-2 sm:grid-cols-5 gap-2">
        ${VIDEOS.map((item) => {
          const active = item.id === vid.id;
          return `
            <button type="button" onclick="window.LegalWorld.openVideoModal('${item.id}')"
              class="p-2 rounded-xl text-left border transition ${
                active
                  ? 'bg-cyan-500/20 border-cyan-300/60 text-white'
                  : 'bg-white/5 border-white/10 text-slate-300 hover:bg-white/10'
              }">
              <div class="h-10 rounded-lg mb-1.5 flex items-center justify-between px-2 text-[9px] font-bold text-white"
                style="background:linear-gradient(135deg,${item.accentFrom},${item.accentTo})">
                <span>${item.code}</span>
                <span>${item.duration}</span>
              </div>
              <div class="text-[11px] font-semibold truncate">${esc(item.title.split('—')[0].trim())}</div>
            </button>
          `;
        }).join('')}
      </div>
    </div>
  `;
  refreshIcons();
}

function toggleVideoPlay() {
  const realVid = document.getElementById('realHtml5Video');
  if (realVid) {
    if (realVid.paused) realVid.play();
    else realVid.pause();
    return;
  }
  state.videoPlaying = !state.videoPlaying;
  clearInterval(state.videoSimTimer);
  if (state.videoPlaying) {
    state.videoSimTimer = setInterval(() => {
      state.videoSimProgress += 1.5;
      if (state.videoSimProgress >= 100) {
        state.videoSimProgress = 0;
        state.videoPlaying = false;
        clearInterval(state.videoSimTimer);
      }
      renderVideoModal();
    }, 300);
  }
  renderVideoModal();
}

function seekVideoPreview(val) {
  state.videoSimProgress = Number(val) || 0;
  renderVideoModal();
}

function toggleVideoSubtitles() {
  state.videoShowSubs = !state.videoShowSubs;
  renderVideoModal();
}

function fullscreenVideo() {
  const box = document.getElementById('videoStageBox');
  if (!box) return;
  if (document.fullscreenElement) document.exitFullscreen?.();
  else box.requestFullscreen?.();
}

// ----------------------------------------------------------------------------
// LEGAL AI APPLICATION MODE (Modern AI Chat Workspace — No 3D Required!)
// ----------------------------------------------------------------------------
function startLookupWithQuestion(question, domainName = '') {
  state.appDomain = domainName || '';
  setMode('app');
  setTimeout(() => {
    const input = document.getElementById('appChatInput');
    if (input) {
      input.value = question || '';
      input.focus();
    }
  }, 50);
}

function renderAppMode() {
  const host = document.getElementById('appModeContent');
  if (!host) return;

  const isDemo = (state.systemStatus?.app_mode || 'demo') !== 'live';

  host.innerHTML = `
    <div class="h-full grid grid-cols-1 md:grid-cols-12 overflow-hidden">
      <!-- Left Sidebar: Domains + History -->
      <aside class="md:col-span-4 lg:col-span-3 border-r border-white/10 bg-slate-950/75 p-4 flex flex-col gap-3.5 overflow-y-auto">
        <div class="flex items-center justify-between">
          <button type="button" onclick="window.LegalWorld.newAppChat()"
            class="flex-1 py-2 px-3 rounded-xl text-xs font-bold bg-cyan-500 hover:bg-cyan-400 text-slate-950 transition flex items-center justify-center gap-1.5">
            <i data-lucide="plus" class="w-4 h-4"></i>
            <span>Phiên tra cứu mới</span>
          </button>
        </div>

        <div>
          <label class="block text-[11px] font-bold uppercase tracking-wider text-slate-400 mb-1.5">Chọn lĩnh vực pháp luật</label>
          <select id="appDomainSelect" onchange="window.LegalWorld.setAppDomain(this.value)"
            class="w-full px-3 py-2 rounded-xl text-xs bg-slate-900 border border-white/15 text-white focus:outline-none focus:border-cyan-400">
            <option value="">Tất cả lĩnh vực</option>
            ${LEGAL_DOMAINS.map((d) => `<option value="${esc(d.name)}" ${state.appDomain === d.name ? 'selected' : ''}>${esc(d.name)}</option>`).join('')}
          </select>
        </div>

        <div>
          <label class="block text-[11px] font-bold uppercase tracking-wider text-slate-400 mb-1.5">Thời điểm hiệu lực (tùy chọn)</label>
          <input id="appAsOfDateInput" type="date" value="${esc(state.appAsOfDate)}" onchange="window.LegalWorld.setAppAsOfDate(this.value)"
            class="w-full px-3 py-2 rounded-xl text-xs bg-slate-900 border border-white/15 text-white focus:outline-none focus:border-cyan-400" />
        </div>

        ${
          isDemo
            ? `<label class="flex items-center gap-2 text-xs text-amber-200 bg-amber-500/10 border border-amber-400/25 rounded-xl px-3 py-2 cursor-pointer">
                <input type="checkbox" ${state.appSimulateSelfCorrection ? 'checked' : ''} onchange="window.LegalWorld.toggleAppSelfCorr(this.checked)" class="accent-amber-400" />
                <span>Mô phỏng Self-Correction (DEMO)</span>
              </label>`
            : ''
        }

        <div class="flex-1 min-h-0 flex flex-col">
          <div class="flex items-center justify-between mb-1.5">
            <span class="text-[11px] font-bold uppercase tracking-wider text-slate-400">Lịch sử tra cứu (${state.historyList.length})</span>
            <button type="button" onclick="window.LegalWorld.refreshHistory()" class="text-[10px] text-cyan-300 hover:underline">Làm mới</button>
          </div>
          <div class="space-y-1.5 overflow-y-auto pr-1 flex-1">
            ${
              state.historyList.length
                ? state.historyList
                    .map(
                      (h) => `
                        <div class="group rounded-xl bg-white/5 hover:bg-white/10 border border-white/10 p-2.5 transition flex items-start justify-between gap-2">
                          <button type="button" onclick="window.LegalWorld.loadHistoryItem('${esc(h.id)}')" class="text-left min-w-0 flex-1">
                            <div class="text-xs font-medium text-white line-clamp-2">${esc(h.question)}</div>
                            <div class="mt-1 flex items-center gap-1.5 text-[10px] text-slate-400">
                              <span class="${h.citation_status === 'PASS' ? 'text-emerald-300' : h.citation_status === 'FAIL' ? 'text-rose-300' : 'text-amber-300'} font-bold">${esc(h.citation_status)}</span>
                              <span>· ${h.citations_count || 0} nguồn</span>
                            </div>
                          </button>
                          <button type="button" onclick="window.LegalWorld.deleteHistoryItem('${esc(h.id)}')"
                            class="opacity-50 group-hover:opacity-100 p-1 rounded text-slate-400 hover:text-rose-300" title="Xóa">
                            <i data-lucide="trash-2" class="w-3.5 h-3.5"></i>
                          </button>
                        </div>
                      `
                    )
                    .join('')
                : `<p class="text-xs text-slate-400 italic">Chưa có lịch sử tra cứu.</p>`
            }
          </div>
        </div>

        <div class="pt-3 border-t border-white/10 flex flex-wrap gap-2 text-[11px]">
          <a href="${portalHref('user')}" class="flex-1 text-center py-1.5 px-2 rounded-lg bg-white/8 hover:bg-white/15 text-slate-200 border border-white/10">User Portal đầy đủ</a>
          <a href="${portalHref('admin')}" class="flex-1 text-center py-1.5 px-2 rounded-lg bg-white/8 hover:bg-white/15 text-slate-200 border border-white/10">Admin Portal</a>
        </div>
      </aside>

      <!-- Main Chat & Structured Result Workspace -->
      <section class="md:col-span-8 lg:col-span-9 flex flex-col min-h-0 bg-slate-900/45">
        <div id="appMessagesScroll" class="flex-1 overflow-y-auto p-4 sm:p-6 space-y-5">
          ${
            state.appMessages.length === 0
              ? `<div class="max-w-3xl mx-auto py-8 space-y-6">
                  <div class="text-center space-y-2">
                    <div class="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-cyan-400/15 border border-cyan-400/35 text-cyan-200 text-xs font-semibold">
                      <i data-lucide="scale" class="w-3.5 h-3.5"></i>
                      <span>LEGAL AI ASSISTANT · Giao diện Tra cứu Thực tế</span>
                    </div>
                    <h2 class="text-2xl sm:text-3xl font-bold text-white">Tra cứu pháp luật Việt Nam có kiểm chứng trích dẫn</h2>
                    <p class="text-xs sm:text-sm text-slate-300">Nhập câu hỏi tự nhiên bên dưới hoặc chọn một tình huống mẫu thực tế. Kết quả luôn chuẩn 5 phần và gắn trạng thái kiểm chứng trung thực.</p>
                  </div>

                  <div class="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                    ${DEMO_SCENARIOS.slice(0, 4)
                      .map(
                        (sc) => `
                          <button type="button" onclick="window.LegalWorld.sendAppChat(${JSON.stringify(sc.question).replace(/"/g, '&quot;')})"
                            class="text-left p-3.5 rounded-2xl bg-slate-900/80 hover:bg-slate-800/90 border border-white/12 hover:border-cyan-400/45 transition space-y-1">
                            <div class="text-[10px] font-bold uppercase text-cyan-300">${esc(sc.domain)}</div>
                            <div class="text-xs font-semibold text-white leading-snug">${esc(sc.question)}</div>
                          </button>
                        `
                      )
                      .join('')}
                  </div>
                </div>`
              : state.appMessages.map((msg) => renderStructuredChatCard(msg)).join('')
          }

          ${
            state.appLoading
              ? `<div class="max-w-4xl mx-auto rounded-2xl bg-cyan-500/10 border border-cyan-400/35 p-4 flex items-center gap-3 text-xs text-cyan-100">
                  <span class="w-4 h-4 rounded-full border-2 border-cyan-300 border-t-transparent animate-spin shrink-0"></span>
                  <span>Hệ thống đang chạy 7 bước: Phân tích câu hỏi → Phân rã vấn đề → Truy xuất RAG Qdrant → Tổng hợp lập luận → Kiểm chứng Citation Validator...</span>
                </div>`
              : ''
          }
        </div>

        <!-- Bottom Composer -->
        <div class="p-4 border-t border-white/10 bg-slate-950/85 backdrop-blur-md">
          <form onsubmit="event.preventDefault(); window.LegalWorld.sendAppChat();" class="max-w-4xl mx-auto flex gap-2.5 items-end">
            <textarea id="appChatInput" rows="2"
              placeholder="Nhập câu hỏi pháp luật Việt Nam (VD: Công ty đơn phương chấm dứt hợp đồng lao động cần báo trước bao lâu?)..."
              onkeydown="if(event.key==='Enter' && !event.shiftKey){event.preventDefault(); window.LegalWorld.sendAppChat();}"
              class="flex-1 px-4 py-2.5 rounded-2xl text-sm bg-slate-900 border border-white/15 text-white placeholder-slate-400 focus:outline-none focus:border-cyan-400 resize-none"></textarea>
            <button type="submit" ${state.appLoading ? 'disabled' : ''}
              class="px-5 py-3 rounded-2xl text-xs font-bold bg-gradient-to-r from-cyan-500 to-blue-600 hover:from-cyan-400 hover:to-blue-500 text-white shadow-lg shadow-cyan-500/25 transition shrink-0 flex items-center gap-1.5 disabled:opacity-50">
              <i data-lucide="send" class="w-4 h-4"></i>
              <span>Tra cứu</span>
            </button>
          </form>
          <p class="max-w-4xl mx-auto mt-1.5 text-[10px] text-slate-400 text-center">
            Hệ thống hỗ trợ tra cứu và tham khảo thông tin pháp luật, không thay thế tư vấn pháp lý chính thức từ luật sư hoặc cơ quan có thẩm quyền.
          </p>
        </div>
      </section>
    </div>
  `;
  refreshIcons();
}

function renderStructuredChatCard(res) {
  const sec = res.structured_sections || {};
  const issueSummary = sec.issue_summary || `Câu hỏi liên quan đến: ${res.question}`;
  const legalAnalysis = sec.analysis_explanation || res.explanation || res.answer || '';
  const guidance = sec.conclusion || res.conclusion || 'Vui lòng đối chiếu trực tiếp văn bản pháp luật gốc trước khi áp dụng cho tình huống cụ thể.';
  const citations = res.citations || [];
  const steps = res.processing_status?.steps || [];

  return `
    <article class="max-w-4xl mx-auto space-y-3">
      <!-- User Question Bubble -->
      <div class="flex justify-end">
        <div class="max-w-2xl rounded-2xl rounded-tr-sm bg-blue-600/35 border border-blue-400/40 px-4 py-3 text-sm text-white font-medium">
          ${esc(res.question)}
        </div>
      </div>

      <!-- Structured 5-Part AI Legal Answer -->
      <div class="rounded-2xl bg-slate-900/90 border border-white/12 p-5 space-y-4 shadow-xl">
        <div class="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-white/10">
          <div class="flex items-center gap-2">
            <span class="w-7 h-7 rounded-lg bg-gradient-to-br from-cyan-400 to-blue-600 text-slate-950 flex items-center justify-center font-bold text-xs">AI</span>
            <div>
              <div class="text-xs font-bold text-white">Kết quả Tra cứu Pháp lý Chuẩn 5 Phần</div>
              <div class="text-[10px] text-slate-400">${res.processing_time_ms || 0} ms · ${res.is_mock ? 'DEMO MODE (Không tự gán PASS)' : 'LIVE MODE'}</div>
            </div>
          </div>
          ${citationBadgeHtml(res.citation_status)}
        </div>

        <!-- 1. Tóm tắt vấn đề -->
        <div class="space-y-1">
          <h4 class="text-xs font-bold uppercase tracking-wider text-cyan-300">1. Tóm tắt vấn đề</h4>
          <p class="text-xs sm:text-sm text-slate-200 leading-relaxed">${esc(issueSummary)}</p>
          ${
            (res.analysis || []).length
              ? `<div class="flex flex-wrap gap-1.5 pt-1">
                  ${res.analysis
                    .map(
                      (a) => `<span class="px-2 py-0.5 rounded-lg text-[11px] bg-blue-500/15 text-blue-200 border border-blue-400/25">▸ ${esc(a.issue)}</span>`
                    )
                    .join('')}
                </div>`
              : ''
          }
        </div>

        <!-- 2. Phân tích pháp lý -->
        <div class="space-y-1">
          <h4 class="text-xs font-bold uppercase tracking-wider text-cyan-300">2. Phân tích pháp lý</h4>
          <div class="text-xs sm:text-sm text-slate-200 leading-relaxed whitespace-pre-wrap">${esc(legalAnalysis)}</div>
        </div>

        <!-- 3. Căn cứ pháp lý -->
        <div class="space-y-2">
          <h4 class="text-xs font-bold uppercase tracking-wider text-amber-300">3. Căn cứ pháp lý (${citations.length} nguồn trích dẫn)</h4>
          ${
            citations.length
              ? `<div class="space-y-2">
                  ${citations
                    .map(
                      (c, idx) => `
                        <div class="rounded-xl bg-slate-950/80 border border-white/10 p-3 space-y-1.5">
                          <div class="flex flex-wrap items-start justify-between gap-2">
                            <div class="text-xs font-bold text-white">${idx + 1}. ${esc(c.document_title || c.document_name)}</div>
                            ${citationBadgeHtml(c.validation_status)}
                          </div>
                          <div class="flex flex-wrap gap-1.5 text-[10px] text-amber-200">
                            ${c.document_number ? `<span class="px-2 py-0.5 rounded bg-white/8">Số hiệu: ${esc(c.document_number)}</span>` : ''}
                            ${c.article ? `<span class="px-2 py-0.5 rounded bg-amber-500/15 border border-amber-400/25">${esc(c.article)}</span>` : ''}
                            ${c.clause ? `<span class="px-2 py-0.5 rounded bg-white/8">${esc(c.clause)}</span>` : ''}
                            ${c.effective_date ? `<span class="px-2 py-0.5 rounded bg-white/8">Hiệu lực: ${esc(c.effective_date)}</span>` : ''}
                          </div>
                          <p class="text-xs text-slate-300 leading-relaxed">${esc(c.quoted_text || c.evidence)}</p>
                          ${c.validation_reason ? `<div class="text-[11px] text-slate-400 italic">Kiểm chứng: ${esc(c.validation_reason)}</div>` : ''}
                          <div class="flex flex-wrap gap-2 pt-1">
                            ${
                              c.document_id
                                ? `<button type="button" onclick="window.LegalWorld.viewDocChunks('${esc(c.document_id)}', '${esc(c.document_title || c.document_name)}', '${esc(c.article || '')}')"
                                    class="px-2.5 py-1 rounded-lg text-[11px] font-semibold bg-cyan-500/15 hover:bg-cyan-500/25 text-cyan-200 border border-cyan-400/30">
                                    Xem nguồn văn bản gốc
                                  </button>`
                                : ''
                            }
                            <button type="button" onclick="window.LegalWorld.inspectCitationIn3D(${JSON.stringify(c.claim || res.question).replace(/"/g, '&quot;')}, ${JSON.stringify(c.document_title || c.document_name).replace(/"/g, '&quot;')}, ${JSON.stringify(c.article || '').replace(/"/g, '&quot;')}, ${JSON.stringify(c.evidence || '').replace(/"/g, '&quot;')})"
                              class="px-2.5 py-1 rounded-lg text-[11px] font-semibold bg-amber-500/15 hover:bg-amber-500/25 text-amber-200 border border-amber-400/30">
                              Kiểm tra trích dẫn tại Validator 3D
                            </button>
                          </div>
                        </div>
                      `
                    )
                    .join('')}
                </div>`
              : `<div class="rounded-xl bg-amber-500/10 border border-amber-400/25 p-3 text-xs text-amber-100">
                  Chưa truy xuất được văn bản căn cứ đạt chuẩn xác minh cho câu hỏi này trong kho dữ liệu hiện tại.
                </div>`
          }
        </div>

        <!-- 4. Hướng xử lý tham khảo -->
        <div class="space-y-1">
          <h4 class="text-xs font-bold uppercase tracking-wider text-emerald-300">4. Hướng xử lý tham khảo</h4>
          <p class="text-xs sm:text-sm text-slate-200 leading-relaxed">${esc(guidance)}</p>
          ${
            (res.limitations || []).length
              ? `<ul class="mt-1.5 space-y-1 text-[11px] text-amber-200/90">
                  ${res.limitations.map((lim) => `<li>• ${esc(lim)}</li>`).join('')}
                </ul>`
              : ''
          }
        </div>

        <!-- 5. Trạng thái kiểm chứng & Quá trình xử lý 7 bước -->
        <div class="rounded-xl bg-slate-950/75 border border-white/10 p-3.5 space-y-2">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <h4 class="text-xs font-bold uppercase tracking-wider text-white">5. Trạng thái kiểm chứng & Quá trình xử lý</h4>
            <span class="text-[11px] text-slate-300">${esc(res.verification_label || res.citation_status)}</span>
          </div>
          ${
            steps.length
              ? `<details class="text-xs text-slate-300">
                  <summary class="cursor-pointer font-semibold text-cyan-300 hover:text-cyan-200">Xem chi tiết ${steps.length} bước xử lý thực tế (RAG → Agent → Citation Validator)</summary>
                  <div class="mt-2 space-y-1.5">
                    ${steps
                      .map(
                        (s) => `
                          <div class="flex items-start justify-between gap-2 px-2.5 py-1.5 rounded-lg bg-white/5 border border-white/8 text-[11px]">
                            <div>
                              <span class="font-bold text-white">${s.step_number}. ${esc(s.label)}</span>
                              <div class="text-slate-400">${esc(s.detail)}</div>
                            </div>
                            <span class="font-bold uppercase text-[9px] shrink-0 ${s.status === 'completed' ? 'text-emerald-300' : 'text-amber-300'}">${esc(s.status)}</span>
                          </div>
                        `
                      )
                      .join('')}
                  </div>
                </details>`
              : ''
          }
        </div>
      </div>
    </article>
  `;
}

async function sendAppChat(presetQuestion) {
  const input = document.getElementById('appChatInput');
  const rawQ = (presetQuestion || input?.value || '').trim();
  if (!rawQ) return showToast('Vui lòng nhập câu hỏi pháp luật.', 'warn');
  const finalQuestion = state.appDomain && !rawQ.toLowerCase().includes(state.appDomain.toLowerCase())
    ? `[Lĩnh vực: ${state.appDomain}] ${rawQ}`
    : rawQ;

  if (input) input.value = '';
  state.appLoading = true;
  renderAppMode();

  try {
    const res = await apiCall('/api/chat', {
      method: 'POST',
      body: {
        question: finalQuestion,
        conversation_id: state.appConversationId,
        as_of_date: state.appAsOfDate || null,
        simulate_self_correction: state.appSimulateSelfCorrection,
      },
    });
    state.appConversationId = res.conversation_id || state.appConversationId;
    state.appMessages.push(res);
    try {
      state.historyList = await apiCall('/api/history?limit=30');
    } catch {}
  } catch (err) {
    showToast(`Lỗi tra cứu /api/chat: ${err.message}`, 'error');
  } finally {
    state.appLoading = false;
    renderAppMode();
    const scroller = document.getElementById('appMessagesScroll');
    if (scroller) scroller.scrollTop = scroller.scrollHeight;
  }
}

async function loadHistoryItem(historyId) {
  try {
    const detail = await apiCall(`/api/history/${encodeURIComponent(historyId)}`);
    state.appMessages = [detail];
    state.appConversationId = detail.conversation_id || null;
    renderAppMode();
  } catch (err) {
    showToast(`Không tải được bản ghi lịch sử: ${err.message}`, 'error');
  }
}

async function deleteHistoryItem(historyId) {
  try {
    await apiCall(`/api/history/${encodeURIComponent(historyId)}`, { method: 'DELETE' });
    state.historyList = state.historyList.filter((h) => h.id !== historyId);
    renderAppMode();
    showToast('Đã xóa bản ghi lịch sử.', 'info');
  } catch (err) {
    showToast(`Lỗi xóa lịch sử: ${err.message}`, 'error');
  }
}

function inspectCitationIn3D(claim, docName, article, evidence) {
  setMode('explore');
  selectZone('validator', { openDrawer: true });
  setTimeout(() => {
    const cEl = document.getElementById('valClaimInput');
    const dEl = document.getElementById('valDocInput');
    const aEl = document.getElementById('valArticleInput');
    const eEl = document.getElementById('valEvidenceInput');
    if (cEl) cEl.value = claim || '';
    if (dEl) dEl.value = docName || '';
    if (aEl) aEl.value = article || '';
    if (eEl) eEl.value = evidence || '';
    runLiveCitationValidate();
  }, 150);
}

// ----------------------------------------------------------------------------
// PRESENTATION MODE (Full-screen Thesis Defense Tour)
// ----------------------------------------------------------------------------
function goToPresentationChapter(idx) {
  const total = PRESENTATION_CHAPTERS.length;
  state.presIndex = ((idx % total) + total) % total;
  const ch = PRESENTATION_CHAPTERS[state.presIndex];

  if (state.scene3D && state.rendererMode === '3d') {
    state.scene3D.focusZone(ch.zoneId, ch.agentAnim);
  }
  state.activeZone = ch.zoneId;
  state.presCountdown = ch.durationSec;
  renderPresentationHUD();
}

function togglePresentationAutoPlay() {
  if (state.presAutoPlay) {
    stopPresentationAutoPlay();
  } else {
    state.presAutoPlay = true;
    const ch = PRESENTATION_CHAPTERS[state.presIndex];
    state.presCountdown = ch.durationSec;
    clearInterval(state.presTimer);
    state.presTimer = setInterval(() => {
      state.presCountdown -= 1;
      if (state.presCountdown <= 0) {
        if (state.presIndex < PRESENTATION_CHAPTERS.length - 1) {
          goToPresentationChapter(state.presIndex + 1);
        } else {
          stopPresentationAutoPlay();
        }
      } else {
        const badge = document.getElementById('presCountdownLabel');
        if (badge) badge.textContent = `Tự chuyển sau ${state.presCountdown}s`;
      }
    }, 1000);
    renderPresentationHUD();
  }
}

function stopPresentationAutoPlay() {
  state.presAutoPlay = false;
  clearInterval(state.presTimer);
  renderPresentationHUD();
}

function togglePresentationFullscreen() {
  if (document.fullscreenElement) document.exitFullscreen?.();
  else document.documentElement.requestFullscreen?.();
}

function renderPresentationHUD() {
  const ch = PRESENTATION_CHAPTERS[state.presIndex];
  const card = document.getElementById('presSlideCard');
  const timeline = document.getElementById('presTimelineBar');
  const playBtn = document.getElementById('presPlayPauseBtn');
  if (!ch || !card || !timeline) return;

  card.innerHTML = `
    <div class="flex items-center justify-between gap-2 mb-2">
      <div class="flex items-center gap-2">
        <span class="px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-amber-400 text-slate-950">CHƯƠNG ${ch.index} / ${PRESENTATION_CHAPTERS.length}</span>
        <span id="presCountdownLabel" class="text-[11px] text-cyan-300 font-semibold">${state.presAutoPlay ? `Tự chuyển sau ${state.presCountdown}s` : 'Điều khiển thủ công'}</span>
      </div>
      <div class="flex items-center gap-1.5">
        <button type="button" onclick="window.LegalWorld.openVideoModal('${ch.videoId}')"
          class="px-2.5 py-1 rounded-lg text-[11px] font-semibold bg-cyan-400/20 hover:bg-cyan-400/30 text-cyan-200 border border-cyan-400/40 flex items-center gap-1">
          <i data-lucide="play" class="w-3 h-3"></i> Video minh họa
        </button>
        <button type="button" onclick="window.LegalWorld.setMode('app')"
          class="px-2.5 py-1 rounded-lg text-[11px] font-semibold bg-emerald-500/20 hover:bg-emerald-500/30 text-emerald-200 border border-emerald-400/40 flex items-center gap-1">
          <i data-lucide="zap" class="w-3 h-3"></i> Demo Trực tiếp
        </button>
      </div>
    </div>
    <h2 class="text-lg sm:text-xl font-bold text-white leading-snug">${esc(ch.title)}</h2>
    <ul class="mt-2.5 space-y-1.5">
      ${ch.talkingPoints
        .map(
          (tp) => `<li class="text-xs sm:text-sm text-slate-200 flex items-start gap-2 leading-relaxed">
            <span class="text-cyan-400 mt-0.5">◆</span><span>${esc(tp)}</span>
          </li>`
        )
        .join('')}
    </ul>
  `;

  timeline.innerHTML = PRESENTATION_CHAPTERS.map((item, i) => {
    const active = i === state.presIndex;
    const passed = i < state.presIndex;
    return `
      <button type="button" onclick="window.LegalWorld.goToPresentationChapter(${i})"
        class="flex-1 text-left px-2 py-1.5 rounded-xl border transition min-w-0 ${
          active
            ? 'bg-cyan-400/25 border-cyan-300 text-white shadow-[0_0_15px_rgba(34,211,238,0.28)]'
            : passed
            ? 'bg-white/10 border-cyan-400/25 text-cyan-100'
            : 'bg-white/5 border-white/10 text-slate-400 hover:text-white hover:bg-white/10'
        }">
        <div class="text-[9px] font-bold uppercase opacity-80">Ch.${item.index}</div>
        <div class="text-[10px] font-semibold truncate">${esc(item.title.replace(/^Khu vực \d+ — /, ''))}</div>
      </button>
    `;
  }).join('');

  if (playBtn) {
    playBtn.innerHTML = state.presAutoPlay
      ? `<i data-lucide="pause" class="w-4 h-4"></i><span>Tạm dừng</span>`
      : `<i data-lucide="play" class="w-4 h-4"></i><span>Tự chạy</span>`;
  }
  refreshIcons();
}

// Keyboard shortcuts for Presentation Mode & Modals
window.addEventListener('keydown', (e) => {
  if (e.target && ['INPUT', 'TEXTAREA', 'SELECT'].includes(e.target.tagName)) return;
  if (e.key === 'Escape') {
    closeVideoModal();
    closeSourceDocModal();
    if (state.mode === 'presentation') setMode('explore');
  } else if (state.mode === 'presentation') {
    if (e.key === 'ArrowRight') goToPresentationChapter(state.presIndex + 1);
    else if (e.key === 'ArrowLeft') goToPresentationChapter(state.presIndex - 1);
    else if (e.key === ' ') {
      e.preventDefault();
      togglePresentationAutoPlay();
    } else if (e.key.toLowerCase() === 'f') {
      togglePresentationFullscreen();
    }
  }
});

// ----------------------------------------------------------------------------
// EXPOSE PUBLIC CONTROLLER
// ----------------------------------------------------------------------------
window.LegalWorld = {
  setMode,
  switchRenderer: () => switchRenderer(state.rendererMode === '3d' ? '2d' : '3d'),
  selectZone: (id) => selectZone(id, { openDrawer: id !== 'overview' }),
  selectDomain: (domainId) => {
    state.selectedDomainId = domainId;
    openZoneDrawer('discovery');
  },
  closeZoneDrawer,
  toggleGuide: (open) => {
    state.guideOpen = open;
    renderGuideHUD();
  },
  guideExplain: (topicKey) => {
    const t = AI_GUIDE_TOPICS[topicKey];
    if (!t) return;
    if (topicKey === 'rag') selectZone('rag', { openDrawer: false });
    else if (topicKey === 'agent') selectZone('agent', { openDrawer: false });
    else if (topicKey === 'validator') selectZone('validator', { openDrawer: false });
    setGuideMessage(t.title, t.text, t.anim);
  },
  zoomIn: () => state.scene3D?.zoom(0.82),
  zoomOut: () => state.scene3D?.zoom(1.22),
  resetCamera: () => selectZone('overview', { openDrawer: false }),

  // Live Zone Actions
  runLiveRagSearch,
  runLiveAgentAnalyze,
  fillValidatorPreset,
  runLiveCitationValidate,
  runArenaLiveDemo,
  openDemoResultInApp,
  viewDocChunks,
  closeSourceDocModal,

  // Video Modal
  openVideoModal,
  closeVideoModal,
  toggleVideoPlay,
  seekVideoPreview,
  toggleVideoSubtitles,
  fullscreenVideo,

  // App Mode
  startLookupWithQuestion,
  sendAppChat,
  newAppChat: () => {
    state.appMessages = [];
    state.appConversationId = null;
    renderAppMode();
  },
  setAppDomain: (v) => { state.appDomain = v; },
  setAppAsOfDate: (v) => { state.appAsOfDate = v; },
  toggleAppSelfCorr: (v) => { state.appSimulateSelfCorrection = v; },
  refreshHistory: async () => {
    try {
      state.historyList = await apiCall('/api/history?limit=30');
      renderAppMode();
    } catch {}
  },
  loadHistoryItem,
  deleteHistoryItem,
  inspectCitationIn3D,

  // Presentation Mode
  goToPresentationChapter,
  prevChapter: () => goToPresentationChapter(state.presIndex - 1),
  nextChapter: () => goToPresentationChapter(state.presIndex + 1),
  togglePresentationAutoPlay,
  togglePresentationFullscreen,
};

document.addEventListener('DOMContentLoaded', bootstrap);
