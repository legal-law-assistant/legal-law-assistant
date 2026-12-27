'use client';

import { useEffect, useState } from 'react';
import { legalApi } from '../../services/api';
import type { SystemStatusResponse } from '../../types/legal';

export default function SettingsPage() {
  const [status, setStatus] = useState<SystemStatusResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    legalApi
      .getStatus()
      .then(setStatus)
      .catch((err: Error) => setError(err.message));
  }, []);

  const services = status
    ? [status.database, status.qdrant, status.llm, status.rag, status.agent, status.citation_validator]
    : [];

  return (
    <div className="bg-white border border-slate-200 rounded-xl p-6 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-bold text-[#0F2544]">Cài đặt & Trạng thái Hệ thống</h1>
          <p className="text-sm text-[#6B7788]">
            Chế độ hiện tại: <strong>{status?.app_mode?.toUpperCase() || '...'}</strong>
            {status?.software_version ? ` · v${status.software_version}` : ''}
          </p>
        </div>
      </div>

      {error && (
        <div className="p-3 rounded-lg bg-amber-50 border border-amber-200 text-xs text-amber-800">
          Không kết nối được FastAPI Backend: {error}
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
