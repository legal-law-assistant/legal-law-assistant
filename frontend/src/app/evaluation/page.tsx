'use client';

import { useEffect, useState } from 'react';
import { legalApi } from '../../services/api';

export default function EvaluationPage() {
  const [data, setData] = useState<any>(null);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    legalApi
      .getEvaluationResults()
      .then(setData)
      .catch((err: Error) => setError(err.message));
  }, []);

  async function handleRunEval() {
    setRunning(true);
    setError(null);
    try {
      const res = await legalApi.runEvaluation(30);
      setData(res);
    } catch (err: any) {
      setError(err.message || 'Không chạy được đánh giá.');
    } finally {
      setRunning(false);
    }
  }

  return (
    <div className="space-y-5">
      <div className="bg-white border border-slate-200 rounded-xl p-6 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-lg font-bold text-[#0F2544]">Đánh giá hệ thống (4 phiên bản)</h1>
            <p className="text-sm text-[#6B7788]">{data?.note || 'Đang tải cấu hình đánh giá...'}</p>
          </div>
          <button
            type="button"
            onClick={handleRunEval}
            disabled={running}
            className="px-4 py-2 rounded-lg text-xs font-semibold bg-[#0F2544] text-white hover:bg-[#1E3A5F] disabled:opacity-50"
          >
            {running ? 'Đang chạy đánh giá...' : 'Chạy Evaluation (30 mẫu)'}
          </button>
        </div>
        {error && (
          <div className="p-3 rounded-lg bg-amber-50 border border-amber-200 text-xs text-amber-800">{error}</div>
        )}
      </div>

      {data?.variants?.length > 0 && (
        <div className="bg-white border border-slate-200 rounded-xl overflow-x-auto max-w-full">
          <table className="w-full min-w-[640px] text-left text-xs">
            <thead className="bg-[#F5F8FC] text-[#6B7788] uppercase border-b border-slate-200">
              <tr>
                <th className="px-4 py-3">Phiên bản</th>
                <th className="px-4 py-3">Recall@k</th>
                <th className="px-4 py-3">Answer Accuracy</th>
                <th className="px-4 py-3">Citation Accuracy</th>
                <th className="px-4 py-3">Hallucination Rate</th>
                <th className="px-4 py-3">Latency (ms)</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {data.variants.map((v: any) => (
                <tr key={v.variant}>
                  <td className="px-4 py-3 font-bold text-[#0F2544]">{v.variant}</td>
                  <td className="px-4 py-3">{v.recall_at_k ?? '—'}</td>
                  <td className="px-4 py-3">{v.answer_accuracy ?? '—'}</td>
                  <td className="px-4 py-3">{v.citation_accuracy ?? '—'}</td>
                  <td className="px-4 py-3">{v.hallucination_rate ?? '—'}</td>
                  <td className="px-4 py-3">{v.latency_ms ?? '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
