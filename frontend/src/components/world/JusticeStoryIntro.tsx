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
  label: string;
  title: string;
  subtitle: string;
  startSec: number;
  endSec: number;
  characters: string[];
  cues: StoryCue[];
}

// Internal synchronization timeline only: 260s total (40+42+42+46+46+44). Never rendered on screen.
export const TOTAL_DURATION_SEC = 260;

export const JUSTICE_CHAPTERS: StoryChapter[] = [
  {
    index: 1,
    label: 'CHƯƠNG 1',
    title: 'JUSTICE GATE — Cánh Cổng Công Lý',
    subtitle: 'Thành phố Galaxy tương lai · An gặp AURA trước Cánh Cổng Công Lý',
    startSec: 0,
    endSec: 40,
    characters: ['An', 'AURA'],
    cues: [
      {
        startSec: 0,
        endSec: 10,
        speaker: 'Lời dẫn',
        role: 'Người dẫn chuyện',
        accent: '#C084FC',
        text: 'Giữa thành phố ánh sáng của kỷ nguyên số, An đứng trước câu hỏi về quyền lợi lao động nhưng không biết bắt đầu từ đâu.',
      },
      {
        startSec: 10,
        endSec: 20,
        speaker: 'An',
        role: 'Nhân vật chính · Người dân',
        accent: '#38BDF8',
        text: 'Tôi chỉ muốn biết quyền lợi của mình được pháp luật bảo vệ như thế nào.',
      },
      {
        startSec: 20,
        endSec: 31,
        speaker: 'AURA',
        role: 'Trợ lý AI Hologram',
        accent: '#35D9F2',
        text: 'Mỗi câu hỏi đều xứng đáng có một câu trả lời. Nhưng trước tiên, chúng ta cần tìm đúng nguồn tri thức.',
      },
      {
        startSec: 31,
        endSec: 40,
        speaker: 'An',
        role: 'Nhân vật chính · Người dân',
        accent: '#38BDF8',
        text: 'Vậy hãy dẫn tôi đến nơi có thể tìm thấy sự thật.',
      },
    ],
  },
  {
    index: 2,
    label: 'CHƯƠNG 2',
    title: 'LEGAL LIBRARY — Thư Viện Tri Thức',
    subtitle: 'Không gian thư viện pháp luật 3D · Minh giới thiệu kho văn bản',
    startSec: 40,
    endSec: 82,
    characters: ['Minh', 'An', 'AURA'],
    cues: [
      {
        startSec: 40,
        endSec: 48,
        speaker: 'Lời dẫn',
        role: 'Người dẫn chuyện',
        accent: '#C084FC',
        text: 'Cánh cổng mở ra một thư viện vô tận nơi những văn bản pháp luật tỏa sáng giữa không gian.',
      },
      {
        startSec: 48,
        endSec: 56,
        speaker: 'Minh',
        role: 'Người giữ tri thức',
        accent: '#FCD34D',
        text: 'Chào mừng con đến với Thư viện Tri thức.',
      },
      {
        startSec: 56,
        endSec: 64,
        speaker: 'An',
        role: 'Nhân vật chính',
        accent: '#38BDF8',
        text: 'Ở đây có thể tìm thấy những quy định pháp luật sao?',
      },
      {
        startSec: 64,
        endSec: 74,
        speaker: 'Minh',
        role: 'Người giữ tri thức',
        accent: '#FCD34D',
        text: 'Thư viện lưu trữ những văn bản đã được hệ thống thu thập. Nhưng biết văn bản nào liên quan đến câu hỏi mới là điều quan trọng.',
      },
      {
        startSec: 74,
        endSec: 82,
        speaker: 'AURA',
        role: 'Trợ lý AI Hologram',
        accent: '#35D9F2',
        text: 'Tôi sẽ xác định lĩnh vực và truy xuất những tài liệu phù hợp.',
      },
    ],
  },
  {
    index: 3,
    label: 'CHƯƠNG 3',
    title: 'AI INTELLIGENCE CENTER — Trung Tâm Trí Tuệ',
    subtitle: 'Quả cầu AI Galaxy · Phân tích ngữ cảnh và ý định câu hỏi',
    startSec: 82,
    endSec: 124,
    characters: ['An', 'AURA'],
    cues: [
      {
        startSec: 82,
        endSec: 91,
        speaker: 'Lời dẫn',
        role: 'Người dẫn chuyện',
        accent: '#C084FC',
        text: 'Tại Trung tâm Trí tuệ Nhân tạo, câu hỏi của An hóa thành những luồng ánh sáng kết nối mạng lưới phân tích ngữ nghĩa.',
      },
      {
        startSec: 91,
        endSec: 99,
        speaker: 'An',
        role: 'Nhân vật chính',
        accent: '#38BDF8',
        text: 'Làm sao hệ thống hiểu được điều tôi đang hỏi?',
      },
      {
        startSec: 99,
        endSec: 108,
        speaker: 'AURA',
        role: 'Trợ lý AI Hologram',
        accent: '#35D9F2',
        text: 'Tôi phân tích ngữ cảnh, nhận diện lĩnh vực và xác định thông tin cần tìm.',
      },
      {
        startSec: 108,
        endSec: 115,
        speaker: 'An',
        role: 'Nhân vật chính',
        accent: '#38BDF8',
        text: 'Nếu tôi hỏi một vấn đề không liên quan đến pháp luật thì sao?',
      },
      {
        startSec: 115,
        endSec: 124,
        speaker: 'AURA',
        role: 'Trợ lý AI Hologram',
        accent: '#35D9F2',
        text: 'Tôi vẫn có thể hỗ trợ. Pháp luật là lĩnh vực chuyên sâu của chúng ta, nhưng tri thức không chỉ giới hạn ở một chủ đề.',
      },
    ],
  },
  {
    index: 4,
    label: 'CHƯƠNG 4',
    title: 'RAG KNOWLEDGE NETWORK — Mạng Lưới Tri Thức',
    subtitle: 'Không gian dữ liệu vô tận · Kết Nối truy xuất bằng chứng pháp lý',
    startSec: 124,
    endSec: 170,
    characters: ['An', 'Kết Nối', 'AURA'],
    cues: [
      {
        startSec: 124,
        endSec: 133,
        speaker: 'Lời dẫn',
        role: 'Người dẫn chuyện',
        accent: '#C084FC',
        text: 'An bước vào mạng lưới dữ liệu vũ trụ, nơi hàng nghìn đoạn văn bản pháp luật liên kết thành dòng chảy tri thức.',
      },
      {
        startSec: 133,
        endSec: 141,
        speaker: 'An',
        role: 'Nhân vật chính',
        accent: '#38BDF8',
        text: 'Có quá nhiều văn bản. Làm sao tìm đúng quy định?',
      },
      {
        startSec: 141,
        endSec: 151,
        speaker: 'Kết Nối',
        role: 'Người dẫn đường dữ liệu RAG',
        accent: '#C084FC',
        text: 'Mỗi câu hỏi sẽ được đối chiếu với kho dữ liệu để tìm những đoạn nội dung liên quan.',
      },
      {
        startSec: 151,
        endSec: 161,
        speaker: 'AURA',
        role: 'Trợ lý AI Hologram',
        accent: '#35D9F2',
        text: 'Tôi sẽ sử dụng những bằng chứng được truy xuất, không tự tạo ra điều luật.',
      },
      {
        startSec: 161,
        endSec: 170,
        speaker: 'An',
        role: 'Nhân vật chính',
        accent: '#38BDF8',
        text: 'Vậy câu trả lời sẽ dựa trên những gì thực sự được tìm thấy?',
      },
    ],
  },
  {
    index: 5,
    label: 'CHƯƠNG 5',
    title: 'CITATION VERIFICATION — Phán Quyết Của Sự Thật',
    subtitle: 'Phòng kiểm chứng Galaxy · CITA xác minh từng điều khoản và trích dẫn',
    startSec: 170,
    endSec: 216,
    characters: ['CITA', 'An', 'AURA'],
    cues: [
      {
        startSec: 170,
        endSec: 179,
        speaker: 'Lời dẫn',
        role: 'Người dẫn chuyện',
        accent: '#C084FC',
        text: 'Một câu trả lời nghe hợp lý chưa chắc đã chính xác nếu thiếu căn cứ. CITA bước ra giữa phòng kiểm chứng hologram.',
      },
      {
        startSec: 179,
        endSec: 188,
        speaker: 'CITA',
        role: 'Chuyên gia Citation Validator',
        accent: '#34D399',
        text: 'Tôi sẽ kiểm tra từng căn cứ trước khi câu trả lời được đưa ra.',
      },
      {
        startSec: 188,
        endSec: 196,
        speaker: 'An',
        role: 'Nhân vật chính',
        accent: '#38BDF8',
        text: 'Nếu trích dẫn không đúng thì sao?',
      },
      {
        startSec: 196,
        endSec: 207,
        speaker: 'CITA',
        role: 'Chuyên gia Citation Validator',
        accent: '#34D399',
        text: 'Thông tin không đủ bằng chứng sẽ được đánh dấu. Không thể coi một căn cứ chưa kiểm chứng là sự thật.',
      },
      {
        startSec: 207,
        endSec: 216,
        speaker: 'AURA',
        role: 'Trợ lý AI Hologram',
        accent: '#35D9F2',
        text: 'Độ tin cậy quan trọng hơn việc trả lời thật nhanh.',
      },
    ],
  },
  {
    index: 6,
    label: 'CHƯƠNG 6',
    title: 'JUSTICE HALL — Ánh Sáng Công Lý',
    subtitle: 'Đại sảnh Công lý Galaxy · Hội tụ năm nhân vật và mở lối vào thế giới 3D',
    startSec: 216,
    endSec: 260,
    characters: ['An', 'AURA', 'Minh', 'CITA', 'Kết Nối'],
    cues: [
      {
        startSec: 216,
        endSec: 225,
        speaker: 'An',
        role: 'Nhân vật chính',
        accent: '#38BDF8',
        text: 'Bây giờ tôi đã biết mình cần tìm hiểu điều gì và căn cứ nào cần kiểm tra.',
      },
      {
        startSec: 225,
        endSec: 232,
        speaker: 'AURA',
        role: 'Trợ lý AI Hologram',
        accent: '#35D9F2',
        text: 'Tri thức giúp con người hiểu vấn đề.',
      },
      {
        startSec: 232,
        endSec: 239,
        speaker: 'CITA',
        role: 'Chuyên gia Citation Validator',
        accent: '#34D399',
        text: 'Bằng chứng giúp con người đánh giá độ tin cậy.',
      },
      {
        startSec: 239,
        endSec: 247,
        speaker: 'An',
        role: 'Nhân vật chính',
        accent: '#38BDF8',
        text: 'Và quyết định cuối cùng vẫn thuộc về con người.',
      },
      {
        startSec: 247,
        endSec: 260,
        speaker: 'Lời dẫn',
        role: 'LEGAL AI WORLD',
        accent: '#FCD34D',
        text: 'LEGAL AI WORLD – nơi tri thức gặp gỡ công nghệ, nơi câu hỏi tìm thấy con đường đến bằng chứng, và nơi mỗi người có thêm cơ hội tiếp cận công lý.',
      },
    ],
  },
];

