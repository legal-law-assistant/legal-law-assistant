'use client';

import { useEffect, useState } from 'react';
import { legalApi } from '../../services/api';
import type { CitationReportResponse } from '../../types/legal';

export default function CitationsPage() {
  const [items, setItems] = useState<any[]>([]);
  const [report, setReport] = useState<CitationReportResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([legalApi.getCitations(), legalApi.getCitationReport()])
      .then(([list, rep]) => {
        setItems(list || []);
        setReport(rep);
      })
      .catch((err: Error) => setError(err.message));
  }, []);

  return (
    <div className="space-y-5">
      <div className="bg-white border border-slate-200 rounded-xl p-5 space-y-3">
        <h1 className="text-lg font-bold text-[#0F2544]">Citation Validator ({items.length} bản ghi)</h1>
        <p className="text-sm text-[#6B7788]">
          Hiển thị claim, nguồn pháp luật, bằng chứng và lý do PASS / FAIL / INSUFFICIENT EVIDENCE theo 6 tiêu chí.
        </p>
        {error && (
          <div className="p-3 rounded-lg bg-amber-50 border border-amber-200 text-xs text-amber-800">{error}</div>
        )}
        {report && (
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-1">
            <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
              <div className="text-xs text-slate-500">Tổng đã kiểm tra</div>
              <div className="text-xl font-bold text-[#0F2544]">{report.total_checked}</div>
            </div>
            <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200">
              <div className="text-xs text-emerald-700">PASS</div>
              <div className="text-xl font-bold text-emerald-700">{report.valid_count}</div>
            </div>
            <div className="p-3 rounded-lg bg-rose-50 border border-rose-200">
              <div className="text-xs text-rose-700">FAIL</div>
              <div className="text-xl font-bold text-rose-700">{report.invalid_count}</div>
            </div>
            <div className="p-3 rounded-lg bg-amber-50 border border-amber-200">
              <div className="text-xs text-amber-700">INSUFFICIENT / UNVERIFIED</div>
              <div className="text-xl font-bold text-amber-700">
                {report.insufficient_count + (report.needs_review_count || 0)}
              </div>
            </div>
          </div>
        )}
      </div>

      <div className="bg-white border border-slate-200 rounded-xl divide-y divide-slate-100">
        {items.length === 0 ? (
          <div className="p-8 text-center text-sm text-slate-500">Chưa có bản ghi kiểm chứng trích dẫn.</div>
        ) : (
          items.map((c) => (
            <div key={c.id} className="p-4 space-y-1.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-sm font-bold text-[#0F2544]">
                  {c.document_name} {c.article ? `· ${c.article}` : ''}
                </span>
                <span
                  className={`px-2.5 py-0.5 rounded-full text-[11px] font-bold ${
                    c.validation_status === 'PASS'
                      ? 'bg-emerald-100 text-emerald-700'
                      : c.validation_status === 'FAIL'
                      ? 'bg-rose-100 text-rose-700'
                      : 'bg-amber-100 text-amber-800'
                  }`}
                >
                  {c.validation_status}
                </span>
              </div>
              <div className="text-xs text-slate-600">
                <strong>Claim:</strong> {c.claim}
              </div>
              <div className="text-xs text-slate-700">
                <strong>Lý do:</strong> {c.validation_reason}
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
