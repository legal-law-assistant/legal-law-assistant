'use client';

import { useEffect, useState } from 'react';
import { legalApi } from '../../services/api';

function formatMetricPct(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return 'N/A';
  return `${(value * 100).toFixed(1)}%`;
}

function formatLatency(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return 'N/A';
  return `${Math.round(value)} ms`;
}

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
    if (running) return;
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
      <div className="bg-white border border-slate-200 rounded-xl p-5 sm:p-6 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="text-lg font-bold text-[#0F2544]">Đánh giá hệ thống (4 phiên bản)</h1>
              {data?.execution_status && (
                <span className="px-2 py-0.5 rounded-full text-[11px] font-semibold bg-slate-100 text-slate-700 border border-slate-200">
                  {data.execution_status === 'not_run'
                    ? 'Chưa chạy'
                    : data.execution_status === 'partial_retrieval'
                      ? 'Đã đánh giá Retrieval (LLM: N/A)'
                      : data.execution_status}
                </span>
              )}
            </div>
            <p className="text-sm text-[#6B7788] mt-1">{data?.note || 'Đang tải cấu hình đánh giá...'}</p>
            {data?.dataset_size > 0 && (
              <p className="text-xs text-slate-500 mt-1">
                Tổng mẫu: <strong>{data.dataset_size}</strong> · Câu có đáp án:{' '}
                <strong>{data.evaluated_answerable_count ?? 0}</strong> · Câu cần từ chối:{' '}
                <strong>{data.refusal_case_count ?? 0}</strong>
              </p>
            )}
          </div>
          <button
            type="button"
            onClick={handleRunEval}
            disabled={running}
            className="px-4 py-2 rounded-lg text-xs font-semibold bg-[#0F2544] text-white hover:bg-[#1E3A5F] disabled:opacity-50 shrink-0"
          >
            {running ? 'Đang chạy đánh giá...' : 'Chạy Evaluation (30 mẫu)'}
          </button>
        </div>
        {error && (
          <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-xs font-medium text-red-800">
            {error}
          </div>
        )}
      </div>

      {data?.variants?.length > 0 && (
        <div className="bg-white border border-slate-200 rounded-xl overflow-x-auto max-w-full">
          <table className="w-full min-w-[640px] text-left text-xs">
            <thead className="bg-[#F5F8FC] text-[#6B7788] uppercase border-b border-slate-200">
              <tr>
                <th className="px-4 py-3">Phiên bản</th>
                <th className="px-4 py-3">Recall@5</th>
                <th className="px-4 py-3">Answer Accuracy</th>
                <th className="px-4 py-3">Citation Accuracy</th>
                <th className="px-4 py-3">Hallucination Rate</th>
                <th className="px-4 py-3">Latency</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {data.variants.map((v: any) => (
                <tr key={v.variant}>
                  <td className="px-4 py-3 font-bold text-[#0F2544]">{v.variant}</td>
                  <td className="px-4 py-3">{formatMetricPct(v.recall_at_k)}</td>
                  <td className="px-4 py-3 text-slate-500">{formatMetricPct(v.answer_accuracy)}</td>
                  <td className="px-4 py-3 text-slate-500">{formatMetricPct(v.citation_accuracy)}</td>
                  <td className="px-4 py-3 text-slate-500">{formatMetricPct(v.hallucination_rate)}</td>
                  <td className="px-4 py-3">{formatLatency(v.latency_ms)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {data?.samples?.length > 0 && (
        <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
          <div className="px-4 py-3 border-b border-slate-200 bg-[#F5F8FC] text-xs font-bold text-[#0F2544]">
            Chi tiết từng mẫu kiểm thử ({data.samples.length} câu)
          </div>
          <div className="overflow-x-auto max-w-full">
            <table className="w-full min-w-[760px] text-left text-xs">
              <thead className="bg-slate-50 text-[#6B7788] uppercase border-b border-slate-200">
                <tr>
                  <th className="px-3 py-2.5">Mã</th>
                  <th className="px-3 py-2.5">Câu hỏi</th>
                  <th className="px-3 py-2.5">Nguồn kỳ vọng</th>
                  <th className="px-3 py-2.5">Nguồn truy xuất (Top-5)</th>
                  <th className="px-3 py-2.5">Trạng thái</th>
                  <th className="px-3 py-2.5">Thời gian</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.samples.map((s: any) => (
                  <tr key={s.question_id} className="align-top">
                    <td className="px-3 py-2.5 font-semibold text-[#0F2544] whitespace-nowrap">
                      {s.question_id}
                    </td>
                    <td className="px-3 py-2.5 text-slate-700 max-w-xs">{s.question}</td>
                    <td className="px-3 py-2.5 text-slate-600">
                      {(s.expected_sources || []).join(', ') || 'N/A'}
                    </td>
                    <td className="px-3 py-2.5 text-slate-600 max-w-xs">
                      {(s.retrieved_sources || []).slice(0, 3).join('; ') || 'Không có'}
                    </td>
                    <td className="px-3 py-2.5 whitespace-nowrap">
                      <span
                        className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                          s.status === 'RETRIEVAL_HIT'
                            ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                            : s.status === 'REFUSAL_CASE'
                              ? 'bg-blue-50 text-blue-700 border border-blue-200'
                              : 'bg-amber-50 text-amber-800 border border-amber-200'
                        }`}
                      >
                        {s.status}
                      </span>
                    </td>
                    <td className="px-3 py-2.5 whitespace-nowrap text-slate-600">
                      {formatLatency(s.latency_ms)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
