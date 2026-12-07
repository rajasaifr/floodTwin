"""Generate maps from actual Sentinel-1, model and UNOSAT raster products."""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from matplotlib.patches import Patch
import numpy as np
import rasterio

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "module5"
PROCESSED = ROOT / "data" / "processed" / "module5"
FIGURES = ROOT / "results" / "module5" / "figures"


def main() -> None:
    metadata = json.loads((RAW / "sentinel1_metadata.json").read_text(encoding="utf-8"))
    with rasterio.open(RAW / "sentinel1_flood.tif") as source:
        vv = source.read(1)
        valid = source.dataset_mask() > 0
        bounds = source.bounds
    with rasterio.open(PROCESSED / "flood_probability.tif") as source:
        probability = source.read(1)
    with rasterio.open(PROCESSED / "flood_mask.tif") as source:
        detected = source.read(1) == 1
    with rasterio.open(PROCESSED / "reference_flood.tif") as source:
        reference = source.read(1) == 1
    with rasterio.open(PROCESSED / "reference_water.tif") as source:
        other_water = source.read(1) == 1
    extent = [bounds.left, bounds.right, bounds.bottom, bounds.top]
    date = metadata["scenes"]["flood"]["acquisition_utc"][:16].replace("T", " ") + " UTC"
    FIGURES.mkdir(parents=True, exist_ok=True)

    def base(title: str):
        fig, ax = plt.subplots(figsize=(8, 7))
        ax.set(title=title, xlabel="Easting (m, EPSG:32642)", ylabel="Northing (m, EPSG:32642)")
        ax.set_xlim(bounds.left, bounds.right)
        ax.set_ylim(bounds.bottom, bounds.top)
        ax.plot([bounds.left + 300, bounds.left + 1300], [bounds.bottom + 250] * 2,
                color="black", linewidth=3)
        ax.text(bounds.left + 800, bounds.bottom + 300, "1 km", ha="center", fontsize=9)
        return fig, ax

    fig, ax = base(f"Sentinel-1 RTC VV (dB), {date}")
    im = ax.imshow(np.where(valid, vv, np.nan), extent=extent, origin="upper", cmap="gray",
                   vmin=-25, vmax=5)
    fig.colorbar(im, ax=ax, label="RTC gamma-nought VV (dB)")
    fig.tight_layout()
    fig.savefig(FIGURES / "sentinel1_flood_vv.png", dpi=160)
    plt.close(fig)

    fig, ax = base(f"Radiance v2 detected water, {date}")
    ax.imshow(np.where(valid, vv, np.nan), extent=extent, origin="upper", cmap="gray", vmin=-25, vmax=5)
    ax.imshow(np.where(detected, 1.0, np.nan), extent=extent, origin="upper", cmap="Blues",
              alpha=0.65, vmin=0, vmax=1)
    ax.legend(handles=[Patch(facecolor="#1f78b4", label="Model score ≥ 0.25")], loc="upper right")
    fig.tight_layout()
    fig.savefig(FIGURES / "model_detection.png", dpi=160)
    plt.close(fig)

    fig, ax = base("UNOSAT preliminary flood polygons, Sentinel-2, 20 Aug 2025")
    ax.imshow(np.where(valid, vv, np.nan), extent=extent, origin="upper", cmap="gray", vmin=-25, vmax=5)
    ax.imshow(np.where(other_water, 1.0, np.nan), extent=extent, origin="upper",
              cmap=ListedColormap(["#49a5d6"]), alpha=0.5)
    ax.imshow(np.where(reference, 1.0, np.nan), extent=extent, origin="upper",
              cmap=ListedColormap(["#f5b029"]), alpha=0.8)
    ax.legend(handles=[Patch(facecolor="#f5b029", label="UNOSAT FloodExtent"),
                       Patch(facecolor="#49a5d6", label="UNOSAT WaterExtent")], loc="upper right")
    fig.tight_layout()
    fig.savefig(FIGURES / "unosat_reference.png", dpi=160)
    plt.close(fig)

    # These are spatial overlap classes, deliberately not TP/FP/FN accuracy labels.
    classes = np.zeros(valid.shape, dtype="uint8")
    classes[valid & detected & ~reference] = 1
    classes[valid & reference & ~detected] = 2
    classes[valid & detected & reference] = 3
    fig, ax = base("Descriptive overlap: radar 13:13 vs optical 08:35 UTC")
    ax.imshow(np.where(valid, vv, np.nan), extent=extent, origin="upper", cmap="gray", vmin=-25, vmax=5)
    colors = ListedColormap(["#27954a", "#cf2f2f", "#ffd94a"])
    ax.imshow(np.ma.masked_where(classes == 0, classes - 1), extent=extent, origin="upper",
              cmap=colors, vmin=0, vmax=2, alpha=0.8)
    ax.legend(handles=[Patch(facecolor="#27954a", label="Model only; reference status unknown"),
                       Patch(facecolor="#cf2f2f", label="UNOSAT only; time offset"),
                       Patch(facecolor="#ffd94a", label="Both mapped water")], loc="upper right", fontsize=8)
    fig.tight_layout()
    fig.savefig(FIGURES / "descriptive_overlap.png", dpi=160)
    plt.close(fig)

    fig, ax = base(f"Radiance v2 water score, {date}")
    im = ax.imshow(np.where(valid, probability, np.nan), extent=extent, origin="upper",
                   cmap="viridis", vmin=0, vmax=1)
    fig.colorbar(im, ax=ax, label="Uncalibrated model score")
    fig.tight_layout()
    fig.savefig(FIGURES / "flood_probability.png", dpi=160)
    plt.close(fig)
    print(f"PASS five real-data figures saved to {FIGURES}")


if __name__ == "__main__":
    main()
