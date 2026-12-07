"""Export five source-backed maps for Module 2 review."""
from __future__ import annotations

import argparse

import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import rasterio
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from rasterio.transform import array_bounds

from common import METRIC_CRS, PROCESSED, RESULTS, focus_area, read_json

COLORS = {"river": "#1f5d96", "canal": "#48a1b8", "stream": "#92c7d7",
          "road": "#545b63", "building": "#8a4b44", "flood16": "#d58a3c", "flood20": "#377cb6"}


def layer(filename: str) -> gpd.GeoDataFrame:
    frame = gpd.read_file(PROCESSED / filename)
    if str(frame.crs) != METRIC_CRS:
        raise ValueError(f"Wrong CRS in {filename}: {frame.crs}")
    return frame


def boundaries():
    focus = focus_area().to_crs(METRIC_CRS)
    domain = gpd.read_file(PROCESSED / "proposed_computational_domain.geojson").to_crs(METRIC_CRS)
    points = gpd.read_file(PROCESSED / "provisional_boundary_candidates.geojson").to_crs(METRIC_CRS)
    return focus, domain, points


def bar(ax, x: float, y: float, km: int) -> None:
    ax.plot([x, x + km * 1000], [y, y], color="#222", linewidth=3, solid_capstyle="butt", zorder=20)
    ax.text(x + km * 500, y + 100, f"{km} km", fontsize=9, ha="center", va="bottom", zorder=20)


def base(ax, title: str, extent, km: int) -> None:
    minx, miny, maxx, maxy = extent
    padding_x = (maxx - minx) * .025
    padding_y = (maxy - miny) * .025
    ax.set_xlim(minx - padding_x, maxx + padding_x)
    ax.set_ylim(miny - padding_y, maxy + padding_y)
    ax.set_aspect("equal")
    ax.set_title(title, loc="left", fontsize=15, fontweight="bold", pad=12)
    ax.set_xlabel("UTM zone 42N easting (m)")
    ax.set_ylabel("UTM zone 42N northing (m)")
    ax.grid(alpha=.12, zorder=0)
    bar(ax, minx + 0.04 * (maxx - minx), miny + .06 * (maxy - miny), km)


def save(fig, filename: str, footer: str) -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    fig.text(.02, .015, footer, fontsize=8, color="#555")
    fig.tight_layout(rect=[0, .035, 1, 1])
    fig.savefig(RESULTS / filename, dpi=200, facecolor="white")
    plt.close(fig)
    print(filename)


def terrain_map() -> None:
    focus, domain, _ = boundaries()
    river = layer("kabul_river_centerline_epsg32642.geojson")
    with rasterio.open(PROCESSED / "elevation_epsg32642_30m.tif") as src:
        elevation = src.read(1, masked=True)
        west, south, east, north = array_bounds(src.height, src.width, src.transform)
        extent = (west, east, south, north)
    with rasterio.open(PROCESSED / "hillshade_epsg32642_30m.tif") as src:
        shade = src.read(1, masked=True)
    fig, ax = plt.subplots(figsize=(12, 9))
    ax.imshow(shade, extent=extent, origin="upper", cmap="Greys", vmin=30, vmax=240, alpha=.45)
    colors = ax.imshow(elevation, extent=extent, origin="upper", cmap="terrain", alpha=.78,
                       vmin=float(np.percentile(elevation.compressed(), 2)),
                       vmax=float(np.percentile(elevation.compressed(), 98)))
    domain.boundary.plot(ax=ax, color="#262626", linewidth=1.4)
    focus.boundary.plot(ax=ax, color="#b02727", linewidth=2.6)
    river.plot(ax=ax, color=COLORS["river"], linewidth=1.5)
    base(ax, "Copernicus GLO-30 elevation and hillshade", domain.total_bounds, 2)
    fig.colorbar(colors, ax=ax, shrink=.72, label="DSM elevation (m; EGM2008)", pad=.02)
    ax.legend(handles=[Line2D([0], [0], color="#b02727", lw=2.5, label="5 km focus area"),
                       Line2D([0], [0], color="#262626", lw=1.5, label="Provisional domain"),
                       Line2D([0], [0], color=COLORS["river"], lw=2, label="Mapped Kabul centerline")], loc="upper right")
    save(fig, "terrain_elevation_hillshade.png", "Source: Copernicus DEM GLO-30 Public COG 2021; 30 m DSM. Colors use 2nd–98th percentile stretch; no bed or levee survey.")


