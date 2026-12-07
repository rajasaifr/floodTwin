"""Read-only access to the allowlisted historical satellite experiment."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "module5"
PROCESSED = ROOT / "data" / "processed" / "module5"
RESULT_ID = "radiance_v2_s1_20250820_rtc"


class SatelliteResultError(Exception):
    """No verified allowlisted satellite result is available."""


def _read(path: Path) -> dict:
    if not path.is_file():
        raise SatelliteResultError(f"Missing satellite prerequisite: {path.name}")
    return json.loads(path.read_text(encoding="utf-8"))


def status() -> dict:
    prerequisites = {
        "pre_flood_raster": RAW / "sentinel1_preflood.tif",
        "flood_raster": RAW / "sentinel1_flood.tif",
        "model_checkpoint": ROOT / "models" / "radiance" / "best.pt",
        "probability_raster": PROCESSED / "flood_probability.tif",
        "binary_mask": PROCESSED / "flood_mask.tif",
        "reference": PROCESSED / "reference_flood.tif",
        "inference_metadata": PROCESSED / "inference_metadata.json",
    }
    present = {name: path.is_file() for name, path in prerequisites.items()}
    return {"module": 5, "status": "ready_exploratory" if all(present.values()) else "unavailable",
            "prerequisites": present, "historical_accuracy": "BLOCKED: temporal offset, no confirmed dry reference, RTC domain shift",
            "independent_of_sfincs": True}


def observations() -> dict:
    return _read(RAW / "sentinel1_metadata.json")


def list_results() -> list[dict]:
    if not (PROCESSED / "inference_metadata.json").is_file():
        return []
    return [{"result_id": RESULT_ID, "classification": "exploratory_pretrained_satellite_detection_RTC_domain_shift",
             "acquisition_utc": _read(PROCESSED / "inference_metadata.json")["acquisition_utc"]}]


def result(result_id: str) -> dict:
    if result_id != RESULT_ID:
        raise SatelliteResultError("Unknown satellite result ID")
    record = _read(PROCESSED / "inference_metadata.json")
    required = ("flood_probability.tif", "flood_mask.tif", "flood_polygons.geojson")
    if any(not (PROCESSED / name).is_file() for name in required):
        raise SatelliteResultError("Satellite result files are incomplete")
    return {"result_id": RESULT_ID, **record}


def metrics(result_id: str) -> dict:
    result(result_id)
    return {"result_id": RESULT_ID, **_read(PROCESSED / "evaluation.json")}
