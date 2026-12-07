"""Download and verify UNOSAT product 4175 vector polygons."""
from __future__ import annotations

import argparse
import hashlib
import zipfile
from pathlib import Path

import geopandas as gpd
import requests

from common import DATA, FLOOD_DIR, FLOOD_URL, UNOSAT, now_utc, write_json


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true", help="Redownload official ZIP")
    args = parser.parse_args()
    UNOSAT.mkdir(parents=True, exist_ok=True)
    archive = UNOSAT / "FL20250818PAK_SHP.zip"
    if args.refresh or not archive.exists():
        response = requests.get(FLOOD_URL, timeout=90)
        response.raise_for_status()
        archive.write_bytes(response.content)
    with zipfile.ZipFile(archive) as bundle:
        for member in bundle.infolist():
            target = (UNOSAT / member.filename).resolve()
            if not target.is_relative_to(UNOSAT.resolve()):
                raise ValueError(f"Unsafe ZIP member: {member.filename}")
        bundle.extractall(UNOSAT)
    summary = {}
    for shp in sorted(FLOOD_DIR.glob("*.shp")):
        frame = gpd.read_file(shp)
        if frame.crs is None:
            raise ValueError(f"Missing CRS in {shp}")
        projected = frame.to_crs("EPSG:32642")
        summary[shp.stem] = {
            "features": len(frame), "crs": str(frame.crs),
            "area_km2": round(projected.geometry.area.sum() / 1e6, 4),
            "bounds_epsg4326": frame.to_crs(4326).total_bounds.tolist(),
            "attributes": list(frame.columns),
        }
    metadata = {
        "url": FLOOD_URL, "product": "https://unosat.org/products/4175",
        "downloaded_or_checked_utc": now_utc(),
        "sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
        "bytes": archive.stat().st_size,
        "files": summary,
        "caveat": "Preliminary satellite interpretation; not field validated. FloodExtent differs from WaterExtent.",
    }
    write_json(DATA / "unosat_source.json", metadata)
    print(f"PASS UNOSAT ZIP: {archive} ({metadata['bytes']} bytes)")
    for name, item in summary.items():
        print(f"  {name}: {item['features']} features, {item['area_km2']} km²")


if __name__ == "__main__":
    main()
