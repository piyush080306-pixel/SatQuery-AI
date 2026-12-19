"""Dataset manifest preparation tests."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from scripts.prepare_datasets import write_levir_cd_manifests


def test_write_levir_cd_manifests_preserves_official_splits(tmp_path: Path):
    root = tmp_path / "levir_cd"
    for split in ("train", "val", "test"):
        for folder in ("A", "B", "label"):
            directory = root / split / folder
            directory.mkdir(parents=True)
            (directory / f"{split}_1.png").write_bytes(b"fixture")

    manifests = write_levir_cd_manifests(root)

    assert set(manifests) == {"train", "val", "test"}
    for split, manifest in manifests.items():
        rows = [json.loads(line) for line in manifest.read_text(encoding="utf-8").splitlines()]
        assert len(rows) == 1
        assert Path(rows[0]["a"]).parent.name == "A"
        assert Path(rows[0]["b"]).parent.name == "B"
        assert Path(rows[0]["mask"]).parent.name == "label"


def test_write_levir_cd_manifests_rejects_mismatched_names(tmp_path: Path):
    root = tmp_path / "levir_cd"
    split_root = root / "train"
    for folder in ("A", "B", "label"):
        (split_root / folder).mkdir(parents=True)
    (split_root / "A" / "same.png").write_bytes(b"fixture")
    (split_root / "B" / "different.png").write_bytes(b"fixture")
    (split_root / "label" / "same.png").write_bytes(b"fixture")

    with pytest.raises(ValueError, match="names do not match"):
        write_levir_cd_manifests(root)
