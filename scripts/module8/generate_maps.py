"""Plot actual OSM candidate routes for hypothetical team assignments."""
from __future__ import annotations

import json
from pathlib import Path

import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from shapely.geometry import Point, shape

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results/module8/figures"


def base(ax, roads, boundary):
    roads.plot(ax=ax, color="#c5c5c5", linewidth=.45)
    boundary.boundary.plot(ax=ax, color="#2171b5", linewidth=1, label="Study boundary")
    x0, y0, x1, y1 = boundary.total_bounds
    ax.set_xlim(x0 - 400, x1 + 400)
    ax.set_ylim(y0 - 400, y1 + 400)
    ax.set_aspect("equal")
    ax.set_xlabel("Easting (m), EPSG:32642")
    ax.set_ylabel("Northing (m), EPSG:32642")


def points(scenario):
    lookup = {location["osm_id"]: location for location in scenario["locations"]}
    starts = {team["start_location_id"] for team in scenario["teams"] if team["available"]}
    targets = {item["location_id"] for item in scenario["destinations"]}
    frame = gpd.GeoDataFrame([{"osm_id": key, "name": lookup[key]["name"],
                              "team_start": key in starts, "target": key in targets,
                              "geometry": Point(lookup[key]["coordinate"])}
                             for key in starts | targets], crs=4326).to_crs(32642)
    return frame


def save(fig, name):
    fig.text(.02, .015, "Real OSM geometry; hypothetical staffing/demand. Satellite water and road passability unverified.", fontsize=7)
    fig.tight_layout(rect=(0, .03, 1, 1))
    fig.savefig(OUT / name, dpi=160)
    plt.close(fig)


def main() -> None:
    stored = json.loads((ROOT / "data/processed/module8/optimization_results.json").read_text(encoding="utf-8"))["results"]
    roads = gpd.read_file(ROOT / "data/processed/module7/road_edges.geojson")
    roads = roads.drop_duplicates(subset=["osm_way_id", "u", "v"])
    boundary = gpd.read_file(ROOT / "data/study_area.geojson").to_crs(32642)
    OUT.mkdir(parents=True, exist_ok=True)

    normal = stored["normal_conditions"]
    fig, ax = plt.subplots(figsize=(10, 8))
    base(ax, roads, boundary)
    places = points(normal["assumptions"])
    places[places.team_start].plot(ax=ax, color="#2166ac", marker="^", markersize=80, label="Hypothetical team start")
    places[places.target].plot(ax=ax, color="#b2182b", marker="o", markersize=45, label="Hypothetical demand target")
    for row in places.itertuples():
        ax.annotate(row.osm_id, (row.geometry.x, row.geometry.y), xytext=(3, 3), textcoords="offset points", fontsize=6)
    ax.set_title("Mapped Nowshera locations, hypothetical rescue scenario")
    ax.legend(loc="lower left", fontsize=8)
    save(fig, "rescue_locations.png")

    colors = ["#b2182b", "#2166ac", "#1b7837"]
    for scenario_id, filename, title in (
        ("normal_conditions", "normal_assignments.png", "Normal-routing hypothetical assignments"),
        ("flood_aware", "flood_aware_assignments.png", "Cautious-routing hypothetical assignments"),
        ("limited_resources", "limited_resources.png", "Conservative policy with reduced hypothetical resources")):
        result = stored[scenario_id]
        fig, ax = plt.subplots(figsize=(10, 8))
        base(ax, roads, boundary)
        scenario_places = points(result["assumptions"])
        scenario_places[scenario_places.team_start].plot(ax=ax, color="#2166ac", marker="^", markersize=75,
                                                          label="Available team")
        scenario_places[scenario_places.target].plot(ax=ax, color="#666666", marker="o", markersize=30,
                                                      label="Demand target")
        for index, assignment in enumerate(result["optimization"]["assignments"]):
            geom = shape(assignment["route_geojson"]["geometry"])
            line = gpd.GeoSeries([geom], crs=4326).to_crs(32642)
            line.plot(ax=ax, color=colors[index % len(colors)], linewidth=2.7,
                      label=f"{assignment['team_id']} → {assignment['destination_id']} ({assignment['units']} unit)")
        if scenario_id == "limited_resources":
            unmet = result["optimization"]["metrics"]["unmet_by_destination"]
            lookup = {item["id"]: item["location_id"] for item in result["assumptions"]["destinations"]}
            missing = scenario_places[scenario_places.osm_id.isin({lookup[key] for key, value in unmet.items() if value > 0})]
            missing.plot(ax=ax, color="#762a83", marker="x", markersize=100, label="Unmet hypothetical demand")
        ax.set_title(title)
        ax.legend(loc="lower left", fontsize=6)
        save(fig, filename)

    fig, axes = plt.subplots(1, 2, figsize=(10, 5))
    names = list(stored)
    x = np.arange(len(names))
    for axis, key, title in ((axes[0], "weighted_demand_served", "Weighted hypothetical demand served"),
                             (axes[1], "total_estimated_travel_min", "Sum of estimated one-way travel (min)")):
        cp = [stored[name]["optimization"]["metrics"][key] for name in names]
        greedy = [stored[name]["greedy_baseline"]["metrics"][key] for name in names]
        axis.bar(x - .18, cp, width=.35, label="CP-SAT")
        axis.bar(x + .18, greedy, width=.35, label="Greedy")
        axis.set_xticks(x, [name.replace("_", " ") for name in names], rotation=15, ha="right")
        axis.set_title(title)
        axis.legend()
    fig.suptitle("Hypothetical scenario comparison; priorities are assumptions")
    save(fig, "solver_vs_greedy.png")
    print(f"Saved five figures in {OUT}")


if __name__ == "__main__":
    main()
