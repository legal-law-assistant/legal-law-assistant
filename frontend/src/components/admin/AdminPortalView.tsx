'use client';

import { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  BarChart3,
  Bot,
  CheckCircle2,
  Cpu,
  Database,
  FileSearch,
  History,
  Lock,
  LogOut,
  RefreshCw,
  RotateCcw,
  Search,
  Server,
  Shield,
  ShieldAlert,
  ShieldCheck,
  Users,
  XCircle,
} from 'lucide-react';
import { clearAuthToken, legalApi, setAuthToken } from '../../services/api';
import type {
  AdminQueryDetailResponse,
  AdminQueryListItem,
  CitationReportResponse,
  CitationStatus,
  RagSearchResponse,
  UserProfile,
} from '../../types/legal';

type AdminTab =
  | 'dashboard'
  | 'queries'
  | 'agent'
  | 'rag'
  | 'llm'
  | 'citations'
  | 'self-correction'
  | 'system';

const TABS: Array<{ id: AdminTab; label: string; icon: typeof BarChart3 }> = [
  { id: 'dashboard', label: 'Dashboard', icon: BarChart3 },
  { id: 'queries', label: 'Câu hỏi & Lịch sử', icon: History },
  { id: 'agent', label: 'Theo dõi Agent', icon: Cpu },
  { id: 'rag', label: 'Theo dõi RAG', icon: Database },
  { id: 'llm', label: 'Theo dõi LLM', icon: Bot },
  { id: 'citations', label: 'Citation Validator', icon: ShieldCheck },
  { id: 'self-correction', label: 'Self-Correction', icon: RotateCcw },
  { id: 'system', label: 'Hệ thống & RBAC', icon: Server },
];

