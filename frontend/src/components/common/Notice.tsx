import { AlertTriangle, CheckCircle2, Info, XCircle } from "lucide-react";
import { cn } from "../../utils/cn";

type NoticeTone = "info" | "success" | "warning" | "error";

const TONE: Record<NoticeTone, { cls: string; Icon: typeof Info }> = {
  info: { cls: "border-cyan-signal/30 bg-cyan-signal/[0.07] text-cyan-signal", Icon: Info },
  success: {
    cls: "border-emerald-signal/30 bg-emerald-signal/[0.07] text-emerald-signal",
    Icon: CheckCircle2,
  },
  warning: {
    cls: "border-amber-tactical/30 bg-amber-tactical/[0.07] text-amber-tactical",
    Icon: AlertTriangle,
  },
  error: { cls: "border-rose-alert/30 bg-rose-alert/[0.07] text-rose-alert", Icon: XCircle },
};

interface NoticeProps {
  tone?: NoticeTone;
  title?: string;
  children: React.ReactNode;
  className?: string;
}

/** Inline advisory banner. */
export function Notice({ tone = "info", title, children, className }: NoticeProps) {
  const { cls, Icon } = TONE[tone];
  return (
    <div className={cn("flex gap-3 rounded-xl border px-3.5 py-3 text-sm", cls, className)}>
      <Icon className="mt-0.5 size-4 shrink-0" />
      <div className="min-w-0">
        {title && <p className="font-medium">{title}</p>}
        <div className="text-ink-200/90 [&_p]:text-xs [&_p]:leading-relaxed">{children}</div>
      </div>
    </div>
  );
}
