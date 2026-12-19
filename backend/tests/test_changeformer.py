"""ChangeFormer adapter contract tests using a tiny local test model."""
from __future__ import annotations

import sys
import types

import numpy as np
import pytest
import torch
from torch import nn

from app.models.change_detection.changeformer_adapter import ChangeFormerAdapter


class TinyChangeFormer(nn.Module):
    in_channels = 3

    def forward(self, image_a, image_b):
        return {"change_logits": torch.zeros((1, 1, 4, 4), device=image_a.device)}


def test_changeformer_runs_plugin_inference_on_cpu(tmp_path, monkeypatch):
    plugin = types.ModuleType("changeformer_impl")
    plugin.build_changeformer = lambda **architecture: TinyChangeFormer()
    monkeypatch.setitem(sys.modules, "changeformer_impl", plugin)

    checkpoint = tmp_path / "changeformer.pt"
    torch.save(
        {"state_dict": TinyChangeFormer().state_dict(), "meta": {"architecture": {}}},
        checkpoint,
    )
    model = ChangeFormerAdapter()
    model.metadata.checkpoint_path = str(checkpoint)
    model.metadata.device = "cpu"

    output = model.predict({
        "image_a": np.zeros((3, 8, 8), dtype=np.float32),
        "image_b": np.ones((3, 8, 8), dtype=np.float32),
        "threshold": 0.6,
    })

    assert output.status == "COMPLETED"
    assert output.data["probability_map"].shape == (8, 8)
    assert output.data["change_mask"].shape == (8, 8)
    assert output.data["changed_pixels"] == 0
    assert model.metadata.device == "cpu"


def test_changeformer_reports_missing_implementation(tmp_path, monkeypatch):
    monkeypatch.delitem(sys.modules, "changeformer_impl", raising=False)
    model = ChangeFormerAdapter()
    model.metadata.checkpoint_path = str(tmp_path / "changeformer.pt")

    available, reason = model._check_availability()

    assert not available
    assert reason and "changeformer_impl" in reason


def test_changeformer_rejects_mismatched_images(tmp_path, monkeypatch):
    plugin = types.ModuleType("changeformer_impl")
    plugin.build_changeformer = lambda **architecture: TinyChangeFormer()
    monkeypatch.setitem(sys.modules, "changeformer_impl", plugin)
    checkpoint = tmp_path / "changeformer.pt"
    torch.save({"state_dict": TinyChangeFormer().state_dict(), "meta": {}}, checkpoint)

    model = ChangeFormerAdapter()
    model.metadata.checkpoint_path = str(checkpoint)
    model.metadata.device = "cpu"
    model.load()
    output = model.predict({
        "image_a": np.zeros((3, 8, 8), dtype=np.float32),
        "image_b": np.zeros((3, 7, 8), dtype=np.float32),
    })

    assert output.status == "FAILED"
    assert "shapes differ" in output.errors[0]
