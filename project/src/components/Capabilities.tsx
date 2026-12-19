import {
  MessageSquareText,
  Captions,
  Crosshair,
  GitCompareArrows,
  Blend,
  BrainCircuit,
  ArrowUpRight,
} from 'lucide-react';
import { CAPABILITIES } from '@/data/capabilities';
import type { Capability } from '@/data/capabilities';

const ICONS: Record<string, React.ComponentType<{ className?: string }>> = {
  MessageSquareText,
  Captions,
  Crosshair,
  GitCompareArrows,
  Blend,
  BrainCircuit,
};

function CapabilityCard({ cap, index }: { cap: Capability; index: number }) {
  const Icon = ICONS[cap.icon] ?? BrainCircuit;
  return (
    <div
      className="group relative glass rounded-2xl p-6 card-hover animate-fade-up"
      style={{ animationDelay: `${index * 80}ms` }}
    >
      <div className="absolute top-6 right-6 opacity-0 group-hover:opacity-100 transition-opacity">
        <ArrowUpRight className="w-4 h-4 text-cyan-400" />
      </div>

      <div className="w-11 h-11 rounded-xl bg-gradient-to-br from-cyan-500/20 to-teal-500/10 border border-cyan-500/20 flex items-center justify-center mb-5">
        <Icon className="w-5 h-5 text-cyan-400" />
      </div>

      <div className="text-[10px] font-mono uppercase tracking-wider text-cyan-400 mb-2">
        {cap.task.replace(/_/g, ' ')}
      </div>
      <h3 className="font-display text-xl font-semibold text-white mb-1.5">{cap.title}</h3>
      <p className="text-sm text-cyan-300/80 mb-4">{cap.tagline}</p>
      <p className="text-sm text-ink-300 leading-relaxed mb-5">{cap.description}</p>

      <div className="space-y-2 mb-5">
        <div className="flex items-center gap-2 text-xs">
          <span className="text-ink-400 uppercase tracking-wider w-16 shrink-0">Inputs</span>
          <span className="text-ink-200">{cap.inputs}</span>
        </div>
        <div className="flex items-center gap-2 text-xs">
          <span className="text-ink-400 uppercase tracking-wider w-16 shrink-0">Models</span>
          <span className="text-ink-200">{cap.models.join(' · ')}</span>
        </div>
      </div>

      {/* mini flow */}
      <div className="pt-4 border-t border-white/5">
        <div className="flex items-center gap-1">
          {cap.flow.map((step, i) => (
            <div key={i} className="flex items-center gap-1 flex-1 min-w-0">
              <div className="flex-1 min-w-0">
                <div className="h-1 rounded-full bg-gradient-to-r from-cyan-500 to-teal-500 opacity-60 group-hover:opacity-100 transition-opacity" />
                <div className="mt-1.5 text-[10px] text-ink-400 truncate">{step.label}</div>
              </div>
              {i < cap.flow.length - 1 && (
                <div className="w-2 h-px bg-white/10 shrink-0" />
              )}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

export default function Capabilities() {
  return (
    <section id="capabilities" className="relative py-24">
      <div className="section-pad">
        <div className="max-w-2xl mb-14">
          <div className="text-xs font-mono uppercase tracking-wider text-cyan-400 mb-3">
            Capabilities
          </div>
          <h2 className="font-display text-3xl md:text-4xl font-bold text-white tracking-tight">
            One platform, five specialist workflows
          </h2>
          <p className="mt-4 text-ink-300 leading-relaxed">
            Each capability is backed by a dedicated remote-sensing model with its own loading,
            inference, and evidence pipeline. An agentic controller routes your query to the
            right one.
          </p>
        </div>

        <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-5">
          {CAPABILITIES.map((cap, i) => (
            <CapabilityCard key={cap.id} cap={cap} index={i} />
          ))}
        </div>
      </div>
    </section>
  );
}
