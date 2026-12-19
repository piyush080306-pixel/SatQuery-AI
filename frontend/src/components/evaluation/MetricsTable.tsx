import type { EvaluationResultRead } from "../../types/api";
import { formatDateTime, formatNumber } from "../../utils/format";
import { EmptyState } from "../common/Feedback";
import { BarChart3 } from "lucide-react";

/** Side-by-side metric matrix for stored evaluation results. */
export function MetricsTable({ results }: { results: EvaluationResultRead[] }) {
  if (results.length === 0) {
    return (
      <EmptyState
        icon={BarChart3}
        title="No evaluation results yet"
        description="Run a benchmark to record real, machine-readable metrics. Results persist and appear here."
      />
    );
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[640px] border-collapse text-left text-sm">
        <thead>
          <tr className="text-[10px] uppercase tracking-widest text-ink-500">
            <th className="px-4 py-3 font-medium">Dataset</th>
            <th className="px-4 py-3 font-medium">Model</th>
            <th className="px-4 py-3 font-medium">Split</th>
            <th className="px-4 py-3 font-medium">Metric</th>
            <th className="px-4 py-3 text-right font-medium">Value</th>
            <th className="px-4 py-3 text-right font-medium">Recorded</th>
          </tr>
        </thead>
        <tbody>
          {results.map((row) => (
            <tr key={row.id} className="border-t border-ink-500/12 hover:bg-white/[0.02]">
              <td className="px-4 py-2.5 font-mono text-xs text-ink-200">{row.dataset_name}</td>
              <td className="px-4 py-2.5 font-mono text-xs text-ink-300">{row.model_name}</td>
              <td className="px-4 py-2.5 text-xs text-ink-400">{row.split_name}</td>
              <td className="px-4 py-2.5 font-mono text-xs text-cyan-signal/90">
                {row.metric_name}
              </td>
              <td className="px-4 py-2.5 text-right font-mono text-xs text-ink-100">
                {formatNumber(row.metric_value, 4)}
              </td>
              <td className="px-4 py-2.5 text-right text-[11px] text-ink-500">
                {formatDateTime(row.evaluation_date)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
