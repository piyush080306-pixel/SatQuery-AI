import { NavLink } from "react-router-dom";
import {
  Activity,
  BarChart3,
  Boxes,
  ChevronsLeft,
  ChevronsRight,
  History,
  Radar,
  SplitSquareHorizontal,
} from "lucide-react";
import { cn } from "../../utils/cn";
import { useUiStore } from "../../store/uiStore";
import { useHealth } from "../../hooks/useHealth";
import { Badge } from "../common/Badge";

const NAV = [
  { to: "/console", label: "Command Console", icon: Radar, hint: "Agentic query hub" },
  {
    to: "/workspace/change-detection",
    label: "Change Studio",
    icon: SplitSquareHorizontal,
    hint: "Dual-observation compare",
  },
  { to: "/models", label: "Model Registry", icon: Boxes, hint: "Weights & telemetry" },
  { to: "/evaluation", label: "Evaluation Hub", icon: BarChart3, hint: "Benchmark metrics" },
  { to: "/history", label: "Analysis History", icon: History, hint: "Traces & reports" },
];

export function Sidebar() {
  const collapsed = useUiStore((s) => s.sidebarCollapsed);
  const toggle = useUiStore((s) => s.toggleSidebar);
  const { data: health, isError, isLoading } = useHealth();

  const online = Boolean(health) && !isError;
  const statusLabel = isLoading ? "Probing" : online ? "Online" : "Offline";
  const statusTone = isLoading ? "info" : online ? "success" : "danger";

  return (
    <aside
      className={cn(
        "glass-strong z-20 flex h-full shrink-0 flex-col border-r border-ink-500/15 transition-[width] duration-300",
        collapsed ? "w-[76px]" : "w-64",
      )}
    >
      <div className="flex items-center gap-3 border-b border-ink-500/15 px-4 py-4">
        <span className="relative grid size-9 shrink-0 place-items-center rounded-xl border border-cyan-signal/30 bg-cyan-signal/10">
          <Radar className="size-5 text-cyan-signal" />
          <span className="absolute inset-0 rounded-xl border border-cyan-signal/20 animate-pulse-soft" />
        </span>
        {!collapsed && (
          <div className="min-w-0">
            <p className="truncate text-sm font-semibold tracking-wide text-ink-100">
              SatQuery <span className="text-cyan-signal">AI</span>
            </p>
            <p className="truncate text-[10px] uppercase tracking-[0.2em] text-ink-400">
              Geospatial Intel
            </p>
          </div>
        )}
      </div>

      <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-4">
        {NAV.map(({ to, label, icon: Icon, hint }) => (
          <NavLink
            key={to}
            to={to}
            title={collapsed ? label : hint}
            className={({ isActive }) =>
              cn(
                "group relative flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm transition-all",
                isActive
                  ? "bg-cyan-signal/12 text-cyan-signal"
                  : "text-ink-300 hover:bg-white/[0.05] hover:text-ink-100",
                collapsed && "justify-center px-0",
              )
            }
          >
            {({ isActive }) => (
              <>
                {isActive && (
                  <span className="absolute left-0 top-1/2 h-6 w-0.5 -translate-y-1/2 rounded-r bg-cyan-signal shadow-glow-cyan" />
                )}
                <Icon className="size-[18px] shrink-0" />
                {!collapsed && <span className="truncate">{label}</span>}
              </>
            )}
          </NavLink>
        ))}
      </nav>

      <div className="space-y-3 border-t border-ink-500/15 p-3">
        {!collapsed && (
          <div className="rounded-xl border border-ink-500/15 bg-white/[0.02] p-3">
            <div className="flex items-center justify-between">
              <span className="text-[10px] uppercase tracking-widest text-ink-400">Backend</span>
              <Badge tone={statusTone} dot pulse={online}>
                {statusLabel}
              </Badge>
            </div>
            {online && (
              <div className="mt-2 space-y-1 text-[11px] text-ink-400">
                <p className="flex items-center justify-between">
                  <span>Models</span>
                  <span className="font-mono text-ink-200">
                    {String((health?.models as { available?: number } | undefined)?.available ?? "—")}
                    /{String((health?.models as { total?: number } | undefined)?.total ?? "—")}
                  </span>
                </p>
                <p className="flex items-center justify-between">
                  <span>Device</span>
                  <span className="font-mono text-ink-200">
                    {String((health?.gpu as { resolved_device?: string } | undefined)?.resolved_device ?? "—")}
                  </span>
                </p>
              </div>
            )}
          </div>
        )}
        <button
          onClick={toggle}
          className={cn(
            "flex w-full items-center gap-2 rounded-lg px-3 py-2 text-xs text-ink-400 transition hover:bg-white/[0.05] hover:text-ink-100",
            collapsed && "justify-center px-0",
          )}
          title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
        >
          {collapsed ? (
            <ChevronsRight className="size-4" />
          ) : (
            <>
              <ChevronsLeft className="size-4" />
              <span>Collapse</span>
            </>
          )}
        </button>
      </div>
    </aside>
  );
}

export function SidebarActivityIcon() {
  return <Activity className="size-4" />;
}
