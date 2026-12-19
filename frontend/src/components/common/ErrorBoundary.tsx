import { Component, type ErrorInfo, type ReactNode } from "react";
import { RefreshCw, ShieldAlert } from "lucide-react";

interface Props {
  children: ReactNode;
}

interface State {
  error: Error | null;
}

/**
 * Top-level safety net. If a screen throws during render we show an honest,
 * recoverable error surface instead of a blank page — the interface must never
 * silently die or mask a failure.
 */
export class ErrorBoundary extends Component<Props, State> {
  state: State = { error: null };

  static getDerivedStateFromError(error: Error): State {
    return { error };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    // Surface the failure in the console for diagnosis; never swallow it.
    console.error("Unhandled UI error:", error, info.componentStack);
  }

  private reset = () => this.setState({ error: null });

  render() {
    const { error } = this.state;
    if (!error) return this.props.children;

    return (
      <div className="grid min-h-screen place-items-center bg-obsidian px-6 text-ink-100">
        <div className="w-full max-w-lg rounded-2xl border border-rose-alert/30 bg-rose-alert/[0.06] p-6">
          <div className="flex items-center gap-2 text-rose-alert">
            <ShieldAlert className="size-5" />
            <h1 className="text-sm font-semibold uppercase tracking-widest">
              Interface error
            </h1>
          </div>
          <p className="mt-3 text-sm text-ink-300">
            A screen failed to render. This is reported honestly rather than masked. The
            details below can be shared with the engineering team.
          </p>
          <pre className="mt-3 max-h-48 overflow-auto rounded-lg bg-obsidian/70 p-3 font-mono text-[11px] text-rose-alert/90">
            {error.message || String(error)}
          </pre>
          <div className="mt-4 flex gap-2">
            <button
              onClick={this.reset}
              className="inline-flex items-center gap-2 rounded-lg border border-cyan-signal/40 bg-cyan-signal/10 px-3 py-2 text-xs font-medium text-cyan-signal transition hover:bg-cyan-signal/20"
            >
              <RefreshCw className="size-3.5" /> Try again
            </button>
            <button
              onClick={() => window.location.reload()}
              className="inline-flex items-center gap-2 rounded-lg border border-ink-500/30 px-3 py-2 text-xs font-medium text-ink-300 transition hover:bg-white/[0.05]"
            >
              Reload application
            </button>
          </div>
        </div>
      </div>
    );
  }
}
