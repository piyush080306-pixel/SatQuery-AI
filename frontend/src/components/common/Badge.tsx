import type { ReactNode } from "react";
import { cn } from "../../utils/cn";
import { TONE_CLASSES, TONE_DOT, type Tone } from "../../utils/status";

interface BadgeProps {
  tone?: Tone;
  children: ReactNode;
  dot?: boolean;
  pulse?: boolean;
  className?: string;
  title?: string;
}

/** Compact status chip used for execution states, modalities and tags. */
export function Badge({ tone = "neutral", children, dot, pulse, className, title }: BadgeProps) {
  return (
    <span
      title={title}
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-medium uppercase tracking-wider",
        TONE_CLASSES[tone],
        className,
      )}
    >
      {dot && (
        <span
          className={cn(
            "size-1.5 rounded-full",
            TONE_DOT[tone],
            pulse && "animate-pulse-soft",
          )}
        />
      )}
      {children}
    </span>
  );
}

export function Tag({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-md border border-ink-500/25 bg-ink-500/10 px-2 py-0.5 font-mono text-[11px] text-ink-200",
        className,
      )}
    >
      {children}
    </span>
  );
}
