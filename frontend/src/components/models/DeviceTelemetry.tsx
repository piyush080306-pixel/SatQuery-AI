import { Cpu, Gauge, HardDrive, Server, Zap } from "lucide-react";
import { Panel, PanelHeader } from "../common/Panel";
import { Badge } from "../common/Badge";
import type { ModelStatusResponse } from "../../types/api";

export function DeviceTelemetry({ status }: { status: ModelStatusResponse | undefined }) {
  const device = status?.device;
  const cuda = Boolean(device?.cuda_available);
  const resolved = device?.resolved_device ?? "—";

  const tiles = [
    {
      label: "Resolved device",
      value: resolved,
      icon: Cpu,
      tone: cuda ? "emerald" : "amber",
      hint: cuda ? "GPU acceleration active" : "CPU inference",
    },
    {
      label: "Torch",
      value: device?.torch_version ?? (device?.torch_available ? "available" : "n/a"),
      icon: Server,
      tone: "neutral",
      hint: device?.torch_available ? "torch runtime present" : "torch not importable",
    },
    {
      label: "Accelerators",
      value: device?.device_count ?? (cuda ? "?" : 0),
      icon: Zap,
      tone: cuda ? "emerald" : "neutral",
      hint: cuda ? "CUDA devices detected" : "no CUDA devices",
    },
    {
      label: "Loaded models",
      value: status?.loaded ?? "—",
      icon: Gauge,
      tone: "cyan",
      hint: "checkpoints resident in memory",
    },
  ];

  return (
    <Panel>
      <PanelHeader
        title="Hardware Telemetry"
        subtitle="Device placement & model residency"
        icon={<HardDrive className="size-4" />}
      />
      <div className="grid gap-3 p-4 sm:grid-cols-2 xl:grid-cols-4">
        {tiles.map(({ label, value, icon: Icon, tone, hint }) => (
          <div
            key={label}
            className="rounded-xl border border-ink-500/15 bg-white/[0.02] p-3"
          >
            <div className="flex items-center justify-between">
              <span className="text-[10px] uppercase tracking-widest text-ink-500">{label}</span>
              <Icon className="size-3.5 text-ink-400" />
            </div>
            <p className="mt-1.5 truncate font-mono text-lg text-ink-100">{String(value)}</p>
            <div className="mt-1">
              <Badge tone={tone as never}>{hint}</Badge>
            </div>
          </div>
        ))}
      </div>

      {device?.devices && device.devices.length > 0 && (
        <div className="border-t border-ink-500/15 px-4 py-3">
          <p className="mb-2 text-[10px] uppercase tracking-widest text-ink-500">CUDA devices</p>
          <div className="flex flex-wrap gap-2">
            {device.devices.map((d) => (
              <span
                key={d.index}
                className="inline-flex items-center gap-2 rounded-lg border border-ink-500/20 bg-white/[0.03] px-2.5 py-1 text-[11px] text-ink-200"
              >
                <span className="font-mono text-emerald-signal">cuda:{d.index}</span>
                {d.name}
                <span className="text-ink-500">{d.memory_gb} GB</span>
              </span>
            ))}
          </div>
        </div>
      )}

      <div className="grid grid-cols-3 gap-3 border-t border-ink-500/15 p-4 text-center">
        {[
          { label: "Total", value: status?.total ?? "—", tone: "text-ink-100" },
          { label: "Available", value: status?.available ?? "—", tone: "text-emerald-signal" },
          { label: "Unavailable", value: status?.unavailable ?? "—", tone: "text-amber-tactical" },
        ].map((s) => (
          <div key={s.label}>
            <p className={`font-mono text-xl ${s.tone}`}>{String(s.value)}</p>
            <p className="text-[10px] uppercase tracking-widest text-ink-500">{s.label}</p>
          </div>
        ))}
      </div>
    </Panel>
  );
}
