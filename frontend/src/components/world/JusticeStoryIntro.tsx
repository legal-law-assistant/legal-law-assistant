'use client';

import dynamic from 'next/dynamic';
import { useEffect, useMemo, useRef, useState } from 'react';
import {
  Play,
  Pause,
  Volume2,
  VolumeX,
  Subtitles,
  SkipForward,
  RotateCcw,
  ChevronRight,
  Sparkles,
} from 'lucide-react';

const JusticeStory3DStage = dynamic(
  () => import('./JusticeStory3DStage').then((m) => m.JusticeStory3DStage),
  { ssr: false }
);

export interface StoryCue {
  startSec: number;
  endSec: number;
  speaker: 'An' | 'AURA' | 'Minh' | 'CITA' | 'Kết Nối' | 'Lời dẫn';
  role: string;
  accent: string;
  text: string;
}

export interface StoryChapter {
  index: number;
  code: string;
  title: string;
  subtitle: string;
  startSec: number;
  endSec: number;
  gradient: string;
  characters: string[];
  cues: StoryCue[];
}

export const TOTAL_DURATION_SEC = 310; // 05:10

export const JUSTICE_CHAPTERS: StoryChapter[] = [
  {
    index: 1,
    code: 'CHƯƠNG 1 · 00:00–00:50',
    title: 'JUSTICE GATE — Cánh Cổng Công Lý',
    subtitle: 'Thành phố tương lai · An gặp AURA trước Cánh Cổng Công Lý',
    startSec: 0,
    endSec: 50,
    gradient: 'from-[#080B1E] via-[#21123F] to-[#0891B2]/40',
    characters: ['An', 'AURA'],
    cues: [
      {
        startSec: 0,
        endSec: 16,
        speaker: 'An',
        role: 'Nhân vật chính · Người dân',
        accent: '#38BDF8',
        text: 'Tôi chỉ muốn biết quyền lợi của mình được pháp luật bảo vệ như thế nào.',
      },
      {
        startSec: 16,
        endSec: 34,
        speaker: 'AURA',
        role: 'Trợ lý AI Hologram',
        accent: '#35D9F2',
        text: 'Mỗi câu hỏi đều xứng đáng có một câu trả lời. Nhưng trước tiên, chúng ta cần tìm đúng nguồn tri thức.',
      },
      {
        startSec: 34,
        endSec: 50,
        speaker: 'An',
        role: 'Nhân vật chính · Người dân',
        accent: '#38BDF8',
        text: 'Vậy hãy dẫn tôi đến nơi có thể tìm thấy sự thật.',
      },
    ],
  },
  {
    index: 2,
    code: 'CHƯƠNG 2 · 00:50–01:40',
    title: 'LEGAL LIBRARY — Thư Viện Tri Thức',
    subtitle: 'Thư viện pháp luật khổng lồ · Minh giới thiệu kho văn bản',
    startSec: 50,
    endSec: 100,
    gradient: 'from-[#080B1E] via-[#1E1B4B] to-[#D6B36A]/35',
    characters: ['Minh', 'An', 'AURA'],
    cues: [
      {
        startSec: 50,
        endSec: 62,
        speaker: 'Minh',
        role: 'Người giữ tri thức',
        accent: '#D6B36A',
        text: 'Chào mừng con đến với Thư viện Tri thức.',
      },
      {
        startSec: 62,
        endSec: 74,
        speaker: 'An',
        role: 'Nhân vật chính',
        accent: '#38BDF8',
        text: 'Ở đây có thể tìm thấy tất cả quy định pháp luật sao?',
      },
      {
        startSec: 74,
        endSec: 88,
        speaker: 'Minh',
        role: 'Người giữ tri thức',
        accent: '#D6B36A',
        text: 'Thư viện lưu trữ những văn bản đã được hệ thống thu thập. Nhưng biết văn bản nào liên quan đến câu hỏi mới là điều quan trọng.',
      },
      {
        startSec: 88,
        endSec: 100,
        speaker: 'AURA',
        role: 'Trợ lý AI Hologram',
        accent: '#35D9F2',
        text: 'Tôi sẽ xác định lĩnh vực và truy xuất những tài liệu phù hợp.',
      },
    ],
  },
  {
    index: 3,
    code: 'CHƯƠNG 3 · 01:40–02:30',
    title: 'AI INTELLIGENCE CENTER — Trung Tâm Trí Tuệ',
    subtitle: 'Quả cầu AI & mạng neural phân tích ý định, ngữ cảnh',
    startSec: 100,
    endSec: 150,
    gradient: 'from-[#080B1E] via-[#31105E] to-[#8B5CF6]/40',
    characters: ['An', 'AURA'],
    cues: [
      {
        startSec: 100,
        endSec: 112,
        speaker: 'An',
        role: 'Nhân vật chính',
        accent: '#38BDF8',
        text: 'Làm sao hệ thống hiểu được điều tôi đang hỏi?',
      },
      {
        startSec: 112,
        endSec: 125,
        speaker: 'AURA',
        role: 'Trợ lý AI Hologram',
        accent: '#35D9F2',
        text: 'Tôi phân tích ngữ cảnh, nhận diện lĩnh vực và xác định thông tin cần tìm.',
      },
      {
        startSec: 125,
        endSec: 136,
        speaker: 'An',
        role: 'Nhân vật chính',
        accent: '#38BDF8',
        text: 'Nếu tôi hỏi một vấn đề không liên quan đến pháp luật thì sao?',
      },
      {
        startSec: 136,
        endSec: 150,
        speaker: 'AURA',
        role: 'Trợ lý AI Hologram',
        accent: '#35D9F2',
        text: 'Tôi vẫn có thể hỗ trợ. Pháp luật là lĩnh vực chuyên sâu của chúng ta, nhưng tri thức không chỉ giới hạn ở một chủ đề.',
      },
    ],
  },
  {
    index: 4,
    code: 'CHƯƠNG 4 · 02:30–03:25',
    title: 'RAG KNOWLEDGE NETWORK — Mạng Lưới Tri Thức',
    subtitle: 'Không gian dữ liệu 3D · Kết Nối dẫn đường tới bằng chứng',
    startSec: 150,
    endSec: 205,
    gradient: 'from-[#080B1E] via-[#0E2A47] to-[#35D9F2]/40',
    characters: ['An', 'Kết Nối', 'AURA'],
    cues: [
      {
        startSec: 150,
        endSec: 163,
        speaker: 'An',
        role: 'Nhân vật chính',
        accent: '#38BDF8',
        text: 'Có quá nhiều văn bản. Làm sao tìm đúng quy định?',
      },
      {
        startSec: 163,
        endSec: 178,
        speaker: 'Kết Nối',
        role: 'Người dẫn đường dữ liệu RAG',
        accent: '#6366F1',
        text: 'Mỗi câu hỏi sẽ được đối chiếu với kho dữ liệu để tìm những đoạn nội dung liên quan.',
      },
      {
        startSec: 178,
        endSec: 192,
        speaker: 'AURA',
        role: 'Trợ lý AI Hologram',
        accent: '#35D9F2',
        text: 'Tôi sẽ sử dụng các bằng chứng được truy xuất, không tự tạo ra điều luật.',
      },
      {
        startSec: 192,
        endSec: 205,
        speaker: 'An',
        role: 'Nhân vật chính',
        accent: '#38BDF8',
        text: 'Vậy câu trả lời sẽ dựa trên những gì thực sự được tìm thấy?',
      },
    ],
  },
  {
    index: 5,
    code: 'CHƯƠNG 5 · 03:25–04:20',
    title: 'CITATION VERIFICATION — Phán Quyết Của Sự Thật',
    subtitle: 'Phòng kiểm chứng công lý · CITA xác minh từng căn cứ pháp lý',
    startSec: 205,
    endSec: 260,
    gradient: 'from-[#080B1E] via-[#1B1445] to-[#10B981]/35',
    characters: ['CITA', 'An', 'AURA'],
    cues: [
      {
        startSec: 205,
        endSec: 218,
        speaker: 'CITA',
        role: 'Người kiểm chứng · Citation Validator',
        accent: '#34D399',
        text: 'Tôi sẽ kiểm tra từng căn cứ trước khi câu trả lời được đưa ra.',
      },
      {
        startSec: 218,
        endSec: 230,
        speaker: 'An',
        role: 'Nhân vật chính',
        accent: '#38BDF8',
        text: 'Nếu trích dẫn không đúng thì sao?',
      },
      {
        startSec: 230,
        endSec: 247,
        speaker: 'CITA',
        role: 'Người kiểm chứng · Citation Validator',
        accent: '#34D399',
        text: 'Thông tin không đủ bằng chứng sẽ được đánh dấu. Không thể coi một căn cứ chưa kiểm chứng là sự thật.',
      },
      {
        startSec: 247,
        endSec: 260,
        speaker: 'AURA',
        role: 'Trợ lý AI Hologram',
        accent: '#35D9F2',
        text: 'Độ tin cậy quan trọng hơn việc trả lời thật nhanh.',
      },
    ],
  },
  {
    index: 6,
    code: 'CHƯƠNG 6 · 04:20–05:10',
    title: 'JUSTICE HALL — Ánh Sáng Công Lý',
    subtitle: 'Đại sảnh Công lý · An, AURA, Minh, CITA đón bình minh tri thức',
    startSec: 260,
    endSec: 310,
    gradient: 'from-[#080B1E] via-[#2A1454] to-[#D6B36A]/45',
    characters: ['An', 'AURA', 'Minh', 'CITA'],
    cues: [
      {
        startSec: 260,
        endSec: 272,
        speaker: 'An',
        role: 'Nhân vật chính',
        accent: '#38BDF8',
        text: 'Bây giờ tôi đã biết mình cần tìm hiểu điều gì và căn cứ nào cần kiểm tra.',
      },
      {
        startSec: 272,
        endSec: 281,
        speaker: 'AURA',
        role: 'Trợ lý AI Hologram',
        accent: '#35D9F2',
        text: 'Tri thức giúp con người hiểu vấn đề.',
      },
      {
        startSec: 281,
        endSec: 290,
        speaker: 'CITA',
        role: 'Người kiểm chứng',
        accent: '#34D399',
        text: 'Bằng chứng giúp con người đánh giá độ tin cậy.',
      },
      {
        startSec: 290,
        endSec: 298,
        speaker: 'An',
        role: 'Nhân vật chính',
        accent: '#38BDF8',
        text: 'Và quyết định cuối cùng vẫn thuộc về con người.',
      },
      {
        startSec: 298,
        endSec: 310,
        speaker: 'Lời dẫn',
        role: 'LEGAL AI WORLD',
        accent: '#D6B36A',
        text: 'LEGAL AI WORLD – nơi tri thức gặp gỡ công nghệ, nơi câu hỏi tìm thấy con đường đến bằng chứng, và nơi mỗi người có thêm cơ hội tiếp cận công lý.',
      },
    ],
  },
];

