import { useEffect, useRef, useState } from "react";

/** Probe whether an image URL resolves (used to show honest fallbacks). */
export function useImageProbe(url: string | null): {
  status: "idle" | "loading" | "loaded" | "error";
} {
  const [status, setStatus] = useState<"idle" | "loading" | "loaded" | "error">("idle");
  const token = useRef(0);

  useEffect(() => {
    if (!url) {
      setStatus("idle");
      return;
    }
    const current = ++token.current;
    setStatus("loading");
    const img = new Image();
    img.onload = () => {
      if (current === token.current) setStatus("loaded");
    };
    img.onerror = () => {
      if (current === token.current) setStatus("error");
    };
    img.src = url;
    return () => {
      img.onload = null;
      img.onerror = null;
    };
  }, [url]);

  return { status };
}