function StatusPill({ status }: { status: string }) {
  const s = (status || '').toUpperCase();
  if (s === 'PASS' || s === 'ONLINE' || s === 'COMPLETED') {
    return (
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-bold bg-emerald-50 text-emerald-700 border border-emerald-200">
        <CheckCircle2 className="w-3 h-3" />
        {status}
      </span>
    );
  }
  if (s === 'FAIL' || s === 'ERROR' || s === 'OFFLINE') {
    return (
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-bold bg-rose-50 text-rose-700 border border-rose-200">
        <XCircle className="w-3 h-3" />
        {status}
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-bold bg-amber-50 text-amber-800 border border-amber-200">
      <ShieldAlert className="w-3 h-3" />
      {s === 'UNVERIFIED' ? 'INSUFFICIENT EVIDENCE' : status}
    </span>
  );
}

export function AdminPortalView() {
  const [activeTab, setActiveTab] = useState<AdminTab>('dashboard');
  const [needLogin, setNeedLogin] = useState(false);
  const [identifier, setIdentifier] = useState('');
  const [password, setPassword] = useState('');
  const [authError, setAuthError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const [dashboard, setDashboard] = useState<any>(null);
  const [queries, setQueries] = useState<AdminQueryListItem[]>([]);
  const [querySearch, setQuerySearch] = useState('');
  const [queryStatusFilter, setQueryStatusFilter] = useState('');
  const [selectedDetail, setSelectedDetail] = useState<AdminQueryDetailResponse | null>(null);

  const [agentLogs, setAgentLogs] = useState<any[]>([]);
  const [citations, setCitations] = useState<any[]>([]);
  const [citationReport, setCitationReport] = useState<CitationReportResponse | null>(null);
  const [users, setUsers] = useState<UserProfile[]>([]);
  const [activityLogs, setActivityLogs] = useState<any[]>([]);
  const [systemConfig, setSystemConfig] = useState<any>(null);

  // Live RAG Search tool inside RAG tab
  const [ragQuery, setRagQuery] = useState('');
  const [ragRes, setRagRes] = useState<RagSearchResponse | null>(null);
  const [ragErr, setRagErr] = useState<string | null>(null);

  // Live Citation Validator inside Citations tab
  const [valClaim, setValClaim] = useState('');
  const [valDoc, setValDoc] = useState('');
  const [valArticle, setValArticle] = useState('');
  const [valResult, setValResult] = useState<any>(null);

  const loadAdminData = useCallback(async () => {
    setLoading(true);
    setAuthError(null);
    try {
      const dash = await legalApi.getAdminDashboard();
      setDashboard(dash);
      setNeedLogin(false);

      const qParams = new URLSearchParams();
      if (querySearch.trim()) qParams.set('search', querySearch.trim());
      if (queryStatusFilter) qParams.set('citation_status', queryStatusFilter);
      const qs = qParams.toString() ? `?${qParams.toString()}` : '';

      const [qList, aLogs, citList, citRep, uList, actLogs, sysCfg, teamSummary, integStatus] = await Promise.all([
        legalApi.getAdminQueries(qs).catch(() => []),
        legalApi.getAgentLogs().catch(() => []),
        legalApi.getCitations().catch(() => []),
        legalApi.getCitationReport().catch(() => null),
        legalApi.getAdminUsers().catch(() => []),
        legalApi.getAdminActivityLogs(80).catch(() => []),
        legalApi.getAdminConfig().catch(() => null),
        legalApi.getTeamDataSummary().catch(() => null),
        legalApi.getIntegrationStatus().catch(() => null),
      ]);

      const integ = integStatus as any;
      const supaDocs = Number(teamSummary?.qdrant_corpus?.total_documents || 0);
      const supaChunks = Number(teamSummary?.qdrant_corpus?.total_chunks || 0);
      if (dash && (dash.total_documents || 0) === 0 && supaDocs > 0) {
        setDashboard({
          ...dash,
          total_documents: supaDocs,
          active_documents: supaDocs,
          synced_documents: supaDocs,
          total_chunks: supaChunks,
          qdrant_connected: Boolean(integ?.supabase_connected ?? true),
        });
      }

      const enrichedCfg =
        sysCfg && integ
          ? {
              ...sysCfg,
              llm_provider: integ.llm_provider || sysCfg.llm_provider,
              llm_api_key_configured: Boolean(integ.llm_configured || sysCfg.llm_api_key_configured),
              retrieval_mode: integ.retrieval_mode || sysCfg.retrieval_mode,
              supabase_connected: Boolean(integ.supabase_connected),
            }
          : sysCfg;

      setQueries(qList);
      setAgentLogs(aLogs);
      setCitations(citList);
      setCitationReport(citRep);
      setUsers(uList);
      setActivityLogs(actLogs);
      setSystemConfig(enrichedCfg);

      if (qList.length > 0 && !selectedDetail) {
        const firstDet = await legalApi.getAdminQueryDetail(qList[0].id).catch(() => null);
        if (firstDet) setSelectedDetail(firstDet);
      }
    } catch (err: any) {
      setNeedLogin(true);
      setAuthError(err.message || 'Yêu cầu đăng nhập tài khoản Quản trị viên (Admin).');
    } finally {
      setLoading(false);
    }
  }, [querySearch, queryStatusFilter, selectedDetail]);

  useEffect(() => {
    loadAdminData();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function handleAdminLogin(e: React.FormEvent) {
    e.preventDefault();
    setAuthError(null);
    try {
      const res = await legalApi.login(identifier.trim(), password);
      if (res.user.role !== 'admin') {
        setAuthError('Tài khoản này thuộc vai trò USER, không có quyền truy cập Admin Portal.');
        return;
      }
      setAuthToken(res.access_token);
      setPassword('');
      await loadAdminData();
    } catch (err: any) {
      setAuthError(err.message || 'Đăng nhập thất bại.');
    }
  }

  async function handleInspectQuery(requestId: string, switchTab?: AdminTab) {
    try {
      const det = await legalApi.getAdminQueryDetail(requestId);
      setSelectedDetail(det);
      if (switchTab) setActiveTab(switchTab);
    } catch (err: any) {
      setAuthError(err.message);
    }
  }

  async function handleLogout() {
    try {
      await legalApi.logout();
    } catch {
      // ignore
    }
    clearAuthToken();
    setDashboard(null);
    setNeedLogin(true);
  }

  if (needLogin) {
    return (
      <div className="max-w-md mx-auto my-10 bg-white border border-slate-200 rounded-2xl p-6 shadow-sm space-y-4 text-slate-900">
        <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[#2563EB]">
          <Lock className="w-4 h-4" />
          <span>Admin Portal · RBAC Protected</span>
        </div>
        <h1 className="text-xl font-bold text-[#0F2544]">Đăng nhập Quản trị viên</h1>
        <p className="text-xs text-slate-500">
          Khu vực theo dõi vận hành hệ thống (Agent, RAG, LLM, Citation Validator, Self-Correction). Chỉ tài khoản vai trò <strong>ADMIN</strong> mới được phép truy cập.
        </p>
        {authError && (
          <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-xs text-rose-700">
            {authError}
          </div>
        )}
        <form onSubmit={handleAdminLogin} className="space-y-3">
          <input
            required
            value={identifier}
            onChange={(e) => setIdentifier(e.target.value)}
            placeholder="Email hoặc tên đăng nhập quản trị"
            className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm text-slate-900 focus:outline-none focus:border-[#0F2544]"
          />
          <input
            required
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="Mật khẩu quản trị"
            className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm text-slate-900 focus:outline-none focus:border-[#0F2544]"
          />
          <button
            type="submit"
            className="w-full py-2.5 rounded-xl bg-[#0F2544] hover:bg-[#1E3A5F] text-white text-sm font-semibold transition"
          >
            Đăng nhập Admin Portal
          </button>
        </form>
      </div>
    );
  }

  if (loading && !dashboard) {
    return <div className="p-8 text-sm text-slate-500">Đang tải dữ liệu Admin Portal...</div>;
  }

  const maxDayTotal = Math.max(
    1,
    ...((dashboard?.queries_over_time || []).map((b: any) => b.total || 0))
  );
  const selfCorrectionQueries = queries.filter(
    (q) => q.self_correction_performed || q.self_correction_attempts > 0
  );
  const errorLogs = agentLogs.filter((lg) => lg.error_message || lg.overall_status === 'error');

  return (
    <div className="space-y-5 text-slate-900">
      {/* Header Banner */}
      <div className="rounded-2xl bg-[#0F2544] text-white p-5 flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="text-[11px] font-bold uppercase tracking-wider text-cyan-300 flex items-center gap-1.5">
            <Shield className="w-3.5 h-3.5" />
            <span>Admin Command Center · {dashboard?.app_mode?.toUpperCase() || 'DEMO'}</span>
          </div>
          <h1 className="text-lg sm:text-xl font-bold mt-1">
            Quản trị & Giám sát Hệ thống Trợ lý Pháp luật
          </h1>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => loadAdminData()}
            className="px-3 py-2 rounded-xl text-xs font-semibold bg-white/10 hover:bg-white/20 text-white flex items-center gap-1.5"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            <span>Làm mới</span>
          </button>
          <button
            type="button"
            onClick={handleLogout}
            className="px-3 py-2 rounded-xl text-xs font-semibold bg-rose-500/20 hover:bg-rose-500/30 text-rose-100 border border-rose-400/30 flex items-center gap-1.5"
          >
            <LogOut className="w-3.5 h-3.5" />
            <span>Đăng xuất</span>
          </button>
        </div>
      </div>

      {/* Responsive Tab Bar */}
      <div className="flex items-center gap-1.5 overflow-x-auto pb-1">
        {TABS.map((t) => {
          const Icon = t.icon;
          const active = activeTab === t.id;
          return (
            <button
              key={t.id}
              type="button"
              onClick={() => setActiveTab(t.id)}
              className={`px-3.5 py-2 rounded-xl text-xs font-semibold whitespace-nowrap border flex items-center gap-1.5 transition ${
                active
                  ? 'bg-[#0F2544] text-white border-[#0F2544] shadow-sm'
                  : 'bg-white text-slate-700 border-slate-200 hover:bg-slate-50'
              }`}
            >
              <Icon className="w-3.5 h-3.5" />
              <span>{t.label}</span>
            </button>
          );
        })}
      </div>

      {/* ================================================================= */}
      {/* TAB 1: DASHBOARD TỔNG QUAN                                        */}
      {/* ================================================================= */}
      {activeTab === 'dashboard' && dashboard && (
        <div className="space-y-5">
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 sm:gap-4">
            <div className="bg-white border border-slate-200 rounded-2xl p-4">
              <div className="text-xs text-slate-500">Tổng câu hỏi đã xử lý</div>
              <div className="text-2xl font-extrabold text-[#0F2544] mt-1">{dashboard.total_queries}</div>
              <div className="text-[11px] text-emerald-700 mt-1">
                Thành công: {dashboard.successful_queries_count ?? dashboard.total_queries}
              </div>
            </div>
            <div className="bg-white border border-slate-200 rounded-2xl p-4">
              <div className="text-xs text-slate-500">Citation PASS / FAIL</div>
              <div className="text-2xl font-extrabold text-[#0F2544] mt-1">
                <span className="text-emerald-600">{dashboard.citation_pass_count}</span>
                <span className="text-slate-300 mx-1">/</span>
                <span className="text-rose-600">{dashboard.citation_fail_count}</span>
              </div>
              <div className="text-[11px] text-slate-500 mt-1">
                Chưa đủ bằng chứng: {dashboard.citation_unverified_count}
              </div>
            </div>
            <div className="bg-white border border-slate-200 rounded-2xl p-4">
              <div className="text-xs text-slate-500">Tỷ lệ xác minh thành công</div>
              <div className="text-2xl font-extrabold text-[#2563EB] mt-1">
                {dashboard.citation_pass_rate !== null && dashboard.citation_pass_rate !== undefined
                  ? `${dashboard.citation_pass_rate}%`
                  : 'Chưa đủ mẫu'}
              </div>
              <div className="text-[11px] text-slate-500 mt-1">
                Tổng trích dẫn kiểm tra: {dashboard.total_citations_checked}
              </div>
            </div>
            <div className="bg-white border border-slate-200 rounded-2xl p-4">
              <div className="text-xs text-slate-500">Độ trễ TB & Lỗi xử lý</div>
              <div className="text-2xl font-extrabold text-[#0F2544] mt-1">
                {dashboard.avg_response_time_ms !== null && dashboard.avg_response_time_ms !== undefined
                  ? `${dashboard.avg_response_time_ms} ms`
                  : '—'}
              </div>
              <div className="text-[11px] text-rose-600 mt-1">
                Lỗi API / xử lý: {dashboard.error_count ?? 0}
              </div>
            </div>
          </div>

          {/* Activity Over Time Real Chart + Service Health */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
            <div className="lg:col-span-7 bg-white border border-slate-200 rounded-2xl p-5 space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-bold text-[#0F2544] flex items-center gap-2">
                  <Activity className="w-4 h-4 text-[#2563EB]" />
                  <span>Biểu đồ hoạt động theo ngày (Dữ liệu thật)</span>
                </h2>
                <span className="text-[11px] text-slate-400">14 ngày gần nhất</span>
              </div>

              {(!dashboard.queries_over_time || dashboard.queries_over_time.length === 0) ? (
                <div className="py-10 text-center text-xs text-slate-400">
                  Chưa có lượt truy vấn nào được ghi nhận.
                </div>
              ) : (
                <div className="space-y-2.5">
                  {dashboard.queries_over_time.map((bucket: any) => {
                    const pct = Math.round(((bucket.total || 0) / maxDayTotal) * 100);
                    return (
                      <div key={bucket.date} className="space-y-1">
                        <div className="flex items-center justify-between text-xs">
                          <span className="font-mono text-slate-600">{bucket.date}</span>
                          <span className="text-slate-600">
                            <strong className="text-[#0F2544]">{bucket.total}</strong> lượt (PASS: {bucket.pass} · FAIL: {bucket.fail})
                          </span>
                        </div>
                        <div className="h-2.5 rounded-full bg-slate-100 overflow-hidden">
                          <div
                            className="h-full rounded-full bg-[#2563EB]"
                            style={{ width: `${Math.max(4, pct)}%` }}
                          />
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>

            <div className="lg:col-span-5 bg-white border border-slate-200 rounded-2xl p-5 space-y-3">
              <h2 className="text-sm font-bold text-[#0F2544]">Tình trạng thành phần hệ thống</h2>
              <div className="space-y-2">
                {[
                  dashboard.backend_status,
                  dashboard.database_status,
                  dashboard.qdrant_status,
                  dashboard.llm_status,
                  dashboard.agent_rag_status,
                ]
                  .filter(Boolean)
                  .map((sv: any) => (
                    <div
                      key={sv.name}
                      className="p-3 rounded-xl bg-slate-50 border border-slate-200 flex items-start justify-between gap-2"
                    >
                      <div className="min-w-0">
                        <div className="text-xs font-bold text-[#0F2544]">{sv.name}</div>
                        <div className="text-[11px] text-slate-600 mt-0.5">{sv.detail}</div>
                      </div>
                      <StatusPill status={sv.status} />
                    </div>
                  ))}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* ================================================================= */}
      {/* TAB 2: QUẢN LÝ CÂU HỎI & LỊCH SỬ HỘI THOẠI (ALL USERS)          */}
      {/* ================================================================= */}
      {activeTab === 'queries' && (
        <div className="bg-white border border-slate-200 rounded-2xl p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-sm font-bold text-[#0F2544]">
                Danh sách câu hỏi & lịch sử xử lý ({queries.length})
              </h2>
              <p className="text-xs text-slate-500">
                Chọn bất kỳ phiên xử lý để kiểm tra chi tiết Agent, RAG, LLM và Citation Validator.
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <div className="relative">
                <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  value={querySearch}
                  onChange={(e) => setQuerySearch(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter') loadAdminData();
                  }}
                  placeholder="Tìm câu hỏi..."
                  className="pl-8 pr-3 py-1.5 rounded-xl border border-slate-300 text-xs"
                />
              </div>
              <select
                value={queryStatusFilter}
                onChange={(e) => setQueryStatusFilter(e.target.value)}
                className="px-3 py-1.5 rounded-xl border border-slate-300 text-xs bg-white"
              >
                <option value="">Tất cả trạng thái</option>
                <option value="PASS">PASS</option>
                <option value="FAIL">FAIL</option>
                <option value="UNVERIFIED">INSUFFICIENT EVIDENCE</option>
              </select>
              <button
                type="button"
                onClick={() => loadAdminData()}
                className="px-3 py-1.5 rounded-xl bg-[#0F2544] text-white text-xs font-semibold"
              >
                Lọc
              </button>
            </div>
          </div>

          {/* Desktop Table */}
          <div className="hidden md:block overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-slate-500 uppercase border-b border-slate-200">
                <tr>
                  <th className="px-3 py-2.5">Thời gian</th>
                  <th className="px-3 py-2.5">Người dùng</th>
                  <th className="px-3 py-2.5">Câu hỏi</th>
                  <th className="px-3 py-2.5">Citation Validator</th>
                  <th className="px-3 py-2.5">Thời gian xử lý</th>
                  <th className="px-3 py-2.5 text-right">Thao tác</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {queries.map((q) => (
                  <tr key={q.id} className="hover:bg-slate-50">
                    <td className="px-3 py-2.5 text-slate-500 whitespace-nowrap">
                      {new Date(q.created_at).toLocaleString('vi-VN')}
                    </td>
                    <td className="px-3 py-2.5 font-medium">{q.username}</td>
                    <td className="px-3 py-2.5 max-w-md">
                      <div className="font-semibold text-[#0F2544] line-clamp-1">{q.question}</div>
                      <div className="text-[11px] text-slate-500 line-clamp-1">{q.answer_preview}</div>
                    </td>
                    <td className="px-3 py-2.5">
                      <StatusPill status={q.citation_status} />
                    </td>
                    <td className="px-3 py-2.5 font-mono">{q.processing_time_ms} ms</td>
                    <td className="px-3 py-2.5 text-right">
                      <button
                        type="button"
                        onClick={() => handleInspectQuery(q.id, 'agent')}
                        className="px-2.5 py-1 rounded-lg bg-[#EFF6FF] text-[#1D4ED8] font-semibold hover:bg-blue-100"
                      >
                        Chi tiết xử lý
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Mobile Card Layout */}
          <div className="md:hidden space-y-2.5">
            {queries.map((q) => (
              <div key={q.id} className="p-3.5 rounded-xl border border-slate-200 space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-[11px] text-slate-500">
                    {new Date(q.created_at).toLocaleString('vi-VN')} · {q.username}
                  </span>
                  <StatusPill status={q.citation_status} />
                </div>
                <div className="text-xs font-bold text-[#0F2544]">{q.question}</div>
                <div className="text-[11px] text-slate-600 line-clamp-2">{q.answer_preview}</div>
                <div className="flex items-center justify-between pt-1">
                  <span className="text-[11px] font-mono text-slate-500">{q.processing_time_ms} ms</span>
                  <button
                    type="button"
                    onClick={() => handleInspectQuery(q.id, 'agent')}
                    className="px-3 py-1.5 rounded-lg bg-[#0F2544] text-white text-xs font-semibold"
                  >
                    Xem chi tiết
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* ================================================================= */}
      {/* TAB 3: THEO DÕI AGENT                                             */}
      {/* ================================================================= */}
      {activeTab === 'agent' && (
        <div className="space-y-4">
          {selectedDetail ? (
            <div className="bg-white border border-slate-200 rounded-2xl p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
                <div>
                  <div className="text-[11px] font-bold uppercase text-[#2563EB]">
                    Phiên xử lý Agent: {selectedDetail.request_id}
                  </div>
                  <h2 className="text-base font-bold text-[#0F2544] mt-0.5">
                    {selectedDetail.chat.question}
                  </h2>
                </div>
                <StatusPill status={selectedDetail.agent_overall_status} />
              </div>

              <div className="space-y-2">
                <div className="text-xs font-bold text-[#0F2544]">
                  Các vấn đề pháp lý phân rã & Kế hoạch tìm kiếm ({selectedDetail.chat.analysis.length})
                </div>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
                  {selectedDetail.chat.analysis.map((iss, idx) => (
                    <div key={idx} className="p-3 rounded-xl bg-slate-50 border border-slate-200 text-xs space-y-1">
                      <div className="font-bold text-[#0F2544]">
                        Nhánh {idx + 1}: {iss.issue}
                      </div>
                      {iss.legal_domain && (
                        <div className="text-[11px] text-[#2563EB]">Lĩnh vực: {iss.legal_domain}</div>
                      )}
                      {iss.sub_query && (
                        <div className="text-[11px] text-slate-600">Sub-query: {iss.sub_query}</div>
                      )}
                    </div>
                  ))}
                </div>
              </div>

              <div className="space-y-2">
                <div className="text-xs font-bold text-[#0F2544]">
                  Các bước điều phối nhiều văn bản (Pipeline Steps)
                </div>
                <div className="space-y-1.5">
                  {selectedDetail.chat.processing_status.steps.map((st) => (
                    <div
                      key={st.step_number}
                      className="p-3 rounded-xl bg-slate-50 border border-slate-200 flex flex-wrap items-center justify-between gap-2 text-xs"
                    >
                      <div>
                        <span className="font-bold text-[#0F2544]">
                          {st.step_number}. {st.label}
                        </span>
                        <div className="text-[11px] text-slate-600 mt-0.5">{st.detail}</div>
                      </div>
                      <StatusPill status={st.status} />
                    </div>
                  ))}
                </div>
              </div>
            </div>
          ) : (
            <div className="bg-white border border-slate-200 rounded-2xl p-6 text-xs text-slate-500">
              Chọn một câu hỏi trong tab “Câu hỏi & Lịch sử” để xem chi tiết luồng Agent.
            </div>
          )}

          <div className="bg-white border border-slate-200 rounded-2xl p-5 space-y-3">
            <h3 className="text-sm font-bold text-[#0F2544]">Nhật ký chạy Agent gần đây ({agentLogs.length})</h3>
            <div className="space-y-2">
              {agentLogs.slice(0, 15).map((lg) => (
                <button
                  key={lg.id}
                  type="button"
                  onClick={() => handleInspectQuery(lg.request_id, 'agent')}
                  className="w-full text-left p-3 rounded-xl bg-slate-50 hover:bg-slate-100 border border-slate-200 flex flex-wrap items-center justify-between gap-2 text-xs"
                >
                  <div className="min-w-0 flex-1">
                    <div className="font-semibold text-[#0F2544] truncate">{lg.question}</div>
                    <div className="text-[11px] text-slate-500">
                      {new Date(lg.created_at).toLocaleString('vi-VN')} · {lg.latency_ms} ms · Self-Correction: {lg.self_correction_attempts}
                    </div>
                  </div>
                  <StatusPill status={lg.overall_status} />
                </button>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* ================================================================= */}
      {/* TAB 4: THEO DÕI RAG & NGUỒN DỮ LIỆU                               */}
      {/* ================================================================= */}
      {activeTab === 'rag' && (
        <div className="space-y-4">
          {selectedDetail && (
            <div className="bg-white border border-slate-200 rounded-2xl p-5 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-sm font-bold text-[#0F2544]">
                  Tài liệu pháp luật đã truy xuất cho phiên: {selectedDetail.request_id}
                </h2>
                <StatusPill status={selectedDetail.chat.is_mock ? 'DEMO' : 'COMPLETED'} />
              </div>
              {selectedDetail.chat.citations.length === 0 ? (
                <div className="text-xs text-slate-500">Không có đoạn văn bản nào được truy xuất.</div>
              ) : (
                <div className="space-y-2.5">
                  {selectedDetail.chat.citations.map((c, i) => (
                    <div key={i} className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 space-y-1.5 text-xs">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-bold text-[#0F2544]">
                          {i + 1}. {c.document_title || c.document_name}
                        </span>
                        <div className="flex items-center gap-2">
                          {c.relevance_score !== null && c.relevance_score !== undefined && (
                            <span className="px-2 py-0.5 rounded bg-blue-50 text-[#1D4ED8] font-bold">
                              Similarity: {c.relevance_score.toFixed(3)}
                            </span>
                          )}
                          <StatusPill status={c.validation_status} />
                        </div>
                      </div>
                      <div className="flex flex-wrap gap-1.5 text-[11px] text-slate-600">
                        {c.document_number && <span>Số hiệu: {c.document_number}</span>}
                        {c.article && <span>· {c.article}</span>}
                        {c.clause && <span>· {c.clause}</span>}
                        {c.point && <span>· {c.point}</span>}
                        {c.effective_date && <span>· Hiệu lực: {c.effective_date}</span>}
                      </div>
                      <p className="text-slate-700 leading-relaxed">{c.evidence}</p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* Direct RAG Search Tester */}
          <div className="bg-white border border-slate-200 rounded-2xl p-5 space-y-3">
            <div className="text-sm font-bold text-[#0F2544] flex items-center gap-2">
              <FileSearch className="w-4 h-4 text-[#2563EB]" />
              <span>Kiểm tra truy xuất RAG / Qdrant trực tiếp</span>
            </div>
            <div className="flex flex-col sm:flex-row gap-2">
              <input
                value={ragQuery}
                onChange={(e) => setRagQuery(e.target.value)}
                placeholder="Nhập truy vấn kiểm tra Qdrant Vector Search..."
                className="flex-1 px-3.5 py-2 rounded-xl border border-slate-300 text-xs"
              />
              <button
                type="button"
                onClick={async () => {
                  if (!ragQuery.trim()) return;
                  setRagErr(null);
                  try {
                    const res = await legalApi.ragSearch(ragQuery.trim(), 5, 0.15);
                    setRagRes(res);
                  } catch (e: any) {
                    setRagErr(e.message);
                  }
                }}
                className="px-4 py-2 rounded-xl bg-[#0F2544] text-white text-xs font-semibold"
              >
                Truy xuất Qdrant
              </button>
            </div>
            {ragErr && <div className="text-xs text-rose-600">{ragErr}</div>}
            {ragRes && (
              <div className="space-y-2 pt-2">
                <div className="text-xs text-slate-600">
                  Trạng thái Qdrant: <strong>{ragRes.qdrant_available ? 'Sẵn sàng' : 'Chưa sẵn sàng'}</strong> · {ragRes.detail}
                </div>
                {ragRes.hits.map((h, i) => (
                  <div key={i} className="p-3 rounded-xl bg-slate-50 border border-slate-200 text-xs space-y-1">
                    <div className="flex justify-between font-bold text-[#0F2544]">
                      <span>{h.document_name}</span>
                      <span>Score: {h.relevance_score.toFixed(3)}</span>
                    </div>
                    <div className="text-[11px] text-slate-500">
                      {[h.article, h.clause, h.point, h.document_number].filter(Boolean).join(' · ')}
                    </div>
                    <p className="text-slate-700">{h.content}</p>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* ================================================================= */}
      {/* TAB 5: THEO DÕI LLM (ZERO SECRETS EXPOSED)                        */}
      {/* ================================================================= */}
      {activeTab === 'llm' && (
        <div className="bg-white border border-slate-200 rounded-2xl p-5 space-y-4">
          <h2 className="text-sm font-bold text-[#0F2544]">
            Giám sát quá trình tạo câu trả lời của LLM (Không lộ API Key / Token)
          </h2>
          {selectedDetail ? (
            <div className="space-y-3">
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
                <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200">
                  <div className="text-slate-500">Trạng thái tạo câu trả lời</div>
                  <div className="mt-1">
                    <StatusPill status={selectedDetail.llm_status} />
                  </div>
                </div>
                <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200">
                  <div className="text-slate-500">Mô hình sử dụng</div>
                  <div className="font-bold text-[#0F2544] mt-1">{selectedDetail.llm_model}</div>
                </div>
                <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200">
                  <div className="text-slate-500">Thời gian xử lý</div>
                  <div className="font-bold font-mono text-[#0F2544] mt-1">
                    {selectedDetail.chat.processing_time_ms} ms
                  </div>
                </div>
              </div>
              {selectedDetail.error_message && (
                <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-xs text-rose-700">
                  <strong>Lỗi phát sinh:</strong> {selectedDetail.error_message}
                </div>
              )}
              <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-1.5">
                <div className="text-xs font-bold text-[#0F2544]">Kết quả đầu ra đã ghi nhận</div>
                <p className="text-xs text-slate-700 whitespace-pre-line leading-relaxed">
                  {selectedDetail.chat.answer}
                </p>
              </div>
            </div>
          ) : (
            <div className="text-xs text-slate-500">Chọn một phiên xử lý trong tab “Câu hỏi & Lịch sử”.</div>
          )}
        </div>
      )}

      {/* ================================================================= */}
      {/* TAB 6: QUẢN LÝ CITATION VALIDATOR                                 */}
      {/* ================================================================= */}
      {activeTab === 'citations' && (
        <div className="space-y-4">
          {citationReport && (
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              <div className="bg-white border border-slate-200 rounded-2xl p-4">
                <div className="text-xs text-slate-500">Tổng lượt kiểm tra</div>
                <div className="text-xl font-extrabold text-[#0F2544] mt-1">{citationReport.total_checked}</div>
              </div>
              <div className="bg-white border border-slate-200 rounded-2xl p-4">
                <div className="text-xs text-slate-500">PASS</div>
                <div className="text-xl font-extrabold text-emerald-600 mt-1">{citationReport.valid_count}</div>
              </div>
              <div className="bg-white border border-slate-200 rounded-2xl p-4">
                <div className="text-xs text-slate-500">FAIL</div>
                <div className="text-xl font-extrabold text-rose-600 mt-1">{citationReport.invalid_count}</div>
              </div>
              <div className="bg-white border border-slate-200 rounded-2xl p-4">
                <div className="text-xs text-slate-500">INSUFFICIENT EVIDENCE</div>
                <div className="text-xl font-extrabold text-amber-600 mt-1">{citationReport.insufficient_count}</div>
              </div>
            </div>
          )}

          {selectedDetail && selectedDetail.chat.validation_details && (
            <div className="bg-white border border-slate-200 rounded-2xl p-5 space-y-3">
              <h2 className="text-sm font-bold text-[#0F2544]">
                Chi tiết kiểm chứng từng trích dẫn — Phiên {selectedDetail.request_id}
              </h2>
              {selectedDetail.chat.validation_details.map((vd) => (
                <div key={vd.citation_index} className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 text-xs space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-bold text-[#0F2544]">
                      #{vd.citation_index}. {vd.document_title} ({vd.location})
                    </span>
                    <StatusPill status={vd.validation_status} />
                  </div>
                  <div className="text-slate-600">{vd.reason}</div>
                </div>
              ))}
            </div>
          )}

          {/* Interactive 6-criteria validator */}
          <div className="bg-white border border-slate-200 rounded-2xl p-5 space-y-3">
            <h3 className="text-sm font-bold text-[#0F2544]">Kiểm thử trực tiếp Citation Validator (6 tiêu chí)</h3>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
              <input
                value={valClaim}
                onChange={(e) => setValClaim(e.target.value)}
                placeholder="Nhận định (Claim) cần kiểm tra *"
                className="sm:col-span-3 px-3 py-2 rounded-xl border border-slate-300 text-xs"
              />
              <input
                value={valDoc}
                onChange={(e) => setValDoc(e.target.value)}
                placeholder="Tên văn bản (tùy chọn)"
                className="px-3 py-2 rounded-xl border border-slate-300 text-xs"
              />
              <input
                value={valArticle}
                onChange={(e) => setValArticle(e.target.value)}
                placeholder="Điều (vd: Điều 35)"
                className="px-3 py-2 rounded-xl border border-slate-300 text-xs"
              />
              <button
                type="button"
                onClick={async () => {
                  if (!valClaim.trim()) return;
                  const res = await legalApi.validateCitation({
                    claim: valClaim.trim(),
                    document_name: valDoc.trim() || null,
                    article: valArticle.trim() || null,
                  });
                  setValResult(res);
                }}
                className="px-4 py-2 rounded-xl bg-[#0F2544] text-white text-xs font-semibold"
              >
                Kiểm chứng
              </button>
            </div>
            {valResult && (
              <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 text-xs space-y-1.5">
                <div className="flex items-center justify-between">
                  <StatusPill status={valResult.validation_status} />
                  <span>Support: {valResult.support_status}</span>
                </div>
                <div className="text-slate-700">{valResult.reason}</div>
              </div>
            )}
          </div>

          <div className="bg-white border border-slate-200 rounded-2xl p-5 space-y-2.5">
            <h3 className="text-sm font-bold text-[#0F2544]">Lịch sử kiểm tra trích dẫn ({citations.length})</h3>
            <div className="space-y-2 max-h-96 overflow-y-auto">
              {citations.slice(0, 30).map((c) => (
                <div key={c.id} className="p-3 rounded-xl bg-slate-50 border border-slate-200 text-xs space-y-1">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-bold text-[#0F2544]">{c.document_name}</span>
                    <StatusPill status={c.validation_status} />
                  </div>
                  <div className="text-slate-700">Claim: {c.claim}</div>
                  <div className="text-slate-500">Lý do: {c.validation_reason}</div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* ================================================================= */}
      {/* TAB 7: THEO DÕI SELF-CORRECTION                                   */}
      {/* ================================================================= */}
      {activeTab === 'self-correction' && (
        <div className="bg-white border border-slate-200 rounded-2xl p-5 space-y-4">
          <h2 className="text-sm font-bold text-[#0F2544]">
            Theo dõi cơ chế Self-Correction ({selfCorrectionQueries.length} phiên kích hoạt)
          </h2>
          {selfCorrectionQueries.length === 0 ? (
            <div className="p-6 rounded-xl bg-slate-50 text-xs text-slate-500 text-center">
              Chưa có phiên nào kích hoạt Self-Correction. Khi Citation Validator trả về FAIL, Agent sẽ tự động truy xuất lại, sinh lại câu trả lời và ghi nhận tại đây.
            </div>
          ) : (
            <div className="space-y-3">
              {selfCorrectionQueries.map((q) => (
                <div key={q.id} className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-2 text-xs">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-bold text-[#0F2544]">{q.question}</span>
                    <div className="flex items-center gap-2">
                      <span className="px-2 py-0.5 rounded bg-amber-100 text-amber-800 font-semibold">
                        {q.self_correction_attempts} lần thử lại
                      </span>
                      <StatusPill status={q.citation_status} />
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => handleInspectQuery(q.id)}
                    className="text-xs font-semibold text-[#2563EB] hover:underline"
                  >
                    Tải chi tiết các bước thử lại & kết quả cuối
                  </button>
                </div>
              ))}
            </div>
          )}

          {selectedDetail && selectedDetail.chat.self_correction.performed && (
            <div className="p-4 rounded-xl bg-[#EFF6FF] border border-blue-200 space-y-2 text-xs">
              <div className="font-bold text-[#0F2544]">
                Chi tiết vòng lặp Self-Correction ({selectedDetail.request_id})
              </div>
              {selectedDetail.chat.self_correction.steps.map((st) => (
                <div key={st.attempt} className="p-3 rounded-xl bg-white border border-blue-100 space-y-1">
                  <div className="font-bold text-[#0F2544]">
                    Lần thử #{st.attempt}: {st.initial_status} → {st.resulting_status}
                  </div>
                  <div className="text-slate-700">Hành động: {st.action}</div>
                  <div className="text-slate-500">{st.detail}</div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* ================================================================= */}
      {/* TAB 8: QUẢN LÝ HỆ THỐNG & RBAC                                    */}
      {/* ================================================================= */}
      {activeTab === 'system' && (
        <div className="space-y-4">
          {systemConfig && (
            <div className="bg-white border border-slate-200 rounded-2xl p-5 space-y-3">
              <h2 className="text-sm font-bold text-[#0F2544]">
                Cấu hình hệ thống hiện hành (Đã ẩn hoàn toàn API Key & thông tin nhạy cảm)
              </h2>
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2.5 text-xs">
                {[
                  ['APP_MODE', systemConfig.app_mode],
                  ['LLM Provider', systemConfig.llm_provider],
                  ['LLM Model', systemConfig.llm_model],
                  ['LLM API Key', systemConfig.llm_api_key_masked],
                  ['Embedding Model', systemConfig.embedding_model],
                  ['Qdrant Mode / Collection', `${systemConfig.qdrant_mode} / ${systemConfig.qdrant_collection}`],
                  ['Database Backend', systemConfig.database_backend],
                  ['Max Self-Correction', String(systemConfig.max_self_correction_attempts)],
                ].map(([k, v]) => (
                  <div key={k} className="p-3 rounded-xl bg-slate-50 border border-slate-200">
                    <div className="text-[11px] text-slate-500">{k}</div>
                    <div className="font-semibold text-[#0F2544] mt-0.5 truncate">{v}</div>
                  </div>
                ))}
              </div>
            </div>
          )}

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div className="bg-white border border-slate-200 rounded-2xl p-5 space-y-3">
              <h3 className="text-sm font-bold text-[#0F2544] flex items-center gap-2">
                <Users className="w-4 h-4 text-[#2563EB]" />
                <span>Người dùng & Phân quyền RBAC ({users.length})</span>
              </h3>
              <div className="space-y-2 max-h-72 overflow-y-auto">
                {users.map((u) => (
                  <div key={u.id} className="p-3 rounded-xl bg-slate-50 border border-slate-200 flex items-center justify-between gap-2 text-xs">
                    <div>
                      <div className="font-bold text-[#0F2544]">{u.full_name} ({u.username})</div>
                      <div className="text-[11px] text-slate-500">{u.email}</div>
                    </div>
                    <span className="px-2 py-0.5 rounded-full font-bold bg-slate-200 text-slate-700 uppercase text-[10px]">
                      {u.role}
                    </span>
                  </div>
                ))}
              </div>
            </div>

            <div className="bg-white border border-slate-200 rounded-2xl p-5 space-y-3">
              <h3 className="text-sm font-bold text-[#0F2544] flex items-center gap-2">
                <AlertTriangle className="w-4 h-4 text-rose-600" />
                <span>Lịch sử lỗi xử lý & Nhật ký hoạt động ({errorLogs.length} lỗi)</span>
              </h3>
              <div className="space-y-2 max-h-72 overflow-y-auto">
                {errorLogs.length === 0 ? (
                  <div className="text-xs text-slate-500">Không có lỗi xử lý nào được ghi nhận.</div>
                ) : (
                  errorLogs.map((er) => (
                    <div key={er.id} className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-xs">
                      <div className="font-bold text-rose-800">{er.question}</div>
                      <div className="text-rose-700 mt-0.5">{er.error_message}</div>
                    </div>
                  ))
                )}
                {activityLogs.slice(0, 10).map((act) => (
                  <div key={act.id} className="p-2.5 rounded-xl bg-slate-50 border border-slate-200 text-xs">
                    <div className="flex justify-between font-semibold text-[#0F2544]">
                      <span>{act.username} · {act.action}</span>
                      <span className="text-[10px] text-slate-400">
                        {new Date(act.created_at).toLocaleString('vi-VN')}
                      </span>
                    </div>
                    <div className="text-[11px] text-slate-600 mt-0.5">{act.detail}</div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
