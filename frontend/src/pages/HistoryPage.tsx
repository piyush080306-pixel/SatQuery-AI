import { useMemo, useState } from "react";
import { Filter, History as HistoryIcon, Inbox, RefreshCw } from "lucide-react";
import { Panel, PanelHeader } from "../components/common/Panel";
import { Badge } from "../components/common/Badge";
import { Button } from "../components/common/Button";
import { EmptyState, ErrorState, LoadingBlock } from "../components/common/Feedback";
import { ReportViewer } from "../components/reports/ReportViewer";
import { useAnalysis, useHistory } from "../hooks/useHistory";
import { describeError } from "../services/api";
import { executionStatusMeta, taskMeta, TASK_META, EXECUTION_STATUS_META } from "../utils/status";
import { formatDateTime, formatDuration, truncate } from "../utils/format";
import { cn } from "../utils/cn";

export function HistoryPage() {
  const [taskType, setTaskType] = useState("");
  const [status, setStatus] = useState("");
  const [selectedId, setSelectedId] = useState<string | null>(null);

  const params = useMemo(
    () => ({
      task_type: taskType || undefined,
      status: status || undefined,
      limit: 100,
      offset: 0,
    }),
    [status, taskType],
  );

  const history = useHistory(params);
  const detail = useAnalysis(selectedId);

  const items = history.data?.items ?? [];

  return (
    <div className="grid gap-5 xl:grid-cols-[minmax(0,400px)_minmax(0,1fr)]">
      <Panel className="xl:sticky xl:top-4 xl:max-h-[calc(100vh-7rem)]">
        <PanelHeader
          title="Analysis History"
          subtitle={history.data ? `${history.data.total} records` : "loading…"}
          icon={<HistoryIcon className="size-4" />}
          actions={
            <Button
              size="sm"
              variant="ghost"
              icon={<RefreshCw className="size-3.5" />}
              onClick={() => history.refetch()}
            />
          }
        />
        <div className="flex flex-wrap items-center gap-2 border-b border-ink-500/15 px-4 py-3">
          <Filter className="size-3.5 text-ink-500" />
          <select
            value={taskType}
            onChange={(e) => setTaskType(e.target.value)}
            className="rounded-md border border-ink-500/25 bg-obsidian-800 px-2 py-1 text-[11px] text-ink-200 focus:border-cyan-signal/50 focus:outline-none"
          >
            <option value="">All tasks</option>
            {Object.keys(TASK_META).map((key) => (
              <option key={key} value={key}>
                {TASK_META[key].short}
              </option>
            ))}
          </select>
          <select
            value={status}
            onChange={(e) => setStatus(e.target.value)}
            className="rounded-md border border-ink-500/25 bg-obsidian-800 px-2 py-1 text-[11px] text-ink-200 focus:border-cyan-signal/50 focus:outline-none"
          >
            <option value="">All statuses</option>
            {Object.keys(EXECUTION_STATUS_META).map((key) => (
              <option key={key} value={key}>
                {key}
              </option>
            ))}
          </select>
        </div>

        <div className="min-h-0 flex-1 overflow-y-auto p-3">
          {history.isLoading ? (
            <LoadingBlock label="Loading history…" />
          ) : history.isError ? (
            <ErrorState message={describeError(history.error)} onRetry={() => history.refetch()} />
          ) : items.length === 0 ? (
            <EmptyState
              icon={Inbox}
              title="No analyses recorded"
              description="Run a query from the Command Console — completed analyses are persisted here with their execution traces."
            />
          ) : (
            <ul className="space-y-1.5">
              {items.map((analysis) => {
                const statusMeta = executionStatusMeta(analysis.status);
                const task = taskMeta(analysis.task_type);
                const active = analysis.id === selectedId;
                return (
                  <li key={analysis.id}>
                    <button
                      onClick={() => setSelectedId(analysis.id)}
                      className={cn(
                        "w-full rounded-lg border px-3 py-2.5 text-left transition",
                        active
                          ? "border-cyan-signal/40 bg-cyan-signal/[0.08]"
                          : "border-ink-500/15 bg-white/[0.02] hover:border-ink-400/30 hover:bg-white/[0.04]",
                      )}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="inline-flex items-center gap-1.5">
                          <Badge tone={statusMeta.tone} dot>
                            {statusMeta.label}
                          </Badge>
                          <span className="text-[10px] uppercase tracking-wider text-ink-500">
                            {task.short}
                          </span>
                        </span>
                        <span className="text-[10px] text-ink-500">
                          {formatDuration(analysis.processing_duration_ms)}
                        </span>
                      </div>
                      <p className="mt-1.5 text-xs text-ink-200">{truncate(analysis.query, 120)}</p>
                      <p className="mt-1 text-[10px] text-ink-500">
                        {formatDateTime(analysis.created_at)}
                        {analysis.selected_models.length > 0 &&
                          ` · ${analysis.selected_models.join(", ")}`}
                      </p>
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      </Panel>

      <div className="min-w-0">
        {selectedId ? (
          detail.isLoading ? (
            <LoadingBlock label="Loading analysis…" />
          ) : detail.isError ? (
            <ErrorState message={describeError(detail.error)} onRetry={() => detail.refetch()} />
          ) : detail.data ? (
            <ReportViewer analysis={detail.data} />
          ) : null
        ) : (
          <Panel>
            <EmptyState
              icon={HistoryIcon}
              title="Select an analysis"
              description="Choose a record from the history list to inspect its grounded result, visual evidence, execution trace and generate a PDF report."
            />
          </Panel>
        )}
      </div>
    </div>
  );
}
