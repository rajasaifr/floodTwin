"""Plot real road geometry and cached candidate route comparisons."""
from __future__ import annotations

import json
from pathlib import Path

import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from shapely.geometry import Point

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data/processed/module7"
OUT = ROOT / "results/module7/figures"
COLORS = {"potentially_exposed": "#b2182b", "near_detected_water": "#ef8a62",
          "no_detected_exposure": "#555555", "unknown": "#999999"}


def route(name: str) -> gpd.GeoDataFrame:
    return gpd.read_file(DATA / "routes" / f"{name}.geojson").to_crs(32642)


def map_base(ax, roads, focus, *, zoom: bool = True) -> None:
    roads.plot(ax=ax, color="#c0c0c0", linewidth=.45)
    focus.boundary.plot(ax=ax, color="#2171b5", linewidth=1, label="Module 1 focus boundary")
    if zoom:
        x0, y0, x1, y1 = focus.total_bounds
        ax.set_xlim(x0 - 350, x1 + 350)
        ax.set_ylim(y0 - 350, y1 + 350)
    ax.set_aspect("equal")
    ax.set_xlabel("Easting (m), EPSG:32642")
    ax.set_ylabel("Northing (m), EPSG:32642")


def save(fig, filename: str) -> None:
    fig.text(.02, .015, "OSM © contributors; Radiance v2 exploratory RTC water; candidate routes, no verified closures or safe passage.", fontsize=7)
    fig.tight_layout(rect=(0, .03, 1, 1))
    fig.savefig(OUT / filename, dpi=160)
    plt.close(fig)


def main() -> None:
    edges = gpd.read_file(DATA / "road_edges.geojson")
    # Remove reverse-direction copies for cartographic clarity, not for routing.
    edges = edges.drop_duplicates(subset=["osm_way_id", "u", "v"])
    focus = gpd.read_file(ROOT / "data/study_area.geojson").to_crs(32642)
    summary = json.loads((ROOT / "results/module7/route_comparison.json").read_text())
    OUT.mkdir(parents=True, exist_ok=True)

    fig, ax = plt.subplots(figsize=(10, 8))
    map_base(ax, edges, focus, zoom=False)
    ax.set_title("Cached Nowshera OSM corridor driving graph")
    ax.legend(loc="lower right")
    save(fig, "road_network.png")

    fig, ax = plt.subplots(figsize=(10, 8))
    map_base(ax, edges, focus)
    for label in ("unknown", "near_detected_water", "potentially_exposed"):
        selection = edges[edges.exposure_class == label]
        if len(selection):
            selection.plot(ax=ax, color=COLORS[label], linewidth=2.1 if label == "potentially_exposed" else 1.25,
                           label=label.replace("_", " "))
    ax.set_title("Road graph exposure classes, Sentinel-1 20 Aug 2025")
    ax.legend(loc="lower right", fontsize=8)
    save(fig, "road_exposure.png")

    fig, ax = plt.subplots(figsize=(10, 8))
    map_base(ax, edges, focus)
    route("qazi_to_dhq_normal").plot(ax=ax, color="#b2182b", linewidth=3, label="Normal shortest route")
    route("qazi_to_dhq_cautious").plot(ax=ax, color="#2166ac", linewidth=2.5, label="Cautious candidate")
    ax.set_title("Qazi Medical Complex to DHQ Hospital: normal vs cautious")
    ax.legend(loc="lower right")
    save(fig, "normal_vs_cautious.png")

    fig, ax = plt.subplots(figsize=(10, 8))
    map_base(ax, edges, focus)
    route("qazi_to_dhq_conservative").plot(ax=ax, color="#1b7837", linewidth=3,
                                            label="Conservative candidate, Qazi to DHQ")
    pair = summary["pairs"][1]
    marker = gpd.GeoSeries([Point(pair["origin"]["coordinate"]), Point(pair["destination"]["coordinate"])], crs=4326).to_crs(32642)
    marker.plot(ax=ax, color="#762a83", marker="x", markersize=70,
                label="CMH and city marker: no conservative path")
    ax.set_title("Conservative policy: candidate and unreachable example")
    ax.legend(loc="lower right", fontsize=8)
    save(fig, "conservative_reachability.png")

    fig, axes = plt.subplots(1, 2, figsize=(11, 5))
    names = [item["id"].replace("_", " ") for item in summary["pairs"]]
    x = np.arange(len(names))
    for idx, policy in enumerate(("normal", "cautious", "conservative")):
        distances = [item["policies"][policy]["distance_km"] for item in summary["pairs"]]
        exposure = [item["policies"][policy]["potentially_exposed_km"] for item in summary["pairs"]]
        axes[0].bar(x + (idx - 1) * .23, [value if value is not None else 0 for value in distances],
                    width=.22, label=policy)
        axes[1].bar(x + (idx - 1) * .23, [value if value is not None else 0 for value in exposure],
                    width=.22, label=policy)
        for j, value in enumerate(distances):
            if value is None:
                axes[0].text(x[j] + (idx - 1) * .23, .2, "unreachable", rotation=90, fontsize=6)
    for axis, ylabel in zip(axes, ("Route distance (km)", "Detected-water intersection (km)")):
        axis.set_xticks(x, names, rotation=20, ha="right")
        axis.set_ylabel(ylabel)
        axis.legend(fontsize=8)
    fig.suptitle("Three mapped-location route comparisons; assumptions are not closure observations")
    save(fig, "route_comparison.png")
    print(f"Saved five figures in {OUT}")


if __name__ == "__main__":
    main()
