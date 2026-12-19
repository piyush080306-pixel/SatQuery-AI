import { AnimatePresence, motion } from "framer-motion";
import {
  BrainCircuit,
  CheckCircle2,
  CircleDashed,
  Clock,
  Cpu,
  GitBranch,
  Loader2,
  ShieldAlert,
  XCircle,
} from "lucide-react";
import type { ExecutionStep, ExecutionTraceRead } from "../../types/api";
import { executionStatusMeta, type Tone } from "../../utils/status";
import { cn } from "../../utils/cn";
import { Badge } from "../common/Badge";
import { formatDuration } from "../../utils/format";
import { EmptyState } from "../common/Feedback";

const TOOL_ICON: Record<string, typeof Cpu> = {
  query_analyzer: BrainCircuit,
  task_classifier: GitBranch,
  workflow_planner: GitBranch,
  metadata_validator: ShieldAlert,
  image_alignment: GitBranch,
  model_selector: Cpu,
  evidence_validator: ShieldAlert,
};

function statusIcon(status: string) {
  switch (status) {
    case "COMPLETED":
      return <CheckCircle2 className="size-4 text-emerald-signal" />;
    case "RUNNING":
      return <Loader2 className="size-4 animate-spin text-cyan-signal" />;
    case "FAILED":
      return <XCircle className="size-4 text-rose-alert" />;
    case "UNAVAILABLE":
      return <ShieldAlert className="size-4 text-amber-tactical" />;
    default:
      return <CircleDashed className="size-4 text-ink-500" />;
  }
}

function StepRow({ step, index }: { step: ExecutionStep; index: number }) {
  const meta = executionStatusMeta(step.status);
  const Icon = TOOL_ICON[step.tool] ?? Cpu;
  return (
    <motion.li
      initial={{ opacity: 0, x: -8 }}
      animate={{ opacity: 1, x: 0 }}
      transition={{ delay: index * 0.06, duration: 0.28, ease: "easeOut" }}
      className="relative flex gap-3 pb-4 last:pb-0"
    >
      <span className="absolute left-[13px] top-7 h-[calc(100%-1.5rem)] w-px bg-ink-500/20 last:hidden" />
      <span className="relative z-[1] grid size-7 shrink-0 place-items-center rounded-full border border-ink-500/25 bg-obsidian-800">
        {statusIcon(step.status)}
      </span>
      <div className="min-w-0 flex-1 rounded-lg border border-ink-500/15 bg-white/[0.02] px-3 py-2">
        <div className="flex items-center justify-between gap-2">
          <div className="flex min-w-0 items-center gap-2">
            <Icon className="size-3.5 shrink-0 text-ink-400" />
            <span className="truncate font-mono text-xs text-ink-100">{step.tool}</span>
          </div>
          <div className="flex shrink-0 items-center gap-2">
            {step.duration_ms !== null && (
              <span className="inline-flex items-center gap-1 text-[10px] text-ink-500">
                <Clock className="size-3" />
                {formatDuration(step.duration_ms)}
              </span>
            )}
            <Badge tone={meta.tone as Tone}>{meta.label}</Badge>
          </div>
        </div>
        {step.detail && <p className="mt-1 truncate text-[11px] text-ink-400">{step.detail}</p>}
        {step.warnings.length > 0 && (
          <ul className="mt-1.5 space-y-0.5">
            {step.warnings.map((warning, i) => (
              <li key={i} className="flex items-start gap-1.5 text-[11px] text-amber-tactical/90">
                <ShieldAlert className="mt-0.5 size-3 shrink-0" />
                <span>{warning}</span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </motion.li>
  );
}

interface ExecutionTraceProps {
  trace: ExecutionTraceRead | null;
  running?: boolean;
  className?: string;
}

/** Sticky, animated, auditable execution-trace timeline. */
export function ExecutionTracePanel({ trace, running, className }: ExecutionTraceProps) {
  return (
    <div className={cn("flex h-full flex-col", className)}>
      <div className="flex items-center justify-between border-b border-ink-500/15 px-4 py-2.5">
        <div className="flex items-center gap-2">
          <GitBranch className="size-4 text-cyan-signal" />
          <span className="text-xs font-semibold uppercase tracking-widest text-ink-200">
            Execution Trace
          </span>
        </div>
        {trace && (
          <span className="font-mono text-[10px] text-ink-500">
            {trace.execution_id.slice(0, 12)}
          </span>
        )}
      </div>

      <div className="min-h-0 flex-1 overflow-y-auto p-4">
        <AnimatePresence mode="wait">
          {running && !trace ? (
            <motion.div
              key="running"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              className="space-y-3"
            >
              {[0, 1, 2, 3].map((i) => (
                <div key={i} className="flex gap-3">
                  <div className="size-7 animate-pulse rounded-full bg-ink-500/20" />
                  <div className="h-10 flex-1 animate-pulse rounded-lg bg-ink-500/10" />
                </div>
              ))}
              <p className="pt-1 text-center text-[11px] uppercase tracking-widest text-cyan-signal/80">
                Controller routing…
              </p>
            </motion.div>
          ) : trace ? (
            <motion.ol key="trace" className="relative">
              {trace.steps.map((step, index) => (
                <StepRow key={`${step.tool}-${index}`} step={step} index={index} />
              ))}
            </motion.ol>
          ) : (
            <EmptyState
              key="empty"
              icon={GitBranch}
              title="No trace yet"
              description="Run a query to watch the agentic controller classify the task, select specialist models and execute tools step by step."
            />
          )}
        </AnimatePresence>
      </div>

      {trace && (
        <div className="border-t border-ink-500/15 px-4 py-2.5">
          <div className="flex items-center justify-between text-[11px] text-ink-400">
            <span>
              {trace.selected_models.length} model{trace.selected_models.length === 1 ? "" : "s"} ·
              total {formatDuration(trace.duration_ms)}
            </span>
            <div className="flex flex-wrap justify-end gap-1">
              {trace.selected_models.map((model) => (
                <span
                  key={model}
                  className="rounded border border-ink-500/25 bg-white/[0.03] px-1.5 py-0.5 font-mono text-[10px] text-ink-300"
                >
                  {model}
                </span>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
