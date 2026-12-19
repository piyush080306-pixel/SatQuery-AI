import { ShieldAlert } from "lucide-react";
import { DeviceTelemetry } from "../components/models/DeviceTelemetry";
import { ModelRegistryTable } from "../components/models/ModelRegistryTable";
import { Panel, PanelHeader } from "../components/common/Panel";
import { LoadingBlock, ErrorState } from "../components/common/Feedback";
import { Notice } from "../components/common/Notice";
import { useModels, useModelStatus } from "../hooks/useModels";
import { describeError } from "../services/api";
import { formatNumber } from "../utils/format";

export function ModelsPage() {
  const models = useModels();
  const status = useModelStatus();

  if (models.isLoading && status.isLoading) {
    return <LoadingBlock label="Loading model registry…" />;
  }

  if (models.isError) {
    return (
      <ErrorState message={describeError(models.error)} onRetry={() => models.refetch()} />
    );
  }

  return (
    <div className="space-y-5">
      <DeviceTelemetry status={status.data} />

      <ModelRegistryTable models={models.data ?? []} status={status.data} />

      <div className="grid gap-5 lg:grid-cols-2">
        <Panel>
          <PanelHeader
            title="Checkpoint Provenance"
            subtitle="Where weights come from — recorded, never assumed"
            icon={<ShieldAlert className="size-4" />}
          />
          <div className="space-y-3 p-4">
            {(models.data ?? []).map((model) => (
              <div
                key={model.id}
                className="rounded-lg border border-ink-500/15 bg-white/[0.02] p-3"
              >
                <p className="font-mono text-xs text-ink-100">{model.model_name}</p>
                <p className="mt-1 text-[11px] text-ink-400">
                  {model.provenance
                    ? JSON.stringify(model.provenance).slice(0, 220)
                    : "No provenance metadata recorded."}
                </p>
              </div>
            ))}
            {(models.data ?? []).length === 0 && (
              <p className="text-xs text-ink-500">No models registered.</p>
            )}
          </div>
        </Panel>

        <div className="space-y-5">
          <Panel>
            <PanelHeader
              title="Runtime Counters"
              subtitle="Inference invocations since process start"
              icon={<ShieldAlert className="size-4" />}
            />
            <div className="grid grid-cols-2 gap-3 p-4">
              {(status.data?.models ?? []).map((model) => (
                <div
                  key={model.model_name}
                  className="rounded-lg border border-ink-500/15 bg-white/[0.02] p-3"
                >
                  <p className="truncate font-mono text-[11px] text-ink-200">{model.model_name}</p>
                  <p className="mt-1 font-mono text-lg text-cyan-signal">
                    {formatNumber(model.inference_count, 0)}
                  </p>
                  <p className="text-[10px] uppercase tracking-widest text-ink-500">
                    {model.status}
                  </p>
                </div>
              ))}
            </div>
          </Panel>

          <Notice tone="warning" title="Honest status representation">
            <p>
              <span className="text-emerald-signal">Ready</span> means the checkpoint is resident in
              memory, <span className="text-cyan-signal">Offline</span> means a checkpoint exists but
              is lazily unloaded, and{" "}
              <span className="text-amber-tactical">Unavailable</span> means no usable checkpoint is
              deployed. Workflows that require an unavailable model return an explicit{" "}
              <code className="font-mono">UNAVAILABLE</code> result — SatQuery AI never simulates
              inference.
            </p>
          </Notice>
        </div>
      </div>
    </div>
  );
}
