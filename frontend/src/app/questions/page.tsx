'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { legalApi } from '../../services/api';
import type { QuestionItem, QuestionsResponse } from '../../types/legal';

export default function QuestionsPage() {
  const [data, setData] = useState<QuestionsResponse | null>(null);
  const [search, setSearch] = useState('');
  const [domain, setDomain] = useState('');
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    legalApi
      .getAllQuestions()
      .then(setData)
      .catch((err: Error) => setError(err.message));
  }, []);

  const filtered: QuestionItem[] = (data?.items || []).filter((q) => {
    if (domain && q.domain !== domain) return false;
    if (search.trim()) {
      const s = search.trim().toLowerCase();
      return (
        q.question.toLowerCase().includes(s) ||
        q.category_name.toLowerCase().includes(s) ||
        q.domain.toLowerCase().includes(s)
      );
    }
    return true;
  });

  return (
    <div className="space-y-5">
      <div className="bg-white border border-slate-200 rounded-xl p-5 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-lg font-bold text-[#0F2544]">
              Bộ câu hỏi pháp luật ({data?.total_questions ?? 0} câu · {data?.total_categories ?? 0} nhóm chủ đề)
            </h1>
            <p className="text-xs text-[#6B7788] mt-0.5">
              {data?.note || 'Tách biệt hoàn toàn khỏi kho vector Qdrant để phục vụ đánh giá và gợi ý tra cứu.'}
            </p>
          </div>
          <Link
            href="/chat"
            className="px-3.5 py-2 rounded-lg text-xs font-semibold bg-[#0F2544] text-white hover:bg-[#1E3A5F]"
          >
            Mở AI Chat Workspace
          </Link>
        </div>

        {error && (
          <div className="p-3 rounded-lg bg-amber-50 border border-amber-200 text-xs text-amber-800">
            Không kết nối được FastAPI Backend: {error}
          </div>
        )}

        <div className="flex flex-col sm:flex-row gap-3">
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Tìm câu hỏi hoặc nhóm chủ đề..."
            className="flex-1 px-3 py-2 rounded-lg border border-slate-300 text-sm"
          />
          <select
            value={domain}
            onChange={(e) => setDomain(e.target.value)}
            className="px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white"
          >
            <option value="">Tất cả lĩnh vực ({data?.domains?.length ?? 0})</option>
            {(data?.domains || []).map((d) => (
              <option key={d} value={d}>
                {d}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="bg-white border border-slate-200 rounded-xl divide-y divide-slate-100">
        {filtered.length === 0 ? (
          <div className="p-8 text-center text-sm text-slate-500">
            {data ? 'Không tìm thấy câu hỏi phù hợp.' : 'Đang tải bộ câu hỏi từ FastAPI Backend...'}
          </div>
        ) : (
          filtered.slice(0, 100).map((q, idx) => (
            <div key={q.id} className="p-4 flex flex-wrap items-center justify-between gap-3 hover:bg-slate-50">
              <div className="min-w-0 flex-1 space-y-1">
                <div className="flex flex-wrap items-center gap-2 text-[11px]">
                  <span className="font-bold text-[#2563EB]">#{idx + 1}</span>
                  <span className="px-2 py-0.5 rounded bg-blue-50 text-[#0F2544] font-semibold">{q.domain}</span>
                  <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-700">{q.category_name}</span>
                  <span className="px-2 py-0.5 rounded bg-amber-50 text-amber-800">{q.difficulty}</span>
                </div>
                <p className="text-sm font-medium text-[#0F172A]">{q.question}</p>
              </div>
              <Link
                href="/chat"
                className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-[#EFF6FF] text-[#1D4ED8] border border-blue-200 hover:bg-blue-100 shrink-0"
              >
                Tra cứu câu này
              </Link>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
