'use client';

import { motion } from 'framer-motion';
import {
  BookOpen,
  Compass,
  Cpu,
  Database,
  Film,
  Landmark,
  MessageSquare,
  PlayCircle,
  ShieldCheck,
} from 'lucide-react';
import { LEGAL_DOMAINS, ZONES, type VideoId, type ZoneId } from '../../data/worldData';

interface Campus2DFallbackProps {
  activeZone: ZoneId;
  selectedDomainId: string;
  onSelectZone: (zoneId: ZoneId) => void;
  onSelectDomain: (domainId: string) => void;
  onOpenVideo: (videoId: VideoId) => void;
  onOpenApp: () => void;
}

const ZONE_CARDS: Array<{
  id: ZoneId;
  icon: typeof Compass;
  positionClass: string;
}> = [
  { id: 'arena', icon: PlayCircle, positionClass: 'lg:col-start-2 lg:row-start-1' },
  { id: 'discovery', icon: Compass, positionClass: 'lg:col-start-1 lg:row-start-2' },
  { id: 'overview', icon: Landmark, positionClass: 'lg:col-start-2 lg:row-start-2' },
  { id: 'rag', icon: Database, positionClass: 'lg:col-start-3 lg:row-start-2' },
  { id: 'validator', icon: ShieldCheck, positionClass: 'lg:col-start-1 lg:row-start-3' },
  { id: 'agent', icon: Cpu, positionClass: 'lg:col-start-3 lg:row-start-3' },
];

export function Campus2DFallback({
  activeZone,
  selectedDomainId,
  onSelectZone,
  onSelectDomain,
  onOpenVideo,
  onOpenApp,
}: Campus2DFallbackProps) {
  return (
    <div className="w-full h-full overflow-y-auto world-backdrop pt-20 pb-24 px-4 sm:px-8">
      <div className="max-w-6xl mx-auto space-y-6">
        <div className="glass-panel rounded-2xl p-5 flex flex-wrap items-center justify-between gap-4">
          <div>
            <div className="text-[11px] font-bold uppercase tracking-wider text-[#22D3EE]">
              Chế độ Bản đồ Campus 2D (Fallback Mode)
            </div>
            <h2 className="text-lg sm:text-xl font-extrabold text-white mt-0.5">
              Bản đồ Kiến trúc LEGAL AI WORLD
            </h2>
            <p className="text-xs text-slate-300 mt-1">
              Tối ưu cho thiết bị cấu hình trung bình hoặc trình duyệt không bật WebGL — toàn bộ chức năng vẫn kết nối đầy đủ.
            </p>
          </div>
          <button
            type="button"
            onClick={onOpenApp}
            className="px-4 py-2.5 rounded-xl text-xs font-bold bg-gradient-to-r from-[#2563EB] to-[#06B6D4] text-white shadow-cyanGlow flex items-center gap-2 hover:brightness-110 transition"
          >
            <MessageSquare className="w-4 h-4" />
            <span>Mở Giao diện Tra cứu Pháp luật</span>
          </button>
        </div>

        {/* 2D Campus Spatial Grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {ZONE_CARDS.map(({ id, icon: Icon, positionClass }) => {
            const z = ZONES[id];
            const isActive = activeZone === id;
            return (
              <motion.div
                key={id}
                whileHover={{ y: -3 }}
                onClick={() => onSelectZone(id)}
                className={`cursor-pointer glass-panel rounded-2xl p-5 transition border ${positionClass} ${
                  isActive
                    ? 'border-[#22D3EE] ring-2 ring-[#22D3EE]/30 shadow-cyanGlow'
                    : 'border-blue-400/25 hover:border-[#22D3EE]/60'
                }`}
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="flex items-center gap-3">
                    <div
                      className="w-10 h-10 rounded-xl flex items-center justify-center border border-white/15 shrink-0"
                      style={{ backgroundColor: `${z.color}25`, color: z.color }}
                    >
                      <Icon className="w-5 h-5" />
                    </div>
                    <div>
                      <div className="text-[10px] font-bold tracking-wider text-[#22D3EE]">{z.code}</div>
                      <h3 className="text-sm font-bold text-white">{z.name}</h3>
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      onOpenVideo(z.videoId);
                    }}
                    className="px-2.5 py-1 rounded-lg text-[10px] font-semibold bg-cyan-500/15 text-cyan-200 border border-cyan-400/35 hover:bg-cyan-500/25 flex items-center gap-1"
                  >
                    <Film className="w-3 h-3" />
                    <span>Video</span>
                  </button>
                </div>
                <div className="mt-3 text-xs font-semibold text-blue-100">{z.viTitle}</div>
                <p className="mt-1 text-[11px] text-slate-300 leading-relaxed">{z.subtitle}</p>
              </motion.div>
            );
          })}
        </div>

        {/* 11 Legal Discovery Domains Quick Grid */}
        <div className="glass-panel rounded-2xl p-5 space-y-3">
          <div className="flex items-center gap-2 text-xs font-bold text-[#D4AF37] uppercase tracking-wider">
            <BookOpen className="w-4 h-4" />
            <span>Khu vực 01 · 11 Lĩnh vực Pháp luật (Legal Discovery)</span>
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-2.5">
            {LEGAL_DOMAINS.map((dom) => {
              const selected = selectedDomainId === dom.id;
              return (
                <button
                  key={dom.id}
                  type="button"
                  onClick={() => onSelectDomain(dom.id)}
                  className={`text-left px-3 py-2.5 rounded-xl border transition ${
                    selected
                      ? 'bg-[#2563EB]/30 border-[#22D3EE] text-white shadow-cyanGlow'
                      : 'bg-[#06122B]/70 border-blue-400/20 text-slate-200 hover:border-[#22D3EE]/50'
                  }`}
                >
                  <div className="flex items-center gap-2">
                    <span className="w-2.5 h-2.5 rounded-full shrink-0" style={{ backgroundColor: dom.color }} />
                    <span className="text-xs font-bold truncate">{dom.name}</span>
                  </div>
                  <div className="text-[10px] text-slate-400 mt-1 line-clamp-1">{dom.corpusNote}</div>
                </button>
              );
            })}
          </div>
        </div>
      </div>
    </div>
  );
}
