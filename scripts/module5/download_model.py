"""Cache only the corrected Radiance v2 code and checkpoint at a pinned revision."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from huggingface_hub import hf_hub_download

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from backend.satellite.model_loader import MODEL_DIR, REPO, REVISION, file_hash, load_model  # noqa: E402


def main() -> None:
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    for filename in ("model.py", "best.pt"):
        hf_hub_download(REPO, filename, revision=REVISION, local_dir=MODEL_DIR)
    metadata = {"repository": REPO, "revision": REVISION,
                "checkpoint_filename": "best.pt", "checkpoint_version": "corrected_v2_2026-09-06",
                "checkpoint_sha256": file_hash(MODEL_DIR / "best.pt"),
                "model_code_sha256": file_hash(MODEL_DIR / "model.py"),
                "excluded_legacy_checkpoint": "legacy/v1_degenerate_best.pt",
                "license": "CC-BY-4.0", "architecture": "ViT-B/16 MAE encoder + four-stage upsampling head",
                "input": "[B,2,224,224] VV,VH dB clipped [-60,20], z-scored",
                "mean_db": [-12.577, -20.265], "std_db": [5.176, 5.870],
                "output": "[B,1,224,224] logits; sigmoid gives uncalibrated scores"}
    (MODEL_DIR / "provenance.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    model, device = load_model("cpu")
    print(json.dumps({"status": "PASS", "device_for_load": device, "checkpoint_sha256": metadata["checkpoint_sha256"],
                      "parameters": sum(p.numel() for p in model.parameters())}, indent=2))


if __name__ == "__main__":
    main()
