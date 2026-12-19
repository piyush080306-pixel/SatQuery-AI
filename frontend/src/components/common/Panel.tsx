import type { ReactNode } from "react";
import { cn } from "../../utils/cn";

interface PanelProps {
  children: ReactNode;
  className?: string;
  strong?: boolean;
  glow?: boolean;
}

/** Glassmorphic bento container. */
export function Panel({ children, className, strong, glow }: PanelProps) {
  return (
    <div
      className={cn(
        "rounded-2xl border border-ink-500/15 backdrop-blur-md",
        strong ? "bg-obsidian-800/85" : "bg-slate-midnight/60",
        glow && "shadow-glow-cyan",
        className,
      )}
    >
      {children}
    </div>
  );
}

interface PanelHeaderProps {
  title: ReactNode;
  subtitle?: ReactNode;
  icon?: ReactNode;
  actions?: ReactNode;
  className?: string;
}

export function PanelHeader({ title, subtitle, icon, actions, className }: PanelHeaderProps) {
  return (
    <div
      className={cn(
        "flex items-center justify-between gap-4 border-b border-ink-500/15 px-4 py-3",
        className,
      )}
    >
      <div className="flex min-w-0 items-center gap-3">
        {icon && (
          <span className="grid size-8 shrink-0 place-items-center rounded-lg border border-cyan-signal/25 bg-cyan-signal/10 text-cyan-signal">
            {icon}
          </span>
        )}
        <div className="min-w-0">
          <h2 className="truncate text-sm font-semibold tracking-wide text-ink-100">{title}</h2>
          {subtitle && <p className="truncate text-xs text-ink-400">{subtitle}</p>}
        </div>
      </div>
      {actions && <div className="flex shrink-0 items-center gap-2">{actions}</div>}
    </div>
  );
}
