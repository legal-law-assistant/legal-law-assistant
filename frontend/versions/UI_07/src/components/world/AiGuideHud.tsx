'use client';

import { Bot, ChevronDown } from 'lucide-react';
import { AI_GUIDE_TOPICS, type AgentAnimationState, type ZoneId } from '../../data/worldData';

interface AiGuideHudProps {
  open: boolean;
  title: string;
  text: string;
  animation: AgentAnimationState;
  onToggleOpen: (open: boolean) => void;
  onSelectTopic: (topic: keyof typeof AI_GUIDE_TOPICS, targetZone?: ZoneId) => void;
  onPreviewAnimation: (anim: AgentAnimationState) => void;
}

const ANIM_LABELS: Record<AgentAnimationState, string> = {
  idle: 'Idle · Sẵn sàng',
  greeting: 'Greeting · Chào đón',
  pointing: 'Pointing · Chỉ dẫn',
  walking: 'Walking · Di chuyển',
  explaining: 'Explaining · Giải thích',
};

const ANIM_PILLS: Array<{ id: AgentAnimationState; label: string }> = [
  { id: 'idle', label: 'Idle' },
  { id: 'greeting', label: 'Greeting' },
  { id: 'pointing', label: 'Pointing' },
  { id: 'walking', label: 'Walking' },
  { id: 'explaining', label: 'Explaining' },
];

export function AiGuideHud({
  open,
  title,
  text,
  animation,
  onToggleOpen,
  onSelectTopic,
  onPreviewAnimation,
}: AiGuideHudProps) {
  if (!open) {
    return (
      <button
        type="button"
        onClick={() => onToggleOpen(true)}
        className="glass-panel px-3.5 py-2.5 rounded-2xl flex items-center gap-2.5 text-xs font-semibold text-white hover:border-[#22D3EE] transition"
      >
        <span className="w-7 h-7 rounded-full bg-gradient-to-br from-[#2563EB] to-[#22D3EE] flex items-center justify-center font-bold shadow-cyanGlow">
          AI
        </span>
        <span>Mở AI Guide 3D</span>
      </button>
    );
  }

  return (
    <div className="glass-panel rounded-2xl p-3.5 w-[355px] sm:w-[405px] max-w-[92vw] border border-[#22D3EE]/35 space-y-2.5">
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-center gap-2.5 min-w-0">
          <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-[#2563EB] to-[#22D3EE] text-white flex items-center justify-center shrink-0 shadow-cyanGlow">
            <Bot className="w-5 h-5" />
          </div>
          <div className="min-w-0">
            <div className="text-xs font-bold text-white truncate">{title}</div>
            <span className="inline-flex items-center gap-1.5 text-[10px] font-semibold text-[#22D3EE]">
              <span className="w-1.5 h-1.5 rounded-full bg-[#22D3EE] animate-pulse" />
              {ANIM_LABELS[animation]}
            </span>
          </div>
        </div>
        <button
          type="button"
          onClick={() => onToggleOpen(false)}
          className="p-1 rounded-lg text-slate-400 hover:text-white hover:bg-white/10"
          title="Thu gọn"
        >
          <ChevronDown className="w-4 h-4" />
        </button>
      </div>

      <p className="text-xs leading-relaxed text-slate-200">{text}</p>

      <div className="flex flex-wrap gap-1.5">
        {(
          [
            ['welcome', 'Tổng quan', 'overview'],
            ['rag', 'RAG là gì?', 'rag'],
            ['agent', 'AI Agent?', 'agent'],
            ['validator', 'Validator?', 'validator'],
          ] as const
        ).map(([key, label, targetZone]) => (
          <button
            key={key}
            type="button"
            onClick={() => onSelectTopic(key, targetZone)}
            className="px-2.5 py-1 rounded-lg text-[11px] font-semibold bg-[#0A1D42]/90 hover:bg-[#2563EB]/35 text-cyan-200 border border-blue-400/25 transition"
          >
            {label}
          </button>
        ))}
      </div>

      <div className="pt-1.5 border-t border-blue-400/15 flex flex-wrap items-center gap-1">
        <span className="text-[9px] font-bold uppercase tracking-wider text-slate-400 mr-1">
          Animation:
        </span>
        {ANIM_PILLS.map((item) => {
          const active = animation === item.id;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => onPreviewAnimation(item.id)}
              className={`px-2 py-0.5 rounded-md text-[10px] font-semibold border transition ${
                active
                  ? 'bg-[#22D3EE]/25 border-[#22D3EE] text-white'
                  : 'bg-[#040B1A]/75 border-white/10 text-slate-400 hover:text-slate-200'
              }`}
            >
              {item.label}
            </button>
          );
        })}
      </div>
    </div>
  );
}
