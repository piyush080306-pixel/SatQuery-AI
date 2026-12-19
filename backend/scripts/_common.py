"""Shared bootstrap and console helpers for the SatQuery AI CLI scripts.

Importing this module:

* adds the backend root to ``sys.path`` so the scripts can be executed
  directly (``python scripts/train_models.py ...``) without installing the
  package, and
* exposes a handful of tiny console helpers so every script prints a
  consistent, readable summary.

Nothing here fabricates results: helpers only format what the application
actually computed.
"""
from __future__ import annotations

import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))


def banner(title: str) -> None:
    print("=" * 74)
    print(title)
    print("=" * 74)


def section(title: str) -> None:
    print(f"\n--- {title} " + "-" * max(0, 68 - len(title)))


def ok(message: str) -> None:
    print(f"  [ OK ]  {message}")


def warn(message: str) -> None:
    print(f"  [WARN]  {message}")


def fail(message: str) -> None:
    print(f"  [FAIL]  {message}")


def info(message: str) -> None:
    print(f"  [info]  {message}")


def kv(key: str, value: object) -> None:
    print(f"    {key:<28} {value}")
