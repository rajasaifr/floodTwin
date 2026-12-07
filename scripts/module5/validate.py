"""Read-only validation of cached Module 5 observations and outputs."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import rasterio
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))


def digest(path: Path) -> str:
    sha = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            sha.update(chunk)
    return sha.hexdigest()


def validate(root: Path = ROOT) -> dict:
    checks: dict[str, dict] = {}

    def check(name: str, action) -> None:
        try:
            detail = action()
            checks[name] = {"status": "PASS", "detail": detail}
        except Exception as exc:
            checks[name] = {"status": "FAIL", "detail": f"{type(exc).__name__}: {exc}"}

    raw = root / "data/raw/module5"
    out = root / "data/processed/module5"
    model = root / "models/radiance"

    def provenance():
        metadata = json.loads((model / "provenance.json").read_text())
        assert digest(model / "best.pt") == metadata["checkpoint_sha256"]
        assert digest(model / "model.py") == metadata["model_code_sha256"]
        assert metadata["checkpoint_version"].startswith("corrected_v2")
        return metadata["revision"]
    check("model_provenance", provenance)

    def source():
        metadata = json.loads((raw / "sentinel1_metadata.json").read_text())
        for key, filename in (("preflood", "sentinel1_preflood.tif"), ("flood", "sentinel1_flood.tif")):
            assert digest(raw / filename) == metadata["scenes"][key]["sha256"]
        assert metadata["band_order"] == ["VV", "VH"]
        return "Both scene hashes, acquisition metadata and VV/VH order match"
    check("source_provenance", source)

    def grids():
        names = [raw / "sentinel1_preflood.tif", raw / "sentinel1_flood.tif"] + [out / f for f in (
            "flood_probability.tif", "flood_mask.tif", "reference_flood.tif", "reference_water.tif",
            "evaluation_mask.tif", "otsu_change_baseline.tif")]
        with rasterio.open(names[0]) as reference:
            shape, transform, crs = reference.shape, reference.transform, reference.crs
            assert crs.to_epsg() == 32642 and reference.res == (10.0, 10.0)
            for path in names:
                with rasterio.open(path) as dataset:
                    assert (dataset.shape, dataset.transform, dataset.crs) == (shape, transform, crs), path.name
                    assert np.array_equal(dataset.dataset_mask(), reference.dataset_mask()), path.name
                    assert np.isfinite(dataset.read()[:, dataset.dataset_mask() > 0]).all(), path.name
                    if path.name.startswith("sentinel1_"):
                        assert dataset.count == 2 and dataset.descriptions == ("VV", "VH")
        return f"{len(names)} aligned EPSG:32642 rasters at 10 m"
    check("raster_alignment_and_values", grids)

    def results():
        inference = json.loads((out / "inference_metadata.json").read_text())
        evaluation = json.loads((out / "evaluation.json").read_text())
        assert inference["source_sha256"] == digest(raw / "sentinel1_flood.tif")
        assert inference["checkpoint_sha256"] == digest(model / "best.pt")
        with rasterio.open(out / "flood_probability.tif") as p, rasterio.open(out / "flood_mask.tif") as m, rasterio.open(out / "reference_flood.tif") as r, rasterio.open(out / "evaluation_mask.tif") as e:
            valid = p.dataset_mask() > 0
            probability, binary = p.read(1), m.read(1)
            threshold = inference["outputs"]["threshold"]
            assert np.all((probability[valid] >= 0) & (probability[valid] <= 1))
            assert np.array_equal(binary[valid], (probability[valid] >= threshold).astype("uint8"))
            assert int(binary[valid].sum()) == inference["outputs"]["detected_pixels"]
            assert int(binary[valid].sum() * 100) == evaluation["predicted_water_area_m2"]
            assert int(((binary == 1) & (r.read(1) == 1) & valid).sum() * 100) == evaluation["descriptive_overlap_area_m2"]
            assert not np.any(e.read(1)[valid])
            assert all(evaluation[key] is None for key in ("iou", "precision", "recall", "f1", "confusion_matrix"))
        polygons = json.loads((out / "flood_polygons.geojson").read_text())
        assert len(polygons["features"]) == inference["outputs"]["polygon_count"]
        return f"{inference['outputs']['detected_pixels']} detected pixels; formal accuracy remains BLOCKED"
    check("inference_and_reference", results)

    def metadata_and_api():
        def reject_constant(value):
            raise ValueError(f"Nonstandard JSON number: {value}")
        for path in (model / "provenance.json", raw / "sentinel1_metadata.json",
                     out / "inference_metadata.json", out / "reference_metadata.json", out / "evaluation.json"):
            json.loads(path.read_text(encoding="utf-8"), parse_constant=reject_constant)
        from fastapi.testclient import TestClient
        from backend.api.main import app
        client = TestClient(app)
        assert client.get("/satellite/status").json()["status"] == "ready_exploratory"
        assert client.get("/satellite/observations").status_code == 200
        listed = client.get("/satellite/results").json()
        assert len(listed) == 1
        result_id = listed[0]["result_id"]
        assert client.get(f"/satellite/results/{result_id}").status_code == 200
        metrics = client.get(f"/satellite/results/{result_id}/metrics")
        assert metrics.status_code == 200 and metrics.json()["iou"] is None
        return "Five strict JSON documents and satellite GET endpoints"
    check("metadata_and_backend", metadata_and_api)

    def figures():
        for name in ("sentinel1_flood_vv", "model_detection", "unosat_reference", "descriptive_overlap", "flood_probability"):
            with Image.open(root / "results/module5/figures" / f"{name}.png") as figure:
                figure.verify()
        return "Five readable actual-data figures"
    check("figures", figures)

    return {"module": 5, "checks": checks, "failed": sum(v["status"] == "FAIL" for v in checks.values()),
            "accuracy": "BLOCKED: no confirmed negative UNOSAT coverage; temporal and radar-domain differences"}


if __name__ == "__main__":
    report = validate()
    print(json.dumps(report, indent=2))
    raise SystemExit(1 if report["failed"] else 0)
