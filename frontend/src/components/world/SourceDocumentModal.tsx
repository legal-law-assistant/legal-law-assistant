'use client';

import { useCallback, useEffect, useMemo, useState } from 'react';
import { AlertTriangle, BookOpen, FileText, Layers, Loader2, X } from 'lucide-react';
import { legalApi } from '../../services/api';
import type { ChapterSummary, LegalChunkItem } from '../../types/legal';

interface SourceDocumentModalProps {
  documentId: string | null;
  documentTitle?: string;
  versionId?: string | null;
  chunkId?: string | null;
  articleFilter?: string | null;
  highlightText?: string | null;
  onClose: () => void;
}

const PAGE_SIZE = 50;

export function SourceDocumentModal({
  documentId,
  documentTitle,
  versionId,
  chunkId,
  articleFilter,
  highlightText,
  onClose,
}: SourceDocumentModalProps) {
  const [loading, setLoading] = useState(false);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [docNumber, setDocNumber] = useState<string | null>(null);
  const [resolvedVersion, setResolvedVersion] = useState<number | null>(null);
  const [totalChunks, setTotalChunks] = useState(0);
  const [page, setPage] = useState(1);
  const [hasMore, setHasMore] = useState(false);
  const [chapters, setChapters] = useState<ChapterSummary[]>([]);
  const [selectedChapter, setSelectedChapter] = useState<string | null>(null);
  const [isFallback, setIsFallback] = useState(false);
  const [fallbackWarning, setFallbackWarning] = useState<string | null>(null);
  const [chunks, setChunks] = useState<LegalChunkItem[]>([]);

  const buildQueryString = useCallback(
    (targetPage: number, chapterFilter: string | null) => {
      const sp = new URLSearchParams();
      if (versionId) sp.set('version_id', versionId);
      if (articleFilter) sp.set('article', articleFilter);
      if (chapterFilter) sp.set('chapter', chapterFilter);
      sp.set('page', String(targetPage));
      sp.set('page_size', String(PAGE_SIZE));
      return `?${sp.toString()}`;
    },
    [versionId, articleFilter]
  );

  // Reset selected chapter when opening a different document
  useEffect(() => {
    setSelectedChapter(null);
  }, [documentId, versionId, articleFilter]);

  useEffect(() => {
    if (!documentId) return;
    let cancelled = false;
    setLoading(true);
    setError(null);
    setPage(1);
    const qs = buildQueryString(1, selectedChapter);
    legalApi
      .getLegalDocumentChunks(documentId, qs)
      .then((res) => {
        if (cancelled) return;
        setDocNumber(res.document_number || null);
        setResolvedVersion(res.version_number || null);
        setTotalChunks(res.total_chunks || 0);
        setPage(res.page || 1);
        setHasMore(Boolean(res.has_more));
        setChapters(res.chapters || []);
        setIsFallback(Boolean(res.is_fallback));
        setFallbackWarning(res.fallback_warning || null);
        setChunks(res.items || []);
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
  }, [documentId, versionId, articleFilter, selectedChapter, buildQueryString]);

  async function handleLoadNextPage() {
    if (!documentId || !hasMore || loadingMore) return;
    setLoadingMore(true);
    setError(null);
    try {
      const nextPage = page + 1;
      const res = await legalApi.getLegalDocumentChunks(documentId, buildQueryString(nextPage, selectedChapter));
      setChunks((prev) => {
        const seen = new Set(prev.map((c) => c.chunk_id));
        const added = (res.items || []).filter((c) => !seen.has(c.chunk_id));
        return [...prev, ...added];
      });
      setPage(res.page || nextPage);
      setTotalChunks(res.total_chunks || totalChunks);
      setHasMore(Boolean(res.has_more));
      if (res.is_fallback) {
        setIsFallback(true);
        setFallbackWarning(res.fallback_warning || null);
      }
    } catch (err: any) {
      setError(err.message || 'Không tải thêm được trang tiếp theo.');
    } finally {
      setLoadingMore(false);
    }
  }

  async function handleLoadAllPages() {
    if (!documentId || !hasMore || loadingMore) return;
    setLoadingMore(true);
    setError(null);
    try {
      let curPage = page;
      let more: boolean = hasMore;
      const acc = [...chunks];
      const seen = new Set(acc.map((c) => c.chunk_id));
      while (more) {
        curPage += 1;
        const res = await legalApi.getLegalDocumentChunks(documentId, buildQueryString(curPage, selectedChapter));
        for (const item of res.items || []) {
          if (!seen.has(item.chunk_id)) {
            seen.add(item.chunk_id);
            acc.push(item);
          }
        }
        more = Boolean(res.has_more) && (res.items || []).length > 0;
        setChunks([...acc]);
        setPage(res.page || curPage);
        setTotalChunks(res.total_chunks || acc.length);
        setHasMore(more);
        if (res.is_fallback) {
          setIsFallback(true);
          setFallbackWarning(res.fallback_warning || null);
        }
      }
    } catch (err: any) {
      setError(err.message || 'Không tải hết được toàn bộ các trang văn bản.');
    } finally {
      setLoadingMore(false);
    }
  }

  // Group chunks sequentially by real DB `chapter` without inventing chapter names
  const groupedSections = useMemo(() => {
    const sections: Array<{ chapter: string | null; items: LegalChunkItem[] }> = [];
    for (const ch of chunks) {
      const chapName = ch.chapter && ch.chapter.trim() ? ch.chapter.trim() : null;
      const last = sections[sections.length - 1];
      if (last && last.chapter === chapName) {
        last.items.push(ch);
      } else {
        sections.push({ chapter: chapName, items: [ch] });
      }
    }
    return sections;
  }, [chunks]);

  if (!documentId) return null;

  return (
    <div
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
      className="fixed inset-0 z-50 bg-[#040B1A]/85 backdrop-blur-md flex items-center justify-center p-2.5 sm:p-4"
    >
      <div className="w-full max-w-4xl max-h-[90dvh] glass-panel rounded-2xl border border-[#22D3EE]/40 flex flex-col overflow-hidden">
        <div className="px-5 py-4 border-b border-blue-400/20 flex items-center justify-between gap-3">
          <div className="flex items-center gap-2.5 min-w-0">
            <BookOpen className="w-5 h-5 text-[#22D3EE] shrink-0" />
            <div className="min-w-0">
              <h3 className="text-sm font-bold text-white truncate">
                {documentTitle || 'Văn bản pháp luật gốc'}
              </h3>
              <div className="text-[11px] text-slate-300 flex flex-wrap items-center gap-2">
                {docNumber && <span>Số hiệu: {docNumber}</span>}
                {resolvedVersion && <span className="text-cyan-300">Phiên bản v{resolvedVersion}</span>}
                {articleFilter && <span className="text-[#D4AF37]">Lọc chính xác: {articleFilter}</span>}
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
          {isFallback && (
            <div className="p-3.5 rounded-xl bg-amber-500/15 border border-amber-400/45 text-xs text-amber-100 flex items-start gap-2.5">
              <AlertTriangle className="w-4 h-4 text-amber-300 shrink-0 mt-0.5" />
              <div>
                <div className="font-bold text-amber-200">Dữ liệu dự phòng (có thể chưa đầy đủ)</div>
                <div className="mt-0.5 text-amber-100/90">
                  {fallbackWarning ||
                    'Đang hiển thị dữ liệu dự phòng từ kho cục bộ do lỗi kết nối Supabase; nội dung có thể chưa đầy đủ.'}
                </div>
              </div>
            </div>
          )}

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
              {/* Chapter selector bar (real DB chapters only — never invent chapter names) */}
              {chapters.length > 0 ? (
                <div className="space-y-1.5 pb-2 border-b border-blue-400/15">
                  <div className="flex items-center gap-1.5 text-[11px] font-semibold text-cyan-200">
                    <Layers className="w-3.5 h-3.5" />
                    <span>Xem theo Chương ({chapters.length} chương trong cơ sở dữ liệu)</span>
                  </div>
                  <div className="flex flex-wrap gap-1.5 max-h-28 overflow-y-auto pr-1">
                    <button
                      type="button"
                      onClick={() => setSelectedChapter(null)}
                      className={`px-2.5 py-1 rounded-lg text-[11px] font-semibold border transition ${
                        selectedChapter === null
                          ? 'bg-[#22D3EE]/20 border-[#22D3EE] text-white'
                          : 'bg-[#050E22]/75 border-blue-400/20 text-slate-300 hover:border-blue-400/50'
                      }`}
                    >
                      Tất cả chương
                    </button>
                    {chapters.map((c) => {
                      const active = selectedChapter === c.name;
                      return (
                        <button
                          key={c.name}
                          type="button"
                          onClick={() => setSelectedChapter(c.name)}
                          className={`px-2.5 py-1 rounded-lg text-[11px] font-medium border transition text-left max-w-full truncate ${
                            active
                              ? 'bg-[#2563EB]/35 border-[#22D3EE] text-white'
                              : 'bg-[#050E22]/75 border-blue-400/20 text-slate-300 hover:border-blue-400/50'
                          }`}
                          title={`${c.name} (${c.chunk_count} đoạn)`}
                        >
                          {c.name.length > 48 ? `${c.name.slice(0, 48)}…` : c.name}{' '}
                          <span className="text-[10px] text-cyan-300">({c.chunk_count})</span>
                        </button>
                      );
                    })}
                  </div>
                </div>
              ) : (
                <div className="text-[11px] text-slate-400 pb-1">
                  Văn bản này không có dữ liệu phân chương trong cơ sở dữ liệu — hiển thị liên tục theo thứ tự Điều/Khoản.
                </div>
              )}

              <div className="text-xs text-slate-300 flex flex-wrap items-center justify-between gap-2 pb-2 border-b border-blue-400/15">
                <span>
                  Đang hiển thị <strong className="text-[#22D3EE]">{chunks.length}</strong> /{' '}
                  <strong className="text-white">{totalChunks}</strong> đoạn
                </span>
                {hasMore && (
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      disabled={loadingMore}
                      onClick={handleLoadNextPage}
                      className="px-2.5 py-1 rounded-lg text-[11px] font-semibold bg-cyan-500/20 hover:bg-cyan-500/30 text-cyan-200 border border-cyan-400/40 disabled:opacity-50"
                    >
                      {loadingMore ? 'Đang tải...' : `Tải thêm (+${Math.min(PAGE_SIZE, totalChunks - chunks.length)})`}
                    </button>
                    <button
                      type="button"
                      disabled={loadingMore}
                      onClick={handleLoadAllPages}
                      className="px-2.5 py-1 rounded-lg text-[11px] font-semibold bg-[#D4AF37]/20 hover:bg-[#D4AF37]/30 text-[#F3E5AB] border border-[#D4AF37]/45 disabled:opacity-50"
                    >
                      Tải toàn bộ ({totalChunks} đoạn)
                    </button>
                  </div>
                )}
              </div>

              {chunks.length === 0 ? (
                <div className="py-8 text-center text-xs text-slate-400">
                  Không tìm thấy đoạn văn bản phù hợp.
                </div>
              ) : (
                <div className="space-y-4">
                  {groupedSections.map((sec, sIdx) => (
                    <div key={`${sec.chapter || 'no-chapter'}-${sIdx}`} className="space-y-2.5">
                      {sec.chapter ? (
                        <div className="sticky top-0 z-10 px-3 py-1.5 rounded-lg bg-[#0A1D42]/95 border border-cyan-400/30 text-xs font-bold text-[#22D3EE]">
                          {sec.chapter}
                        </div>
                      ) : chapters.length > 0 ? (
                        <div className="px-3 py-1 rounded-lg bg-slate-800/70 border border-white/10 text-[11px] font-semibold text-slate-300">
                          Không thuộc chương cụ thể (theo dữ liệu gốc)
                        </div>
                      ) : null}

                      {sec.items.map((ch) => {
                        const isHighlighted =
                          Boolean(chunkId && ch.chunk_id === chunkId) ||
                          Boolean(
                            highlightText &&
                              highlightText.trim().length >= 20 &&
                              ch.content.toLowerCase().includes(highlightText.trim().slice(0, 60).toLowerCase())
                          );
                        return (
                          <div
                            key={ch.chunk_id}
                            className={`rounded-xl p-3.5 space-y-1.5 transition ${
                              isHighlighted
                                ? 'bg-[#172554]/90 border-2 border-[#D4AF37] shadow-[0_0_20px_rgba(212,175,55,0.2)]'
                                : 'bg-[#050E22]/85 border border-blue-400/20'
                            }`}
                          >
                            <div className="flex flex-wrap items-center gap-1.5 text-[10px] font-semibold">
                              <FileText className="w-3.5 h-3.5 text-[#22D3EE]" />
                              {isHighlighted && (
                                <span className="px-2 py-0.5 rounded bg-[#D4AF37] text-[#050E22] font-bold">
                                  Đoạn trích dẫn
                                </span>
                              )}
                              {ch.article && (
                                <span className="px-2 py-0.5 rounded bg-[#D4AF37]/20 text-[#F3E5AB]">{ch.article}</span>
                              )}
                              {ch.clause && (
                                <span className="px-2 py-0.5 rounded bg-white/10 text-slate-200">{ch.clause}</span>
                              )}
                              {ch.point && (
                                <span className="px-2 py-0.5 rounded bg-cyan-500/15 text-cyan-200">{ch.point}</span>
                              )}
                            </div>
                            <p className="text-xs text-slate-200 leading-relaxed whitespace-pre-wrap break-words">
                              {ch.content}
                            </p>
                          </div>
                        );
                      })}
                    </div>
                  ))}
                </div>
              )}

              {hasMore && (
                <div className="pt-2 flex items-center justify-center gap-2">
                  <button
                    type="button"
                    disabled={loadingMore}
                    onClick={handleLoadNextPage}
                    className="px-4 py-2 rounded-xl text-xs font-bold bg-cyan-500/20 hover:bg-cyan-500/30 text-cyan-200 border border-cyan-400/40 flex items-center gap-1.5 disabled:opacity-50"
                  >
                    {loadingMore && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                    <span>Tải thêm trang tiếp ({chunks.length}/{totalChunks})</span>
                  </button>
                  <button
                    type="button"
                    disabled={loadingMore}
                    onClick={handleLoadAllPages}
                    className="px-4 py-2 rounded-xl text-xs font-bold bg-[#D4AF37]/20 hover:bg-[#D4AF37]/30 text-[#F3E5AB] border border-[#D4AF37]/45 disabled:opacity-50"
                  >
                    Tải hết các trang
                  </button>
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
