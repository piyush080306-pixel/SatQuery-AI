import type { LucideIcon } from "lucide-react";
import { cn } from "../../utils/cn";

interface StatCardProps {
  label: string;
  value: React.ReactNode;
  hint?: string;
  icon?: LucideIcon;
  tone?: "cyan" | "amber" | "emerald" | "neutral" | "rose";
  className?: string;
}

const TONE: Record<string, string> = {
  cyan: "text-cyan-signal border-cyan-signal/25 bg-cyan-signal/10",
  amber: "text-amber-tactical border-amber-tactical/25 bg-amber-tactical/10",
  emerald: "text-emerald-signal border-emerald-signal/25 bg-emerald-signal/10",
  rose: "text-rose-alert border-rose-alert/25 bg-rose-alert/10",
  neutral: "text-ink-300 border-ink-500/25 bg-white/[0.03]",
};

/** Bento metric tile for the command console header. */
export function StatCard({ label, value, hint, icon: Icon, tone = "neutral", className }: StatCardProps) {
  return (
    <div className={cn("panel relative overflow-hidden p-4", className)}>
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-[11px] font-medium uppercase tracking-widest text-ink-400">{label}</p>
          <p className="mt-1.5 truncate text-2xl font-semibold tabular-nums text-ink-100">{value}</p>
          {hint && <p className="mt-1 truncate text-xs text-ink-400">{hint}</p>}
        </div>
        {Icon && (
          <span className={cn("grid size-9 shrink-0 place-items-center rounded-lg border", TONE[tone])}>
            <Icon className="size-4" />
          </span>
        )}
      </div>
    </div>
  );
}
