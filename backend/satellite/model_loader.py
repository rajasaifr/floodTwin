"""Load the corrected Radiance SEN1Floods11 v2 checkpoint without training."""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[2]
MODEL_DIR = ROOT / "models" / "radiance"
REPO = "stratus-labs/radiance-sen1floods11-v1"
REVISION = "abb11400995b05dc1045ee65ea3e7355a957fc87"


def file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_model(device: str | None = None, model_dir: Path = MODEL_DIR):
    code = model_dir / "model.py"
    checkpoint = model_dir / "best.pt"
    if not code.is_file() or not checkpoint.is_file():
        raise FileNotFoundError("Corrected Radiance model.py or best.pt missing; run scripts/module5/download_model.py")
    provenance = model_dir / "provenance.json"
    if provenance.is_file():
        saved = json.loads(provenance.read_text(encoding="utf-8"))
        if saved.get("revision") != REVISION or saved.get("checkpoint_sha256") != file_hash(checkpoint):
            raise RuntimeError("Radiance checkpoint does not match pinned provenance")
    spec = importlib.util.spec_from_file_location("radiance_upstream_model", code)
    if spec is None or spec.loader is None:
        raise RuntimeError("Cannot import upstream Radiance model")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    model = module.RadianceSegModel(module.RadianceMAE(img_size=224, patch_size=16, in_chans=2))
    state = torch.load(checkpoint, map_location="cpu", weights_only=True)
    model.load_state_dict(state["model"], strict=True)
    selected = device or ("cuda" if torch.cuda.is_available() else "cpu")
    model.to(selected).eval()
    return model, selected
