import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { EvaluationResultRead } from "../../types/api";
import { formatNumber } from "../../utils/format";

const COLORS = ["#00f2fe", "#10b981", "#ffb703", "#fb7185", "#a78bfa", "#38bdf8"];

/** Bar chart of stored metric values for one dataset/model pair. */
export function MetricsChart({ results }: { results: EvaluationResultRead[] }) {
  const data = results
    .filter((r) => r.metric_value !== null)
    .map((r) => ({ name: r.metric_name, value: r.metric_value as number }));

  if (data.length === 0) {
    return (
      <div className="grid h-64 place-items-center text-xs text-ink-500">
        No numeric metrics recorded for this selection.
      </div>
    );
  }

  return (
    <div className="h-64 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 8, right: 8, bottom: 8, left: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" vertical={false} />
          <XAxis
            dataKey="name"
            tick={{ fill: "#94a3b8", fontSize: 10 }}
            axisLine={{ stroke: "rgba(148,163,184,0.2)" }}
            tickLine={false}
          />
          <YAxis
            tick={{ fill: "#94a3b8", fontSize: 10 }}
            axisLine={false}
            tickLine={false}
            width={44}
          />
          <Tooltip
            cursor={{ fill: "rgba(0,242,254,0.06)" }}
            contentStyle={{
              background: "rgba(10,15,29,0.95)",
              border: "1px solid rgba(148,163,184,0.25)",
              borderRadius: 10,
              fontSize: 12,
              color: "#e6edf7",
            }}
            formatter={(value: number) => [formatNumber(value, 4), "value"]}
          />
          <Bar dataKey="value" radius={[4, 4, 0, 0]} maxBarSize={48}>
            {data.map((_, index) => (
              <Cell key={index} fill={COLORS[index % COLORS.length]} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
