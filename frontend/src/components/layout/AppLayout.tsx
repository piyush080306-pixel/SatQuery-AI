import type { ReactNode } from "react";
import { Outlet, useLocation } from "react-router-dom";
import { Sidebar } from "./Sidebar";
import { TopBar } from "./TopBar";

const TITLES: Record<string, { title: string; subtitle: string }> = {
  "/console": {
    title: "Agentic Command Console",
    subtitle: "Natural-language querying · multimodal ingestion · auditable execution traces",
  },
  "/workspace/change-detection": {
    title: "Dual-Observation & Change Detection Studio",
    subtitle: "Synchronized bi-temporal compare · slider wipe · change-probability heatmap",
  },
  "/models": {
    title: "Model Registry & Telemetry",
    subtitle: "Checkpoint provenance · availability states · device placement",
  },
  "/evaluation": {
    title: "Benchmark Evaluation & Research Hub",
    subtitle: "Official dataset metrics · before/after adaptation comparison",
  },
  "/history": {
    title: "Analysis History & Reports",
    subtitle: "Persisted analyses · execution traces · PDF/JSON report export",
  },
};

function resolveTitle(pathname: string) {
  if (TITLES[pathname]) return TITLES[pathname];
  const match = Object.keys(TITLES).find((key) => pathname.startsWith(key));
  return match ? TITLES[match] : { title: "SatQuery AI", subtitle: "" };
}

export function AppLayout({ children }: { children?: ReactNode }) {
  const { pathname } = useLocation();
  const { title, subtitle } = resolveTitle(pathname);

  return (
    <div className="flex h-screen w-full overflow-hidden">
      <Sidebar />
      <div className="flex min-w-0 flex-1 flex-col">
        <TopBar title={title} subtitle={subtitle} />
        <main className="grid-lines min-h-0 flex-1 overflow-y-auto">
          <div className="mx-auto w-full max-w-[1600px] p-5">{children ?? <Outlet />}</div>
        </main>
      </div>
    </div>
  );
}
