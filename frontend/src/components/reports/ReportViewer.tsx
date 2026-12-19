import { FileJson, FileText, Download, FileDown } from "lucide-react";
import type { AnalysisRead, AnalysisResult } from "../../types/api";
import { Panel, PanelHeader } from "../common/Panel";
import { Button } from "../common/Button";
import { Badge } from "../common/Badge";
import { Notice } from "../common/Notice";
import { EmptyState } from "../common/Feedback";
import { ResultPanel } from "../console/ResultPanel";
import { ExecutionTracePanel } from "../console/ExecutionTrace";
import { useExecutionTrace } from "../../hooks/useHistory";
import { useGenerateReport, useReports } from "../../hooks/useReports";
import { executionStatusMeta, taskMeta } from "../../utils/status";
import { describeError, reportDownloadUrl } from "../../services/api";
import { formatDateTime, formatDuration } from "../../utils/format";

export function ReportViewer({ analysis }: { analysis: AnalysisRead }) {
  const trace = useExecutionTrace(analysis.execution_id);
  const reports = useReports(analysis.id);
  const generate = useGenerateReport();

  const result = analysis.result as AnalysisResult | null;
  const statusMeta = executionStatusMeta(analysis.status);
  const task = taskMeta(analysis.task_type);

  const handleGenerate = async (format: "PDF" | "JSON") => {
    const report = await generate.mutateAsync({ analysisId: analysis.id, format });
    window.open(reportDownloadUrl(report.id), "_blank", "noopener");
  };

  return (
    <div className="space-y-5">
      <Panel>
        <PanelHeader
          title="Analysis Record"
          subtitle={analysis.id}
          icon={<FileText className="size-4" />}
          actions={
            <div className="flex items-center gap-2">
              <Button
                size="sm"
                variant="primary"
                icon={<FileDown className="size-3.5" />}
                loading={generate.isPending && generate.variables?.format === "PDF"}
                onClick={() => handleGenerate("PDF")}
              >
                PDF
              </Button>
              <Button
                size="sm"
                variant="secondary"
                icon={<FileJson className="size-3.5" />}
                loading={generate.isPending && generate.variables?.format === "JSON"}
                onClick={() => handleGenerate("JSON")}
              >
                JSON
              </Button>
            </div>
          }
        />
        <div className="space-y-3 p-4">
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone={statusMeta.tone} dot>
              {statusMeta.label}
            </Badge>
            <Badge tone="info">{task.label}</Badge>
            {analysis.confidence !== null && (
              <Badge tone="neutral">confidence {analysis.confidence.toFixed(2)}</Badge>
            )}
            <span className="text-[11px] text-ink-500">
              created {formatDateTime(analysis.created_at)}
            </span>
            {analysis.completed_at && (
              <span className="text-[11px] text-ink-500">
                · {formatDuration(analysis.processing_duration_ms)}
              </span>
            )}
          </div>

          <p className="rounded-lg border border-ink-500/15 bg-white/[0.02] p-3 text-sm text-ink-100">
            {analysis.query}
          </p>

          {generate.isError && (
            <Notice tone="error">
              <p>{describeError(generate.error)}</p>
            </Notice>
          )}

          <div>
            <p className="mb-2 text-[11px] uppercase tracking-widest text-ink-500">
              Generated reports
            </p>
            {reports.data && reports.data.length > 0 ? (
              <ul className="space-y-1.5">
                {reports.data.map((report) => (
                  <li
                    key={report.id}
                    className="flex items-center justify-between rounded-lg border border-ink-500/15 bg-white/[0.02] px-3 py-2"
                  >
                    <span className="inline-flex items-center gap-2 text-xs text-ink-200">
                      {report.report_format === "PDF" ? (
                        <FileText className="size-3.5 text-cyan-signal" />
                      ) : (
                        <FileJson className="size-3.5 text-amber-tactical" />
                      )}
                      {report.report_format} · {formatDateTime(report.generated_at)}
                    </span>
                    <a
                      href={reportDownloadUrl(report.id)}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1.5 text-[11px] text-cyan-signal hover:underline"
                    >
                      <Download className="size-3.5" /> download
                    </a>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-xs text-ink-500">
                No reports generated yet — use the buttons above to export.
              </p>
            )}
          </div>
        </div>
      </Panel>

      <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_minmax(0,400px)]">
        <Panel>
          <PanelHeader title="Result & Evidence" icon={<FileText className="size-4" />} />
          <div className="p-4">
            {result ? (
              <ResultPanel result={result} />
            ) : (
              <EmptyState
                icon={FileText}
                title="No structured result stored"
                description="This analysis record does not include a result payload."
              />
            )}
          </div>
        </Panel>

        <Panel strong className="xl:sticky xl:top-4 xl:max-h-[calc(100vh-7rem)]">
          {trace.data ? (
            <ExecutionTracePanel trace={trace.data} />
          ) : (
            <ExecutionTracePanel trace={null} />
          )}
        </Panel>
      </div>
    </div>
  );
}
