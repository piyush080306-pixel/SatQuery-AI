import { useEffect, useState } from "react";
import { Cpu, Github, ShieldCheck } from "lucide-react";
import { Badge } from "../common/Badge";
import { useHealth } from "../../hooks/useHealth";
import { API_BASE_URL } from "../../services/api";

interface TopBarProps {
  title: string;
  subtitle?: string;
}

export function TopBar({ title, subtitle }: TopBarProps) {
  const { data: health, isError } = useHealth();
  const [clock, setClock] = useState(() => new Date());

  useEffect(() => {
    const id = window.setInterval(() => setClock(new Date()), 1000);
    return () => window.clearInterval(id);
  }, []);

  const device = (health?.gpu as { resolved_device?: string } | undefined)?.resolved_device;
  const cuda = (health?.gpu as { cuda_available?: boolean } | undefined)?.cuda_available;

  return (
    <header className="glass sticky top-0 z-10 flex items-center justify-between gap-4 border-b border-ink-500/15 px-5 py-3">
      <div className="min-w-0">
        <h1 className="truncate text-base font-semibold tracking-wide text-ink-100">{title}</h1>
        {subtitle && <p className="truncate text-xs text-ink-400">{subtitle}</p>}
      </div>

      <div className="flex items-center gap-2">
        <Badge
          tone={isError ? "danger" : "success"}
          dot
          pulse={!isError}
          title={API_BASE_URL}
          className="hidden sm:inline-flex"
        >
          {isError ? "API offline" : "API linked"}
        </Badge>
        <span
          className="hidden items-center gap-1.5 rounded-full border border-ink-500/25 bg-white/[0.03] px-2.5 py-0.5 text-[11px] text-ink-300 md:inline-flex"
          title="Inference device resolved by the backend"
        >
          <Cpu className="size-3.5 text-amber-tactical" />
          <span className="font-mono">{device ?? "cpu"}</span>
          {cuda && <span className="text-emerald-signal">· cuda</span>}
        </span>
        <span className="hidden items-center gap-1.5 rounded-full border border-ink-500/25 bg-white/[0.03] px-2.5 py-0.5 text-[11px] text-ink-300 lg:inline-flex">
          <ShieldCheck className="size-3.5 text-cyan-signal" />
          <span className="font-mono">{clock.toLocaleTimeString()}</span>
        </span>
        <a
          href="http://localhost:8000/docs"
          target="_blank"
          rel="noreferrer"
          className="hidden items-center gap-1.5 rounded-full border border-ink-500/25 bg-white/[0.03] px-2.5 py-0.5 text-[11px] text-ink-300 transition hover:text-cyan-signal xl:inline-flex"
        >
          <Github className="size-3.5" />
          API Docs
        </a>
      </div>
    </header>
  );
}
