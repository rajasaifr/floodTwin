"""Plot source-backed candidate, flood/infrastructure, and DEM maps."""
from __future__ import annotations

import argparse
import csv

import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import rasterio
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from rasterio.windows import from_bounds
from shapely.geometry import box
from shapely.ops import unary_union

from check_dem_coverage import tile_source
from common import CANDIDATES, DATA, FLOOD_DIR, PROJECTED_CRS, RESULTS


def frame(category: str) -> gpd.GeoDataFrame:
    frames = [gpd.read_file(DATA / "osm" / key / f"{category}.geojson") for key in CANDIDATES]
    return gpd.GeoDataFrame(__import__("pandas").concat(frames, ignore_index=True), crs="EPSG:4326").drop_duplicates("osm_id").to_crs(PROJECTED_CRS)


def flood(date: str) -> gpd.GeoDataFrame:
    filename = "HJ2B_20250816_FloodExtent_PK.shp" if date == "16" else "S2_20250820_FloodExtent_PK.shp"
    return gpd.read_file(FLOOD_DIR / filename).to_crs(PROJECTED_CRS)


def scale(ax, x: float, y: float, km: int = 2) -> None:
    ax.plot([x, x + km * 1000], [y, y], color="black", lw=3)
    ax.text(x + km * 500, y + 130, f"{km} km", ha="center", fontsize=9)


def setup(ax, title: str) -> None:
    ax.set_title(title, loc="left", fontsize=15, fontweight="bold")
    ax.set_xlabel("UTM zone 42N easting (m)")
    ax.set_ylabel("UTM zone 42N northing (m)")
    ax.set_aspect("equal")
    ax.grid(alpha=.15)


def comparison() -> None:
    fig, ax = plt.subplots(figsize=(12, 7.5))
    roads, rivers = frame("roads"), frame("waterways")
    region = unary_union([gpd.GeoSeries([box(*c["bbox"])], crs=4326).to_crs(PROJECTED_CRS).iloc[0] for c in CANDIDATES.values()]).buffer(350)
    f16, f20 = flood("16"), flood("20")
    f16 = f16[f16.intersects(region)]
    f20 = f20[f20.intersects(region)]
    f16.plot(ax=ax, color="#f1b75a", alpha=.55, linewidth=0)
    f20.plot(ax=ax, color="#2072ad", alpha=.65, linewidth=0)
    roads.plot(ax=ax, color="#595d61", linewidth=.65, alpha=.85)
    rivers[rivers["waterway"] == "river"].plot(ax=ax, color="#173f72", linewidth=2)
    colors = {"A": "#9d463a", "B": "#242424", "C": "#623d91"}
    for key, candidate in CANDIDATES.items():
        poly = gpd.GeoSeries([box(*candidate["bbox"])], crs=4326).to_crs(PROJECTED_CRS)
        poly.boundary.plot(ax=ax, color=colors[key], linewidth=2.5, linestyle="--")
        point = poly.iloc[0].centroid
        ax.text(point.x, point.y + 1900, key, ha="center", fontsize=16, weight="bold", color=colors[key], bbox=dict(facecolor="white", alpha=.7, edgecolor="none"))
    ax.set_xlim(region.bounds[0] - 150, region.bounds[2] + 150)
    ax.set_ylim(region.bounds[1] - 150, region.bounds[3] + 150)
    scale(ax, region.bounds[0] + 500, region.bounds[1] + 450)
    setup(ax, "Nowshera candidate focus areas and August 2025 mapped flood")
    ax.legend(handles=[Patch(color="#f1b75a", label="UNOSAT flood, 16 Aug"), Patch(color="#2072ad", label="UNOSAT flood, 20 Aug"),
                       Line2D([0], [0], color="#173f72", lw=2, label="OSM river"), Line2D([0], [0], color="#595d61", lw=1, label="OSM roads")], loc="lower right")
    fig.text(.01, .01, "UNOSAT product 4175; OSM current extract. Flood mapping preliminary; boundaries are candidate windows.", fontsize=8)
    fig.tight_layout(rect=[0, .02, 1, 1])
    fig.savefig(RESULTS / "candidate_comparison.png", dpi=180)
    plt.close(fig)


