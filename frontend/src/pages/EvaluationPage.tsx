import { useMemo, useState } from "react";
import { Activity, Beaker, FileWarning, Play, RefreshCw, TrendingUp } from "lucide-react";
import { Panel, PanelHeader } from "../components/common/Panel";
import { Button } from "../components/common/Button";
import { Notice } from "../components/common/Notice";
import { LoadingBlock, ErrorState } from "../components/common/Feedback";
import { DatasetCard } from "../components/evaluation/DatasetCard";
import { MetricsChart } from "../components/evaluation/MetricsChart";
import { MetricsTable } from "../components/evaluation/MetricsTable";
import {
  useEvaluationDatasets,
  useEvaluationResults,
  useRunEvaluation,
} from "../hooks/useEvaluation";
import { useModels } from "../hooks/useModels";
import { describeError } from "../services/api";
import { formatNumber } from "../utils/format";

export function EvaluationPage() {
  const datasets = useEvaluationDatasets();
  const models = useModels();
  const results = useEvaluationResults({ limit: 300 });
  const runEvaluation = useRunEvaluation();

  const [dataset, setDataset] = useState<string | null>(null);
  const [modelName, setModelName] = useState<string>("");
  const [split, setSplit] = useState("val");
  const [limit, setLimit] = useState<number | "">("");

  const effectiveDataset = dataset ?? datasets.data?.[0]?.name ?? null;
  const effectiveModel = modelName || models.data?.[0]?.model_name || "";

  const filteredResults = useMemo(
    () =>
      (results.data ?? []).filter(
        (r) => r.dataset_name === effectiveDataset && r.model_name === effectiveModel,
      ),
    [effectiveModel, effectiveDataset, results.data],
  );

  const run = () => {
    if (!effectiveDataset || !effectiveModel) return;
    runEvaluation.mutate({
      dataset: effectiveDataset,
      model_name: effectiveModel,
      split,
      limit: limit === "" ? null : Number(limit),
    });
  };

  if (datasets.isLoading) return <LoadingBlock label="Loading benchmark catalogue…" />;
  if (datasets.isError)
    return <ErrorState message={describeError(datasets.error)} onRetry={() => datasets.refetch()} />;

  const outcome = runEvaluation.data;

  return (
    <div className="space-y-5">
      <div className="grid gap-5 xl:grid-cols-[minmax(0,380px)_minmax(0,1fr)]">
        <Panel>
          <PanelHeader
            title="Benchmark Datasets"
            subtitle="Official splits only — no test-set leakage"
            icon={<Beaker className="size-4" />}
          />
          <div className="space-y-2.5 p-4">
            {(datasets.data ?? []).map((ds) => (
              <DatasetCard
                key={ds.name}
                dataset={ds}
                selected={ds.name === effectiveDataset}
                onSelect={() => setDataset(ds.name)}
              />
            ))}
          </div>
        </Panel>

        <Panel>
          <PanelHeader
            title="Evaluation Runner"
            subtitle="Execute a benchmark against a registered model"
            icon={<Play className="size-4" />}
          />
          <div className="space-y-4 p-4">
            <div className="grid gap-3 sm:grid-cols-3">
              <label className="block">
                <span className="mb-1 block text-[11px] uppercase tracking-widest text-ink-500">
                  Model
                </span>
                <select
                  value={effectiveModel}
                  onChange={(e) => setModelName(e.target.value)}
                  className="w-full rounded-lg border border-ink-500/25 bg-obsidian-800 px-3 py-2 text-xs text-ink-100 focus:border-cyan-signal/50 focus:outline-none"
                >
                  {(models.data ?? []).map((m) => (
                    <option key={m.id} value={m.model_name}>
                      {m.model_name}
                    </option>
                  ))}
                </select>
              </label>
              <label className="block">
                <span className="mb-1 block text-[11px] uppercase tracking-widest text-ink-500">
                  Split
                </span>
                <select
                  value={split}
                  onChange={(e) => setSplit(e.target.value)}
                  className="w-full rounded-lg border border-ink-500/25 bg-obsidian-800 px-3 py-2 text-xs text-ink-100 focus:border-cyan-signal/50 focus:outline-none"
                >
                  <option value="val">val</option>
                  <option value="train">train</option>
                  <option value="test">test</option>
                </select>
              </label>
              <label className="block">
                <span className="mb-1 block text-[11px] uppercase tracking-widest text-ink-500">
                  Limit (optional)
                </span>
                <input
                  type="number"
                  min={1}
                  value={limit}
                  onChange={(e) => setLimit(e.target.value === "" ? "" : Number(e.target.value))}
                  placeholder="all"
                  className="w-full rounded-lg border border-ink-500/25 bg-obsidian-800 px-3 py-2 text-xs text-ink-100 focus:border-cyan-signal/50 focus:outline-none"
                />
              </label>
            </div>

            <div className="flex items-center gap-3">
              <Button
                variant="primary"
                icon={<Play className="size-4" />}
                loading={runEvaluation.isPending}
                disabled={!effectiveDataset || !effectiveModel}
                onClick={run}
              >
                Run evaluation
              </Button>
              <Button
                variant="ghost"
                size="sm"
                icon={<RefreshCw className="size-3.5" />}
                onClick={() => results.refetch()}
              >
                Refresh results
              </Button>
            </div>

            {runEvaluation.isError && (
              <Notice tone="error" title="Evaluation failed">
                <p>{describeError(runEvaluation.error)}</p>
              </Notice>
            )}

            {outcome && (
              <Notice
                tone={outcome.status === "COMPLETED" ? "success" : "warning"}
                title={
                  outcome.status === "COMPLETED"
                    ? `Completed · ${outcome.num_samples ?? "?"} samples`
                    : "Evaluation unavailable"
                }
              >
                {outcome.status === "COMPLETED" && outcome.metrics ? (
                  <dl className="mt-1 grid grid-cols-2 gap-x-4 gap-y-1 sm:grid-cols-3">
                    {Object.entries(outcome.metrics).map(([key, value]) => (
                      <div key={key} className="flex items-center justify-between gap-2">
                        <dt className="font-mono text-[11px] text-ink-400">{key}</dt>
                        <dd className="font-mono text-[11px] text-ink-100">
                          {typeof value === "number"
                            ? formatNumber(value, 4)
                            : JSON.stringify(value)}
                        </dd>
                      </div>
                    ))}
                  </dl>
                ) : (
                  <p className="inline-flex items-start gap-1.5">
                    <FileWarning className="mt-0.5 size-3.5 shrink-0" />
                    {outcome.reason ??
                      "The dataset manifest or model checkpoint is not available on this deployment."}
                  </p>
                )}
              </Notice>
            )}
          </div>
        </Panel>
      </div>

      <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_minmax(0,420px)]">
        <Panel>
          <PanelHeader
            title="Metric Matrix"
            subtitle="Persisted results across all runs"
            icon={<TrendingUp className="size-4" />}
          />
          <div className="p-2">
            <MetricsTable results={results.data ?? []} />
          </div>
        </Panel>

        <Panel>
          <PanelHeader
            title="Selected Metric Profile"
            subtitle={`${effectiveDataset ?? "—"} · ${effectiveModel || "—"}`}
            icon={<Activity className="size-4" />}
          />
          <div className="p-4">
            <MetricsChart results={filteredResults} />
            <p className="mt-2 text-[11px] leading-relaxed text-ink-500">
              Charts reflect only metrics actually recorded by a completed run. Unavailable
              evaluations contribute no values — nothing is interpolated or invented.
            </p>
          </div>
        </Panel>
      </div>
    </div>
  );
}
