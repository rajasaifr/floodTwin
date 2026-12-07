"""Run pinned Radiance v2 on real, georeferenced August 20 Sentinel-1 RTC."""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from backend.satellite.inference import infer_probability  # noqa: E402
from backend.satellite.model_loader import MODEL_DIR, load_model  # noqa: E402
from backend.satellite.postprocessing import write_outputs  # noqa: E402
from backend.satellite.preprocessing import load_sar_db, normalize_sar  # noqa: E402

SOURCE = ROOT / "data" / "raw" / "module5" / "sentinel1_flood.tif"
OUTPUT = ROOT / "data" / "processed" / "module5"


def main() -> None:
    if not (MODEL_DIR / "provenance.json").is_file():
        raise FileNotFoundError("Run scripts/module5/download_model.py first")
    data, valid, profile = load_sar_db(SOURCE)
    normalized = normalize_sar(data, valid)
    model, device = load_model()
    start = time.perf_counter()
    probability = infer_probability(model, normalized, valid, device, batch_size=4)
    runtime = time.perf_counter() - start
    output = write_outputs(probability, valid, profile, OUTPUT, threshold=0.25)
    source_meta = json.loads((SOURCE.parent / "sentinel1_metadata.json").read_text(encoding="utf-8"))
    model_meta = json.loads((MODEL_DIR / "provenance.json").read_text(encoding="utf-8"))
    metadata = {"classification": "exploratory_pretrained_satellite_detection_RTC_domain_shift",
                "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "acquisition_utc": source_meta["scenes"]["flood"]["acquisition_utc"],
                "source_scene": source_meta["scenes"]["flood"]["stac_item_id"],
                "source_sha256": source_meta["scenes"]["flood"]["sha256"],
                "model_revision": model_meta["revision"], "checkpoint_sha256": model_meta["checkpoint_sha256"],
                "preprocessing": "VV,VH RTC gamma0 linear converted to dB; clip [-60,20]; Radiance mean/std z-score",
                "inference": "224x224 windows, 112 stride, batch 4, average overlapping scores",
                "device": device, "gpu_name": torch.cuda.get_device_name(0) if device == "cuda" else None,
                "inference_seconds": runtime,
                "input_shape": list(data.shape), "probability_min_max": [float(probability[valid].min()),
                                                                   float(probability[valid].max())],
                "outputs": {key: (value.replace(str(ROOT) + "\\", "").replace("\\", "/")
                                  if isinstance(value, str) and value.startswith(str(ROOT)) else value)
                            for key, value in output.items()},
                "warning": "Scores uncalibrated; RTC gamma0 differs from sigma0 training domain; not a forecast"}
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / "inference_metadata.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(metadata, indent=2), flush=True)


if __name__ == "__main__":
    main()
