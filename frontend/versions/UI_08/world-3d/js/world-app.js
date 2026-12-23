// ============================================================================
// LEGAL AI WORLD (UI_02) — Main Interactive UI Controller
// - Galaxy Splash (Gold Scales + LEGAL AI WORLD) -> Dedicated Intro Page -> 3D World
// - HUST IT Concise Definitions with Google Ref Links + Return-to-Original Flow
// - 3D Character Story Video Player (5 Chapters)
// - Free Custom Question Input across Zone 02, Zone 03, Zone 04, and ChatGPT-style Galaxy App
// - Functional Domain & Effective Date filters, Working Swagger API links
// ============================================================================

import { LegalWorldScene } from './world-scene.js';
import { StoryVideo3DPlayer } from './world-story-player.js';

const { ZONES, STORY_CAST, LEGAL_DOMAINS, VIDEOS, AGENT_FEATURED_SCENARIO, PRESENTATION_CHAPTERS, AI_GUIDE_TOPICS } =
  window.LegalWorldData;

const esc = (v) => (window.LegalApp && window.LegalApp.esc ? window.LegalApp.esc(v) : String(v ?? ''));
const isStaticSite = () => Boolean(window.LegalApp && window.LegalApp.isStaticPreview && window.LegalApp.isStaticPreview());
const portalHref = (role) => (isStaticSite() ? `./portal.html#${role}` : `/${role}`);
const swaggerHref = () => (isStaticSite() ? './swagger.html' : '/docs');
const audioHref = (file) => (isStaticSite() ? `./audio/${file}` : `/static/audio/${file}`);

const state = {
  introDismissed: false,
  mode: 'explore', // 'explore' | 'app' | 'presentation'
  rendererMode: '3d', // '3d' | '2d'
  scene3D: null,
  activeZone: 'overview',
  selectedDomainId: 'lao-dong',

  // AI Guide HUD (HUST IT style + Google reference return flow)
  guideOpen: true,
  guideAnim: 'greeting',
  guideTitle: AI_GUIDE_TOPICS.welcome.title,
  guideText: AI_GUIDE_TOPICS.welcome.text,
  guideGoogleUrl: AI_GUIDE_TOPICS.welcome.googleUrl,
  guideGoogleLabel: AI_GUIDE_TOPICS.welcome.googleLabel,
  guideVisitedGoogle: false,
  guideSavedOriginal: null,

  // Real Backend + Team RAG/Agent data cache
  systemStatus: null,
  docsList: [],
  docsStats: null,
  questionsCache: [],
  questionCategories: [],
  citationReport: null,
  agentStatus: null,
  historyList: [],
  teamDataSummary: null,
  teamCatalog: [],
  teamEvalQuestions: [],

  // Zone live results & preserved user inputs (starts cleanly blank for free testing!)
  ragQueryDraft: '',
  ragSearchResult: null,
  ragSearching: false,
  agentQueryDraft: '',
  agentAnalyzeResult: null,
  agentAnalyzing: false,
  valMode: 'custom', // 'custom' | 'match' | 'conflict' | 'missing'
  valClaimDraft: '',
  valDocDraft: '',
  valArticleDraft: '',
  valEvidenceDraft: '',
  validatorResult: null,
  validatorLoading: false,
  arenaDemoResult: null,
  arenaDemoRunning: false,

  // ChatGPT-style Galaxy Legal AI App Mode
  appSidebarOpen: true,
  appHistorySearch: '',
  appDomain: '',
  appAsOfDate: '',
  appReasoningEnabled: true,
  appSimulateSelfCorrection: false,
  appConversationId: null,
  appMessages: [],
  appLoading: false,

  // 3D Story Video Modal
  activeVideoId: null,
  storyPlayer: null,
  storyAudio: null,
  storyPreloadAudio: null,
  videoPlaying: false,
  videoShowSubs: true,
  videoVoiceEnabled: true,
  videoSpeechToken: 0,
  videoSceneIdx: 0,
  videoProgress: 0,

  // Presentation Mode
  presIndex: 0,
  presAutoPlay: false,
  presTimer: null,
  presCountdown: 0,
};

// ----------------------------------------------------------------------------
// API Helpers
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
  el.className = `fixed bottom-5 right-5 z-[120] max-w-md rounded-xl px-4 py-3 text-xs sm:text-sm font-medium shadow-2xl border backdrop-blur-xl transition-all ${palette[type] || palette.info}`;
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
  return `<span class="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-amber-500/15 text-amber-200 border border-amber-400/35">● INSUFFICIENT EVIDENCE / UNVERIFIED</span>`;
}

// ----------------------------------------------------------------------------
// INITIALIZATION (Splash -> Dedicated Intro Page -> 3D World)
// ----------------------------------------------------------------------------
async function bootstrap() {
  // Resolve top nav links cleanly for both FastAPI localhost & GitHub Pages
  const swLink = document.getElementById('navSwaggerLink');
  const pLink = document.getElementById('navPortalLink');
  const aLink = document.getElementById('navAdminLink');
  if (swLink) swLink.href = swaggerHref();
  if (pLink) pLink.href = portalHref('user');
  if (aLink) aLink.href = portalHref('admin');

  // Initialize 3D Scene in background while Splash & Intro are shown
  const canvasHost = document.getElementById('worldCanvasContainer');
  const labelsHost = document.getElementById('labelsOverlay');

  if (LegalWorldScene.isWebGLSupported()) {
    try {
      state.scene3D = new LegalWorldScene(canvasHost, labelsHost, {
        onSelectZone: (zoneId) => selectZone(zoneId, { openDrawer: zoneId !== 'overview' }),
        onSelectDomain: (domainId) => {
          state.selectedDomainId = domainId;
          selectZone('discovery', { openDrawer: true, skipCamera: true });
          if (state.scene3D && state.rendererMode === '3d') {
            state.scene3D.focusDomain(domainId);
          }
        },
        onOpenVideo: (videoId) => openVideoModal(videoId),
        onClickAgent: () => {
          state.guideOpen = true;
          applyGuideTopic('welcome');
        },
        onHover: (label, x, y) => {
          if (state.mode !== 'explore' || !state.introDismissed) return updateHoverTooltip('', 0, 0);
          updateHoverTooltip(label, x, y);
        },
        onAgentAnimChange: (anim) => {
          state.guideAnim = anim;
          renderGuideHUD();
        },
      });
      state.scene3D.init();
      state.scene3D.setPaused(true); // Pause rendering until user clicks Enter 3D World
      state.rendererMode = '3d';
    } catch (err) {
      console.warn('3D WebGL fallback to 2D:', err);
      switchRenderer('2d', true);
    }
  } else {
    switchRenderer('2d', true);
  }

  // Fetch live Backend data while splash screen displays
  const minSplashDelay = new Promise((r) => setTimeout(r, 1400));
  await Promise.all([loadBackendBootstrapData(), minSplashDelay]);

  renderHeaderStats();
  renderZoneDock();
  renderGuideHUD();
  render2DFallbackMap();
  renderAppMode();

  // Deep-link handling (?mode=app or ?mode=presentation skips intro directly)
  const qs = new URLSearchParams(window.location.search);
  const qMode = qs.get('mode');
  const qZone = qs.get('zone');

  const splash = document.getElementById('loadingCurtain');
  const intro = document.getElementById('introLandingScreen');

  if (qMode === 'app' || qMode === 'presentation' || qZone) {
    state.introDismissed = true;
    if (splash) {
      splash.classList.add('opacity-0', 'pointer-events-none');
      setTimeout(() => splash.remove(), 600);
    }
    if (qMode === 'app') setMode('app');
    else if (qMode === 'presentation') setMode('presentation');
    else if (qZone && ZONES[qZone]) {
      if (state.scene3D) state.scene3D.setPaused(false);
      selectZone(qZone, { openDrawer: true });
    }
  } else {
    // Transition Stage 1 (Galaxy Splash) -> Stage 2 (Dedicated Intro Landing Page)
    if (intro) intro.classList.remove('hidden');
    if (splash) {
      splash.classList.add('opacity-0', 'pointer-events-none');
      setTimeout(() => splash.remove(), 650);
    }
  }

  // Detect returning from Google tab -> restore & highlight original definition!
  window.addEventListener('focus', () => {
    if (state.guideVisitedGoogle && state.guideSavedOriginal) {
      state.guideTitle = state.guideSavedOriginal.title;
      state.guideText = state.guideSavedOriginal.text;
      state.guideGoogleUrl = state.guideSavedOriginal.googleUrl;
      state.guideGoogleLabel = state.guideSavedOriginal.googleLabel;
      renderGuideHUD();
      showToast('Đã quay lại phần giải thích ban đầu của LEGAL AI ASSISTANT.', 'info');
      state.guideVisitedGoogle = false;
    }
  });

  refreshIcons();
}

function enterWorld3D() {
  state.introDismissed = true;
  const intro = document.getElementById('introLandingScreen');
  if (intro) {
    intro.classList.add('opacity-0', 'pointer-events-none');
    setTimeout(() => intro.classList.add('hidden'), 500);
  }
  if (state.scene3D && state.rendererMode === '3d') {
    state.scene3D.setPaused(false);
  }
  setMode('explore');
}

function enterAppDirectly() {
  state.introDismissed = true;
  const intro = document.getElementById('introLandingScreen');
  if (intro) intro.classList.add('hidden');
  setMode('app');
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
    apiCall('/api/v1/team-data/summary'),
    apiCall('/api/v1/team-data/catalog'),
    apiCall('/api/v1/team-data/eval-questions'),
  ]);

  if (results[0].status === 'fulfilled') state.systemStatus = results[0].value;
  if (results[1].status === 'fulfilled') state.docsList = results[1].value?.items || [];
  if (results[2].status === 'fulfilled') state.docsStats = results[2].value;
  if (results[3].status === 'fulfilled') state.questionsCache = results[3].value?.items || [];
  if (results[4].status === 'fulfilled') state.questionCategories = results[4].value?.items || [];
  if (results[5].status === 'fulfilled') state.citationReport = results[5].value;
  if (results[6].status === 'fulfilled') state.agentStatus = results[6].value;
  if (results[7].status === 'fulfilled') state.historyList = results[7].value || [];
  if (results[8].status === 'fulfilled') state.teamDataSummary = results[8].value;
  if (results[9].status === 'fulfilled') state.teamCatalog = results[9].value?.items || [];
  if (results[10].status === 'fulfilled') state.teamEvalQuestions = results[10].value?.items || [];
}

