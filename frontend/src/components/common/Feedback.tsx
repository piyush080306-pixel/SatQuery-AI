import { AlertTriangle, Loader2, type LucideIcon } from "lucide-react";
import { cn } from "../../utils/cn";

export function Spinner({ className, label }: { className?: string; label?: string }) {
  return (
    <div className={cn("flex items-center gap-2 text-ink-400", className)}>
      <Loader2 className="size-4 animate-spin text-cyan-signal" />
      {label && <span className="text-xs">{label}</span>}
    </div>
  );
}

export function LoadingBlock({ label = "Loading telemetry…" }: { label?: string }) {
  return (
    <div className="flex min-h-40 flex-col items-center justify-center gap-3 text-ink-400">
      <Loader2 className="size-6 animate-spin text-cyan-signal" />
      <span className="text-xs uppercase tracking-widest">{label}</span>
    </div>
  );
}

interface EmptyStateProps {
  icon?: LucideIcon;
  title: string;
  description?: string;
  action?: React.ReactNode;
  className?: string;
}

export function EmptyState({ icon: Icon, title, description, action, className }: EmptyStateProps) {
  return (
    <div
      className={cn(
        "flex min-h-40 flex-col items-center justify-center gap-3 px-6 py-10 text-center",
        className,
      )}
    >
      {Icon && (
        <span className="grid size-11 place-items-center rounded-xl border border-ink-500/20 bg-white/[0.03] text-ink-400">
          <Icon className="size-5" />
        </span>
      )}
      <div>
        <p className="text-sm font-medium text-ink-200">{title}</p>
        {description && <p className="mt-1 max-w-md text-xs text-ink-400">{description}</p>}
      </div>
      {action}
    </div>
  );
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="flex min-h-40 flex-col items-center justify-center gap-3 px-6 py-10 text-center">
      <span className="grid size-11 place-items-center rounded-xl border border-rose-alert/30 bg-rose-alert/10 text-rose-alert">
        <AlertTriangle className="size-5" />
      </span>
      <div>
        <p className="text-sm font-medium text-ink-200">Backend request failed</p>
        <p className="mt-1 max-w-md text-xs text-ink-400">{message}</p>
      </div>
      {onRetry && (
        <button
          onClick={onRetry}
          className="rounded-lg border border-ink-500/30 px-3 py-1.5 text-xs text-ink-200 hover:bg-white/[0.05]"
        >
          Retry
        </button>
      )}
    </div>
  );
}
