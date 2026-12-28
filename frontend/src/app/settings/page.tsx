'use client';

import { useEffect, useState } from 'react';
import { legalApi } from '../../services/api';
import type { SystemStatusResponse } from '../../types/legal';

export default function SettingsPage() {
  const [status, setStatus] = useState<SystemStatusResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadStatus = () => {
    setLoading(true);
    setError(null);
    legalApi
      .getStatus()
      .then((res) => {
        setStatus(res);
        setError(null);
      })
      .catch((err: Error) => setError(err.message))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadStatus();
  }, []);

  const services = status
    ? [status.database, status.qdrant, status.llm, status.rag, status.agent, status.citation_validator]
    : [];

  return (
    <div className="bg-white border border-slate-200 rounded-xl p-6 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-bold text-[#0F2544]">Cài đặt & Trạng thái Hệ thống</h1>
          <p className="text-sm text-slate-600">
            Chế độ hiện tại:{' '}
            <strong>{status?.app_mode?.toUpperCase() || (loading ? 'Đang kết nối...' : 'Chưa xác định')}</strong>
            {status?.software_version ? ` · v${status.software_version}` : ''}
          </p>
        </div>
        <button
          type="button"
          onClick={loadStatus}
          disabled={loading}
          className="px-3 py-1.5 rounded-lg text-xs font-semibold border border-slate-300 bg-slate-50 text-[#0F2544] hover:bg-slate-100 disabled:opacity-60"
        >
          {loading ? 'Đang tải...' : 'Làm mới trạng thái'}
        </button>
      </div>

      {error && (
        <div className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-xs font-medium text-rose-800 flex flex-wrap items-center justify-between gap-2">
          <span>Không kết nối được FastAPI Backend: {error}</span>
          <button
            type="button"
            onClick={loadStatus}
            className="px-2.5 py-1 rounded bg-rose-700 text-white text-[11px] font-semibold hover:bg-rose-800"
          >
            Thử lại
          </button>
        </div>
      )}

      {services.length > 0 && (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
          {services.map((svc) => (
            <div key={svc.name} className="p-3.5 rounded-xl border border-slate-200 bg-[#F8FAFC] space-y-1">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold text-[#0F2544]">{svc.name}</span>
                <span
                  className={`px-2 py-0.5 rounded-full text-[10px] font-bold uppercase ${
                    svc.status === 'online'
                      ? 'bg-emerald-100 text-emerald-700'
                      : svc.status === 'configured'
                      ? 'bg-sky-100 text-sky-700'
                      : svc.status === 'demo' || svc.status === 'degraded'
                      ? 'bg-amber-100 text-amber-700'
                      : 'bg-rose-100 text-rose-700'
                  }`}
                >
                  {svc.status}
                </span>
              </div>
              <p className="text-xs text-slate-600">{svc.detail}</p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
