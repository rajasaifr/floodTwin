"""Create actual-data infrastructure and class-summary figures."""
from __future__ import annotations

import json
from pathlib import Path

import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import rasterio
from rasterio.plot import show

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data/processed/module6"
OUT = ROOT / "results/module6"


def main() -> None:
    summary = json.loads((DATA / "impact_summary.json").read_text())
    segments = gpd.read_file(DATA / "road_segments.geojson")
    facilities = gpd.read_file(DATA / "infrastructure_inventory.geojson")
    facilities = facilities[facilities["category"] == "facility"]
    OUT.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(10, 9))
    with rasterio.open(ROOT / "data/processed/module5/flood_mask.tif") as source:
        mask = source.read(1, masked=True)
        show(mask, transform=source.transform, ax=ax, cmap="Blues", alpha=0.45)
    colors = {"intersecting_detected_water": "#b2182b", "near_detected_water": "#ef8a62",
              "outside_detected_water": "#4d4d4d", "outside_observation": "#9e9e9e"}
    for label, color in colors.items():
        selected = segments[segments["exposure_class"] == label]
        if len(selected):
            selected.plot(ax=ax, color=color, linewidth=1.2 if label.startswith("intersecting") else 0.55, label=label.replace("_", " "))
    if len(facilities):
        facilities.plot(ax=ax, color="#542788", markersize=25, marker="^", label="Mapped facilities")
    ax.set_title("Nowshera exploratory satellite-model exposure, Sentinel-1 20 Aug 2025")
    ax.set_xlabel("Easting (m), EPSG:32642")
    ax.set_ylabel("Northing (m), EPSG:32642")
    ax.legend(loc="lower left", fontsize=7)
    ax.set_aspect("equal")
    fig.text(.02, .02, "Radiance v2 on RTC gamma0; intersections are neither observed damage nor road safety. OSM: © contributors.", fontsize=7)
    fig.tight_layout(rect=(0, .03, 1, 1))
    fig.savefig(OUT / "infrastructure_flood_map.png", dpi=170)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(9, 5))
    labels = list(colors)
    lengths = [summary["roads_length_km_by_class"].get(label, 0) for label in labels]
    ax.barh([label.replace("_", " ") for label in labels], lengths, color=[colors[label] for label in labels])
    ax.set_xlabel("Mapped road centreline length (km)")
    ax.set_title("Exploratory satellite-model road exposure; 30 m near threshold")
    for index, length in enumerate(lengths):
        ax.text(length + .05, index, f"{length:.2f}", va="center", fontsize=8)
    fig.tight_layout()
    fig.savefig(OUT / "exposure_summary.png", dpi=170)
    plt.close(fig)
    print(f"Saved two figures in {OUT}")


if __name__ == "__main__":
    main()