const VOICE_PROFILE: Record<string, { pitch: number; rate: number }> = {
  An: { pitch: 1.15, rate: 1.0 },
  AURA: { pitch: 1.05, rate: 1.02 },
  Minh: { pitch: 0.82, rate: 0.94 },
  CITA: { pitch: 0.98, rate: 1.0 },
  'Kết Nối': { pitch: 1.08, rate: 1.05 },
  'Lời dẫn': { pitch: 0.92, rate: 0.96 },
};

interface JusticeStoryIntroProps {
  onComplete: () => void;
}

export function JusticeStoryIntro({ onComplete }: JusticeStoryIntroProps) {
  const [elapsed, setElapsed] = useState(0);
  const [isPlaying, setIsPlaying] = useState(true);
  const [isMuted, setIsMuted] = useState(true);
  const [showSubtitles, setShowSubtitles] = useState(true);
  const [isExiting, setIsExiting] = useState(false);

  const lastSpokenRef = useRef<string>('');
  const audioCtxRef = useRef<AudioContext | null>(null);
  const gainNodeRef = useRef<GainNode | null>(null);
  const completedRef = useRef(false);

  const chapter = useMemo(() => {
    return (
      JUSTICE_CHAPTERS.find((c) => elapsed >= c.startSec && elapsed < c.endSec) ||
      JUSTICE_CHAPTERS[JUSTICE_CHAPTERS.length - 1]
    );
  }, [elapsed]);

  const activeCue = useMemo(() => {
    return (
      chapter.cues.find((q) => elapsed >= q.startSec && elapsed < q.endSec) ||
      chapter.cues[chapter.cues.length - 1]
    );
  }, [chapter, elapsed]);

  const isFinaleLogo = elapsed >= 247;
  const progressPct = Math.min(100, (elapsed / TOTAL_DURATION_SEC) * 100);

  // Internal 260s playback timer (never displayed numerically)
  useEffect(() => {
    if (!isPlaying || isExiting) return;
    const id = window.setInterval(() => {
      setElapsed((prev) => {
        const next = prev + 0.25;
        if (next >= TOTAL_DURATION_SEC) {
          if (!completedRef.current) {
            completedRef.current = true;
            setIsExiting(true);
            window.setTimeout(() => onComplete(), 900);
          }
          return TOTAL_DURATION_SEC;
        }
        return next;
      });
    }, 250);
    return () => window.clearInterval(id);
  }, [isPlaying, isExiting, onComplete]);

  // Subtle royalty-free Web Audio API Galaxy ambient pad when unmuted
  useEffect(() => {
    if (isMuted || !isPlaying) {
      if (gainNodeRef.current && audioCtxRef.current) {
        gainNodeRef.current.gain.setTargetAtTime(0.0001, audioCtxRef.current.currentTime, 0.25);
      }
      return;
    }
    try {
      if (!audioCtxRef.current) {
        const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
        if (!AudioCtx) return;
        const ctx = new AudioCtx();
        const masterGain = ctx.createGain();
        masterGain.gain.value = 0.035;
        masterGain.connect(ctx.destination);

        [110, 164.81, 220].forEach((freq) => {
          const osc = ctx.createOscillator();
          osc.type = 'sine';
          osc.frequency.value = freq;
          osc.connect(masterGain);
          osc.start();
        });
        audioCtxRef.current = ctx;
        gainNodeRef.current = masterGain;
      } else if (audioCtxRef.current.state === 'suspended') {
        audioCtxRef.current.resume().catch(() => {});
      }
      if (gainNodeRef.current && audioCtxRef.current) {
        gainNodeRef.current.gain.setTargetAtTime(0.035, audioCtxRef.current.currentTime, 0.35);
      }
    } catch {
      // Ignore Web Audio errors on restricted devices
    }
  }, [isMuted, isPlaying]);

  // Vietnamese narration via SpeechSynthesis with character pitch/rate differentiation
  useEffect(() => {
    if (typeof window === 'undefined' || !('speechSynthesis' in window)) return;
    if (isMuted || !isPlaying) {
      window.speechSynthesis.cancel();
      return;
    }
    const cueKey = `${chapter.index}:${activeCue.startSec}`;
    if (lastSpokenRef.current === cueKey) return;
    lastSpokenRef.current = cueKey;

    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(activeCue.text);
    const profile = VOICE_PROFILE[activeCue.speaker] || { pitch: 1, rate: 1 };
    utter.lang = 'vi-VN';
    utter.pitch = profile.pitch;
    utter.rate = profile.rate;
    window.speechSynthesis.speak(utter);
  }, [chapter.index, activeCue, isMuted, isPlaying]);

  useEffect(() => {
    return () => {
      if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
        window.speechSynthesis.cancel();
      }
      if (audioCtxRef.current) {
        audioCtxRef.current.close().catch(() => {});
      }
    };
  }, []);

  const handleSkip = () => {
    if (completedRef.current) return;
    completedRef.current = true;
    if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
      window.speechSynthesis.cancel();
    }
    setIsExiting(true);
    window.setTimeout(() => onComplete(), 450);
  };

  const handleReplay = () => {
    completedRef.current = false;
    lastSpokenRef.current = '';
    setElapsed(0);
    setIsPlaying(true);
  };

  const handleNextChapter = () => {
    const next = JUSTICE_CHAPTERS.find((c) => c.index === chapter.index + 1);
    if (next) {
      lastSpokenRef.current = '';
      setElapsed(next.startSec);
    } else {
      handleSkip();
    }
  };

  return (
    <div
      className={`fixed inset-0 z-50 flex flex-col justify-between overflow-hidden bg-[#040718] text-slate-100 transition-opacity duration-700 ${
        isExiting ? 'opacity-0' : 'opacity-100'
      }`}
    >
      {/* Real-time Galaxy Cinematic 3D Stage */}
      <JusticeStory3DStage
        chapterIndex={chapter.index}
        elapsed={elapsed}
        speaker={activeCue.speaker}
      />

      {/* Subtle Galaxy vignette overlay for text readability */}
      <div className="pointer-events-none absolute inset-0 bg-gradient-to-b from-[#040718]/70 via-transparent to-[#040718]/90" />

      {/* Top Cinematic Header — ZERO timestamps */}
      <div className="relative z-10 flex flex-wrap items-center justify-between gap-3 px-5 pt-4 md:px-8">
        <div className="flex items-center gap-2.5">
          <span className="inline-flex items-center gap-1.5 rounded-full border border-cyan-400/40 bg-[#090E2C]/80 px-3 py-1 text-xs font-semibold tracking-wider text-cyan-200 backdrop-blur-md">
            <Sparkles className="h-3.5 w-3.5 text-amber-300" />
            THE JOURNEY OF JUSTICE
          </span>
          <span className="hidden rounded-full border border-violet-400/35 bg-violet-950/60 px-3 py-1 text-xs font-medium text-violet-200 backdrop-blur-md sm:inline-flex">
            {chapter.label}
          </span>
        </div>

        <div className="flex items-center gap-2">
          {isMuted && (
            <button
              type="button"
              onClick={() => setIsMuted(false)}
              className="inline-flex items-center gap-1.5 rounded-full border border-amber-400/50 bg-amber-500/20 px-3 py-1.5 text-xs font-semibold text-amber-200 backdrop-blur-md transition hover:bg-amber-500/30"
            >
              <Volume2 className="h-3.5 w-3.5" />
              Bật âm thanh
            </button>
          )}
          <button
            type="button"
            onClick={handleSkip}
            className="inline-flex items-center gap-1.5 rounded-full border border-white/20 bg-[#090E2C]/80 px-3.5 py-1.5 text-xs font-medium text-slate-200 backdrop-blur-md transition hover:border-cyan-400/50 hover:text-white"
          >
            <SkipForward className="h-3.5 w-3.5" />
            Vào Thế giới 3D
          </button>
        </div>
      </div>

      {/* Center Cinematic Chapter Title & Finale Logo — ZERO timestamps */}
      <div className="pointer-events-none relative z-10 mx-auto flex max-w-3xl flex-col items-center px-6 text-center">
        {isFinaleLogo ? (
          <div className="rounded-3xl border border-amber-400/40 bg-[#040718]/75 px-8 py-6 shadow-[0_0_60px_rgba(245,158,11,0.25)] backdrop-blur-md">
            <p className="text-xs font-semibold uppercase tracking-[0.35em] text-cyan-300">
              HÀNH TRÌNH KHÁM PHÁ CÔNG LÝ
            </p>
            <h1 className="mt-2 bg-gradient-to-r from-amber-200 via-cyan-200 to-violet-300 bg-clip-text text-3xl font-extrabold tracking-wider text-transparent sm:text-5xl">
              LEGAL AI WORLD
            </h1>
            <p className="mt-2 text-xs text-slate-300 sm:text-sm">
              Đang mở Cánh Cổng Công Lý — Justice Gate
            </p>
          </div>
        ) : (
          <div className="rounded-2xl border border-white/10 bg-[#040718]/45 px-5 py-3 backdrop-blur-sm">
            <p className="text-[11px] font-semibold uppercase tracking-[0.28em] text-amber-300/90">
              {chapter.label}
            </p>
            <h2 className="mt-1 bg-gradient-to-r from-white via-cyan-100 to-violet-200 bg-clip-text text-xl font-bold text-transparent sm:text-3xl">
              {chapter.title}
            </h2>
            <p className="mt-1 text-xs text-slate-300 sm:text-sm">{chapter.subtitle}</p>
          </div>
        )}
      </div>

      {/* Bottom Subtitle & Graphical Controls — ZERO timestamps */}
      <div className="relative z-10 mx-auto w-full max-w-4xl px-4 pb-5 md:px-8">
        {/* Active Characters Strip */}
        <div className="mb-2.5 flex flex-wrap items-center justify-center gap-2">
          {chapter.characters.map((charName) => {
            const isSpeaking = activeCue.speaker === charName;
            return (
              <span
                key={charName}
                className={`rounded-full border px-3 py-0.5 text-xs font-semibold transition ${
                  isSpeaking
                    ? 'border-cyan-300 bg-cyan-500/25 text-white shadow-[0_0_14px_rgba(6,182,212,0.5)]'
                    : 'border-white/15 bg-[#090E2C]/70 text-slate-300'
                }`}
              >
                {charName}
              </span>
            );
          })}
        </div>

        {/* Synchronized Vietnamese Subtitle Box */}
        {showSubtitles && (
          <div className="mb-3 rounded-2xl border border-cyan-400/25 bg-[#040718]/85 px-5 py-3.5 text-center shadow-2xl backdrop-blur-md">
            <div className="mb-1 flex items-center justify-center gap-2">
              <span
                className="text-xs font-bold uppercase tracking-wider"
                style={{ color: activeCue.accent }}
              >
                {activeCue.speaker}
              </span>
              <span className="text-[11px] text-slate-400">· {activeCue.role}</span>
            </div>
            <p className="text-sm font-medium leading-relaxed text-white sm:text-base">
              “{activeCue.text}”
            </p>
          </div>
        )}

        {/* Graphical Progress Bar (NO numeric timestamps) */}
        <div className="mb-3">
          <div
            role="slider"
            aria-label="Tiến trình câu chuyện"
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={Math.round(progressPct)}
            tabIndex={0}
            onClick={(e) => {
              const rect = e.currentTarget.getBoundingClientRect();
              const ratio = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
              lastSpokenRef.current = '';
              setElapsed(ratio * TOTAL_DURATION_SEC);
            }}
            className="h-2 w-full cursor-pointer overflow-hidden rounded-full bg-white/15"
          >
            <div
              className="h-full rounded-full bg-gradient-to-r from-cyan-400 via-violet-400 to-amber-300 transition-all duration-200"
              style={{ width: `${progressPct}%` }}
            />
          </div>
        </div>

        {/* Controls & 6-Chapter Selector (NO timestamps) */}
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-1.5">
            <button
              type="button"
              onClick={() => setIsPlaying((p) => !p)}
              className="inline-flex items-center gap-1.5 rounded-xl border border-white/15 bg-[#090E2C]/85 px-3 py-1.5 text-xs font-medium text-white hover:border-cyan-400/50"
            >
              {isPlaying ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
              {isPlaying ? 'Tạm dừng' : 'Phát'}
            </button>
            <button
              type="button"
              onClick={() => setIsMuted((m) => !m)}
              className="inline-flex items-center gap-1.5 rounded-xl border border-white/15 bg-[#090E2C]/85 px-3 py-1.5 text-xs font-medium text-white hover:border-cyan-400/50"
              title={isMuted ? 'Bật âm thanh' : 'Tắt âm thanh'}
            >
              {isMuted ? <VolumeX className="h-3.5 w-3.5 text-amber-300" /> : <Volume2 className="h-3.5 w-3.5 text-cyan-300" />}
            </button>
            <button
              type="button"
              onClick={() => setShowSubtitles((s) => !s)}
              className={`inline-flex items-center gap-1.5 rounded-xl border px-3 py-1.5 text-xs font-medium ${
                showSubtitles
                  ? 'border-cyan-400/50 bg-cyan-500/20 text-cyan-200'
                  : 'border-white/15 bg-[#090E2C]/85 text-slate-400'
              }`}
              title="Bật/tắt phụ đề"
            >
              <Subtitles className="h-3.5 w-3.5" />
            </button>
            <button
              type="button"
              onClick={handleReplay}
              className="inline-flex items-center gap-1.5 rounded-xl border border-white/15 bg-[#090E2C]/85 px-3 py-1.5 text-xs font-medium text-slate-200 hover:border-cyan-400/50"
              title="Xem lại từ đầu"
            >
              <RotateCcw className="h-3.5 w-3.5" />
            </button>
          </div>

          <div className="flex flex-wrap items-center gap-1">
            {JUSTICE_CHAPTERS.map((c) => (
              <button
                key={c.index}
                type="button"
                onClick={() => {
                  lastSpokenRef.current = '';
                  setElapsed(c.startSec);
                }}
                className={`rounded-lg px-2.5 py-1 text-[11px] font-semibold transition ${
                  c.index === chapter.index
                    ? 'bg-gradient-to-r from-cyan-500/40 to-violet-500/40 text-white ring-1 ring-cyan-300/60'
                    : 'bg-[#090E2C]/75 text-slate-400 hover:text-white'
                }`}
              >
                Ch.{c.index}
              </button>
            ))}
            <button
              type="button"
              onClick={handleNextChapter}
              className="ml-1 inline-flex items-center gap-1 rounded-xl border border-amber-400/40 bg-amber-500/20 px-3 py-1.5 text-xs font-semibold text-amber-200 hover:bg-amber-500/30"
            >
              {chapter.index < 6 ? `Chương ${chapter.index + 1}` : 'Vào Justice Gate'}
              <ChevronRight className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
