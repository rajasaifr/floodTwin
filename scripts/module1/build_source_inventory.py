"""Summarize actual Module 1 downloads and metadata-only checks."""
from __future__ import annotations

from common import CANDIDATES, DATA, ROOT, now_utc, read_json, write_json


def main() -> None:
    unosat = read_json(DATA / "unosat_source.json")
    dem = read_json(DATA / "dem_coverage.json")
    sar = read_json(DATA / "sentinel1_coverage.json")
    river = read_json(DATA / "river_data.json")
    osm = {}
    for key in CANDIDATES:
        source = read_json(DATA / "osm" / key / "source.json")
        source["local_file"] = f"data/module1/osm/{key}/extract.osm"
        osm[key] = source
    inventory = {
        "generated_utc": now_utc(),
        "available_public_sources": {
            "UNOSAT": "https://unosat.org/products/4175",
            "OSM_Geofabrik": "https://download.geofabrik.de/asia/pakistan.html",
            "Copernicus_DEM_Earth_Engine": "https://developers.google.com/earth-engine/datasets/catalog/COPERNICUS_DEM_GLO30_2024_1",
            "Copernicus_DEM_AWS_COG": "https://registry.opendata.aws/copernicus-dem/",
            "Sentinel_1_Earth_Engine": "https://developers.google.com/earth-engine/datasets/catalog/COPERNICUS_S1_GRD",
            "ASF_Sentinel_1_metadata": "https://api.daac.asf.alaska.edu/services/search/param",
            "FFD_archive": "https://ffd.pmd.gov.pk/bulletins/archive?year=2025&page=2",
            "Open_Meteo_flood_API": "https://open-meteo.com/en/docs/flood-api",
        },
        "downloaded_successfully": {
            "UNOSAT_SHP_zip": {"local_file": "data/reference/unosat_4175/FL20250818PAK_SHP.zip", "sha256": unosat["sha256"], "bytes": unosat["bytes"], "source": unosat["url"]},
            "OSM_current_extracts": osm,
            "FFD_bulletin_PDFs": {"dates": river["ffd_observations"]["dates"], "count": river["ffd_observations"]["count"], "local_directory": "data/reference/ffd_2025"},
        },
        "metadata_or_remote_preview_checked": {
            "DEM": {"dataset": dem["dataset"], "coverage_by_candidate": {key: value["coverage_pct"] for key, value in dem["candidates"].items()}, "raster_downloaded": False},
            "Sentinel_1": {"scene_counts": {key: value["scene_count"] for key, value in sar["candidates"].items()}, "raster_downloaded": False},
            "Open_Meteo_GloFAS": {"kind": "modeled daily discharge", "query_url": river["open_meteo_glofas"]["query_url"]},
        },
        "requires_account_access_for_future_work": {
            "Earth_Engine": "An Earth Engine project/account may be required to request catalog pixels; public AWS COG and ASF metadata were used here.",
        },
        "missing_or_unverified_inputs": [
            "Observed water-level/stage hydrograph and rating curve at Nowshera",
            "Continuous upstream and downstream hydraulic boundary time series",
            "Surveyed channel bathymetry, embankments, drains and local datum control",
            "Historic 2025 OSM snapshot or complete building/facility inventory",
            "Verified computational domain beyond 5 km focus area",
            "Exact Earth Engine COPERNICUS_DEM_GLO30_2024_1 raster not checked; public 2021-release GLO-30 COG preview used",
        ],
        "notes": ["UNOSAT flood polygons are preliminary and not field validated.",
                  "Downloaded OSM features are current API data, not a 2025 historical snapshot.",
                  "DEM public COG checked by remote windows; no full tile retained.",
                  "Sentinel-1 scene metadata checked; no SAR imagery downloaded."],
    }
    write_json(DATA / "source_inventory.json", inventory)
    print("Source inventory:", DATA / "source_inventory.json")


if __name__ == "__main__":
    main()
