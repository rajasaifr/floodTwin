"""Shared paths and strict JSON output for Module 12 evaluation."""
from __future__ import annotations
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'results/module12'
FIGURES = OUT / 'figures'

def save(name: str, record: dict) -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / name
    path.write_text(json.dumps(record, indent=2, ensure_ascii=False, allow_nan=False) + '\n', encoding='utf-8')
    return path

def read(name: str) -> dict:
    return json.loads((OUT / name).read_text(encoding='utf-8'))
