import { forwardRef, type ButtonHTMLAttributes } from "react";
import { Loader2 } from "lucide-react";
import { cn } from "../../utils/cn";

type Variant = "primary" | "secondary" | "ghost" | "danger" | "amber";
type Size = "sm" | "md" | "lg";

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  size?: Size;
  loading?: boolean;
  icon?: React.ReactNode;
}

const VARIANTS: Record<Variant, string> = {
  primary:
    "bg-cyan-signal/15 text-cyan-signal border border-cyan-signal/40 hover:bg-cyan-signal/25 hover:border-cyan-signal/70 shadow-glow-cyan",
  secondary:
    "bg-white/[0.03] text-ink-100 border border-ink-500/30 hover:bg-white/[0.07] hover:border-ink-400/50",
  ghost: "bg-transparent text-ink-300 hover:text-ink-100 hover:bg-white/[0.05] border border-transparent",
  danger:
    "bg-rose-alert/15 text-rose-alert border border-rose-alert/40 hover:bg-rose-alert/25",
  amber:
    "bg-amber-tactical/15 text-amber-tactical border border-amber-tactical/40 hover:bg-amber-tactical/25",
};

const SIZES: Record<Size, string> = {
  sm: "h-8 px-3 text-xs gap-1.5",
  md: "h-10 px-4 text-sm gap-2",
  lg: "h-12 px-6 text-sm gap-2.5",
};

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(function Button(
  { variant = "secondary", size = "md", loading, icon, className, children, disabled, ...rest },
  ref,
) {
  return (
    <button
      ref={ref}
      disabled={disabled || loading}
      className={cn(
        "inline-flex select-none items-center justify-center rounded-lg font-medium tracking-wide transition-all duration-200",
        "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-signal/50",
        "disabled:cursor-not-allowed disabled:opacity-45",
        VARIANTS[variant],
        SIZES[size],
        className,
      )}
      {...rest}
    >
      {loading ? <Loader2 className="size-4 animate-spin" /> : icon}
      {children}
    </button>
  );
});