// ----------------------------------------------------------------------------
// MODE SWITCHING
// ----------------------------------------------------------------------------
function setMode(nextMode) {
  if (state.mode === 'presentation' && nextMode !== 'presentation') {
    stopPresentationAutoPlay();
  }
  state.mode = nextMode;
  updateHoverTooltip('', 0, 0); // Always hide stray 3D tooltip when switching modes!

  const appOverlay = document.getElementById('appModeOverlay');
  const presOverlay = document.getElementById('presentationOverlay');
  const exploreHUD = document.getElementById('exploreHUD');

  if (nextMode === 'explore') {
    appOverlay?.classList.add('hidden');
    presOverlay?.classList.add('hidden');
    exploreHUD?.classList.remove('hidden');
    if (state.scene3D && state.rendererMode === '3d') state.scene3D.setPaused(false);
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
    if (state.scene3D && state.rendererMode === '3d') state.scene3D.setPaused(false);
    goToPresentationChapter(state.presIndex || 0);
  }

  document.querySelectorAll('[data-mode-btn]').forEach((btn) => {
    const active = btn.dataset.modeBtn === nextMode;
    btn.className = active
      ? 'mystic-btn px-2.5 sm:px-3 py-1.5 rounded-lg text-xs font-semibold bg-[#8B5CF6]/25 text-[#35D9F2] border border-[#35D9F2]/55 shadow-[0_0_18px_rgba(139,92,246,0.35)] flex items-center gap-1.5 whitespace-nowrap'
      : 'mystic-btn px-2.5 sm:px-3 py-1.5 rounded-lg text-xs font-medium text-slate-300 hover:text-white hover:bg-[#8B5CF6]/15 border border-transparent flex items-center gap-1.5 whitespace-nowrap';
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
    if (btn) btn.innerHTML = `<i data-lucide="box" class="w-3.5 h-3.5"></i><span class="hidden xl:inline">Chế độ 3D</span>`;
    if (!silent) showToast('Đã chuyển sang Chế độ Bản đồ 2D Isometric.', 'info');
  } else {
    if (!LegalWorldScene.isWebGLSupported()) {
      showToast('Thiết bị hiện không hỗ trợ WebGL 3D — giữ chế độ 2D Fallback.', 'warn');
      return;
    }
    c2d?.classList.add('hidden');
    c3d?.classList.remove('hidden');
    labels?.classList.remove('hidden');
    if (state.scene3D && state.introDismissed && state.mode !== 'app') state.scene3D.setPaused(false);
    if (btn) btn.innerHTML = `<i data-lucide="map" class="w-3.5 h-3.5"></i><span class="hidden xl:inline">Fallback 2D</span>`;
    if (!silent) showToast('Đã kích hoạt không gian 3D WebGL.', 'success');
  }
  render2DFallbackMap();
  refreshIcons();
}

// ----------------------------------------------------------------------------
// 3D ZONE SELECTION & AI GUIDE (HUST IT Style + Google Link Return Flow)
// ----------------------------------------------------------------------------
function selectZone(zoneId, { openDrawer = true, skipCamera = false } = {}) {
  const zone = ZONES[zoneId];
  if (!zone) return;
  state.activeZone = zoneId;

  if (state.scene3D && state.rendererMode === '3d' && !skipCamera) {
    state.scene3D.focusZone(zoneId);
  }
  setGuideMessage(
    `${zone.code} · ${zone.name}`,
    zone.guideSpeech,
    zoneId === 'overview' ? 'greeting' : 'pointing',
    zone.googleUrl,
    zone.googleLabel
  );
  renderZoneDock();
  render2DFallbackMap();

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

function applyGuideTopic(topicKey) {
  const t = AI_GUIDE_TOPICS[topicKey];
  if (!t) return;
  setGuideMessage(t.title, t.text, t.anim, t.googleUrl, t.googleLabel);
}

function setGuideMessage(title, text, anim = 'explaining', googleUrl = '', googleLabel = '') {
  state.guideTitle = title;
  state.guideText = text;
  state.guideGoogleUrl = googleUrl || AI_GUIDE_TOPICS.welcome.googleUrl;
  state.guideGoogleLabel = googleLabel || 'Xem giải thích thực tế trên Google';
  state.guideVisitedGoogle = false;
  state.guideSavedOriginal = {
    title: state.guideTitle,
    text: state.guideText,
    googleUrl: state.guideGoogleUrl,
    googleLabel: state.guideGoogleLabel,
  };
  if (state.scene3D && state.rendererMode === '3d' && anim) {
    state.scene3D.setAgentAnimation(anim);
  } else {
    state.guideAnim = anim;
  }
  renderGuideHUD();
}

function openGoogleDefinitionLink() {
  state.guideVisitedGoogle = true;
  state.guideSavedOriginal = {
    title: state.guideTitle,
    text: state.guideText,
    googleUrl: state.guideGoogleUrl,
    googleLabel: state.guideGoogleLabel,
  };
  window.open(state.guideGoogleUrl, '_blank', 'noopener,noreferrer');
  renderGuideHUD();
}

function restoreOriginalDefinition() {
  if (state.guideSavedOriginal) {
    state.guideTitle = state.guideSavedOriginal.title;
    state.guideText = state.guideSavedOriginal.text;
    state.guideGoogleUrl = state.guideSavedOriginal.googleUrl;
    state.guideGoogleLabel = state.guideSavedOriginal.googleLabel;
  }
  state.guideVisitedGoogle = false;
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
      ? 'hidden md:inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[10px] font-bold bg-emerald-500/20 text-emerald-300 border border-emerald-400/40 whitespace-nowrap'
      : 'hidden md:inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[10px] font-bold bg-amber-500/20 text-amber-200 border border-amber-400/40 whitespace-nowrap';
    modePill.innerHTML = `<span class="w-1.5 h-1.5 rounded-full ${isLive ? 'bg-emerald-400 animate-pulse' : 'bg-amber-400'}"></span><span>${isLive ? 'LIVE MODE' : 'DEMO MODE'}</span>`;
  }

  const totalDocs = (state.docsStats?.total_documents ?? state.docsList.length) || state.teamDataSummary?.rag_branch?.documents_count || 20;
  const totalChunks = (state.docsStats?.total_chunks ?? state.docsList.reduce((acc, d) => acc + (d.chunk_count || 0), 0)) || state.teamDataSummary?.rag_branch?.parsed_article_chunks || 0;
  const totalCatalog = state.teamCatalog.length || state.teamDataSummary?.agent_branch?.catalog_documents_count || 27;
  const totalEval = state.teamEvalQuestions.length || state.teamDataSummary?.agent_branch?.eval_questions_count || 60;

  const chipsHtml = `
    <div class="glass-pill px-3 py-1.5 rounded-xl text-xs flex items-center gap-2">
      <span class="text-[#35D9F2] font-bold">${totalDocs}</span>
      <span class="text-slate-200">Văn bản thật (RAG)</span>
    </div>
    <div class="glass-pill px-3 py-1.5 rounded-xl text-xs flex items-center gap-2">
      <span class="text-[#D6B36A] font-bold">${Number(totalChunks).toLocaleString('vi-VN')}</span>
      <span class="text-slate-200">Chunks Điều/Khoản</span>
    </div>
    <div class="glass-pill px-3 py-1.5 rounded-xl text-xs flex items-center gap-2">
      <span class="text-[#C4B5FD] font-bold">${totalCatalog}</span>
      <span class="text-slate-200">Danh mục Luật (Agent)</span>
    </div>
    <div class="glass-pill px-3 py-1.5 rounded-xl text-xs flex items-center gap-2">
      <span class="text-emerald-300 font-bold">${totalEval}</span>
      <span class="text-slate-200">Ground-Truth Eval</span>
    </div>
  `;

  const kpiHost = document.getElementById('overviewKpiChips');
  if (kpiHost) kpiHost.innerHTML = chipsHtml;
  const introKpi = document.getElementById('introKpiChips');
  if (introKpi) introKpi.innerHTML = chipsHtml;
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
          class="mystic-btn px-3 py-2 rounded-xl text-xs font-semibold flex items-center gap-1.5 whitespace-nowrap ${
            active
              ? 'bg-gradient-to-r from-[#8B5CF6]/40 via-[#6366F1]/35 to-[#35D9F2]/30 text-[#F1F5FF] border border-[#35D9F2]/65 shadow-[0_0_22px_rgba(139,92,246,0.42)]'
              : 'text-slate-300 hover:text-white hover:bg-[#8B5CF6]/15 border border-transparent'
          }">
          <i data-lucide="${item.icon}" class="w-3.5 h-3.5 ${active ? 'text-[#35D9F2]' : 'text-[#A78BFA]'}"></i>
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
        class="mystic-btn glass-panel px-3.5 py-2.5 rounded-2xl flex items-center gap-2.5 text-xs font-semibold text-[#F1F5FF] shadow-xl">
        <span class="w-7 h-7 rounded-full bg-gradient-to-br from-[#8B5CF6] to-[#35D9F2] text-white flex items-center justify-center font-bold shadow-[0_0_12px_rgba(139,92,246,0.5)]">AI</span>
        <span>Mở Trợ lý Hướng dẫn 3D</span>
      </button>
    `;
    return;
  }

  host.innerHTML = `
    <div class="glass-panel rounded-2xl p-3.5 w-[345px] sm:w-[390px] max-w-[92vw] shadow-2xl border border-[#8B5CF6]/45">
      <div class="flex items-start justify-between gap-2">
        <div class="flex items-center gap-2.5 min-w-0">
          <div class="w-9 h-9 rounded-xl bg-gradient-to-br from-[#8B5CF6] via-[#6366F1] to-[#35D9F2] text-white flex items-center justify-center shrink-0 shadow-[0_0_18px_rgba(139,92,246,0.55)]">
            <i data-lucide="bot" class="w-5 h-5"></i>
          </div>
          <div class="min-w-0">
            <div class="text-xs font-bold text-[#C4B5FD] truncate">${esc(state.guideTitle)}</div>
            <span class="inline-flex items-center gap-1 text-[10px] font-semibold text-[#35D9F2]">
              <span class="w-1.5 h-1.5 rounded-full bg-[#35D9F2] animate-pulse"></span>
              ${esc(animLabels[state.guideAnim] || state.guideAnim)}
            </span>
          </div>
        </div>
        <button type="button" onclick="window.LegalWorld.toggleGuide(false)" class="p-1 rounded-lg text-slate-400 hover:text-white hover:bg-[#8B5CF6]/20" title="Thu gọn">
          <i data-lucide="chevron-down" class="w-4 h-4"></i>
        </button>
      </div>

      <p class="mt-2.5 text-xs leading-relaxed text-[#F1F5FF]">${esc(state.guideText)}</p>

      <!-- Clickable Real Google Reference Link + Return to Original -->
      <div class="mt-2.5 flex flex-wrap items-center gap-2">
        <button type="button" onclick="window.LegalWorld.openGoogleDefinitionLink()"
          class="mystic-btn inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-[11px] font-semibold bg-[#35D9F2]/15 hover:bg-[#35D9F2]/25 text-[#35D9F2] border border-[#35D9F2]/40">
          <i data-lucide="external-link" class="w-3 h-3"></i>
          <span>${esc(state.guideGoogleLabel)}</span>
        </button>
        ${
          state.guideVisitedGoogle
            ? `<button type="button" onclick="window.LegalWorld.restoreOriginalDefinition()"
                class="mystic-btn inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-[11px] font-semibold bg-[#D6B36A]/20 hover:bg-[#D6B36A]/30 text-[#F4DDA8] border border-[#D6B36A]/45">
                <i data-lucide="rotate-ccw" class="w-3 h-3"></i>
                <span>Quay lại giải thích ban đầu</span>
              </button>`
            : ''
        }
      </div>

      <div class="mt-2.5 pt-2.5 border-t border-[#8B5CF6]/25 flex flex-wrap gap-1.5">
        <button type="button" onclick="window.LegalWorld.guideExplain('rag')" class="mystic-btn px-2.5 py-1 rounded-lg text-[11px] font-semibold bg-[#21123F]/80 hover:bg-[#35D9F2]/20 text-[#35D9F2] border border-[#8B5CF6]/35">Giải thích RAG</button>
        <button type="button" onclick="window.LegalWorld.guideExplain('agent')" class="mystic-btn px-2.5 py-1 rounded-lg text-[11px] font-semibold bg-[#21123F]/80 hover:bg-[#8B5CF6]/30 text-[#C4B5FD] border border-[#8B5CF6]/35">Vai trò Agent</button>
        <button type="button" onclick="window.LegalWorld.guideExplain('validator')" class="mystic-btn px-2.5 py-1 rounded-lg text-[11px] font-semibold bg-[#21123F]/80 hover:bg-[#D6B36A]/25 text-[#F4DDA8] border border-[#D6B36A]/35">Citation Validator</button>
      </div>
    </div>
  `;
  refreshIcons();
}

// ----------------------------------------------------------------------------
// 2D ISOMETRIC FALLBACK MAP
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
          <line x1="50" y1="50" x2="50" y2="18" stroke="#34D399" stroke-width="0.6" stroke-dasharray="1.8 1.2"/>
          <line x1="50" y1="50" x2="22" y2="36" stroke="#38BDF8" stroke-width="0.6" stroke-dasharray="1.8 1.2"/>
          <line x1="50" y1="50" x2="78" y2="36" stroke="#22D3EE" stroke-width="0.6" stroke-dasharray="1.8 1.2"/>
          <line x1="50" y1="50" x2="76" y2="74" stroke="#60A5FA" stroke-width="0.6" stroke-dasharray="1.8 1.2"/>
          <line x1="50" y1="50" x2="24" y2="74" stroke="#F59E0B" stroke-width="0.6" stroke-dasharray="1.8 1.2"/>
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
// ZONE INSPECTOR DRAWER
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
          <i data-lucide="play" class="w-3.5 h-3.5"></i><span>Video 3D</span>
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
  const qCorpus = state.teamDataSummary?.qdrant_corpus;
  const qByDomain = qCorpus?.by_domain || {};
  const qTotalDocs = qCorpus?.total_documents || 0;
  const qTotalChunks = qCorpus?.total_chunks || 0;
  const qGroups = [
    { key: 'giao_duc', label: 'Giáo dục', color: '#8B5CF6', icon: '🎓' },
    { key: 'giao_thong', label: 'Giao thông', color: '#35D9F2', icon: '🚦' },
    { key: 'dan_su', label: 'Dân sự', color: '#10B981', icon: '⚖️' },
    { key: 'lao_dong', label: 'Lao động', color: '#F59E0B', icon: '👷' },
  ];

  const activeGroupKey = state.qdrantActiveDomain || null;
  const searchQuery = (state.qdrantDocSearch || '').trim().toLowerCase();

  const qApiBase = (() => {
    try {
      const p = new URLSearchParams(window.location.search).get('api');
      if (p) {
        const clean = p.replace(/\/+$/, '');
        try { localStorage.setItem('LEGAL_API_BASE', clean); } catch {}
        return clean;
      }
    } catch {}
    const fromApp = (window.LegalApp && typeof window.LegalApp.getApiBase === 'function')
      ? window.LegalApp.getApiBase()
      : (window.LegalApp && window.LegalApp.apiBase);
    let fromStorage = '';
    try { fromStorage = localStorage.getItem('LEGAL_API_BASE') || ''; } catch {}
    return String(window.LEGAL_API_BASE || fromApp || fromStorage || 'https://legal-law-assistant-api.vercel.app').replace(/\/+$/, '');
  })();

  window.LegalWorld.openQdrantDomain = async (domainKey) => {
    state.qdrantActiveDomain = domainKey;
    state.qdrantDocSearch = '';
    state.qdrantExpandedFile = null;
    if (!state.qdrantDocsCache) state.qdrantDocsCache = {};
    if (!state.qdrantDocsCache[domainKey]) {
      renderZoneDiscovery(body);
      try {
        const res = await fetch(`${qApiBase}/api/v1/qdrant/documents?domain=${encodeURIComponent(domainKey)}`);
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const data = await res.json();
        state.qdrantDocsCache[domainKey] = data.items || [];
        state.qdrantDocsError = null;
      } catch (e) {
        state.qdrantDocsCache[domainKey] = [];
        state.qdrantDocsError = `OFFLINE: ${e.message || 'Không kết nối được Backend API'}`;
      }
    }
    renderZoneDiscovery(body);
  };

  window.LegalWorld.backToQdrantGroups = () => {
    state.qdrantActiveDomain = null;
    state.qdrantDocSearch = '';
    state.qdrantExpandedFile = null;
    renderZoneDiscovery(body);
  };

  window.LegalWorld.filterQdrantDocs = (val) => {
    state.qdrantDocSearch = val || '';
    renderZoneDiscovery(body);
    const inp = body.querySelector('#qdrant-doc-search');
    if (inp) { inp.focus(); inp.setSelectionRange(inp.value.length, inp.value.length); }
  };

  window.LegalWorld.toggleQdrantDoc = (fg) => {
    state.qdrantExpandedFile = state.qdrantExpandedFile === fg ? null : fg;
    renderZoneDiscovery(body);
  };

  if (activeGroupKey) {
    const grp = qGroups.find((g) => g.key === activeGroupKey) || qGroups[0];
    const cached = (state.qdrantDocsCache && state.qdrantDocsCache[activeGroupKey]);
    const list = (cached || []).filter((doc) => {
      if (!searchQuery) return true;
      return (`${doc.ten_van_ban} ${doc.so_hieu} ${doc.loai_van_ban} ${doc.file_goc}`).toLowerCase().includes(searchQuery);
    });
    body.innerHTML = `
      <div class="space-y-3">
        <div class="flex items-center justify-between gap-2">
          <button type="button" onclick="window.LegalWorld.backToQdrantGroups()"
            class="mystic-btn px-2.5 py-1.5 rounded-xl text-[11px] font-bold bg-[#0C0F29]/90 border border-[#35D9F2]/40 text-[#35D9F2] hover:bg-[#21123F]">
            ← Quay lại 4 nhóm
          </button>
          <span class="px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-500/20 text-emerald-300 border border-emerald-400/40">${list.length} văn bản thật</span>
        </div>
        <div class="flex items-center gap-2">
          <span class="w-2.5 h-2.5 rounded-full" style="background:${grp.color};box-shadow:0 0 10px ${grp.color}"></span>
          <h3 class="text-sm font-bold text-[#F1F5FF]">${grp.icon} ${esc(grp.label)}</h3>
        </div>
        <input id="qdrant-doc-search" type="text" value="${esc(state.qdrantDocSearch || '')}"
          oninput="window.LegalWorld.filterQdrantDocs(this.value)"
          placeholder="Tìm tên văn bản, số hiệu..."
          class="w-full px-3 py-2 rounded-xl text-xs bg-[#080B1E]/90 border border-[#8B5CF6]/45 text-white placeholder-slate-400 focus:outline-none focus:border-[#35D9F2]" />
        ${
          !cached
            ? `<div class="text-xs text-[#35D9F2] py-4 text-center">Đang tải danh sách văn bản thật từ Qdrant...</div>`
            : list.length === 0
              ? `<div class="text-xs text-slate-400 py-4 text-center">Không tìm thấy văn bản phù hợp.</div>`
              : `<div class="space-y-2 max-h-[420px] overflow-y-auto pr-1">
                  ${list.map((doc) => {
                    const expanded = state.qdrantExpandedFile === doc.file_goc;
                    return `<div class="rounded-xl bg-[#0C0F29]/90 border border-[#8B5CF6]/35 p-3 space-y-1.5">
                      <button type="button" onclick="window.LegalWorld.toggleQdrantDoc('${esc(doc.file_goc).replace(/'/g, "\\'")}')" class="w-full text-left space-y-1">
                        <div class="text-xs font-bold text-[#F1F5FF] leading-snug">${esc(doc.ten_van_ban)}</div>
                        <div class="flex flex-wrap items-center gap-2 text-[10px] text-slate-300">
                          ${doc.so_hieu ? `<span class="text-[#35D9F2] font-semibold">${esc(doc.so_hieu)}</span>` : ''}
                          ${doc.ngay_ban_hanh ? `<span class="text-emerald-300">BH: ${esc(doc.ngay_ban_hanh)}</span>` : ''}
                          ${doc.loai_van_ban ? `<span class="px-1.5 py-0.5 rounded bg-[#21123F] text-[#C4B5FD]">${esc(doc.loai_van_ban)}</span>` : ''}
                          <span class="text-[#D6B36A]">${doc.chunks_count} chunks</span>
                        </div>
                      </button>
                      ${
                        expanded
                          ? `<div class="mt-2 pt-2 border-t border-[#8B5CF6]/30 text-[11px] text-slate-200 leading-relaxed space-y-1">
                              ${doc.sample_citation ? `<div class="text-[#35D9F2] font-semibold">${esc(doc.sample_citation)}</div>` : ''}
                              <div>${esc(doc.sample_content || 'Không có nội dung xem trước.')}</div>
                            </div>`
                          : ''
                      }
                    </div>`;
                  }).join('')}
                </div>`
        }
      </div>
    `;
    return;
  }

  body.innerHTML = `
    <div class="space-y-4">
      <div class="flex items-center justify-between gap-2">
        <div class="text-[11px] font-bold uppercase tracking-wider text-[#C4B5FD]">4 Nhóm Pháp Luật Chính · Dữ liệu Qdrant</div>
        <span class="px-2 py-0.5 rounded-full text-[10px] font-bold ${qTotalDocs > 0 ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-400/40' : 'bg-amber-500/20 text-amber-200 border border-amber-400/40'}">${qTotalDocs > 0 ? `${qTotalDocs} VB · ${Number(qTotalChunks).toLocaleString('vi-VN')} chunks` : (state.qdrantStatsError ? 'Chưa kết nối Backend' : 'Đang tải...')}</span>
      </div>
      <div class="grid grid-cols-2 gap-3">
        ${qGroups.map((g) => {
          const stat = qByDomain[g.key];
          const docLabel = stat ? `${stat.documents_count} văn bản` : (state.qdrantStatsError ? 'Cần LIVE Backend' : 'Đang tải...');
          const chunkLabel = stat ? `${Number(stat.chunks_count).toLocaleString('vi-VN')} chunks · Qdrant` : 'Chờ API thật';
          return `<button type="button" onclick="window.LegalWorld.openQdrantDomain('${g.key}')"
            style="border-color:${g.color}88;box-shadow:0 0 18px ${g.color}28;"
            class="mystic-btn p-4 rounded-2xl text-left border bg-[#0C0F29]/90 hover:bg-[#21123F]/90 transition space-y-2">
            <div class="flex items-center justify-between">
              <span class="text-xl">${g.icon}</span>
              <span class="w-2.5 h-2.5 rounded-full" style="background:${g.color};box-shadow:0 0 10px ${g.color}"></span>
            </div>
            <div class="text-sm font-bold text-[#F1F5FF]">${esc(g.label)}</div>
            <div class="text-xs font-semibold text-[#35D9F2]">${docLabel}</div>
            <div class="text-[10px] text-[#D6B36A]">${chunkLabel}</div>
          </button>`;
        }).join('')}
      </div>
      <div class="text-[11px] text-slate-300 text-center">${state.qdrantStatsError ? 'Đang ở chế độ STATIC DEMO — mở http://127.0.0.1:8000/world để kết nối Qdrant thật.' : 'Nhấn vào từng nhóm để xem danh sách văn bản pháp luật thật, tìm kiếm và đọc nội dung.'}</div>
    </div>
  `;
  if (!qTotalDocs && !state.qdrantStatsLoading && !state.qdrantStatsError) {
    state.qdrantStatsLoading = true;
    fetch(`${qApiBase}/api/v1/team-data/summary`)
      .then((r) => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
      .then((data) => {
        state.teamDataSummary = data;
        state.qdrantStatsLoading = false;
        if (data?.qdrant_corpus?.total_documents > 0) {
          state.qdrantStatsError = false;
        } else {
          state.qdrantStatsError = true;
        }
        renderZoneDiscovery(body);
      })
      .catch(() => {
        state.qdrantStatsLoading = false;
        state.qdrantStatsError = true;
        renderZoneDiscovery(body);
      });
  }
}

function _legacyRenderZoneDiscoveryUnused(body) {
  const selected = LEGAL_DOMAINS.find((d) => d.id === state.selectedDomainId) || LEGAL_DOMAINS[0];
  const matchedDocs = getDomainMatchedDocs(selected);
  const matchedQuestions = getDomainMatchedQuestions(selected);
  const hasRealCorpus = matchedDocs.length > 0;
  const qCorpus = state.teamDataSummary?.qdrant_corpus;
  const qByDomain = qCorpus?.by_domain || {};
  const qTotalDocs = qCorpus?.total_documents || 0;
  const qTotalChunks = qCorpus?.total_chunks || 0;
  const qLabels = [
    { key: 'giao_duc', label: 'Giáo dục', color: '#8B5CF6' },
    { key: 'giao_thong', label: 'Giao thông', color: '#35D9F2' },
    { key: 'dan_su', label: 'Dân sự', color: '#10B981' },
    { key: 'lao_dong', label: 'Lao động', color: '#F59E0B' },
  ];

  body.innerHTML = `
    <div class="space-y-4">
      ${
        qTotalDocs > 0
          ? `<div class="rounded-2xl bg-[#0C0F29]/90 border border-[#35D9F2]/40 p-3 space-y-2">
              <div class="flex items-center justify-between gap-2">
                <div class="text-[11px] font-bold uppercase tracking-wider text-[#35D9F2]">Kho Qdrant thật (RAG Hiền)</div>
                <span class="px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-500/20 text-emerald-300 border border-emerald-400/40">${qTotalDocs} VB · ${Number(qTotalChunks).toLocaleString('vi-VN')} chunks</span>
              </div>
              <div class="grid grid-cols-2 gap-1.5">
                ${qLabels.map((item) => {
                  const stat = qByDomain[item.key] || { documents_count: 0, chunks_count: 0 };
                  return `<div class="px-2.5 py-1.5 rounded-xl bg-[#080B1E]/80 border border-[#8B5CF6]/30 flex items-center justify-between gap-1">
                    <span class="flex items-center gap-1.5 text-[11px] text-slate-200 font-semibold"><span class="w-2 h-2 rounded-full" style="background:${item.color}"></span>${item.label}</span>
                    <span class="text-[10px] font-bold text-[#35D9F2]">${stat.documents_count} VB</span>
                  </div>`;
                }).join('')}
              </div>
            </div>`
          : ''
      }
      <div>
        <div class="text-[11px] font-bold uppercase tracking-wider text-[#C4B5FD] mb-2">11 Lĩnh vực pháp luật · Quảng trường Huyền bí 3D</div>
        <div class="grid grid-cols-2 gap-1.5">
          ${LEGAL_DOMAINS.map((d) => {
            const active = d.id === selected.id;
            const dDocs = getDomainMatchedDocs(d);
            return `
              <button type="button" onclick="window.LegalWorld.selectDomain('${d.id}')"
                style="border-color:${active ? d.color : 'rgba(139,92,246,0.28)'};${active ? `box-shadow:0 0 18px ${d.color}44;` : ''}"
                class="mystic-btn px-2.5 py-2 rounded-xl text-left border flex items-center gap-2 ${
                  active
                    ? 'bg-[#21123F]/95 text-[#F1F5FF]'
                    : 'bg-[#080B1E]/75 text-slate-300 hover:bg-[#21123F]/70 hover:text-white'
                }">
                <span class="w-2.5 h-2.5 rounded-full shrink-0" style="background:${d.color};box-shadow:0 0 10px ${d.color}"></span>
                <div class="min-w-0">
                  <div class="text-[11px] font-semibold truncate">${esc(d.shortName)}</div>
                  <div class="text-[9px] ${dDocs.length ? 'text-[#35D9F2]' : 'text-[#D6B36A]'}">${dDocs.length ? `${dDocs.length} văn bản` : 'Chưa nạp VB'}</div>
                </div>
              </button>
            `;
          }).join('')}
        </div>
      </div>

      <div class="rounded-2xl bg-[#0C0F29]/88 border border-[#8B5CF6]/40 p-4 space-y-3.5 shadow-[inset_0_1px_0_rgba(53,217,242,0.16)]">
        <div class="flex items-start justify-between gap-2">
          <div>
            <h3 class="text-sm font-bold text-[#35D9F2] flex items-center gap-2">
              <span class="w-2.5 h-2.5 rounded-full" style="background:${selected.color};box-shadow:0 0 10px ${selected.color}"></span>
              ${esc(selected.name)}
            </h3>
            <p class="mt-1 text-xs text-[#E2E8F8] leading-relaxed">${esc(selected.description)}</p>
          </div>
          ${
            hasRealCorpus
              ? `<span class="shrink-0 px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-500/20 text-emerald-300 border border-emerald-400/40">Có ${matchedDocs.length} văn bản thật</span>`
              : `<span class="shrink-0 px-2 py-0.5 rounded-full text-[10px] font-bold bg-[#D6B36A]/20 text-[#F4DDA8] border border-[#D6B36A]/45">Chưa nạp VB · DEMO</span>`
          }
        </div>

        ${
          selected.storyRef
            ? `<div class="rounded-xl bg-[#21123F]/75 border border-[#8B5CF6]/45 p-3 space-y-2 shadow-[0_0_18px_rgba(139,92,246,0.18)]">
                <div class="flex items-center justify-between gap-2">
                  <span class="text-[10px] font-bold uppercase tracking-wider text-[#35D9F2]">Hành trình của Minh · Câu chuyện 3D</span>
                  <span class="text-[10px] text-[#D6B36A] font-semibold">${esc(selected.storyRef.chapter.split('·')[0].trim())}</span>
                </div>
                <div class="text-xs text-[#F1F5FF] leading-relaxed">${esc(selected.storyRef.situation)}</div>
                <div class="flex items-center justify-between gap-2 pt-0.5">
                  <span class="text-[10px] text-slate-300">Xuất hiện: <strong class="text-white">${esc(selected.storyRef.characters)}</strong></span>
                  <button type="button" onclick="window.LegalWorld.openVideoModal('${selected.storyRef.videoId}', ${selected.storyRef.sceneIdx})"
                    class="mystic-btn px-2.5 py-1 rounded-lg text-[10px] font-bold bg-[#35D9F2]/20 hover:bg-[#35D9F2]/35 text-[#35D9F2] border border-[#35D9F2]/50 shrink-0">
                    Xem phân cảnh 3D ▶
                  </button>
                </div>
              </div>`
            : ''
        }

        <div>
          <div class="text-[11px] font-bold uppercase tracking-wider text-[#C4B5FD] mb-1.5">Những vấn đề thường gặp</div>
          <ul class="space-y-1">
            ${selected.commonIssues
              .map((iss) => `<li class="text-xs text-[#F1F5FF] flex items-start gap-2"><span class="text-[#35D9F2] mt-0.5">▸</span><span>${esc(iss)}</span></li>`)
              .join('')}
          </ul>
        </div>

        <div>
          <div class="text-[11px] font-bold uppercase tracking-wider text-[#C4B5FD] mb-1.5">Văn bản thực tế trong kho dự án</div>
          ${
            matchedDocs.length
              ? `<div class="space-y-1.5">
                  ${matchedDocs
                    .slice(0, 4)
                    .map(
                      (doc) => `
                        <button type="button" onclick="window.LegalWorld.viewDocChunks('${esc(doc.document_id)}', '${esc(doc.title)}')"
                          class="mystic-btn w-full text-left px-3 py-2 rounded-xl bg-[#21123F]/55 hover:bg-[#21123F]/90 border border-[#8B5CF6]/30 flex items-center justify-between gap-2">
                          <div class="min-w-0">
                            <div class="text-xs font-semibold text-[#F1F5FF] truncate">${esc(doc.title)}</div>
                            <div class="text-[10px] text-slate-300">${esc(doc.document_type || 'Văn bản')} · ${doc.chunk_count || 0} chunks</div>
                          </div>
                          <span class="text-[10px] font-semibold text-[#35D9F2] shrink-0">Xem gốc →</span>
                        </button>
                      `
                    )
                    .join('')}
                </div>`
              : `<div class="rounded-xl bg-[#D6B36A]/12 border border-[#D6B36A]/35 p-3 text-xs text-[#F4DDA8] leading-relaxed">
                  Hiện kho dữ liệu dự án chưa nạp văn bản thuộc lĩnh vực <strong>${esc(selected.name)}</strong>. Bổ sung văn bản tại <a href="${portalHref('admin')}" class="underline text-[#35D9F2] font-semibold">Admin Portal</a>.
                </div>`
          }
        </div>

        <button type="button"
          onclick="window.LegalWorld.startLookupWithQuestion('', '${esc(selected.name)}')"
          class="mystic-btn-primary w-full py-2.5 px-4 rounded-xl text-xs font-bold flex items-center justify-center gap-2">
          <i data-lucide="sparkles" class="w-4 h-4"></i>
          <span>Bắt đầu tra cứu lĩnh vực ${esc(selected.shortName)}</span>
        </button>
      </div>
    </div>
  `;
}

// ---- ZONE 02: RAG LIBRARY (Free custom input!) ----
function renderZoneRag(body) {
  const steps = ['User Question', 'Query Processing', 'Embedding', 'Qdrant Vector Search', 'Retrieved Legal Chunks'];
  const stats = state.docsStats;
  const ragRes = state.ragSearchResult;
  const totalChunks = stats?.total_chunks ?? state.docsList.reduce((acc, d) => acc + (d.chunk_count || 0), 0);

  body.innerHTML = `
    <div class="space-y-4">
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

      <div class="rounded-2xl bg-slate-900/75 border border-white/12 p-3.5 space-y-2.5">
        <div class="text-xs font-bold text-white flex items-center gap-1.5">
          <i data-lucide="search" class="w-3.5 h-3.5 text-cyan-300"></i>
          <span>Truy xuất thực tế qua POST /api/rag/search</span>
        </div>
        <div class="flex gap-2">
          <input id="ragQueryInput" type="text"
            value="${esc(state.ragQueryDraft)}"
            oninput="window.LegalWorld.setDraft('ragQueryDraft', this.value)"
            onkeydown="if(event.key==='Enter') window.LegalWorld.runLiveRagSearch()"
            placeholder="Nhập bất kỳ từ khóa hoặc câu hỏi pháp luật nào..."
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
                              </div>
                              <p class="text-[11px] text-slate-200 leading-relaxed line-clamp-4">${esc(h.content)}</p>
                            </div>
                          `
                        )
                        .join('')
                    : `<div class="rounded-xl bg-amber-500/10 border border-amber-400/25 p-3 text-xs text-amber-100">${esc(ragRes.detail)}</div>`
                }
              </div>`
            : `<p class="text-[11px] text-slate-400">Nhập câu hỏi bất kỳ rồi nhấn <strong>Truy xuất</strong> để chạy Vector Search thực tế trên kho văn bản.</p>`
        }
      </div>

      <div class="rounded-2xl bg-slate-900/75 border border-white/12 p-3.5 space-y-2">
        <div class="flex items-center justify-between">
          <span class="text-xs font-bold text-white">Kho văn bản pháp luật thật (${state.docsList.length} văn bản)</span>
          <button type="button" onclick="window.LegalWorld.openVideoModal('video-02')"
            class="text-[11px] font-semibold text-cyan-300 hover:underline flex items-center gap-1">
            <i data-lucide="film" class="w-3.5 h-3.5"></i> Video 3D RAG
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

