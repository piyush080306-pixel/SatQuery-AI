import { Link } from "react-router-dom";
import { Compass } from "lucide-react";
import { Button } from "../components/common/Button";

export function NotFoundPage() {
  return (
    <div className="grid min-h-[60vh] place-items-center">
      <div className="flex flex-col items-center gap-4 text-center">
        <span className="grid size-14 place-items-center rounded-2xl border border-cyan-signal/25 bg-cyan-signal/[0.07] text-cyan-signal">
          <Compass className="size-7" />
        </span>
        <div>
          <p className="font-mono text-xs uppercase tracking-[0.3em] text-ink-500">Error 404</p>
          <h2 className="mt-1 text-lg font-semibold text-ink-100">Sector not found</h2>
          <p className="mt-1 max-w-sm text-sm text-ink-400">
            The requested console route does not exist in this deployment.
          </p>
        </div>
        <Link to="/console">
          <Button variant="primary">Return to Command Console</Button>
        </Link>
      </div>
    </div>
  );
}