def terrain_derivative_map() -> None:
    focus, domain, _ = boundaries()
    with rasterio.open(PROCESSED / "slope_degrees_epsg32642_30m.tif") as src:
        slope = src.read(1, masked=True)
        west, south, east, north = array_bounds(src.height, src.width, src.transform)
        extent = (west, east, south, north)
    with rasterio.open(PROCESSED / "hillshade_epsg32642_30m.tif") as src:
        shade = src.read(1, masked=True)
    fig, axes = plt.subplots(1, 2, figsize=(16, 7), sharex=True, sharey=True)
    max_slope = float(np.percentile(slope.compressed(), 98))
    for ax, values, title, cmap, lower, upper, label in (
        (axes[0], slope, "Slope from 30 m DSM", "magma", 0, max_slope, "Slope (degrees)"),
        (axes[1], shade, "Hillshade from 30 m DSM", "Greys", 0, 255, "Hillshade (0–255)"),
    ):
        artist = ax.imshow(values, extent=extent, origin="upper", cmap=cmap, vmin=lower, vmax=upper)
        domain.boundary.plot(ax=ax, color="#252525", linewidth=1)
        focus.boundary.plot(ax=ax, color="#cf3030", linewidth=1.7)
        base(ax, title, domain.total_bounds, 2)
        fig.colorbar(artist, ax=ax, shrink=.72, label=label, pad=.01)
    fig.suptitle("Terrain derivatives for geographic review", fontsize=16, fontweight="bold")
    save(fig, "slope_and_hillshade.png", "Source: public Copernicus DEM GLO-30 COG 2021. Derived from a DSM; display only, not channel or levee survey data.")


def drainage_map() -> None:
    focus, domain, _ = boundaries()
    river = layer("kabul_river_centerline_epsg32642.geojson")
    other = layer("other_waterways_epsg32642.geojson")
    water = layer("mapped_river_water_areas_epsg32642.geojson")
    fig, ax = plt.subplots(figsize=(12, 9))
    if not water.empty:
        water.plot(ax=ax, facecolor="#c8e8f2", edgecolor="#7da9c2", linewidth=.4)
    for kind in sorted(other["waterway"].unique()):
        subset = other[other["waterway"] == kind]
        subset.plot(ax=ax, color=COLORS.get(kind, "#9caab4"), linewidth=1.0, linestyle="--" if kind == "pressurised" else "-")
    river.plot(ax=ax, color=COLORS["river"], linewidth=2.5)
    domain.boundary.plot(ax=ax, color="#333", linewidth=1.2)
    focus.boundary.plot(ax=ax, color="#b02727", linewidth=2.2)
    base(ax, "Mapped Kabul River and drainage network", domain.total_bounds, 2)
    handles = [Line2D([0], [0], color=COLORS["river"], lw=2.5, label="Kabul River centerline"),
               Patch(facecolor="#c8e8f2", edgecolor="#7da9c2", label="Mapped river water areas"),
               Line2D([0], [0], color="#b02727", lw=2, label="Focus area")]
    handles += [Line2D([0], [0], color=COLORS.get(kind, "#9caab4"), lw=1.5, label=f"OSM {kind}") for kind in sorted(other["waterway"].unique())]
    ax.legend(handles=handles, loc="upper right", fontsize=8)
    save(fig, "rivers_and_drainage.png", "Source: current OpenStreetMap extract. Lines and water polygons are mapped features, not verified channel geometry or flow paths.")


def infrastructure_map() -> None:
    focus, _, _ = boundaries()
    roads = layer("roads_epsg32642.geojson")
    buildings = layer("buildings_epsg32642.geojson")
    bridges = layer("bridges_epsg32642.geojson")
    facilities = layer("critical_facilities_epsg32642.geojson")
    river = layer("kabul_river_centerline_epsg32642.geojson")
    fig, ax = plt.subplots(figsize=(10, 9))
    roads.plot(ax=ax, color=COLORS["road"], linewidth=.7)
    buildings.plot(ax=ax, facecolor=COLORS["building"], edgecolor="#653932", linewidth=.3)
    river.plot(ax=ax, color=COLORS["river"], linewidth=2)
    point = bridges.geometry.representative_point()
    ax.scatter(point.x, point.y, marker="s", s=45, facecolors="none", edgecolors="#191919", linewidths=1.2, zorder=5)
    markers = {"hospital": ("P", "#ca3c35"), "school": ("o", "#542e9a"), "police": ("^", "#176d4b")}
    for kind, (marker, color) in markers.items():
        subset = facilities[facilities["amenity"] == kind]
        if not subset.empty:
            p = subset.geometry.representative_point()
            ax.scatter(p.x, p.y, marker=marker, c=color, s=90, edgecolors="white", linewidths=.5, zorder=6)
    focus.boundary.plot(ax=ax, color="#252525", linewidth=1.7)
    base(ax, "Mapped roads and critical infrastructure", focus.total_bounds, 1)
    ax.legend(handles=[Line2D([0], [0], color=COLORS["road"], label="OSM highway ways"),
                       Patch(facecolor=COLORS["building"], label="OSM buildings"),
                       Line2D([0], [0], color=COLORS["river"], lw=2, label="Kabul centerline"),
                       Line2D([0], [0], marker="s", markerfacecolor="none", color="#222", linestyle="", label="Bridge-tagged way"),
                       Line2D([0], [0], marker="P", color="#ca3c35", linestyle="", label="Hospital"),
                       Line2D([0], [0], marker="o", color="#542e9a", linestyle="", label="School"),
                       Line2D([0], [0], marker="^", color="#176d4b", linestyle="", label="Police")], loc="upper right", fontsize=8)
    save(fig, "roads_and_critical_infrastructure.png", "Source: current OpenStreetMap. Feature coverage is incomplete; bridge count represents tagged way segments.")


