'use client';

import { useEffect, useState } from 'react';
import { BookOpen, FileText, X } from 'lucide-react';
import { legalApi } from '../../services/api';
import type { LegalChunkItem } from '../../types/legal';

interface SourceDocumentModalProps {
  documentId: string | null;
  documentTitle?: string;
  articleFilter?: string | null;
  onClose: () => void;
}

export function SourceDocumentModal({
  documentId,
  documentTitle,
  articleFilter,
  onClose,
}: SourceDocumentModalProps) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [docNumber, setDocNumber] = useState<string | null>(null);
  const [totalChunks, setTotalChunks] = useState(0);
  const [chunks, setChunks] = useState<LegalChunkItem[]>([]);

  useEffect(() => {
    if (!documentId) return;
    let cancelled = false;
    setLoading(true);
    setError(null);
    const qs = articleFilter ? `?article=${encodeURIComponent(articleFilter)}` : '';
    legalApi
      .getLegalDocumentChunks(documentId, qs)
      .then((res) => {
        if (cancelled) return;
        setDocNumber(res.document_number || null);
        setTotalChunks(res.total_chunks || 0);
        setChunks((res.items || []).slice(0, 40));
      })
      .catch((err: any) => {
        if (cancelled) return;
        setError(err.message || 'Không tải được các đoạn văn bản từ Backend.');
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [documentId, articleFilter]);

  if (!documentId) return null;

  return (
    <div
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
      className="fixed inset-0 z-50 bg-[#040B1A]/85 backdrop-blur-md flex items-center justify-center p-4"
    >
      <div className="w-full max-w-3xl max-h-[85vh] glass-panel rounded-2xl border border-[#22D3EE]/40 flex flex-col overflow-hidden">
        <div className="px-5 py-4 border-b border-blue-400/20 flex items-center justify-between gap-3">
          <div className="flex items-center gap-2.5 min-w-0">
            <BookOpen className="w-5 h-5 text-[#22D3EE] shrink-0" />
            <div className="min-w-0">
              <h3 className="text-sm font-bold text-white truncate">
                {documentTitle || 'Văn bản pháp luật gốc'}
              </h3>
              <div className="text-[11px] text-slate-300 flex items-center gap-2">
                {docNumber && <span>Số hiệu: {docNumber}</span>}
                {articleFilter && <span className="text-[#D4AF37]">Lọc: {articleFilter}</span>}
              </div>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-300 hover:text-white hover:bg-white/10"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <div className="p-5 overflow-y-auto space-y-3">
          {loading && (
            <div className="py-10 text-center text-xs text-cyan-200">
              Đang tải nội dung Điều/Khoản gốc từ cơ sở dữ liệu...
            </div>
          )}

          {error && (
            <div className="p-4 rounded-xl bg-rose-500/15 border border-rose-400/35 text-xs text-rose-200">
              {error}
            </div>
          )}

          {!loading && !error && (
            <>
              <div className="text-xs text-slate-300 flex items-center justify-between pb-2 border-b border-blue-400/15">
                <span>
                  Tổng số chunks: <strong className="text-[#22D3EE]">{totalChunks}</strong> (hiển thị tối đa 40 đoạn đầu)
                </span>
              </div>
              {chunks.length === 0 ? (
                <div className="py-8 text-center text-xs text-slate-400">
                  Không tìm thấy đoạn văn bản phù hợp.
                </div>
              ) : (
                chunks.map((ch) => (
                  <div
                    key={ch.chunk_id}
                    className="rounded-xl bg-[#050E22]/85 border border-blue-400/20 p-3.5 space-y-1.5"
                  >
                    <div className="flex flex-wrap items-center gap-1.5 text-[10px] font-semibold">
                      <FileText className="w-3.5 h-3.5 text-[#22D3EE]" />
                      {ch.chapter && (
                        <span className="px-2 py-0.5 rounded bg-blue-500/20 text-blue-200">{ch.chapter}</span>
                      )}
                      {ch.article && (
                        <span className="px-2 py-0.5 rounded bg-[#D4AF37]/20 text-[#F3E5AB]">{ch.article}</span>
                      )}
                      {ch.clause && (
                        <span className="px-2 py-0.5 rounded bg-white/10 text-slate-200">{ch.clause}</span>
                      )}
                    </div>
                    <p className="text-xs text-slate-200 leading-relaxed whitespace-pre-wrap">{ch.content}</p>
                  </div>
                ))
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
