'use client';

import { useEffect, useRef, useState } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import {
  Captions,
  Compass,
  Cpu,
  Database,
  Film,
  Maximize2,
  Minimize2,
  Pause,
  Play,
  PlayCircle,
  ShieldCheck,
  X,
} from 'lucide-react';
import { VIDEOS, type VideoId } from '../../data/worldData';

interface VideoShowcaseModalProps {
  videoId: VideoId | null;
  documentsCount?: number;
  totalChunks?: number;
  onSelectVideo: (videoId: VideoId) => void;
  onClose: () => void;
}

function getVideoThumbnailIcon(id: VideoId) {
  switch (id) {
    case 'video-01':
      return Compass;
    case 'video-02':
      return Database;
    case 'video-03':
      return Cpu;
    case 'video-04':
      return ShieldCheck;
    case 'video-05':
    default:
      return PlayCircle;
  }
}

export function VideoShowcaseModal({
  videoId,
  documentsCount,
  totalChunks,
  onSelectVideo,
  onClose,
}: VideoShowcaseModalProps) {
  const video = VIDEOS.find((v) => v.id === videoId) || null;
  const stageRef = useRef<HTMLDivElement | null>(null);
  const videoElRef = useRef<HTMLVideoElement | null>(null);

  const [playing, setPlaying] = useState(true);
  const [showSubtitles, setShowSubtitles] = useState(true);
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [progress, setProgress] = useState(0); // 0..100

  useEffect(() => {
    setProgress(0);
    setPlaying(Boolean(videoId));
  }, [videoId]);

  useEffect(() => {
    if (!video || video.videoSrc || !playing) return;
    const timer = setInterval(() => {
      setProgress((prev) => {
        if (prev >= 100) {
          setPlaying(false);
          return 100;
        }
        return Math.min(100, prev + 0.8);
      });
    }, 160);
    return () => clearInterval(timer);
  }, [video, playing]);

  useEffect(() => {
    function onFsChange() {
      setIsFullscreen(Boolean(document.fullscreenElement));
    }
    document.addEventListener('fullscreenchange', onFsChange);
    return () => document.removeEventListener('fullscreenchange', onFsChange);
  }, []);

  if (!video) return null;

  const beatCount = video.beats.length;
  const activeBeatIndex = Math.min(beatCount - 1, Math.floor((progress / 100) * beatCount));
  const rawBeat = video.beats[activeBeatIndex] || video.beats[0];
  const currentBeat =
    documentsCount && totalChunks
      ? {
          ...rawBeat,
          caption: rawBeat.caption.replace(
            /Supabase\s+\d+\s+văn bản\s*\/\s*[\d.,]+\s+chunks/i,
            `Supabase ${documentsCount} văn bản / ${totalChunks.toLocaleString('vi-VN')} chunks`
          ),
        }
      : rawBeat;
  const HeroIcon = getVideoThumbnailIcon(video.id);

  function toggleFullscreen() {
    const el = stageRef.current;
    if (!el) return;
    if (document.fullscreenElement) {
      document.exitFullscreen?.();
    } else {
      el.requestFullscreen?.();
    }
  }

  function handlePlayPause() {
    if (video?.videoSrc && videoElRef.current) {
      if (videoElRef.current.paused) {
        videoElRef.current.play();
        setPlaying(true);
      } else {
        videoElRef.current.pause();
        setPlaying(false);
      }
      return;
    }
    if (progress >= 100) setProgress(0);
    setPlaying((p) => !p);
  }

  return (
    <AnimatePresence>
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        exit={{ opacity: 0 }}
        onClick={(e) => {
          if (e.target === e.currentTarget) onClose();
        }}
        className="fixed inset-0 z-50 bg-[#080B1E]/90 backdrop-blur-md flex items-center justify-center p-3 sm:p-6"
      >
        <motion.div
          initial={{ scale: 0.96, opacity: 0, y: 12 }}
          animate={{ scale: 1, opacity: 1, y: 0 }}
          exit={{ scale: 0.96, opacity: 0 }}
          className="w-full max-w-5xl max-h-[94vh] overflow-y-auto glass-panel rounded-2xl border border-[#35D9F2]/35"
        >
          {/* Header */}
          <div className="px-5 py-4 border-b border-blue-400/20 flex items-center justify-between gap-3">
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <span className="px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-cyan-500/20 text-[#35D9F2] border border-cyan-400/40">
                  {video.code}
                </span>
                <span className="px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-[#D6B36A]/20 text-[#F4DDA8] border border-[#D6B36A]/45">
                  {video.videoSrc ? 'VIDEO SẴN SÀNG' : video.badge}
                </span>
                <span className="text-[11px] text-slate-400">Thời lượng dự kiến: {video.duration}</span>
              </div>
              <h3 className="text-base sm:text-lg font-extrabold text-white mt-1 truncate">{video.title}</h3>
            </div>
            <button
              type="button"
              onClick={onClose}
              aria-label="Đóng màn hình video"
              className="p-2 rounded-xl text-slate-300 hover:text-white hover:bg-white/10 transition shrink-0"
              title="Đóng màn hình video"
            >
              <X className="w-5 h-5" />
            </button>
          </div>

          {/* Stage Player: Real MP4 when available, honest VIDEO COMING SOON storyboard otherwise */}
          <div
            ref={stageRef}
            className="relative aspect-video max-h-[52vh] overflow-hidden bg-[#080B1E] flex flex-col justify-between"
            style={{
              background: `radial-gradient(circle at 25% 25%, ${video.accentTo}55 0%, transparent 50%), linear-gradient(135deg, ${video.accentFrom} 0%, #080B1E 100%)`,
            }}
          >
            {video.videoSrc ? (
              <video
                ref={videoElRef}
                src={video.videoSrc}
                className="absolute inset-0 w-full h-full object-contain bg-black"
                playsInline
                onPlay={() => setPlaying(true)}
                onPause={() => setPlaying(false)}
                onTimeUpdate={() => {
                  const el = videoElRef.current;
                  if (el && el.duration) {
                    setProgress((el.currentTime / el.duration) * 100);
                  }
                }}
              />
            ) : (
              <>
                <div className="relative z-10 p-5 flex items-center justify-between gap-2">
                  <div className="px-3 py-1.5 rounded-xl bg-[#080B1E]/80 border border-cyan-400/35 text-xs font-bold text-[#35D9F2] flex items-center gap-2">
                    <Film className="w-4 h-4" />
                    <span>{currentBeat.title}</span>
                  </div>
                  <div className="px-3 py-1.5 rounded-xl bg-[#D6B36A]/20 border border-[#D6B36A]/60 text-[11px] font-extrabold tracking-wider text-[#F4DDA8]">
                    VIDEO COMING SOON
                  </div>
                </div>

                {/* Custom Visual Thumbnail & Storyboard Stage */}
                <div className="relative z-10 px-6 sm:px-12 flex flex-col items-center text-center my-auto space-y-4">
                  <div className="w-20 h-20 rounded-2xl bg-[#160E33]/90 border border-[#35D9F2]/50 flex items-center justify-center shadow-cyanGlow">
                    <HeroIcon className={`w-10 h-10 text-[#35D9F2] ${playing ? 'animate-pulse' : ''}`} />
                  </div>
                  <div className="max-w-2xl space-y-2">
                    <div className="text-xs font-bold uppercase tracking-widest text-[#D6B36A]">
                      {video.subtitle}
                    </div>
                    <p className="text-sm sm:text-base text-slate-200 leading-relaxed">{video.summary}</p>
                    <p className="text-[11px] text-cyan-200/80">
                      VIDEO COMING SOON — Chưa gắn tệp video thực tế; đang hiển thị bản xem trước phân cảnh kèm phụ đề tiếng Việt.
                    </p>
                  </div>
                </div>
              </>
            )}

            {/* Vietnamese Subtitles Overlay */}
            <div className="relative z-10 px-4 pb-16 flex justify-center mt-auto">
              {showSubtitles && (
                <div className="max-w-3xl w-full px-4 py-2.5 rounded-xl bg-[#080B1E]/90 border border-cyan-400/35 text-center text-xs sm:text-sm text-white shadow-xl">
                  <span className="text-[#35D9F2] font-bold mr-1.5">[{currentBeat.speaker}]:</span>
                  <span>{currentBeat.caption}</span>
                </div>
              )}
            </div>

            {/* Controls Bar */}
            <div className="relative z-20 px-4 py-3 bg-gradient-to-t from-[#080B1E] via-[#080B1E]/90 to-transparent flex items-center gap-3">
              <button
                type="button"
                onClick={handlePlayPause}
                className="p-2 rounded-xl bg-[#35D9F2] hover:bg-cyan-300 text-[#080B1E] font-bold transition"
                title={playing ? 'Tạm dừng' : 'Phát'}
              >
                {playing ? <Pause className="w-4 h-4" /> : <Play className="w-4 h-4" />}
              </button>

              <input
                type="range"
                min={0}
                max={100}
                value={Math.round(progress)}
                onChange={(e) => {
                  const val = Number(e.target.value);
                  setProgress(val);
                  if (video.videoSrc && videoElRef.current && videoElRef.current.duration) {
                    videoElRef.current.currentTime = (val / 100) * videoElRef.current.duration;
                  }
                }}
                className="flex-1 accent-[#35D9F2] cursor-pointer"
                aria-label="Tiến độ video"
              />

              <span className="text-[11px] font-mono text-slate-300 tabular-nums shrink-0">
                {currentBeat.time} / {video.duration}
              </span>

              <button
                type="button"
                onClick={() => setShowSubtitles((s) => !s)}
                className={`px-2.5 py-1.5 rounded-lg text-[11px] font-bold border flex items-center gap-1 transition ${
                  showSubtitles
                    ? 'bg-cyan-500/25 border-cyan-300 text-cyan-100'
                    : 'bg-white/10 border-white/15 text-slate-400'
                }`}
              >
                <Captions className="w-3.5 h-3.5" />
                <span>Phụ đề VI</span>
              </button>

              <button
                type="button"
                onClick={toggleFullscreen}
                className="p-2 rounded-lg bg-white/10 hover:bg-white/20 text-white transition"
                title="Toàn màn hình"
              >
                {isFullscreen ? <Minimize2 className="w-4 h-4" /> : <Maximize2 className="w-4 h-4" />}
              </button>
            </div>
          </div>

          {/* Storyboard Beats & 5-Video Selector with Individual Thumbnails */}
          <div className="p-4 sm:p-5 space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
              {video.beats.map((b, idx) => {
                const active = idx === activeBeatIndex;
                return (
                  <button
                    key={b.time}
                    type="button"
                    onClick={() => {
                      setProgress((idx / beatCount) * 100 + 1);
                      setPlaying(true);
                    }}
                    className={`text-left p-3 rounded-xl border transition ${
                      active
                        ? 'bg-[#8B5CF6]/25 border-[#35D9F2] text-white'
                        : 'bg-[#100C2A]/80 border-blue-400/20 text-slate-300 hover:border-blue-400/50'
                    }`}
                  >
                    <div className="text-[10px] font-bold text-[#35D9F2]">
                      {b.time} · {b.speaker}
                    </div>
                    <div className="text-xs font-semibold mt-0.5">{b.title}</div>
                  </button>
                );
              })}
            </div>

            <div className="pt-3 border-t border-blue-400/20">
              <div className="text-[11px] font-bold uppercase tracking-wider text-slate-400 mb-2">
                Danh sách {VIDEOS.length} Video Minh họa Hệ thống
              </div>
              <div className="grid grid-cols-2 sm:grid-cols-5 gap-2">
                {VIDEOS.map((item) => {
                  const active = item.id === video.id;
                  const ThumbIcon = getVideoThumbnailIcon(item.id);
                  return (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => onSelectVideo(item.id)}
                      className={`p-2.5 rounded-xl text-left border transition ${
                        active
                          ? 'bg-[#8B5CF6]/30 border-[#35D9F2] text-white'
                          : 'bg-[#100C2A]/70 border-blue-400/20 text-slate-300 hover:border-blue-400/50'
                      }`}
                    >
                      <div
                        className="h-14 rounded-lg mb-2 p-2 flex flex-col justify-between text-[9px] font-bold text-white border border-white/15"
                        style={{ background: `linear-gradient(135deg, ${item.accentFrom}, ${item.accentTo})` }}
                      >
                        <div className="flex items-center justify-between">
                          <span>{item.code}</span>
                          <span>{item.duration}</span>
                        </div>
                        <div className="flex items-center justify-between">
                          <ThumbIcon className="w-4 h-4 text-white/90" />
                          <span className="px-1.5 py-0.5 rounded bg-black/35 text-[8px]">
                            {item.videoSrc ? 'READY' : 'COMING SOON'}
                          </span>
                        </div>
                      </div>
                      <div className="text-[11px] font-semibold line-clamp-2 leading-snug">
                        {item.title.split('—')[0].trim()}
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>
          </div>
        </motion.div>
      </motion.div>
    </AnimatePresence>
  );
}
