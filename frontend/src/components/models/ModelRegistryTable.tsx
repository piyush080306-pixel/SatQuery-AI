import { useMemo } from "react";
import { Download, Info, Power, PowerOff, ShieldQuestion } from "lucide-react";
import { Panel, PanelHeader } from "../common/Panel";
import { Badge } from "../common/Badge";
import { Button } from "../common/Button";
import type { ModelInfo, ModelStatusResponse } from "../../types/api";
import { modelAvailabilityMeta } from "../../utils/status";
import { useModelLifecycle } from "../../hooks/useModels";
import { describeError } from "../../services/api";
import { Notice } from "../common/Notice";

interface ModelRegistryTableProps {
  models: ModelInfo[];
  status: ModelStatusResponse | undefined;
}

export function ModelRegistryTable({ models, status }: ModelRegistryTableProps) {
  const { load, unload } = useModelLifecycle();

  const inferenceByName = useMemo(() => {
    const map = new Map<string, number>();
    status?.models?.forEach((m) => map.set(m.model_name, m.inference_count));
    return map;
  }, [status]);

  const error = load.error ?? unload.error;
  const pendingName = load.isPending
    ? load.variables
    : unload.isPending
      ? unload.variables
      : null;

  return (
    <Panel>
      <PanelHeader
        title="Registered Specialist Models"
        subtitle="Live availability, checkpoint provenance and device placement"
        icon={<ShieldQuestion className="size-4" />}
      />
      {error && (
        <div className="px-4 pt-4">
          <Notice tone="error">
            <p>{describeError(error)}</p>
          </Notice>
        </div>
      )}
      <div className="overflow-x-auto p-1">
        <table className="w-full min-w-[900px] border-collapse text-left text-sm">
          <thead>
            <tr className="text-[10px] uppercase tracking-widest text-ink-500">
              <th className="px-4 py-3 font-medium">Model</th>
              <th className="px-4 py-3 font-medium">Type / Version</th>
              <th className="px-4 py-3 font-medium">Modalities</th>
              <th className="px-4 py-3 font-medium">Tasks</th>
              <th className="px-4 py-3 font-medium">Checkpoint</th>
              <th className="px-4 py-3 font-medium">Device</th>
              <th className="px-4 py-3 font-medium">Status</th>
              <th className="px-4 py-3 font-medium text-right">Actions</th>
            </tr>
          </thead>
          <tbody>
            {models.map((model) => {
              const meta = modelAvailabilityMeta(model.availability_status, model.loaded);
              const qualityStatus = model.provenance?.quality_status;
              const busy = pendingName === model.model_name;
              return (
                <tr
                  key={model.id}
                  className="border-t border-ink-500/12 transition hover:bg-white/[0.02]"
                >
                  <td className="px-4 py-3">
                    <p className="font-mono text-xs text-ink-100">{model.model_name}</p>
                    {model.description && (
                      <p className="mt-0.5 max-w-[240px] text-[11px] text-ink-500">
                        {model.description}
                      </p>
                    )}
                  </td>
                  <td className="px-4 py-3 text-[11px] text-ink-300">
                    <p>{model.model_type}</p>
                    <p className="font-mono text-ink-500">v{model.model_version}</p>
                  </td>
                  <td className="px-4 py-3">
                    <div className="flex flex-wrap gap-1">
                      {model.supported_modalities.map((m) => (
                        <span
                          key={m}
                          className="rounded border border-ink-500/25 bg-white/[0.03] px-1.5 py-0.5 font-mono text-[10px] text-ink-300"
                        >
                          {m}
                        </span>
                      ))}
                    </div>
                  </td>
                  <td className="px-4 py-3">
                    <div className="flex flex-wrap gap-1">
                      {model.supported_tasks.slice(0, 2).map((t) => (
                        <span
                          key={t}
                          className="rounded border border-cyan-signal/20 bg-cyan-signal/[0.06] px-1.5 py-0.5 font-mono text-[10px] text-cyan-signal/90"
                        >
                          {t}
                        </span>
                      ))}
                      {model.supported_tasks.length > 2 && (
                        <span className="px-1 text-[10px] text-ink-500">
                          +{model.supported_tasks.length - 2}
                        </span>
                      )}
                    </div>
                  </td>
                  <td className="px-4 py-3">
                    {model.checkpoint_path ? (
                      <span
                        className="inline-flex items-center gap-1.5 font-mono text-[10px] text-ink-400"
                        title={model.checkpoint_path}
                      >
                        <Download className="size-3" />
                        {model.checkpoint_path.split(/[\\/]/).slice(-2).join("/")}
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 text-[10px] text-ink-500">
                        <Info className="size-3" /> none
                      </span>
                    )}
                  </td>
                  <td className="px-4 py-3">
                    <span className="font-mono text-[11px] text-ink-300">{model.device}</span>
                  </td>
                  <td className="px-4 py-3">
                    <Badge tone={meta.tone} dot pulse={model.loaded} title={meta.hint}>
                      {meta.label}
                    </Badge>
                    {qualityStatus === "EXPERIMENTAL_SYNTHETIC" && (
                      <p className="mt-1 max-w-[200px] text-[10px] text-amber-tactical">
                        Synthetic development checkpoint; not validated on real imagery.
                      </p>
                    )}
                    {qualityStatus === "UNVERIFIED" && (
                      <p className="mt-1 max-w-[200px] text-[10px] text-amber-tactical">
                        Checkpoint has not been approved for production use.
                      </p>
                    )}
                    {model.load_error && (
                      <p className="mt-1 max-w-[200px] text-[10px] text-rose-alert/80">
                        {model.load_error}
                      </p>
                    )}
                  </td>
                  <td className="px-4 py-3">
                    <div className="flex items-center justify-end gap-2">
                      <span className="hidden font-mono text-[10px] text-ink-500 lg:inline">
                        {inferenceByName.get(model.model_name) ?? 0} runs
                      </span>
                      {model.loaded ? (
                        <Button
                          size="sm"
                          variant="ghost"
                          loading={busy}
                          icon={<PowerOff className="size-3.5" />}
                          onClick={() => unload.mutate(model.model_name)}
                        >
                          Unload
                        </Button>
                      ) : (
                        <Button
                          size="sm"
                          variant="secondary"
                          loading={busy}
                          icon={<Power className="size-3.5" />}
                          disabled={model.availability_status !== "AVAILABLE"}
                          title={
                            model.availability_status !== "AVAILABLE"
                              ? "No usable checkpoint — cannot load"
                              : "Load into memory"
                          }
                          onClick={() => load.mutate(model.model_name)}
                        >
                          Load
                        </Button>
                      )}
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </Panel>
  );
}
