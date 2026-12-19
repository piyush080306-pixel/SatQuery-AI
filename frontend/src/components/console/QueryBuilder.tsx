import { useState } from "react";
import { CornerDownLeft, Sparkles, Wand2 } from "lucide-react";
import { cn } from "../../utils/cn";
import { Button } from "../common/Button";

export interface QuickAction {
  label: string;
  prompt: string;
  /** Preferred number of images for this action (advisory hint only). */
  needs: 1 | 2;
}

export const QUICK_ACTIONS: QuickAction[] = [
  { label: "Describe land cover", prompt: "Describe the land-cover types visible in this image.", needs: 1 },
  { label: "Caption scene", prompt: "Generate a detailed caption for this remote-sensing scene.", needs: 1 },
  { label: "Locate water bodies", prompt: "Locate the water bodies in this image.", needs: 1 },
  { label: "Detect temporal changes", prompt: "Compare these two observations and identify the changes.", needs: 2 },
  { label: "Run optical-SAR fusion", prompt: "Perform joint optical-SAR analysis of these observations.", needs: 2 },
];

interface QueryBuilderProps {
  value: string;
  onChange: (value: string) => void;
  onSubmit: () => void;
  disabled?: boolean;
  running?: boolean;
  imageCount: number;
}

export function QueryBuilder({
  value,
  onChange,
  onSubmit,
  disabled,
  running,
  imageCount,
}: QueryBuilderProps) {
  const [focused, setFocused] = useState(false);

  return (
    <div className="space-y-3">
      <div
        className={cn(
          "rounded-xl border bg-white/[0.02] transition",
          focused ? "border-cyan-signal/50 shadow-glow-cyan" : "border-ink-500/20",
        )}
      >
        <div className="flex items-center gap-2 px-3 pt-3 text-[11px] uppercase tracking-widest text-ink-400">
          <Wand2 className="size-3.5 text-cyan-signal" />
          Natural-language query
        </div>
        <textarea
          value={value}
          onChange={(e) => onChange(e.target.value)}
          onFocus={() => setFocused(true)}
          onBlur={() => setFocused(false)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) {
              e.preventDefault();
              onSubmit();
            }
          }}
          rows={3}
          placeholder="e.g. Compare these two observations and describe what changed between the two dates."
          className="w-full resize-none bg-transparent px-3 py-2 text-sm text-ink-100 placeholder:text-ink-500 focus:outline-none"
        />
        <div className="flex items-center justify-between border-t border-ink-500/15 px-3 py-2">
          <span className="text-[11px] text-ink-500">
            {imageCount === 0
              ? "Ingest at least one observation to run analysis."
              : `${imageCount} observation${imageCount > 1 ? "s" : ""} staged · ⌘/Ctrl+↵ to run`}
          </span>
          <Button
            variant="primary"
            size="sm"
            loading={running}
            disabled={disabled || !value.trim() || imageCount === 0}
            icon={<Sparkles className="size-3.5" />}
            onClick={onSubmit}
          >
            Run Agent
            <CornerDownLeft className="size-3.5 opacity-60" />
          </Button>
        </div>
      </div>

      <div className="flex flex-wrap gap-2">
        {QUICK_ACTIONS.map((action) => {
          const enabled = imageCount >= action.needs;
          return (
            <button
              key={action.label}
              disabled={!enabled || disabled}
              onClick={() => onChange(action.prompt)}
              title={enabled ? action.prompt : `Requires ${action.needs} observation(s)`}
              className={cn(
                "rounded-full border px-3 py-1 text-[11px] transition",
                enabled
                  ? "border-ink-500/25 bg-white/[0.03] text-ink-200 hover:border-cyan-signal/40 hover:text-cyan-signal"
                  : "cursor-not-allowed border-ink-500/15 text-ink-600 opacity-60",
              )}
            >
              {action.label}
            </button>
          );
        })}
      </div>
    </div>
  );
}