// ---- ZONE 03: AI AGENT CENTER (Hình 6 — NO pre-filled sample question, 100% free input!) ----
function renderZoneAgent(body) {
  const analysis = state.agentAnalyzeResult;
  const st = state.agentStatus;

  body.innerHTML = `
    <div class="space-y-4">
      <div class="rounded-2xl bg-slate-900/75 border border-blue-400/30 p-3.5 space-y-2.5">
        <div class="flex items-center justify-between gap-2">
          <span class="text-[11px] font-bold uppercase tracking-wider text-blue-300">Kiến trúc Phân rã Đa vấn đề (LangGraph)</span>
          <span class="text-[10px] px-2 py-0.5 rounded-full bg-blue-500/20 text-blue-200 border border-blue-400/30">Multi-Agent</span>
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
      </div>

      <!-- Free Custom Question Analyzer (NO pre-filled sample question!) -->
      <div class="rounded-2xl bg-slate-900/75 border border-white/12 p-3.5 space-y-2.5">
        <div class="flex items-center justify-between gap-2">
          <div class="text-xs font-bold text-white flex items-center gap-1.5">
            <i data-lucide="cpu" class="w-3.5 h-3.5 text-blue-300"></i>
            <span>Kiểm thử Phân tích Câu hỏi (POST /api/agent/analyze)</span>
          </div>
          ${
            state.agentQueryDraft
              ? `<button type="button" onclick="window.LegalWorld.clearAgentInput()" class="text-[10px] text-slate-400 hover:text-white">Xóa trắng</button>`
              : ''
          }
        </div>
        <textarea id="agentQuestionInput" rows="3"
          oninput="window.LegalWorld.setDraft('agentQueryDraft', this.value)"
          placeholder="Nhập bất kỳ câu hỏi pháp luật nào do người kiểm thử đề xuất..."
          class="w-full px-3 py-2 rounded-xl text-xs bg-slate-950/80 border border-white/15 text-white placeholder-slate-400 focus:outline-none focus:border-blue-400">${esc(state.agentQueryDraft)}</textarea>
        <div class="flex items-center justify-between gap-2">
          <button type="button" onclick="window.LegalWorld.openVideoModal('video-03')"
            class="text-[11px] font-semibold text-cyan-300 hover:underline flex items-center gap-1">
            <i data-lucide="play-circle" class="w-3.5 h-3.5"></i> Xem Video 3D · Agent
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

      ${
        st
          ? `<div class="rounded-2xl bg-[#0C0F29]/88 border border-[#8B5CF6]/35 p-3.5 grid grid-cols-3 gap-2 text-center">
              <div class="rounded-xl bg-[#21123F]/65 p-2">
                <div class="text-sm font-bold text-white">${st.total_runs ?? 0}</div>
                <div class="text-[10px] text-slate-300">Lượt chạy thật</div>
              </div>
              <div class="rounded-xl bg-[#21123F]/65 p-2">
                <div class="text-sm font-bold text-[#D6B36A]">${st.self_correction_runs ?? 0}</div>
                <div class="text-[10px] text-slate-300">Self-Correction</div>
              </div>
              <div class="rounded-xl bg-[#21123F]/65 p-2">
                <div class="text-sm font-bold text-[#35D9F2]">${st.max_self_correction_attempts ?? 2}</div>
                <div class="text-[10px] text-slate-300">Lượt sửa tối đa</div>
              </div>
            </div>`
          : ''
      }

      ${
        state.teamCatalog.length
          ? `<div class="rounded-2xl bg-[#0C0F29]/88 border border-[#8B5CF6]/35 p-3.5 space-y-2">
              <div class="flex items-center justify-between gap-2">
                <span class="text-[11px] font-bold uppercase tracking-wider text-[#C4B5FD]">Danh mục Pháp luật Thật · feature/agent (${state.teamCatalog.length} văn bản)</span>
                <span class="text-[10px] px-2 py-0.5 rounded-full bg-[#35D9F2]/15 text-[#35D9F2] border border-[#35D9F2]/35">${state.teamEvalQuestions.length} Eval Ground-Truth</span>
              </div>
              <div class="max-h-44 overflow-y-auto space-y-1 pr-1">
                ${state.teamCatalog
                  .map(
                    (c) => `
                      <div class="px-2.5 py-1.5 rounded-xl bg-[#21123F]/55 border border-[#8B5CF6]/25 flex items-center justify-between gap-2">
                        <div class="min-w-0">
                          <div class="text-[11px] font-semibold text-[#F1F5FF] truncate"><span class="text-[#35D9F2] font-bold mr-1">[${esc(c.doc_code)}]</span>${esc(c.document_name)}</div>
                          <div class="text-[10px] text-slate-300 truncate">${esc(c.document_number || '')} · Lĩnh vực: ${esc(c.domain || '')}</div>
                        </div>
                      </div>
                    `
                  )
                  .join('')}
              </div>
            </div>`
          : ''
      }
    </div>
  `;
}

