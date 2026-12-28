'use client';

import { ChevronLeft, ChevronRight, Film, Maximize2, MessageSquare, Pause, Play, X } from 'lucide-react';
import { PRESENTATION_CHAPTERS, ZONES, type VideoId } from '../../data/worldData';

interface PresentationOverlayProps {
  chapterIndex: number;
  autoPlay: boolean;
  countdown: number;
  onPrev: () => void;
  onNext: () => void;
  onSelectChapter: (idx: number) => void;
  onToggleAutoPlay: () => void;
  onToggleFullscreen: () => void;
  onOpenVideo: (videoId: VideoId) => void;
  onOpenLiveDemo: () => void;
  onExit: () => void;
}

export function PresentationOverlay({
  chapterIndex,
  autoPlay,
  countdown,
  onPrev,
  onNext,
  onSelectChapter,
  onToggleAutoPlay,
  onToggleFullscreen,
  onOpenVideo,
  onOpenLiveDemo,
  onExit,
}: PresentationOverlayProps) {
  const ch = PRESENTATION_CHAPTERS[chapterIndex] || PRESENTATION_CHAPTERS[0];
  const zone = ZONES[ch.zoneId];

  return (
    <div className="fixed inset-0 z-30 pointer-events-none">
      {/* Top-Right Presentation Controls */}
      <div className="fixed top-[74px] right-4 sm:right-6 z-40 pointer-events-auto flex items-center gap-2">
        <button
          type="button"
          onClick={onToggleFullscreen}
          className="glass-panel px-3 py-2 rounded-xl text-xs font-semibold text-white hover:border-[#22D3EE] transition flex items-center gap-1.5"
        >
          <Maximize2 className="w-3.5 h-3.5 text-[#22D3EE]" />
          <span>Toàn màn hình</span>
        </button>
        <button
          type="button"
          onClick={onExit}
          className="glass-panel px-3 py-2 rounded-xl text-xs font-semibold text-[#F3E5AB] border-[#D4AF37]/45 hover:border-[#D4AF37] transition flex items-center gap-1.5"
        >
          <X className="w-3.5 h-3.5" />
          <span>Thoát trình diễn</span>
        </button>
      </div>

      {/* Bottom Explanation Card + Timeline */}
      <div className="fixed bottom-4 inset-x-4 sm:inset-x-8 pointer-events-auto max-w-6xl max-h-[72vh] overflow-y-auto mx-auto space-y-2.5">
        <div className="glass-panel rounded-2xl p-4 sm:p-5 border border-[#22D3EE]/35 space-y-3">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <span className="px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-[#22D3EE]/20 text-[#22D3EE] border border-[#22D3EE]/40">
                  CHƯƠNG {ch.index} / {PRESENTATION_CHAPTERS.length}
                </span>
                <span className="text-[11px] font-semibold text-[#D4AF37]">
                  {zone.code} · {zone.name}
                </span>
                {autoPlay && (
                  <span className="text-[10px] font-mono text-cyan-200 bg-cyan-500/15 px-2 py-0.5 rounded-full">
                    Tự chuyển sau {countdown}s
                  </span>
                )}
              </div>
              <h2 className="text-base sm:text-xl font-extrabold text-white mt-1">{ch.title}</h2>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={() => onSelectChapter(0)}
                className="px-3 py-1.5 rounded-xl text-xs font-semibold bg-white/10 hover:bg-white/20 text-slate-100 border border-white/15"
              >
                Về Toàn cảnh
              </button>
              <button
                type="button"
                onClick={() => onOpenVideo(ch.videoId)}
                className="px-3 py-1.5 rounded-xl text-xs font-bold bg-cyan-500/20 hover:bg-cyan-500/30 text-[#22D3EE] border border-cyan-400/40 flex items-center gap-1.5"
              >
                <Film className="w-3.5 h-3.5" />
                <span>Xem Video Minh họa</span>
              </button>
              <button
                type="button"
                onClick={onOpenLiveDemo}
                className="px-3 py-1.5 rounded-xl text-xs font-bold bg-gradient-to-r from-[#2563EB] to-[#06B6D4] text-white flex items-center gap-1.5"
              >
                <MessageSquare className="w-3.5 h-3.5" />
                <span>Chuyển Demo Trực tiếp</span>
              </button>
            </div>
          </div>

          <ul className="grid grid-cols-1 md:grid-cols-3 gap-2">
            {ch.talkingPoints.map((pt, idx) => (
              <li
                key={idx}
                className="rounded-xl bg-[#050E22]/85 border border-blue-400/20 px-3 py-2 text-xs text-slate-200 leading-relaxed"
              >
                <span className="text-[#22D3EE] font-bold mr-1">0{idx + 1}.</span>
                {pt}
              </li>
            ))}
          </ul>
        </div>

        {/* Controls + Chapter Timeline */}
        <div className="glass-panel rounded-2xl p-2.5 border border-blue-400/25 flex flex-col sm:flex-row items-stretch sm:items-center gap-2.5">
          <div className="flex items-center gap-1.5 shrink-0">
            <button
              type="button"
              onClick={onPrev}
              className="px-3 py-2 rounded-xl text-xs font-bold bg-[#0A1D42] hover:bg-[#1E3A8A] text-white border border-blue-400/30 flex items-center gap-1"
            >
              <ChevronLeft className="w-4 h-4" />
              <span>Previous</span>
            </button>
            <button
              type="button"
              onClick={onToggleAutoPlay}
              className="px-3.5 py-2 rounded-xl text-xs font-bold bg-gradient-to-r from-[#2563EB] to-[#06B6D4] text-white flex items-center gap-1.5"
            >
              {autoPlay ? <Pause className="w-4 h-4" /> : <Play className="w-4 h-4" />}
              <span>{autoPlay ? 'Pause' : 'Tự chạy'}</span>
            </button>
            <button
              type="button"
              onClick={onNext}
              className="px-3 py-2 rounded-xl text-xs font-bold bg-[#0A1D42] hover:bg-[#1E3A8A] text-white border border-blue-400/30 flex items-center gap-1"
            >
              <span>Next</span>
              <ChevronRight className="w-4 h-4" />
            </button>
          </div>

          <div className="flex-1 flex items-center gap-1.5 overflow-x-auto pb-0.5 sm:pb-0">
            {PRESENTATION_CHAPTERS.map((item, idx) => {
              const active = idx === chapterIndex;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => onSelectChapter(idx)}
                  className={`px-3 py-1.5 rounded-xl text-[11px] font-semibold whitespace-nowrap shrink-0 border transition ${
                    active
                      ? 'bg-[#2563EB]/35 border-[#22D3EE] text-white shadow-cyanGlow'
                      : 'bg-[#050E22]/75 border-blue-400/20 text-slate-300 hover:border-blue-400/50'
                  }`}
                >
                  {item.index}. {item.title.split('—')[0].trim()}
                </button>
              );
            })}
          </div>
        </div>
      </div>
    </div>
  );
}