function fmtTime(sec: number): string {
  const s = Math.max(0, Math.min(TOTAL_DURATION_SEC, Math.floor(sec)));
  const mm = String(Math.floor(s / 60)).padStart(2, '0');
  const ss = String(s % 60).padStart(2, '0');
  return `${mm}:${ss}`;
}

interface JusticeStoryIntroProps {
  onComplete: () => void;
}

export function JusticeStoryIntro({ onComplete }: JusticeStoryIntroProps) {
  const [elapsed, setElapsed] = useState(0);
  const [playing, setPlaying] = useState(true);
  const [muted, setMuted] = useState(true); // Autoplay-safe for Chrome & Safari
  const [showSubtitles, setShowSubtitles] = useState(true);
  const lastSpokenRef = useRef<string>('');

  const chapter = useMemo(
    () =>
      JUSTICE_CHAPTERS.find((c) => elapsed >= c.startSec && elapsed < c.endSec) ||
      JUSTICE_CHAPTERS[JUSTICE_CHAPTERS.length - 1],
    [elapsed]
  );

  const activeCue = useMemo(
    () =>
      chapter.cues.find((c) => elapsed >= c.startSec && elapsed < c.endSec) ||
      chapter.cues[chapter.cues.length - 1],
    [chapter, elapsed]
  );

  useEffect(() => {
    if (!playing) return;
    const id = window.setInterval(() => {
      setElapsed((prev) => {
        const next = prev + 0.25;
        if (next >= TOTAL_DURATION_SEC) {
          window.clearInterval(id);
          setTimeout(() => onComplete(), 150);
          return TOTAL_DURATION_SEC;
        }
        return next;
      });
    }, 250);
    return () => window.clearInterval(id);
  }, [playing, onComplete]);

  useEffect(() => {
    if (typeof window === 'undefined' || !('speechSynthesis' in window)) return;
    if (muted || !playing) {
      window.speechSynthesis.cancel();
      return;
    }
    const key = `${chapter.index}:${activeCue.startSec}`;
    if (lastSpokenRef.current === key) return;
    lastSpokenRef.current = key;
    try {
      window.speechSynthesis.cancel();
      const u = new SpeechSynthesisUtterance(activeCue.text);
      u.lang = 'vi-VN';
      u.rate = 1.02;
      window.speechSynthesis.speak(u);
    } catch {}
    return () => {
      try {
        window.speechSynthesis.cancel();
      } catch {}
    };
  }, [activeCue, chapter.index, muted, playing]);

  const goNextChapter = () => {
    const next = JUSTICE_CHAPTERS.find((c) => c.index === chapter.index + 1);
    if (next) {
      setElapsed(next.startSec);
    } else {
      onComplete();
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex flex-col justify-between bg-[#080B1E] text-[#F1F5FF] overflow-hidden select-none">
      {/* Real-time 3D Cinematic Film Stage (6 chapters, 5 animated 3D characters, camera dolly/pan) */}
      <JusticeStory3DStage
        chapterIndex={chapter.index}
        elapsed={elapsed}
        speaker={activeCue.speaker}
      />
      <div className="absolute inset-0 bg-gradient-to-b from-[#080B1E]/70 via-transparent to-[#080B1E]/90 pointer-events-none" />

      {/* Top bar */}
      <div className="relative z-10 flex items-center justify-between px-4 sm:px-8 pt-4 pb-2">
        <div className="flex items-center gap-2.5">
          <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-[11px] font-bold bg-violet-500/25 border border-violet-400/40 text-violet-200">
            <Sparkles className="w-3.5 h-3.5 text-[#35D9F2]" />
            THE JOURNEY OF JUSTICE · 05:10
          </span>
          <span className="hidden sm:inline text-xs text-slate-300 font-medium">
            {chapter.code}
          </span>
        </div>

        <div className="flex items-center gap-2">
          {muted && (
            <button
              type="button"
              onClick={() => setMuted(false)}
              className="px-3 py-1.5 rounded-xl text-xs font-semibold bg-cyan-500/20 border border-cyan-400/45 text-cyan-200 hover:bg-cyan-500/30 flex items-center gap-1.5"
            >
              <Volume2 className="w-3.5 h-3.5" />
              Bật thuyết minh
            </button>
          )}
          <button
            type="button"
            onClick={onComplete}
            className="px-3.5 py-1.5 rounded-xl text-xs font-bold bg-white/10 hover:bg-white/20 border border-white/20 text-white flex items-center gap-1.5"
          >
            <SkipForward className="w-3.5 h-3.5" />
            Bỏ qua vào 3D World
          </button>
        </div>
      </div>

      {/* Center cinematic stage */}
      <div className="relative z-10 flex-1 flex flex-col items-center justify-center px-6 text-center max-w-4xl mx-auto">
        <div className="text-xs uppercase tracking-[0.25em] text-[#35D9F2] font-bold mb-2">
          {chapter.code}
        </div>
        <h1 className="text-2xl sm:text-4xl font-extrabold tracking-tight text-white drop-shadow">
          {chapter.title}
        </h1>
        <p className="mt-2 text-xs sm:text-sm text-slate-300 max-w-2xl">{chapter.subtitle}</p>

        {/* Character badges */}
        <div className="mt-6 flex flex-wrap items-center justify-center gap-2">
          {chapter.characters.map((ch) => {
            const isSpeaking = activeCue.speaker === ch;
            return (
              <span
                key={ch}
                className={`px-3.5 py-1.5 rounded-full text-xs font-bold border transition-all ${
                  isSpeaking
                    ? 'bg-violet-500/35 border-[#35D9F2] text-white scale-105 shadow-[0_0_20px_rgba(53,217,242,0.45)]'
                    : 'bg-white/5 border-white/15 text-slate-300'
                }`}
              >
                {ch}
              </span>
            );
          })}
        </div>

        {/* Synchronized Vietnamese Subtitle Card */}
        {showSubtitles && (
          <div className="mt-8 w-full max-w-3xl rounded-2xl px-6 py-5 bg-[#080B1E]/80 border border-violet-400/35 backdrop-blur-md shadow-2xl">
            <div className="flex items-center justify-center gap-2 mb-2">
              <span
                className="text-xs font-extrabold uppercase tracking-wider"
                style={{ color: activeCue.accent }}
              >
                {activeCue.speaker}
              </span>
              <span className="text-[11px] text-slate-400">· {activeCue.role}</span>
            </div>
            <p className="text-base sm:text-xl font-medium leading-relaxed text-[#F8FAFC]">
              “{activeCue.text}”
            </p>
          </div>
        )}
      </div>

      {/* Bottom player controls + 6-chapter timeline */}
      <div className="relative z-10 px-4 sm:px-8 pb-5 pt-3 bg-gradient-to-t from-[#080B1E] via-[#080B1E]/90 to-transparent">
        {/* Chapter pills */}
        <div className="flex flex-wrap items-center justify-center gap-1.5 mb-3">
          {JUSTICE_CHAPTERS.map((c) => (
            <button
              key={c.index}
              type="button"
              onClick={() => setElapsed(c.startSec)}
              className={`px-2.5 py-1 rounded-lg text-[11px] font-semibold border transition ${
                c.index === chapter.index
                  ? 'bg-violet-500/35 border-[#35D9F2] text-white'
                  : 'bg-white/5 border-white/10 text-slate-400 hover:text-white'
              }`}
            >
              Ch.{c.index}
            </button>
          ))}
        </div>

        {/* Timeline scrubber */}
        <div className="flex items-center gap-3 max-w-4xl mx-auto">
          <span className="text-xs font-mono text-cyan-300 w-11 text-right">{fmtTime(elapsed)}</span>
          <input
            type="range"
            min={0}
            max={TOTAL_DURATION_SEC}
            step={1}
            value={Math.floor(elapsed)}
            onChange={(e) => setElapsed(Number(e.target.value))}
            aria-label="Timeline phim 05:10"
            className="flex-1 accent-[#35D9F2] cursor-pointer"
          />
          <span className="text-xs font-mono text-slate-400 w-11">05:10</span>
        </div>

        {/* Control buttons */}
        <div className="mt-3 flex flex-wrap items-center justify-center gap-2">
          <button
            type="button"
            onClick={() => setPlaying((p) => !p)}
            className="px-3.5 py-1.5 rounded-xl text-xs font-bold bg-gradient-to-r from-[#8B5CF6] to-[#35D9F2] text-white flex items-center gap-1.5"
          >
            {playing ? <Pause className="w-3.5 h-3.5" /> : <Play className="w-3.5 h-3.5" />}
            {playing ? 'Tạm dừng' : 'Phát tiếp'}
          </button>
          <button
            type="button"
            onClick={() => setMuted((m) => !m)}
            className="px-3 py-1.5 rounded-xl text-xs font-semibold bg-white/10 hover:bg-white/20 text-slate-100 flex items-center gap-1.5"
          >
            {muted ? <VolumeX className="w-3.5 h-3.5" /> : <Volume2 className="w-3.5 h-3.5" />}
            {muted ? 'Đang tắt tiếng' : 'Đang bật tiếng'}
          </button>
          <button
            type="button"
            onClick={() => setShowSubtitles((s) => !s)}
            className="px-3 py-1.5 rounded-xl text-xs font-semibold bg-white/10 hover:bg-white/20 text-slate-100 flex items-center gap-1.5"
          >
            <Subtitles className="w-3.5 h-3.5" />
            Phụ đề: {showSubtitles ? 'Bật' : 'Tắt'}
          </button>
          <button
            type="button"
            onClick={() => {
              setElapsed(0);
              setPlaying(true);
            }}
            className="px-3 py-1.5 rounded-xl text-xs font-semibold bg-white/10 hover:bg-white/20 text-slate-100 flex items-center gap-1.5"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            Xem lại
          </button>
          <button
            type="button"
            onClick={goNextChapter}
            className="px-3 py-1.5 rounded-xl text-xs font-semibold bg-violet-500/25 hover:bg-violet-500/35 border border-violet-400/40 text-violet-100 flex items-center gap-1"
          >
            {chapter.index < 6 ? `Chương ${chapter.index + 1}` : 'Vào Justice Gate'}
            <ChevronRight className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>
    </div>
  );
}
