"""Satellite preprocessing, evaluation and real pretrained inference checks."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import rasterio
from fastapi.testclient import TestClient
from rasterio.transform import from_origin
from shapely.geometry import box

from backend.api.main import app
from backend.satellite.evaluation import confusion_metrics, rasterize_positives
from backend.satellite.inference import infer_probability
from backend.satellite.model_loader import load_model
from backend.satellite.postprocessing import write_outputs
from backend.satellite.preprocessing import load_sar_db, normalize_sar, window_starts

ROOT = Path(__file__).resolve().parents[2]


def test_input_order_normalization_and_nodata(tmp_path: Path) -> None:
    path = tmp_path / "input.tif"
    profile = {"driver": "GTiff", "height": 3, "width": 3, "count": 2, "dtype": "float32",
               "crs": "EPSG:32642", "transform": from_origin(0, 30, 10, 10), "nodata": -9999.0}
    bands = np.full((2, 3, 3), -12.577, dtype="float32")
    bands[1] = -20.265
    bands[:, 0, 0] = -9999
    with rasterio.open(path, "w", **profile) as dst:
        dst.write(bands)
        dst.set_band_description(1, "VH")
        dst.set_band_description(2, "VV")
    with pytest.raises(ValueError, match="VV, VH"):
        load_sar_db(path)
    with rasterio.open(path, "r+") as dst:
        dst.set_band_description(1, "VV")
        dst.set_band_description(2, "VH")
    data, valid, _ = load_sar_db(path)
    normalized = normalize_sar(data, valid)
    assert not valid[0, 0] and valid.sum() == 8
    assert np.allclose(normalized[:, valid], 0, atol=1e-6)
    assert np.isfinite(normalized).all()


def test_windows_overlap_and_recombine() -> None:
    assert window_starts(515) == [0, 112, 224, 291]
    class ConstantModel:
        def eval(self):
            return self
        def __call__(self, x):
            import torch
            return torch.zeros((x.shape[0], 1, 224, 224), device=x.device)
    input_data = np.zeros((2, 260, 260), dtype="float32")
    valid = np.ones((260, 260), dtype=bool)
    valid[0, 0] = False
    output = infer_probability(ConstantModel(), input_data, valid, "cpu", batch_size=2)
    assert output.shape == (260, 260) and output[0, 0] == -9999
    assert np.allclose(output[valid], 0.5)


def test_polygon_rasterization_metrics_and_alignment(tmp_path: Path) -> None:
    transform = from_origin(0, 20, 10, 10)
    reference = rasterize_positives([box(0, 10, 10, 20)], (2, 2), transform)
    assert reference.tolist() == [[1, 0], [0, 0]]
    prediction = np.array([[1, 1], [0, 0]], dtype="uint8")
    metrics = confusion_metrics(prediction, reference, np.ones((2, 2), dtype=bool), 100)
    assert metrics["confusion_matrix"] == {"tp": 1, "fp": 1, "fn": 0, "tn": 2}
    assert metrics["iou"] == 0.5 and metrics["precision"] == 0.5
    with pytest.raises(ValueError):
        confusion_metrics(prediction, reference, np.zeros((2, 2), dtype=bool), 100)
    profile = {"driver": "GTiff", "height": 2, "width": 2, "count": 2,
               "dtype": "float32", "crs": "EPSG:32642", "transform": transform}
    products = write_outputs(np.array([[0.6, 0.1], [0.3, 0.8]], dtype="float32"),
                             np.array([[1, 1], [0, 1]], dtype=bool), profile, tmp_path)
    assert products["detected_pixels"] == 2
    with rasterio.open(tmp_path / "flood_mask.tif") as ds:
        assert ds.crs.to_epsg() == 32642 and ds.transform == transform
        assert ds.read(1).tolist() == [[1, 0], [255, 1]]
    assert products["polygon_count"] >= 1


def test_checkpoint_missing_and_real_inference(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        load_model("cpu", tmp_path)
    model, device = load_model()
    data, valid, _ = load_sar_db(ROOT / "data" / "raw" / "module5" / "sentinel1_flood.tif")
    normalized = normalize_sar(data[:, :224, :224], valid[:224, :224])
    score = infer_probability(model, normalized, valid[:224, :224], device, batch_size=1)
    assert score.shape == (224, 224) and np.isfinite(score[valid[:224, :224]]).all()
    assert np.min(score[valid[:224, :224]]) >= 0 and np.max(score[valid[:224, :224]]) <= 1


def test_satellite_api_reports_blocked_accuracy() -> None:
    client = TestClient(app)
    assert client.get("/satellite/status").json()["status"] == "ready_exploratory"
    assert client.get("/satellite/observations").status_code == 200
    results = client.get("/satellite/results")
    assert results.status_code == 200 and len(results.json()) == 1
    result_id = results.json()[0]["result_id"]
    assert client.get(f"/satellite/results/{result_id}").status_code == 200
    metrics = client.get(f"/satellite/results/{result_id}/metrics")
    assert metrics.status_code == 200 and metrics.json()["iou"] is None
    assert metrics.json()["status"].startswith("BLOCKED")
    assert client.get("/satellite/results/unknown").status_code == 404
