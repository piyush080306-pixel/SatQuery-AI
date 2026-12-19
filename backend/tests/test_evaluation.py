"""Evaluation metrics and benchmark runner."""
from __future__ import annotations

import numpy as np
import pytest
from types import SimpleNamespace

from app.evaluation import caption_metrics, change_metrics, fusion_metrics, grounding_metrics, vqa_metrics


# --------------------------------------------------------------------------- #
# Metric implementations
# --------------------------------------------------------------------------- #

def test_change_metrics_perfect_prediction():
    pred = np.array([[1, 0], [0, 1]], dtype=np.uint8)
    metrics = change_metrics.change_metrics(pred, pred)
    assert metrics["f1"] == 1.0
    assert metrics["iou"] == 1.0
    assert metrics["overall_accuracy"] == 1.0


def test_change_metrics_all_wrong():
    pred = np.array([[1, 0]], dtype=np.uint8)
    target = np.array([[0, 1]], dtype=np.uint8)
    metrics = change_metrics.change_metrics(pred, target)
    assert metrics["f1"] == 0.0


def test_vqa_open_ended_accuracy():
    metrics = vqa_metrics.vqa_metrics(["A bridge", "two"], [["the bridge"], ["two", "2"]])
    assert metrics["accuracy"] == 1.0
    assert metrics["protocol"].startswith("open_ended")


def test_vqa_closed_ended_majority_vote():
    metrics = vqa_metrics.vqa_metrics(["yes"], [["yes", "yes", "no"]], closed_ended=True)
    assert metrics["accuracy"] == 1.0


def test_grounding_metrics_identical_boxes():
    box = {"x_min": 0.0, "y_min": 0.0, "x_max": 10.0, "y_max": 10.0}
    metrics = grounding_metrics.grounding_metrics([[box]], [[box]])
    assert metrics["mean_iou"] == 1.0
    assert metrics["acc@0.5"] == 1.0
    assert metrics["acc@0.7"] == 1.0


def test_grounding_metrics_no_overlap():
    a = {"x_min": 0.0, "y_min": 0.0, "x_max": 1.0, "y_max": 1.0}
    b = {"x_min": 5.0, "y_min": 5.0, "x_max": 6.0, "y_max": 6.0}
    metrics = grounding_metrics.grounding_metrics([[a]], [[b]])
    assert metrics["mean_iou"] == 0.0
    assert metrics["acc@0.5"] == 0.0


def test_fusion_classification_and_iou():
    pred = np.array([[0, 1], [1, 0]], dtype=np.uint8)
    target = np.array([[0, 1], [1, 1]], dtype=np.uint8)
    metrics = fusion_metrics.fusion_metrics(pred, target, num_classes=2)
    assert "accuracy" in metrics
    assert "miou" in metrics
    assert 0.0 <= metrics["accuracy"] <= 1.0


def test_caption_metrics_reports_unavailable_without_libraries():
    metrics = caption_metrics.caption_metrics([["a bridge over water"]], ["a bridge over water"])
    assert metrics["num_samples"] == 1
    # nltk / pycocoevalcap are optional: the metric is None, never fabricated.
    assert metrics["bleu_4"] is None or isinstance(metrics["bleu_4"], float)
    assert metrics["cider"] is None or isinstance(metrics["cider"], float)


# --------------------------------------------------------------------------- #
# Benchmark runner + API
# --------------------------------------------------------------------------- #

def test_list_datasets_endpoint(client):
    resp = client.get("/api/v1/evaluation/datasets")
    assert resp.status_code == 200
    names = {d["name"] for d in resp.json()}
    assert {"bigearthnet_txt", "vrsbench", "rsvqa", "levir_cd", "synthetic_dev"} <= names
    for ds in resp.json():
        assert "present" in ds


def test_run_unknown_dataset_is_unavailable(client):
    resp = client.post(
        "/api/v1/evaluation/run",
        json={"dataset": "not-a-dataset", "model_name": "Siamese-U-Net"},
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "UNAVAILABLE"


def test_run_unknown_model_is_unavailable(client):
    resp = client.post(
        "/api/v1/evaluation/run",
        json={"dataset": "levir_cd", "model_name": "no-such-model"},
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "UNAVAILABLE"


def test_run_evaluation_uses_requested_split_and_records_threshold(tmp_path, monkeypatch):
    from app.evaluation import benchmark_runner

    dataset_root = tmp_path / "datasets"
    dataset_dir = dataset_root / "levir_cd"
    dataset_dir.mkdir(parents=True)
    (dataset_dir / "val.jsonl").write_text('{"split":"val"}\n', encoding="utf-8")
    (dataset_dir / "test.jsonl").write_text('{"split":"test"}\n', encoding="utf-8")
    result_root = tmp_path / "results"
    monkeypatch.setattr(benchmark_runner.settings, "DATASET_DIR", str(dataset_root))
    monkeypatch.setattr(benchmark_runner.settings, "RESULTS_DIR", str(result_root))

    model = SimpleNamespace(
        is_available=lambda: True,
        metadata=SimpleNamespace(
            provenance={},
            checkpoint_path="candidate.pt",
            version="test-version",
        ),
    )
    monkeypatch.setattr(
        benchmark_runner, "get_registry", lambda: SimpleNamespace(get=lambda name: model)
    )
    monkeypatch.setattr(
        benchmark_runner,
        "_eval_change",
        lambda current_model, rows, *, threshold: {
            "split": rows[0]["split"],
            "threshold": threshold,
        },
    )

    result = benchmark_runner.run_evaluation(
        "levir_cd", "Siamese-U-Net", split="test", threshold=0.73
    )

    assert result["status"] == "COMPLETED"
    assert result["metrics"] == {"split": "test", "threshold": 0.73}
    assert result["threshold"] == 0.73


@pytest.mark.slow
def test_run_levir_cd_without_manifest_is_unavailable(client, change_checkpoint):
    # The dev checkpoint makes the model available, but the official dataset
    # manifest is absent, so the runner must report UNAVAILABLE (never fake it).
    resp = client.post(
        "/api/v1/evaluation/run",
        json={"dataset": "levir_cd", "model_name": "Siamese-U-Net"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "UNAVAILABLE"
    assert "manifest" in body["reason"].lower() or "not found" in body["reason"].lower()


def test_evaluation_results_endpoint(client):
    resp = client.get("/api/v1/evaluation/results")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)
