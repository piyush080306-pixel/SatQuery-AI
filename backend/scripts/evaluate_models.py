"""Run benchmark evaluations and print the metrics.

This is a thin CLI over :func:`app.evaluation.benchmark_runner.run_evaluation`.
It never invents metrics: if the model or the dataset manifest is missing the
runner returns ``status = UNAVAILABLE`` with a reason, which is printed as-is.

Examples::

    python scripts/evaluate_models.py --list
    python scripts/evaluate_models.py --dataset synthetic_dev --model Siamese-U-Net
    python scripts/evaluate_models.py --all --model Siamese-U-Net
"""
from __future__ import annotations

import argparse
import json
import sys

import _common  # noqa: F401  (adds backend root to sys.path)
from _common import banner, info, kv, ok, section, warn

from app.config import settings
from app.evaluation.benchmark_runner import list_datasets, run_evaluation


def _print_datasets() -> int:
    banner("Benchmark datasets")
    for ds in list_datasets():
        marker = "present" if ds["present"] else "MISSING"
        print(f"  {ds['name']:<18} [{marker:<7}] {ds['task']}")
        print(f"      manifest: {ds['manifest']}")
        print(f"      {ds['description']}")
    print()
    info("Run scripts/prepare_datasets.py to create the layout / synthetic split.")
    return 0


def _print_result(result: dict) -> None:
    status = result.get("status")
    section(f"{result.get('dataset')} · {result.get('model')}")
    kv("status", status)
    if status != "COMPLETED":
        warn(result.get("reason", "unavailable"))
        return
    kv("official split", result.get("official_split"))
    kv("num samples", result.get("num_samples"))
    kv("model version", result.get("model_version"))
    metrics = result.get("metrics", {})
    if isinstance(metrics, dict):
        for key, value in metrics.items():
            kv(key, value)
    else:  # pragma: no cover - defensive
        kv("metrics", metrics)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dataset", default=None, help="dataset name")
    parser.add_argument("--model", default="Siamese-U-Net", help="registered model name")
    parser.add_argument("--split", default="val")
    parser.add_argument("--limit", type=int, default=None, help="max samples")
    parser.add_argument("--threshold", type=float, default=None,
                        help="change probability threshold (0..1; default configured value)")
    parser.add_argument("--all", action="store_true", help="evaluate every dataset")
    parser.add_argument("--list", action="store_true", help="list datasets and exit")
    args = parser.parse_args(argv)
    if args.threshold is not None and not 0.0 <= args.threshold <= 1.0:
        parser.error("--threshold must be between 0 and 1")

    settings.ensure_directories()

    if args.list or (not args.dataset and not args.all):
        return _print_datasets()

    banner("SatQuery AI — evaluation")
    kv("model", args.model)

    datasets = [d["name"] for d in list_datasets()] if args.all else [args.dataset]
    completed = 0
    for name in datasets:
        result = run_evaluation(
            name, args.model, split=args.split, limit=args.limit, threshold=args.threshold
        )
        _print_result(result)
        if result.get("status") == "COMPLETED":
            completed += 1
            out = settings.RESULTS_DIR + "/evaluation"
            info(f"report saved under {out}")

    print()
    if completed:
        ok(f"{completed}/{len(datasets)} dataset(s) evaluated")
    else:
        warn("no dataset could be evaluated (missing model or manifest)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