def flood_map() -> None:
    focus, _, _ = boundaries()
    roads = layer("roads_epsg32642.geojson")
    river = layer("kabul_river_centerline_epsg32642.geojson")
    summaries = read_json(PROCESSED / "vector_processing.json")["flood_reference"]
    fig, axes = plt.subplots(1, 2, figsize=(16, 8), sharex=True, sharey=True)
    for ax, date, label, color in ((axes[0], "20250816", "16 August 2025 · HJ-2B", COLORS["flood16"]),
                                    (axes[1], "20250820", "20 August 2025 · Sentinel-2", COLORS["flood20"])):
        flood = layer(f"unosat_flood_reference_{date}_epsg32642.geojson")
        flood.plot(ax=ax, facecolor=color, edgecolor="none", alpha=.7)
        roads.plot(ax=ax, color="#555", linewidth=.55, alpha=.8)
        river.plot(ax=ax, color=COLORS["river"], linewidth=1.7)
        focus.boundary.plot(ax=ax, color="#222", linewidth=1.4)
        base(ax, label, focus.total_bounds, 1)
        ax.text(.03, .96, f"Flood extent: {summaries[date]['area_km2']:.4f} km²\n{summaries[date]['focus_overlap_pct']:.3f}% of focus", transform=ax.transAxes,
                va="top", fontsize=10, bbox=dict(facecolor="white", alpha=.85, edgecolor="#ccc"))
    fig.suptitle("UNOSAT observed flood reference polygons", fontsize=17, fontweight="bold")
    axes[1].legend(handles=[Patch(facecolor=COLORS["flood16"], label="16 Aug extent"),
                            Patch(facecolor=COLORS["flood20"], label="20 Aug extent"),
                            Line2D([0], [0], color="#555", label="OSM roads"),
                            Line2D([0], [0], color=COLORS["river"], lw=2, label="Kabul centerline")], loc="lower right", fontsize=8)
    save(fig, "historical_flood_reference.png", "Source: UNOSAT product 4175, preliminary satellite interpretation. Dates are independent observations, not depth maps or model results.")


def domain_map() -> None:
    focus, domain, points = boundaries()
    river = layer("kabul_river_centerline_epsg32642.geojson")
    other = layer("other_waterways_epsg32642.geojson")
    roads = layer("roads_epsg32642.geojson")
    fig, ax = plt.subplots(figsize=(12, 9))
    domain.plot(ax=ax, facecolor="#eef2e8", edgecolor="#303030", linewidth=1.6)
    other.plot(ax=ax, color="#91b8c3", linewidth=.7)
    river.plot(ax=ax, color=COLORS["river"], linewidth=2.5)
    roads.plot(ax=ax, color="#969696", linewidth=.45)
    focus.plot(ax=ax, facecolor="#f5d8a4", edgecolor="#b02727", linewidth=2.2, alpha=.45)
    for _, row in points.iterrows():
        color = "#357a38" if "upstream" in row["role"] else "#9d3c65"
        ax.scatter([row.geometry.x], [row.geometry.y], c=color, marker="D", s=100, edgecolors="white", zorder=8)
        ax.annotate("Possible upstream inflow" if "upstream" in row["role"] else "Possible downstream level", (row.geometry.x, row.geometry.y),
                    xytext=(12, 12 if "upstream" in row["role"] else -20), textcoords="offset points", fontsize=9,
                    color=color, bbox=dict(facecolor="white", alpha=.8, edgecolor="none"))
    base(ax, "Provisional computational domain and boundary candidates", domain.total_bounds, 2)
    ax.legend(handles=[Patch(facecolor="#eef2e8", edgecolor="#303030", label="Provisional domain"),
                       Patch(facecolor="#f5d8a4", edgecolor="#b02727", label="Module 1 focus"),
                       Line2D([0], [0], color=COLORS["river"], lw=2, label="Mapped Kabul centerline"),
                       Line2D([0], [0], marker="D", color="#357a38", linestyle="", label="Possible inflow"),
                       Line2D([0], [0], marker="D", color="#9d3c65", linestyle="", label="Possible downstream level")], loc="upper right", fontsize=8)
    save(fig, "provisional_domain_and_boundaries.png", "Boundary points are OSM centerline/domain-edge intersections, not gauges or validated SFINCS forcing locations.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    terrain_map(); terrain_derivative_map(); drainage_map(); infrastructure_map(); flood_map(); domain_map()


if __name__ == "__main__":
    main()