// ---- ZONE 04: CITATION VALIDATOR (Hình 5 — Every mode button supports typing ANY custom question!) ----
function renderZoneValidator(body) {
  const rep = state.citationReport;
  const val = state.validatorResult;
  const stages = ['AI Generated Answer', 'Extract Legal Claims', 'Match Legal Evidence', 'Validate Citations', 'Validation Result'];

  const modeHints = {
    custom: 'Tự do nhập nhận định (Claim), văn bản, Điều/Khoản và bằng chứng bất kỳ để đối chiếu 6 tiêu chí.',
    match: 'Chế độ kiểm chứng khớp điều luật: nhập bất kỳ nhận định pháp lý nào, để trống ô bằng chứng để Backend tự tìm nguồn gốc.',
    conflict: 'Chế độ kiểm tra mâu thuẫn (FAIL): nhập nhận định trái ngược với quy định pháp luật và đoạn luật gốc để test phát hiện phủ định.',
    missing: 'Chế độ kiểm tra thiếu căn cứ (UNVERIFIED): nhập nhận định ngoài kho văn bản để xác nhận hệ thống không tự gán PASS.',
  };

  body.innerHTML = `
    <div class="space-y-4">
      <div class="rounded-2xl bg-slate-900/75 border border-amber-400/35 p-3.5 space-y-2">
        <div class="flex items-center justify-between">
          <span class="text-[11px] font-bold uppercase tracking-wider text-amber-300">Kiến trúc Kiểm chứng Trích dẫn (6 Tiêu chí)</span>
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

      <!-- Free Interactive Validator Panel (Hình 5) -->
      <div class="rounded-2xl bg-slate-900/75 border border-white/12 p-3.5 space-y-2.5">
        <div class="flex items-center justify-between gap-2">
          <div class="text-xs font-bold text-white flex items-center gap-1.5">
            <i data-lucide="shield-check" class="w-4 h-4 text-amber-300"></i>
            <span>Kiểm chứng Trích dẫn Thực tế (POST /api/citations/validate)</span>
          </div>
          <button type="button" onclick="window.LegalWorld.clearValidatorInputs()" class="text-[10px] text-slate-400 hover:text-white">Xóa trắng</button>
        </div>

        <!-- Clicking ANY function button selects the test mode and lets tester enter ANY custom question! -->
        <div class="flex flex-wrap gap-1.5">
          <button type="button" onclick="window.LegalWorld.selectValidatorMode('match')"
            class="px-2.5 py-1 rounded-lg text-[10px] font-semibold border transition ${
              state.valMode === 'match'
                ? 'bg-emerald-500/30 text-white border-emerald-300'
                : 'bg-emerald-500/15 hover:bg-emerald-500/25 text-emerald-200 border-emerald-400/30'
            }">
            Kiểm chứng khớp luật
          </button>
          <button type="button" onclick="window.LegalWorld.selectValidatorMode('conflict')"
            class="px-2.5 py-1 rounded-lg text-[10px] font-semibold border transition ${
              state.valMode === 'conflict'
                ? 'bg-rose-500/30 text-white border-rose-300'
                : 'bg-rose-500/15 hover:bg-rose-500/25 text-rose-200 border-rose-400/30'
            }">
            Kiểm tra mâu thuẫn (FAIL)
          </button>
          <button type="button" onclick="window.LegalWorld.selectValidatorMode('missing')"
            class="px-2.5 py-1 rounded-lg text-[10px] font-semibold border transition ${
              state.valMode === 'missing'
                ? 'bg-amber-500/30 text-white border-amber-300'
                : 'bg-amber-500/15 hover:bg-amber-500/25 text-amber-200 border-amber-400/30'
            }">
            Kiểm tra thiếu bằng chứng
          </button>
        </div>

        <p class="text-[11px] text-cyan-200/85 bg-cyan-500/10 border border-cyan-400/20 rounded-xl px-2.5 py-1.5">${esc(modeHints[state.valMode] || modeHints.custom)}</p>

        <textarea id="valClaimInput" rows="2"
          oninput="window.LegalWorld.setDraft('valClaimDraft', this.value)"
          placeholder="Nhập bất kỳ câu hỏi hoặc nhận định pháp lý (Legal Claim) nào cần kiểm chứng..."
          class="w-full px-3 py-2 rounded-xl text-xs bg-slate-950/80 border border-white/15 text-white placeholder-slate-400 focus:outline-none focus:border-amber-400">${esc(state.valClaimDraft)}</textarea>

        <div class="grid grid-cols-2 gap-2">
          <input id="valDocInput" type="text"
            value="${esc(state.valDocDraft)}"
            oninput="window.LegalWorld.setDraft('valDocDraft', this.value)"
            placeholder="Tên văn bản (tùy chọn)"
            class="px-3 py-1.5 rounded-xl text-xs bg-slate-950/80 border border-white/15 text-white placeholder-slate-400 focus:outline-none focus:border-amber-400" />
          <input id="valArticleInput" type="text"
            value="${esc(state.valArticleDraft)}"
            oninput="window.LegalWorld.setDraft('valArticleDraft', this.value)"
            placeholder="Điều / Khoản (tùy chọn)"
            class="px-3 py-1.5 rounded-xl text-xs bg-slate-950/80 border border-white/15 text-white placeholder-slate-400 focus:outline-none focus:border-amber-400" />
        </div>

        <textarea id="valEvidenceInput" rows="2"
          oninput="window.LegalWorld.setDraft('valEvidenceDraft', this.value)"
          placeholder="Đoạn bằng chứng đối chiếu (để trống để Backend tự truy xuất từ kho văn bản thật)..."
          class="w-full px-3 py-2 rounded-xl text-xs bg-slate-950/80 border border-white/15 text-white placeholder-slate-400 focus:outline-none focus:border-amber-400">${esc(state.valEvidenceDraft)}</textarea>

        <div class="flex items-center justify-between gap-2">
          <button type="button" onclick="window.LegalWorld.openVideoModal('video-04')"
            class="text-[11px] font-semibold text-amber-300 hover:underline flex items-center gap-1">
            <i data-lucide="play-circle" class="w-3.5 h-3.5"></i> Xem Video 3D · Validator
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
            : ''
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
      <div class="grid grid-cols-2 gap-2">
        <button type="button" onclick="window.LegalWorld.setMode('presentation')"
          class="py-2.5 px-3 rounded-xl text-xs font-bold bg-gradient-to-r from-amber-500 to-orange-500 text-slate-950 shadow-lg shadow-amber-500/20 hover:brightness-110 transition flex items-center justify-center gap-1.5">
          <i data-lucide="presentation" class="w-4 h-4"></i>
          <span>Presentation Mode</span>
        </button>
        <button type="button" onclick="window.LegalWorld.setMode('app')"
          class="py-2.5 px-3 rounded-xl text-xs font-bold bg-gradient-to-r from-cyan-500 to-blue-600 text-white shadow-lg shadow-cyan-500/20 hover:brightness-110 transition flex items-center justify-center gap-1.5">
          <i data-lucide="message-square" class="w-4 h-4"></i>
          <span>Mở Chatbot Thật</span>
        </button>
      </div>

      <!-- Custom Question Live Pipeline Runner -->
      <div class="rounded-2xl bg-slate-900/75 border border-emerald-400/30 p-3.5 space-y-2.5">
        <div class="flex items-center justify-between">
          <span class="text-xs font-bold text-white flex items-center gap-1.5">
            <i data-lucide="zap" class="w-4 h-4 text-emerald-300"></i>
            Chạy Demo Trực tiếp Toàn Quy trình
          </span>
          <span class="text-[10px] px-2 py-0.5 rounded-full bg-emerald-500/20 text-emerald-300 border border-emerald-400/30">POST /api/chat</span>
        </div>

        <div class="flex gap-2">
          <input id="arenaCustomInput" type="text" placeholder="Nhập câu hỏi bất kỳ để chạy thử 7 bước..."
            onkeydown="if(event.key==='Enter') window.LegalWorld.runArenaCustomDemo()"
            class="flex-1 px-3 py-2 rounded-xl text-xs bg-slate-950/80 border border-white/15 text-white placeholder-slate-400 focus:outline-none focus:border-emerald-400" />
          <button type="button" onclick="window.LegalWorld.runArenaCustomDemo()" ${state.arenaDemoRunning ? 'disabled' : ''}
            class="px-3.5 py-2 rounded-xl text-xs font-bold bg-emerald-500 hover:bg-emerald-400 text-slate-950 transition shrink-0 disabled:opacity-50">
            Chạy ▶
          </button>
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
                  <span class="text-[10px] text-slate-300">${demoRes.processing_time_ms || 0} ms</span>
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
                <button type="button" onclick="window.LegalWorld.openDemoResultInApp()"
                  class="w-full py-2 rounded-xl text-xs font-bold bg-cyan-500/20 hover:bg-cyan-500/30 text-cyan-200 border border-cyan-400/40 transition">
                  Xem đầy đủ kết quả & trích dẫn trong Chatbot →
                </button>
              </div>`
            : ''
        }
      </div>

      <!-- 5 Chapters — Một Hành Trình · 11 Câu Chuyện Pháp Luật -->
      <div class="rounded-2xl bg-slate-900/75 border border-white/12 p-3.5 space-y-2.5">
        <div class="flex items-center justify-between gap-2">
          <div class="text-xs font-bold text-white flex items-center gap-1.5">
            <i data-lucide="film" class="w-4 h-4 text-cyan-300"></i>
            <span>Một Hành Trình – 11 Câu Chuyện Pháp Luật 3D</span>
          </div>
          <span class="text-[10px] text-cyan-300 font-semibold">5 Chương</span>
        </div>
        <div class="text-[11px] text-slate-300 leading-snug">
          Bộ khung nhân vật xuyên suốt 11 lĩnh vực: <strong class="text-cyan-200">Minh, Linh, Bà Hoa, Tuấn, Chị Hương (Luật sư), Ông Thành</strong>.
        </div>
        <div class="space-y-2">
          ${VIDEOS.map(
            (v) => `
              <button type="button" onclick="window.LegalWorld.openVideoModal('${v.id}', 0)"
                class="w-full text-left p-2.5 rounded-xl bg-white/5 hover:bg-white/10 border border-white/10 hover:border-cyan-400/40 transition flex items-center gap-3">
                <div class="w-16 h-11 rounded-lg shrink-0 flex items-center justify-center relative overflow-hidden border border-white/15"
                  style="background:linear-gradient(135deg,${v.accentFrom},${v.accentTo})">
                  <i data-lucide="play" class="w-4 h-4 text-white"></i>
                  <span class="absolute bottom-0.5 right-1 text-[8px] font-bold text-white/90">${v.duration}</span>
                </div>
                <div class="min-w-0 flex-1">
                  <div class="flex items-center gap-1.5">
                    <span class="text-[10px] font-bold text-cyan-300">${v.code}</span>
                    <span class="text-[9px] px-1.5 py-0.2 rounded bg-cyan-500/20 text-cyan-200 border border-cyan-400/30 font-semibold">${v.scenes.length} phân cảnh</span>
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
// LIVE API ACTIONS FOR ZONES
// ----------------------------------------------------------------------------
async function runLiveRagSearch() {
  const input = document.getElementById('ragQueryInput');
  const query = (input?.value || state.ragQueryDraft || '').trim();
  if (!query) return showToast('Vui lòng nhập từ khóa hoặc câu hỏi cần truy xuất.', 'warn');
  state.ragQueryDraft = query;
  state.ragSearching = true;
  openZoneDrawer('rag');
  try {
    state.ragSearchResult = await apiCall('/api/rag/search', {
      method: 'POST',
      body: { query, top_k: 5, score_threshold: 0.15 },
    });
  } catch (err) {
    showToast(`Lỗi gọi /api/rag/search: ${err.message}`, 'error');
  } finally {
    state.ragSearching = false;
    openZoneDrawer('rag');
  }
}

async function runLiveAgentAnalyze(presetQuestion) {
  const input = document.getElementById('agentQuestionInput');
  const question = (presetQuestion || input?.value || state.agentQueryDraft || '').trim();
  if (!question) return showToast('Vui lòng nhập câu hỏi cần phân tích.', 'warn');
  state.agentQueryDraft = question;
  state.agentAnalyzing = true;
  openZoneDrawer('agent');
  try {
    state.agentAnalyzeResult = await apiCall('/api/agent/analyze', {
      method: 'POST',
      body: { question },
    });
  } catch (err) {
    showToast(`Lỗi gọi /api/agent/analyze: ${err.message}`, 'error');
  } finally {
    state.agentAnalyzing = false;
    openZoneDrawer('agent');
  }
}

function selectValidatorMode(mode) {
  state.valMode = mode;
  openZoneDrawer('validator');
  setTimeout(() => {
    document.getElementById('valClaimInput')?.focus();
  }, 40);
}

function clearValidatorInputs() {
  state.valClaimDraft = '';
  state.valDocDraft = '';
  state.valArticleDraft = '';
  state.valEvidenceDraft = '';
  state.validatorResult = null;
  openZoneDrawer('validator');
}

async function runLiveCitationValidate() {
  const claim = (document.getElementById('valClaimInput')?.value || state.valClaimDraft || '').trim();
  const document_name = (document.getElementById('valDocInput')?.value || state.valDocDraft || '').trim() || null;
  const article = (document.getElementById('valArticleInput')?.value || state.valArticleDraft || '').trim() || null;
  const evidence = (document.getElementById('valEvidenceInput')?.value || state.valEvidenceDraft || '').trim() || null;

  if (!claim) return showToast('Vui lòng nhập nhận định pháp lý (Legal Claim) cần kiểm chứng.', 'warn');
  state.valClaimDraft = claim;
  state.valDocDraft = document_name || '';
  state.valArticleDraft = article || '';
  state.valEvidenceDraft = evidence || '';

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

async function runArenaCustomDemo() {
  const input = document.getElementById('arenaCustomInput');
  const question = (input?.value || '').trim();
  if (!question) return showToast('Vui lòng nhập câu hỏi pháp luật bất kỳ để chạy Demo.', 'warn');
  await runArenaLiveDemo(question);
}

async function runArenaLiveDemo(question) {
  state.arenaDemoRunning = true;
  openZoneDrawer('arena');
  try {
    const res = await apiCall('/api/chat', {
      method: 'POST',
      body: { question, conversation_id: null, simulate_self_correction: true },
    });
    state.arenaDemoResult = res;
    if (state.scene3D) state.scene3D.setValidatorStatus(res.citation_status);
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
// SOURCE DOCUMENT CHUNKS VIEWER MODAL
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
// 5-CHAPTER 3D STORYTELLING CINEMA ("MỘT HÀNH TRÌNH – 11 CÂU CHUYỆN PHÁP LUẬT")
// Persistent cast, consistent voices, NO "Nhân vật: Khối 3D" label!
// ----------------------------------------------------------------------------
function openVideoModal(videoId, initialSceneIdx = 0) {
  destroyStoryPlayer();
  const vid = VIDEOS.find((v) => v.id === videoId) || VIDEOS[0];
  const safeIdx = Math.max(0, Math.min(vid.scenes.length - 1, Number(initialSceneIdx) || 0));
  state.activeVideoId = vid.id;
  state.videoPlaying = true;
  state.videoSceneIdx = safeIdx;
  state.videoProgress = (safeIdx / Math.max(1, vid.scenes.length)) * 100;

  const modal = document.getElementById('videoModal');
  if (!modal) return;
  modal.classList.remove('hidden');
  renderVideoModalShell(vid);

  // Mount live Three.js Persistent-Cast 3D Story Engine
  const stageEl = document.getElementById('story3DCanvasMount');
  const canSpeak = state.videoVoiceEnabled && typeof window.speechSynthesis !== 'undefined';
  if (stageEl && LegalWorldScene.isWebGLSupported()) {
    state.storyPlayer = new StoryVideo3DPlayer(stageEl, vid, {
      onProgress: (pct) => {
        state.videoProgress = pct;
        const slider = document.getElementById('storySeekSlider');
        if (slider) slider.value = String(Math.round(pct));
      },
      onSceneChange: (idx) => {
        state.videoSceneIdx = idx;
        updateVideoSceneOverlay(vid);
        if (state.videoVoiceEnabled) speakSceneComplete(vid.scenes[idx]);
      },
      onEnded: () => {
        // Seamlessly continue to the next chapter so all 11 legal stories flow as ONE complete journey!
        const curIdx = VIDEOS.findIndex((v) => v.id === vid.id);
        if (curIdx >= 0 && curIdx < VIDEOS.length - 1) {
          openVideoModal(VIDEOS[curIdx + 1].id, 0);
        } else {
          state.videoPlaying = false;
          updateVideoPlayButton();
        }
      },
    });
    state.storyPlayer.init(safeIdx);
    state.storyPlayer.setWaitForSpeech(canSpeak);
    state.storyPlayer.play();
    if (canSpeak) speakSceneComplete(vid.scenes[safeIdx]);
  }
}

function destroyStoryPlayer() {
  state.videoSpeechToken += 1;
  stopStoryAudio();
  if (window.speechSynthesis) {
    try { window.speechSynthesis.cancel(); } catch {}
  }
  if (state.storyPlayer) {
    state.storyPlayer.dispose();
    state.storyPlayer = null;
  }
}

function stopStoryAudio() {
  if (state.storyAudio) {
    try {
      state.storyAudio.onended = null;
      state.storyAudio.onerror = null;
      state.storyAudio.ontimeupdate = null;
      state.storyAudio.pause();
      state.storyAudio.src = '';
    } catch {}
    state.storyAudio = null;
  }
}

function preloadNextSceneAudio(vid, sceneIdx) {
  let nextFile = null;
  if (vid.scenes[sceneIdx + 1]?.audioFile) {
    nextFile = vid.scenes[sceneIdx + 1].audioFile;
  } else {
    const curChIdx = VIDEOS.findIndex((v) => v.id === vid.id);
    if (curChIdx >= 0 && curChIdx < VIDEOS.length - 1) {
      nextFile = VIDEOS[curChIdx + 1].scenes?.[0]?.audioFile || null;
    }
  }
  if (!nextFile) return;
  try {
    const pre = new Audio(audioHref(nextFile));
    pre.preload = 'auto';
    pre.load();
    state.storyPreloadAudio = pre;
  } catch {}
}

function closeVideoModal() {
  state.videoPlaying = false;
  destroyStoryPlayer();
  document.getElementById('videoModal')?.classList.add('hidden');
}

// Seamless, zero-gap MC Neural Voiceover (HTML5 MP3 studio audio with live timeline sync)
// Falls back cleanly to Web Speech API only if MP3 cannot load.
function speakSceneComplete(sceneObj) {
  state.videoSpeechToken += 1;
  const myToken = state.videoSpeechToken;
  stopStoryAudio();
  if (window.speechSynthesis) {
    try { window.speechSynthesis.cancel(); } catch {}
  }

  if (!sceneObj || !state.videoVoiceEnabled) {
    state.storyPlayer?.setWaitForSpeech(false);
    return;
  }

  const vid = VIDEOS.find((v) => v.id === state.activeVideoId) || VIDEOS[0];
  const scenesCount = Math.max(1, (vid.scenes || []).length);

  if (sceneObj.audioFile) {
    state.storyPlayer?.setWaitForSpeech(true);
    const srcUrl = audioHref(sceneObj.audioFile);
    const audio = new Audio(srcUrl);
    audio.preload = 'auto';
    state.storyAudio = audio;

    // Preload next scene MP3 immediately for gapless transition!
    preloadNextSceneAudio(vid, state.videoSceneIdx);

    audio.ontimeupdate = () => {
      if (myToken !== state.videoSpeechToken || !audio.duration || isNaN(audio.duration)) return;
      const sliceStart = (state.videoSceneIdx / scenesCount) * 100;
      const sliceSize = 100 / scenesCount;
      const pct = sliceStart + sliceSize * Math.min(1, audio.currentTime / audio.duration);
      state.videoProgress = pct;
      const slider = document.getElementById('storySeekSlider');
      if (slider) slider.value = String(Math.round(pct));
    };

    audio.onended = () => {
      if (myToken !== state.videoSpeechToken || !state.videoPlaying) return;
      // Advance immediately with ZERO gap to the next scene / chapter!
      state.storyPlayer?.notifySpeechFinished();
    };

    audio.onerror = () => {
      if (myToken !== state.videoSpeechToken) return;
      speakSceneFallbackTTS(sceneObj, myToken);
    };

    audio.play().catch(() => {
      if (myToken !== state.videoSpeechToken) return;
      speakSceneFallbackTTS(sceneObj, myToken);
    });
    return;
  }

  speakSceneFallbackTTS(sceneObj, myToken);
}

function speakSceneFallbackTTS(sceneObj, myToken) {
  if (!window.speechSynthesis || !sceneObj?.caption) {
    state.storyPlayer?.setWaitForSpeech(false);
    return;
  }
  state.storyPlayer?.setWaitForSpeech(true);
  const u = new SpeechSynthesisUtterance(String(sceneObj.caption).trim());
  u.lang = 'vi-VN';
  u.rate = 1.04;
  u.pitch = 1.06;
  const voices = window.speechSynthesis.getVoices ? window.speechSynthesis.getVoices() : [];
  const viVoice = voices.find((v) => String(v.lang || '').toLowerCase().startsWith('vi'));
  if (viVoice) u.voice = viVoice;
  u.onend = () => {
    if (myToken === state.videoSpeechToken && state.videoPlaying) {
      state.storyPlayer?.notifySpeechFinished();
    }
  };
  u.onerror = () => {
    if (myToken === state.videoSpeechToken) state.storyPlayer?.setWaitForSpeech(false);
  };
  try {
    window.speechSynthesis.speak(u);
  } catch {
    state.storyPlayer?.setWaitForSpeech(false);
  }
}

function renderVideoModalShell(vid) {
  const host = document.getElementById('videoModalContent');
  if (!host) return;
  const sc = vid.scenes[state.videoSceneIdx] || vid.scenes[0];

  host.innerHTML = `
    <div class="flex items-center justify-between px-5 py-3.5 border-b border-white/10 bg-slate-950/90">
      <div class="min-w-0">
        <div class="flex flex-wrap items-center gap-2">
          <span class="px-2 py-0.5 rounded text-[10px] font-bold bg-cyan-400/20 text-cyan-200 border border-cyan-400/35">${vid.code}</span>
          <span class="px-2 py-0.5 rounded text-[10px] font-bold bg-blue-500/20 text-blue-200 border border-blue-400/35">MỘT HÀNH TRÌNH · 11 CÂU CHUYỆN PHÁP LUẬT</span>
        </div>
        <h3 class="text-sm sm:text-base font-bold text-white truncate mt-1">${esc(vid.title)}</h3>
      </div>
      <button type="button" onclick="window.LegalWorld.closeVideoModal()" class="p-1.5 rounded-lg text-slate-300 hover:text-white hover:bg-white/10">
        <i data-lucide="x" class="w-5 h-5"></i>
      </button>
    </div>

    <!-- 3D Persistent-Cast Animated Story Stage -->
    <div id="videoStageBox" class="relative aspect-video bg-[#050e24] overflow-hidden">
      <div id="story3DCanvasMount" class="absolute inset-0 w-full h-full"></div>

      <!-- Top Scene Badge Overlay (Clean — NO "Nhân vật: Khối 3D" tag!) -->
      <div id="storySceneTopBadge" class="absolute top-3 left-3 right-3 flex items-center justify-between gap-2 pointer-events-none">
        <div class="px-3 py-1.5 rounded-xl bg-slate-950/80 border border-cyan-400/35 backdrop-blur-md text-xs font-bold text-cyan-200">
          ${esc(sc.title)}
        </div>
      </div>

      <!-- Synchronized Full Unabridged Vietnamese Story Subtitle Overlay -->
      <div id="storySubtitleBox" class="${state.videoShowSubs ? '' : 'hidden'} absolute bottom-14 left-1/2 -translate-x-1/2 w-[94%] max-w-4xl max-h-36 overflow-y-auto px-4 py-2.5 rounded-2xl bg-slate-950/88 border border-cyan-400/35 text-xs sm:text-sm text-white font-medium shadow-2xl backdrop-blur-md text-center leading-relaxed">
        <span class="text-cyan-300 font-bold mr-1.5">[${esc(sc.speaker)}]:</span>
        <span id="storySubtitleText">${esc(sc.caption)}</span>
      </div>

      <!-- Video Controls Bar -->
      <div class="absolute bottom-0 inset-x-0 px-4 py-2.5 bg-gradient-to-t from-slate-950 via-slate-950/90 to-transparent flex items-center gap-2.5">
        <button id="storyPlayPauseBtn" type="button" onclick="window.LegalWorld.toggleVideoPlay()" class="p-2 rounded-lg bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-bold transition">
          <i data-lucide="pause" class="w-4 h-4"></i>
        </button>
        <input id="storySeekSlider" type="range" min="0" max="100" value="${Math.round(state.videoProgress)}"
          oninput="window.LegalWorld.seekVideoPreview(this.value)"
          class="flex-1 accent-cyan-400 cursor-pointer" />
        <button id="storyVoiceBtn" type="button" onclick="window.LegalWorld.toggleVideoVoice()"
          class="px-2.5 py-1 rounded-lg text-[11px] font-bold border ${state.videoVoiceEnabled ? 'bg-emerald-500/25 border-emerald-400 text-emerald-200' : 'bg-white/10 border-white/15 text-slate-300'}">
          ${state.videoVoiceEnabled ? '🔊 Giọng đọc VI' : '🔇 Thuyết minh'}
        </button>
        <button id="storySubsBtn" type="button" onclick="window.LegalWorld.toggleVideoSubtitles()"
          class="px-2.5 py-1 rounded-lg text-[11px] font-bold border ${state.videoShowSubs ? 'bg-cyan-400/25 border-cyan-300 text-cyan-100' : 'bg-white/10 border-white/15 text-slate-400'}">
          CC · VI
        </button>
        <button type="button" onclick="window.LegalWorld.fullscreenVideo()" class="p-1.5 rounded-lg bg-white/10 hover:bg-white/20 text-white" title="Toàn màn hình">
          <i data-lucide="maximize" class="w-4 h-4"></i>
        </button>
      </div>
    </div>

    <!-- Storyboard Scene Beats -->
    <div class="p-4 bg-slate-950/90 border-t border-white/10 space-y-3">
      <div id="storyBeatsStrip" class="grid grid-cols-1 sm:grid-cols-${Math.min(3, vid.scenes.length)} gap-2">
        ${vid.scenes
          .map(
            (item, idx) => `
              <button type="button" data-beat-idx="${idx}" onclick="window.LegalWorld.jumpToVideoScene(${idx})"
                class="p-2.5 rounded-xl text-left border transition ${
                  idx === state.videoSceneIdx
                    ? 'bg-cyan-500/20 border-cyan-300 text-white'
                    : 'bg-white/5 border-white/10 text-slate-300 hover:bg-white/10'
                }">
                <div class="text-[10px] font-bold text-cyan-300">${item.time} · ${esc(item.speaker)}</div>
                <div class="text-[11px] font-semibold mt-0.5 line-clamp-1">${esc(item.title)}</div>
              </button>
            `
          )
          .join('')}
      </div>

      <!-- 5 Chapters Switcher -->
      <div class="grid grid-cols-2 sm:grid-cols-5 gap-2 pt-2 border-t border-white/10">
        ${VIDEOS.map((item) => {
          const active = item.id === vid.id;
          return `
            <button type="button" onclick="window.LegalWorld.openVideoModal('${item.id}', 0)"
              class="p-2 rounded-xl text-left border transition ${
                active
                  ? 'bg-cyan-500/20 border-cyan-300/60 text-white'
                  : 'bg-white/5 border-white/10 text-slate-300 hover:bg-white/10'
              }">
              <div class="h-8 rounded-lg mb-1 flex items-center justify-between px-2 text-[9px] font-bold text-white"
                style="background:linear-gradient(135deg,${item.accentFrom},${item.accentTo})">
                <span>${item.code}</span>
                <span>${item.duration}</span>
              </div>
              <div class="text-[11px] font-semibold truncate">${esc(item.title.split('(')[0].trim())}</div>
            </button>
          `;
        }).join('')}
      </div>
    </div>
  `;
  refreshIcons();
}

function updateVideoSceneOverlay(vid) {
  const sc = vid.scenes[state.videoSceneIdx] || vid.scenes[0];
  const topBadge = document.getElementById('storySceneTopBadge');
  if (topBadge) {
    topBadge.innerHTML = `
      <div class="px-3 py-1.5 rounded-xl bg-slate-950/80 border border-cyan-400/35 backdrop-blur-md text-xs font-bold text-cyan-200">${esc(sc.title)}</div>
    `;
  }
  const subBox = document.getElementById('storySubtitleBox');
  if (subBox) {
    subBox.innerHTML = `<span class="text-cyan-300 font-bold mr-1.5">[${esc(sc.speaker)}]:</span><span id="storySubtitleText">${esc(sc.caption)}</span>`;
  }
  document.querySelectorAll('[data-beat-idx]').forEach((el) => {
    const active = Number(el.dataset.beatIdx) === state.videoSceneIdx;
    el.className = `p-2.5 rounded-xl text-left border transition ${
      active ? 'bg-cyan-500/20 border-cyan-300 text-white' : 'bg-white/5 border-white/10 text-slate-300 hover:bg-white/10'
    }`;
  });
}

function updateVideoPlayButton() {
  const btn = document.getElementById('storyPlayPauseBtn');
  if (!btn) return;
  btn.innerHTML = `<i data-lucide="${state.videoPlaying ? 'pause' : 'play'}" class="w-4 h-4"></i>`;
  refreshIcons();
}

function toggleVideoPlay() {
  state.videoPlaying = !state.videoPlaying;
  if (state.storyPlayer) {
    if (state.videoPlaying) {
      if (state.videoProgress >= 99) state.storyPlayer.seek(0);
      state.storyPlayer.play();
      if (state.videoVoiceEnabled) {
        if (state.storyAudio && state.storyAudio.paused && state.storyAudio.src) {
          state.storyAudio.play().catch(() => {});
        } else {
          const vid = VIDEOS.find((v) => v.id === state.activeVideoId) || VIDEOS[0];
          speakSceneComplete(vid.scenes[state.videoSceneIdx]);
        }
      }
    } else {
      state.storyPlayer.pause();
      if (state.storyAudio) {
        try { state.storyAudio.pause(); } catch {}
      }
      if (window.speechSynthesis) {
        try { window.speechSynthesis.cancel(); } catch {}
      }
    }
  }
  updateVideoPlayButton();
}

function seekVideoPreview(val) {
  const pct = Number(val) || 0;
  state.videoProgress = pct;
  const prevIdx = state.videoSceneIdx;
  state.storyPlayer?.seek(pct);
  const vid = VIDEOS.find((v) => v.id === state.activeVideoId) || VIDEOS[0];
  const count = Math.max(1, (vid.scenes || []).length);
  if (state.videoSceneIdx === prevIdx && state.storyAudio && state.storyAudio.duration) {
    const sliceStart = (state.videoSceneIdx / count) * 100;
    const sliceSize = 100 / count;
    const localFrac = Math.max(0, Math.min(0.99, (pct - sliceStart) / sliceSize));
    state.storyAudio.currentTime = localFrac * state.storyAudio.duration;
  }
}

function jumpToVideoScene(idx) {
  state.videoSceneIdx = idx;
  state.storyPlayer?.jumpToScene(idx);
  const vid = VIDEOS.find((v) => v.id === state.activeVideoId) || VIDEOS[0];
  updateVideoSceneOverlay(vid);
  if (state.videoVoiceEnabled && state.videoPlaying) speakSceneComplete(vid.scenes[idx]);
}

function toggleVideoSubtitles() {
  state.videoShowSubs = !state.videoShowSubs;
  document.getElementById('storySubtitleBox')?.classList.toggle('hidden', !state.videoShowSubs);
  const btn = document.getElementById('storySubsBtn');
  if (btn) {
    btn.className = `px-2.5 py-1 rounded-lg text-[11px] font-bold border ${
      state.videoShowSubs ? 'bg-cyan-400/25 border-cyan-300 text-cyan-100' : 'bg-white/10 border-white/15 text-slate-400'
    }`;
  }
}

function toggleVideoVoice() {
  state.videoVoiceEnabled = !state.videoVoiceEnabled;
  const btn = document.getElementById('storyVoiceBtn');
  if (btn) {
    btn.className = `px-2.5 py-1 rounded-lg text-[11px] font-bold border ${
      state.videoVoiceEnabled ? 'bg-emerald-500/25 border-emerald-400 text-emerald-200' : 'bg-white/10 border-white/15 text-slate-300'
    }`;
    btn.textContent = state.videoVoiceEnabled ? '🔊 Giọng đọc VI' : '🔇 Thuyết minh';
  }
  if (state.videoVoiceEnabled) {
    state.storyPlayer?.setWaitForSpeech(true);
    const vid = VIDEOS.find((v) => v.id === state.activeVideoId) || VIDEOS[0];
    if (state.videoPlaying) speakSceneComplete(vid.scenes[state.videoSceneIdx]);
  } else {
    state.videoSpeechToken += 1;
    stopStoryAudio();
    state.storyPlayer?.setWaitForSpeech(false);
    if (window.speechSynthesis) {
      try { window.speechSynthesis.cancel(); } catch {}
    }
  }
}

function fullscreenVideo() {
  const box = document.getElementById('videoStageBox');
  if (!box) return;
  if (document.fullscreenElement) document.exitFullscreen?.();
  else box.requestFullscreen?.();
}

// ----------------------------------------------------------------------------
// LEGAL AI APPLICATION MODE (Hình 8, 9, 10 — ChatGPT-style Galaxy UI!)
// - Clean Galaxy Blue aesthetic
// - Removed disclaimer line below composer
// - Blank empty input box (NO sample suggestions)
// - Domain & Effective Date filters show full live impact & counts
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

function getActiveDomainStats(domainName) {
  if (!domainName) {
    const totalChunks = state.docsList.reduce((acc, d) => acc + (d.chunk_count || 0), 0);
    return { docs: state.docsList.length, chunks: totalChunks };
  }
  const dom = LEGAL_DOMAINS.find((d) => d.name === domainName);
  if (!dom) return { docs: state.docsList.length, chunks: 0 };
  const matched = getDomainMatchedDocs(dom);
  return {
    docs: matched.length,
    chunks: matched.reduce((acc, d) => acc + (d.chunk_count || 0), 0),
  };
}

function renderAppMode() {
  const host = document.getElementById('appModeContent');
  if (!host) return;

  const isDemo = (state.systemStatus?.app_mode || 'demo') !== 'live';
  const domStats = getActiveDomainStats(state.appDomain);
  const filteredHistory = state.historyList.filter((h) =>
    !state.appHistorySearch
      ? true
      : String(h.question || '').toLowerCase().includes(state.appHistorySearch.toLowerCase())
  );

  host.innerHTML = `
    <div class="h-full flex overflow-hidden">
      <!-- ChatGPT-style Left Mystical Dark Fantasy Sidebar -->
      <aside class="${state.appSidebarOpen ? 'w-72 sm:w-80' : 'w-0 overflow-hidden'} shrink-0 border-r border-[#8B5CF6]/30 bg-[#080B1E]/88 backdrop-blur-xl transition-all duration-200 flex flex-col">
        <div class="p-3.5 space-y-2 border-b border-[#8B5CF6]/20">
          <div class="flex items-center justify-between gap-2">
            <div class="flex items-center gap-2">
              <img src="${isStaticSite() ? './assets/scales-gold.png' : '/static/assets/scales-gold.png'}" alt="Logo" class="w-6 h-6 object-contain" />
              <span class="text-xs font-extrabold tracking-wide text-[#F1F5FF]">LEGAL AI ASSISTANT</span>
            </div>
            <button type="button" onclick="window.LegalWorld.toggleAppSidebar()" class="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-[#8B5CF6]/20" title="Thu gọn thanh bên">
              <i data-lucide="panel-left-close" class="w-4 h-4"></i>
            </button>
          </div>
          <button type="button" onclick="window.LegalWorld.newAppChat()"
            class="mystic-btn w-full py-2 px-3 rounded-xl text-xs font-semibold bg-[#8B5CF6]/20 hover:bg-[#8B5CF6]/30 text-[#F1F5FF] border border-[#35D9F2]/40 flex items-center gap-2">
            <i data-lucide="square-pen" class="w-4 h-4 text-[#35D9F2]"></i>
            <span>Trò chuyện mới</span>
          </button>
          <div class="relative">
            <i data-lucide="search" class="w-3.5 h-3.5 text-[#A78BFA] absolute left-3 top-1/2 -translate-y-1/2"></i>
            <input type="text" value="${esc(state.appHistorySearch)}"
              oninput="window.LegalWorld.setAppHistorySearch(this.value)"
              placeholder="Tìm kiếm lịch sử..."
              class="w-full pl-8 pr-3 py-1.5 rounded-xl text-xs bg-[#140E30]/90 border border-[#8B5CF6]/30 text-[#F1F5FF] placeholder-slate-400 focus:outline-none focus:border-[#35D9F2]" />
          </div>
        </div>

        <!-- Functional Legal Scope & Effective Date Controls (Full Live Utility!) -->
        <div class="p-3.5 space-y-2.5 border-b border-[#8B5CF6]/20 bg-[#21123F]/40">
          <div>
            <label class="block text-[10px] font-bold uppercase tracking-wider text-[#C4B5FD] mb-1">Chọn lĩnh vực pháp luật</label>
            <select id="appDomainSelect" onchange="window.LegalWorld.setAppDomain(this.value)"
              class="w-full px-3 py-2 rounded-xl text-xs bg-[#080B1E]/92 border border-[#8B5CF6]/40 text-[#F1F5FF] focus:outline-none focus:border-[#35D9F2]">
              <option value="">Tất cả lĩnh vực (${state.docsList.length} văn bản)</option>
              ${LEGAL_DOMAINS.map((d) => {
                const cnt = getDomainMatchedDocs(d).length;
                return `<option value="${esc(d.name)}" ${state.appDomain === d.name ? 'selected' : ''}>${esc(d.name)} (${cnt} VB)</option>`;
              }).join('')}
            </select>
            <div class="mt-1 flex items-center justify-between text-[10px] text-slate-300">
              <span>Phạm vi truy xuất: <strong class="text-[#35D9F2]">${domStats.docs} VB</strong></span>
              <span>${Number(domStats.chunks).toLocaleString('vi-VN')} chunks</span>
            </div>
          </div>

          <div>
            <label class="block text-[10px] font-bold uppercase tracking-wider text-[#C4B5FD] mb-1">Thời điểm hiệu lực pháp lý</label>
            <div class="flex gap-1.5">
              <input id="appAsOfDateInput" type="date" value="${esc(state.appAsOfDate)}"
                onchange="window.LegalWorld.setAppAsOfDate(this.value)"
                class="flex-1 px-2.5 py-1.5 rounded-xl text-xs bg-[#080B1E]/92 border border-[#8B5CF6]/40 text-[#F1F5FF] focus:outline-none focus:border-[#35D9F2]" />
              ${
                state.appAsOfDate
                  ? `<button type="button" onclick="window.LegalWorld.setAppAsOfDate('')" class="px-2 rounded-xl text-[10px] bg-[#8B5CF6]/25 hover:bg-[#8B5CF6]/40 text-white" title="Xóa ngày lọc">✕</button>`
                  : ''
              }
            </div>
            <div class="mt-1 text-[10px] ${state.appAsOfDate ? 'text-emerald-300 font-semibold' : 'text-slate-400'}">
              ${
                state.appAsOfDate
                  ? `Đang lọc văn bản còn hiệu lực tại ngày ${esc(state.appAsOfDate)}`
                  : 'Mặc định: chỉ lấy phiên bản văn bản ACTIVE mới nhất'
              }
            </div>
          </div>

          ${
            isDemo
              ? `<label class="flex items-center gap-2 text-[11px] text-[#F4DDA8] bg-[#D6B36A]/14 border border-[#D6B36A]/35 rounded-xl px-2.5 py-1.5 cursor-pointer">
                  <input type="checkbox" ${state.appSimulateSelfCorrection ? 'checked' : ''} onchange="window.LegalWorld.toggleAppSelfCorr(this.checked)" class="accent-[#D6B36A]" />
                  <span>Mô phỏng Self-Correction</span>
                </label>`
              : ''
          }
        </div>

        <!-- Chat History List -->
        <div class="flex-1 min-h-0 flex flex-col p-3.5 overflow-hidden">
          <div class="flex items-center justify-between mb-2">
            <span class="text-[10px] font-bold uppercase tracking-wider text-slate-400">Lịch sử hội thoại (${filteredHistory.length})</span>
            <button type="button" onclick="window.LegalWorld.refreshHistory()" class="text-[10px] text-cyan-300 hover:underline">Làm mới</button>
          </div>
          <div class="flex-1 overflow-y-auto space-y-1 pr-1">
            ${
              filteredHistory.length
                ? filteredHistory
                    .map(
                      (h) => `
                        <div class="group rounded-xl hover:bg-white/10 px-2.5 py-2 transition flex items-start justify-between gap-2">
                          <button type="button" onclick="window.LegalWorld.loadHistoryItem('${esc(h.id)}')" class="text-left min-w-0 flex-1">
                            <div class="text-xs text-slate-100 line-clamp-1 font-medium">${esc(h.question)}</div>
                            <div class="mt-0.5 text-[10px] text-slate-400 flex items-center gap-1.5">
                              <span class="${h.citation_status === 'PASS' ? 'text-emerald-300' : h.citation_status === 'FAIL' ? 'text-rose-300' : 'text-amber-300'} font-semibold">${esc(h.citation_status)}</span>
                              <span>· ${h.citations_count || 0} nguồn</span>
                            </div>
                          </button>
                          <button type="button" onclick="window.LegalWorld.deleteHistoryItem('${esc(h.id)}')"
                            class="opacity-0 group-hover:opacity-100 p-1 rounded text-slate-400 hover:text-rose-300" title="Xóa">
                            <i data-lucide="trash-2" class="w-3.5 h-3.5"></i>
                          </button>
                        </div>
                      `
                    )
                    .join('')
                : `<p class="text-xs text-slate-500 italic px-1">Chưa có lịch sử tra cứu.</p>`
            }
          </div>
        </div>

        <!-- Bottom Portal & Swagger Links -->
        <div class="p-3 border-t border-white/10 grid grid-cols-3 gap-1.5 text-[10px] font-semibold">
          <a href="${portalHref('user')}" class="text-center py-1.5 rounded-lg bg-white/8 hover:bg-white/15 text-slate-200 border border-white/10">User Portal</a>
          <a href="${portalHref('admin')}" class="text-center py-1.5 rounded-lg bg-amber-500/15 hover:bg-amber-500/25 text-amber-200 border border-amber-400/30">Admin</a>
          <a href="${swaggerHref()}" target="_blank" class="text-center py-1.5 rounded-lg bg-indigo-500/20 hover:bg-indigo-500/30 text-indigo-200 border border-indigo-400/35">Swagger</a>
        </div>
      </aside>

      <!-- Main ChatGPT-style Galaxy Conversation Area -->
      <section class="flex-1 flex flex-col min-w-0 relative">
        <!-- Top Subtle Context Bar -->
        <div class="px-4 py-2.5 border-b border-white/10 bg-[#050f29]/60 backdrop-blur-md flex items-center justify-between gap-2">
          <div class="flex items-center gap-2 min-w-0">
            ${
              !state.appSidebarOpen
                ? `<button type="button" onclick="window.LegalWorld.toggleAppSidebar()" class="p-1.5 rounded-lg bg-white/10 hover:bg-white/20 text-white" title="Mở thanh bên">
                    <i data-lucide="panel-left-open" class="w-4 h-4"></i>
                  </button>`
                : ''
            }
            <span class="text-xs sm:text-sm font-bold text-white truncate">LEGAL AI ASSISTANT</span>
            <span class="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-cyan-500/15 text-cyan-200 border border-cyan-400/30">
              ${state.appDomain ? esc(state.appDomain) : 'Tất cả lĩnh vực'}
            </span>
            ${
              state.appAsOfDate
                ? `<span class="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-emerald-500/15 text-emerald-200 border border-emerald-400/30">Hiệu lực: ${esc(state.appAsOfDate)}</span>`
                : ''
            }
          </div>
          <div class="flex items-center gap-1.5 shrink-0">
            <button type="button" onclick="window.LegalWorld.setMode('explore')" class="px-2.5 py-1 rounded-lg text-[11px] font-semibold bg-white/8 hover:bg-white/15 text-cyan-200 border border-white/12">
              Về Thế giới 3D
            </button>
          </div>
        </div>

        <!-- Messages Stream -->
        <div id="appMessagesScroll" class="flex-1 overflow-y-auto px-4 sm:px-8 py-6 space-y-6">
          ${
            state.appMessages.length === 0
              ? `<div class="h-full flex flex-col items-center justify-center text-center max-w-2xl mx-auto py-12 space-y-4">
                  <img src="${isStaticSite() ? './assets/scales-gold.png' : '/static/assets/scales-gold.png'}" alt="LEGAL AI ASSISTANT" class="w-20 h-auto object-contain scales-float" />
                  <h2 class="text-2xl sm:text-3xl font-extrabold text-white tracking-tight">LEGAL AI ASSISTANT</h2>
                  <p class="text-xs sm:text-sm text-cyan-200/90">
                    Sẵn sàng tra cứu trên ${domStats.docs} văn bản pháp luật (${Number(domStats.chunks).toLocaleString('vi-VN')} chunks)${state.appAsOfDate ? ` · Hiệu lực tại ${esc(state.appAsOfDate)}` : ''}.
                  </p>
                </div>`
              : state.appMessages.map((msg) => renderStructuredChatCard(msg)).join('')
          }

          ${
            state.appLoading
              ? `<div class="max-w-3xl mx-auto rounded-2xl bg-cyan-500/10 border border-cyan-400/35 p-4 flex items-center gap-3 text-xs text-cyan-100">
                  <span class="w-4 h-4 rounded-full border-2 border-cyan-300 border-t-transparent animate-spin shrink-0"></span>
                  <span>Đang thực thi 7 bước: RAG Vector Search → LangGraph Multi-Agent → Citation Validator 6 tiêu chí...</span>
                </div>`
              : ''
          }
        </div>

        <!-- ChatGPT-style Rounded Pill Composer (Blank empty input, NO placeholder suggestions, NO footer disclaimer!) -->
        <div class="px-4 sm:px-8 pb-5 pt-2">
          <form onsubmit="event.preventDefault(); window.LegalWorld.sendAppChat();"
            class="max-w-3xl mx-auto rounded-3xl glass-panel border border-cyan-400/35 shadow-[0_12px_40px_rgba(2,6,23,0.65)] p-2 flex items-end gap-2">
            <button type="button" onclick="window.LegalWorld.newAppChat()" title="Bắt đầu cuộc trò chuyện mới"
              class="w-10 h-10 rounded-full bg-white/8 hover:bg-white/15 text-slate-200 flex items-center justify-center shrink-0 transition">
              <i data-lucide="plus" class="w-4 h-4"></i>
            </button>
            <textarea id="appChatInput" rows="1"
              oninput="this.style.height='auto'; this.style.height=Math.min(this.scrollHeight, 140)+'px';"
              onkeydown="if(event.key==='Enter' && !event.shiftKey){event.preventDefault(); window.LegalWorld.sendAppChat();}"
              class="flex-1 bg-transparent py-2.5 px-2 text-sm text-white focus:outline-none resize-none max-h-[140px]"></textarea>
            <button type="button" onclick="window.LegalWorld.toggleAppReasoning()"
              class="hidden sm:inline-flex items-center gap-1.5 px-3 py-2 rounded-full text-xs font-semibold border transition shrink-0 ${
                state.appReasoningEnabled
                  ? 'bg-cyan-500/20 text-cyan-200 border-cyan-400/45'
                  : 'bg-white/5 text-slate-400 border-white/15'
              }">
              <i data-lucide="cpu" class="w-3.5 h-3.5"></i>
              <span>Suy luận</span>
            </button>
            <button type="submit" ${state.appLoading ? 'disabled' : ''}
              class="w-10 h-10 rounded-full bg-gradient-to-r from-cyan-400 to-blue-600 hover:brightness-110 text-slate-950 flex items-center justify-center shrink-0 shadow-lg shadow-cyan-500/30 transition disabled:opacity-50"
              title="Gửi câu hỏi">
              <i data-lucide="arrow-up" class="w-5 h-5"></i>
            </button>
          </form>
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
  const guidance = sec.conclusion || res.conclusion || '';
  const citations = res.citations || [];
  const steps = res.processing_status?.steps || [];

  return `
    <article class="max-w-3xl mx-auto space-y-4">
      <!-- User Bubble -->
      <div class="flex justify-end">
        <div class="max-w-2xl rounded-3xl rounded-tr-md bg-gradient-to-r from-blue-600/45 to-cyan-600/35 border border-cyan-400/40 px-4 py-3 text-sm text-white font-medium shadow-lg">
          ${esc(res.question)}
        </div>
      </div>

      <!-- Structured 5-Part Answer -->
      <div class="rounded-3xl glass-panel border border-cyan-400/25 p-5 space-y-4 shadow-2xl">
        <div class="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-white/10">
          <div class="flex items-center gap-2.5">
            <div class="w-8 h-8 rounded-xl bg-gradient-to-br from-cyan-400 to-blue-600 text-slate-950 flex items-center justify-center font-extrabold text-xs">AI</div>
            <div>
              <div class="text-xs font-bold text-white">LEGAL AI ASSISTANT · Trả lời chuẩn 5 phần</div>
              <div class="text-[10px] text-slate-400">${res.processing_time_ms || 0} ms${res.as_of_date ? ` · Hiệu lực tại ${esc(res.as_of_date)}` : ''}</div>
            </div>
          </div>
          ${citationBadgeHtml(res.citation_status)}
        </div>

        <div class="space-y-1">
          <h4 class="text-xs font-bold uppercase tracking-wider text-cyan-300">1. Tóm tắt vấn đề</h4>
          <p class="text-xs sm:text-sm text-slate-100 leading-relaxed">${esc(issueSummary)}</p>
          ${
            (res.analysis || []).length
              ? `<div class="flex flex-wrap gap-1.5 pt-1">
                  ${res.analysis.map((a) => `<span class="px-2 py-0.5 rounded-lg text-[11px] bg-blue-500/15 text-blue-200 border border-blue-400/25">▸ ${esc(a.issue)}</span>`).join('')}
                </div>`
              : ''
          }
        </div>

        <div class="space-y-1">
          <h4 class="text-xs font-bold uppercase tracking-wider text-cyan-300">2. Phân tích pháp lý</h4>
          <div class="text-xs sm:text-sm text-slate-100 leading-relaxed whitespace-pre-wrap">${esc(legalAnalysis)}</div>
        </div>

        <div class="space-y-2">
          <h4 class="text-xs font-bold uppercase tracking-wider text-amber-300">3. Căn cứ pháp lý (${citations.length} nguồn trích dẫn)</h4>
          ${
            citations.length
              ? `<div class="space-y-2">
                  ${citations
                    .map(
                      (c, idx) => `
                        <div class="rounded-2xl bg-slate-950/80 border border-white/10 p-3 space-y-1.5">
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
                              Kiểm chứng tại Validator 3D
                            </button>
                          </div>
                        </div>
                      `
                    )
                    .join('')}
                </div>`
              : `<div class="rounded-xl bg-amber-500/10 border border-amber-400/25 p-3 text-xs text-amber-100">Chưa truy xuất được văn bản căn cứ đạt chuẩn xác minh trong kho dữ liệu hiện tại.</div>`
          }
        </div>

        ${
          guidance
            ? `<div class="space-y-1">
                <h4 class="text-xs font-bold uppercase tracking-wider text-emerald-300">4. Hướng xử lý tham khảo</h4>
                <p class="text-xs sm:text-sm text-slate-100 leading-relaxed">${esc(guidance)}</p>
              </div>`
            : ''
        }

        <div class="rounded-2xl bg-slate-950/75 border border-white/10 p-3.5 space-y-2">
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
  state.valClaimDraft = claim || '';
  state.valDocDraft = docName || '';
  state.valArticleDraft = article || '';
  state.valEvidenceDraft = evidence || '';
  setMode('explore');
  selectZone('validator', { openDrawer: true });
  setTimeout(() => runLiveCitationValidate(), 150);
}

// ----------------------------------------------------------------------------
// PRESENTATION MODE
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
          <i data-lucide="play" class="w-3 h-3"></i> Video 3D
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
        .map((tp) => `<li class="text-xs sm:text-sm text-slate-200 flex items-start gap-2 leading-relaxed"><span class="text-cyan-400 mt-0.5">◆</span><span>${esc(tp)}</span></li>`)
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

// Keyboard shortcuts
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
  enterWorld3D,
  enterAppDirectly,
  setMode,
  switchRenderer: () => switchRenderer(state.rendererMode === '3d' ? '2d' : '3d'),
  selectZone: (id) => selectZone(id, { openDrawer: id !== 'overview' }),
  selectDomain: (domainId) => {
    state.selectedDomainId = domainId;
    openZoneDrawer('discovery');
    if (state.scene3D && state.rendererMode === '3d') {
      state.scene3D.focusDomain(domainId);
    }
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
    applyGuideTopic(topicKey);
  },
  openGoogleDefinitionLink,
  restoreOriginalDefinition,
  zoomIn: () => state.scene3D?.zoom(0.82),
  zoomOut: () => state.scene3D?.zoom(1.22),
  resetCamera: () => selectZone('overview', { openDrawer: false }),

  // Draft input handlers (preserve typed text across re-renders)
  setDraft: (field, val) => { state[field] = val; },
  clearAgentInput: () => {
    state.agentQueryDraft = '';
    state.agentAnalyzeResult = null;
    openZoneDrawer('agent');
  },

  // Live Zone Actions
  runLiveRagSearch,
  runLiveAgentAnalyze,
  selectValidatorMode,
  clearValidatorInputs,
  runLiveCitationValidate,
  runArenaCustomDemo,
  runArenaLiveDemo,
  openDemoResultInApp,
  viewDocChunks,
  closeSourceDocModal,

  // 3D Story Video Modal
  openVideoModal,
  closeVideoModal,
  toggleVideoPlay,
  seekVideoPreview,
  jumpToVideoScene,
  toggleVideoSubtitles,
  toggleVideoVoice,
  fullscreenVideo,

  // ChatGPT-style Galaxy App Mode
  startLookupWithQuestion,
  sendAppChat,
  toggleAppSidebar: () => {
    state.appSidebarOpen = !state.appSidebarOpen;
    renderAppMode();
  },
  toggleAppReasoning: () => {
    state.appReasoningEnabled = !state.appReasoningEnabled;
    renderAppMode();
  },
  setAppHistorySearch: (v) => {
    state.appHistorySearch = v;
    renderAppMode();
  },
  newAppChat: () => {
    state.appMessages = [];
    state.appConversationId = null;
    renderAppMode();
  },
  setAppDomain: (v) => {
    state.appDomain = v;
    renderAppMode();
    showToast(v ? `Đã lọc phạm vi tra cứu theo lĩnh vực: ${v}` : 'Đã mở lại toàn bộ kho văn bản pháp luật.', 'info');
  },
  setAppAsOfDate: (v) => {
    state.appAsOfDate = v;
    renderAppMode();
    showToast(v ? `Đã áp dụng mốc hiệu lực pháp lý: ${v}` : 'Đã đặt lại về phiên bản hiệu lực mới nhất (ACTIVE).', 'info');
  },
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