def infrastructure(key: str) -> None:
    boundary = gpd.GeoSeries([box(*CANDIDATES[key]["bbox"])], crs=4326).to_crs(PROJECTED_CRS).iloc[0]
    fig, ax = plt.subplots(figsize=(9, 9))
    for date, color, alpha in (("16", "#eab64c", .55), ("20", "#2478b4", .55)):
        f = flood(date)
        f = f[f.intersects(boundary)]
        f.plot(ax=ax, color=color, linewidth=0, alpha=alpha)
    roads = frame("roads")
    roads[roads.intersects(boundary)].plot(ax=ax, color="#565656", linewidth=.8)
    buildings = frame("buildings")
    if not buildings.empty:
        buildings[buildings.intersects(boundary)].plot(ax=ax, color="#a4433d", linewidth=.4, edgecolor="black")
    waterways = frame("waterways")
    waterways[(waterways["waterway"] == "river") & waterways.intersects(boundary)].plot(ax=ax, color="#164876", linewidth=2)
    facilities = frame("facilities")
    for amenity, marker, color in (("hospital", "+", "#cf2434"), ("school", "o", "#52288a")):
        subset = facilities[(facilities["amenity"] == amenity) & facilities.intersects(boundary)]
        if not subset.empty:
            p = subset.geometry.representative_point()
            ax.scatter(p.x, p.y, marker=marker, c=color, s=90, zorder=8)
    bridges = roads[(roads["bridge"].fillna("") != "") & (roads["bridge"] != "no") & roads.intersects(boundary)]
    if not bridges.empty:
        p = bridges.geometry.centroid
        ax.scatter(p.x, p.y, marker="s", facecolors="none", edgecolors="black", s=55, zorder=7)
    gpd.GeoSeries([boundary], crs=PROJECTED_CRS).boundary.plot(ax=ax, color="black", linewidth=2)
    ax.set_xlim(boundary.bounds[0] - 100, boundary.bounds[2] + 100)
    ax.set_ylim(boundary.bounds[1] - 100, boundary.bounds[3] + 100)
    scale(ax, boundary.bounds[0] + 300, boundary.bounds[1] + 300, 1)
    setup(ax, f"Candidate {key}: mapped flood and infrastructure")
    ax.legend(handles=[Patch(color="#eab64c", label="UNOSAT flood, 16 Aug"), Patch(color="#2478b4", label="UNOSAT flood, 20 Aug"),
                       Line2D([0], [0], color="#565656", label="OSM roads"), Patch(color="#a4433d", label="OSM buildings"),
                       Line2D([0], [0], marker="+", color="#cf2434", linestyle="", label="Hospital"),
                       Line2D([0], [0], marker="o", color="#52288a", linestyle="", label="School"),
                       Line2D([0], [0], marker="s", markerfacecolor="none", color="black", linestyle="", label="Bridge-tagged way")], loc="upper right", fontsize=8)
    fig.text(.01, .01, "OSM buildings/facilities are incompletely mapped. Flood polygons are preliminary, not field-validated.", fontsize=8)
    fig.tight_layout(rect=[0, .02, 1, 1])
    fig.savefig(RESULTS / "flood_infrastructure_map.png", dpi=180)
    plt.close(fig)


def elevation(key: str) -> None:
    bbox = CANDIDATES[key]["bbox"]
    if int(bbox[0]) != int(bbox[2]):
        raise ValueError("Selected area crosses DEM tiles; mosaic both tiles before mapping")
    url = tile_source(int(bbox[1]), int(bbox[0]))
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif", GDAL_HTTP_TIMEOUT="20", GDAL_HTTP_MAX_RETRY="1"):
        with rasterio.open(url) as src:
            window = from_bounds(*bbox, transform=src.transform).round_offsets().round_lengths()
            data = src.read(1, window=window, masked=True)
            west, south, east, north = rasterio.windows.bounds(window, src.transform)
    fig, ax = plt.subplots(figsize=(9, 8))
    im = ax.imshow(data, extent=(west, east, south, north), origin="upper", cmap="terrain", vmin=np.percentile(data.compressed(), 2), vmax=np.percentile(data.compressed(), 98))
    river = frame("waterways").to_crs(4326)
    river[(river["waterway"] == "river") & river.intersects(box(*bbox))].plot(ax=ax, color="#174876", linewidth=1.5)
    boundary = gpd.GeoSeries([box(*bbox)], crs=4326)
    boundary.boundary.plot(ax=ax, color="black", linewidth=1.5)
    ax.set_xlim(bbox[0], bbox[2]); ax.set_ylim(bbox[1], bbox[3])
    ax.set_xlabel("Longitude (°E)"); ax.set_ylabel("Latitude (°N)")
    ax.set_title(f"Candidate {key}: Copernicus DEM GLO-30 surface elevation", loc="left", fontsize=14, fontweight="bold")
    ax.set_aspect("equal")
    fig.colorbar(im, ax=ax, label="Elevation (m; EGM2008)", shrink=.78, pad=.02)
    fig.text(.01, .01, "Copernicus DEM GLO-30 Public COG (2021); ~30 m DSM; colors stretched to 2nd–98th percentile. River bed and embankments unresolved.", fontsize=8)
    fig.tight_layout(rect=[0, .02, 1, 1])
    fig.savefig(RESULTS / "elevation_map.png", dpi=180)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selected", choices=list(CANDIDATES))
    args = parser.parse_args()
    RESULTS.mkdir(parents=True, exist_ok=True)
    if args.selected:
        selected = args.selected
    else:
        with (DATA / "candidate_metrics.csv").open(encoding="utf-8", newline="") as stream:
            selected = max(csv.DictReader(stream), key=lambda row: float(row["weighted_score_0_to_5"]))["candidate"]
    comparison(); print("candidate_comparison.png")
    infrastructure(selected); print("flood_infrastructure_map.png")
    elevation(selected); print("elevation_map.png")


if __name__ == "__main__":
    main()
