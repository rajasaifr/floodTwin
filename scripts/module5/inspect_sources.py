"""Print cached source inventory without downloading or rewriting data."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    raw = json.loads((ROOT / "data/raw/module5/sentinel1_metadata.json").read_text())
    model = json.loads((ROOT / "models/radiance/provenance.json").read_text())
    reference = json.loads((ROOT / "data/processed/module5/reference_metadata.json").read_text())
    print(json.dumps({"satellite_source": raw["source"],
                      "scenes": {name: {"id": scene["stac_item_id"], "acquisition_utc": scene["acquisition_utc"]}
                                 for name, scene in raw["scenes"].items()},
                      "model": {"repository": model["repository"], "revision": model["revision"],
                                "checkpoint_sha256": model["checkpoint_sha256"]},
                      "reference": {"source": reference["source"], "date": reference["reference_date"],
                                    "coverage": reference["analysis_coverage_status"]}}, indent=2))


if __name__ == "__main__":
    main()
