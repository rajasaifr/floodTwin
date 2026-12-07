"""Run and visualize an artificial SFINCS baseline/weir experiment.

Usage: conda run --no-capture-output -n floodtwin python scripts/module4/run_experiment.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation, PillowWriter
import numpy as np
import rasterio
from rasterio.transform import from_origin

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from backend.simulation.interventions.service import (  # noqa: E402
    DEFAULT_BARRIER, InterventionService, RESULTS, compare_flood_outputs,
)


def generate_difference_map(root: Path, arrays: dict) -> None:
    """Write georeferenced float rasters, preserving south-to-north NetCDF rows."""
    comparison = root / "comparison"
    comparison.mkdir(parents=True, exist_ok=True)
    x, y = arrays["x"], arrays["y"]
    transform = from_origin(float(np.min(x) - 30), float(np.max(y) + 30), 60, 60)
    for key, name in (("baseline_hmax", "baseline_max_depth.tif"),
                      ("barrier_hmax", "barrier_max_depth.tif"),
                      ("difference", "barrier_minus_baseline_depth.tif")):
        raster = np.where(arrays["valid"], arrays[key], -9999.0).astype("float32")
        with rasterio.open(comparison / name, "w", driver="GTiff", height=raster.shape[0],
                           width=raster.shape[1], count=1, dtype="float32", crs="EPSG:32642",
                           transform=transform, nodata=-9999.0) as dst:
            dst.write(np.flipud(raster), 1)
            dst.update_tags(classification="synthetic_counterfactual_only", units="m")


def generate_figures(root: Path, arrays: dict) -> None:
    figures = root / "figures"
    figures.mkdir(parents=True, exist_ok=True)
    valid = arrays["valid"]
    barrier_x = DEFAULT_BARRIER["geometry"][0][0]
    barrier_ys = [p[1] for p in DEFAULT_BARRIER["geometry"]]
    extent = [float(arrays["x"].min() - 30), float(arrays["x"].max() + 30),
              float(arrays["y"].min() - 30), float(arrays["y"].max() + 30)]
    common_max = max(float(np.nanmax(arrays["baseline_hmax"])),
                     float(np.nanmax(arrays["barrier_hmax"])))
    items = (("baseline_hmax", "Baseline maximum depth", "baseline_max_depth.png"),
             ("barrier_hmax", "Barrier maximum depth", "barrier_max_depth.png"))
    for key, title, filename in items:
        fig, ax = plt.subplots(figsize=(9, 5.5))
        im = ax.imshow(np.where(valid, arrays[key], np.nan), origin="lower", extent=extent,
                       vmin=0, vmax=common_max, cmap="Blues", interpolation="nearest")
        if key == "barrier_hmax":
            ax.plot([barrier_x] * 2, barrier_ys, color="orange", linewidth=3, label="Synthetic weir")
            ax.legend(loc="upper left")
        ax.set(title=f"{title} — synthetic test only", xlabel="Easting (m, EPSG:32642)",
               ylabel="Northing (m, EPSG:32642)")
        fig.colorbar(im, ax=ax, label="Maximum depth (m)")
        fig.tight_layout()
        fig.savefig(figures / filename, dpi=160)
        plt.close(fig)

    fig, ax = plt.subplots(figsize=(9, 5.5))
    delta = np.where(valid, arrays["difference"], np.nan)
    limit = max(0.025, float(np.nanmax(np.abs(delta))))
    im = ax.imshow(delta, origin="lower", extent=extent, cmap="RdBu_r", vmin=-limit,
                   vmax=limit, interpolation="nearest")
    ax.plot([barrier_x] * 2, barrier_ys, color="black", linewidth=2, label="Synthetic weir")
    ax.legend(loc="upper left")
    ax.set(title="Barrier minus baseline maximum depth — synthetic test only",
           xlabel="Easting (m, EPSG:32642)", ylabel="Northing (m, EPSG:32642)")
    fig.colorbar(im, ax=ax, label="Depth change (m); red = increased, blue = decreased")
    fig.tight_layout()
    fig.savefig(figures / "maximum_depth_difference.png", dpi=160)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(9, 4.5))
    minutes = np.arange(arrays["baseline_h"].shape[0]) * 10
    # At the north-south middle of the grid, inspect the two cells adjacent to the weir.
    for column, side in ((9, "west of weir"), (10, "east of weir")):
        ax.plot(minutes, arrays["baseline_h"][:, 5, column], "--", label=f"Baseline {side}")
        ax.plot(minutes, arrays["barrier_h"][:, 5, column], label=f"Barrier {side}")
    ax.set(title="Depth through time near synthetic weir", xlabel="Minutes from 2000-01-01 00:00 UTC",
           ylabel="Water depth (m)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(figures / "time_comparison.png", dpi=160)
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5), sharex=True, sharey=True)
    frames = arrays["baseline_h"].shape[0]
    artists = [ax.imshow(arrays[key][0], origin="lower", extent=extent, vmin=0,
                         vmax=common_max, cmap="Blues", interpolation="nearest")
               for ax, key in zip(axes, ("baseline_h", "barrier_h"))]
    for ax, title in zip(axes, ("Baseline", "Barrier")):
        ax.set(xlabel="Easting (m)", ylabel="Northing (m)")
        ax.set_title(title)
    fig.colorbar(artists[0], ax=axes, label="Water depth (m)", shrink=0.75)
    fig.suptitle("Synthetic SFINCS experiment — not Nowshera flood risk")
    def update(frame: int):
        for artist, key in zip(artists, ("baseline_h", "barrier_h")):
            artist.set_data(arrays[key][frame])
        fig.suptitle(f"Synthetic SFINCS experiment — t={frame * 10} min")
        return artists
    animation = FuncAnimation(fig, update, frames=frames, interval=500, blit=False)
    animation.save(figures / "flood_evolution.gif", writer=PillowWriter(fps=2))
    plt.close(fig)


def main() -> None:
    job = InterventionService().run(DEFAULT_BARRIER)
    root = RESULTS / job["job_id"]
    summary, arrays = compare_flood_outputs(root / "baseline", root / "barrier")
    (root / "comparison" / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    generate_difference_map(root, arrays)
    generate_figures(root, arrays)
    (RESULTS / "latest_job.json").write_text(json.dumps({"job_id": job["job_id"]}, indent=2) + "\n",
                                             encoding="utf-8")
    print(json.dumps({"job_id": job["job_id"], "status": job["status"], "comparison": summary}, indent=2))


if __name__ == "__main__":
    main()
