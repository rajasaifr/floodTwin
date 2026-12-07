"""Cache modeled GloFAS context and inventory hydraulic boundary evidence."""
from __future__ import annotations

import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "processed" / "module3"
RAW = ROOT / "data" / "raw" / "module3"
API = "https://flood-api.open-meteo.com/v1/flood"
QUERY = {"latitude": "34.0418766,34.0246542", "longitude": "71.895,72.03",
         "daily": "river_discharge", "start_date": "2025-08-15", "end_date": "2025-08-22",
         "timezone": "GMT", "cell_selection": "nearest"}


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    raw_file = RAW / "open_meteo_glofas_20250815_20250822.json"
    if not raw_file.exists():
        response = requests.get(API, params=QUERY, timeout=40)
        response.raise_for_status()
        raw_file.write_bytes(response.content)
    payload = json.loads(raw_file.read_text(encoding="utf-8"))
    if not isinstance(payload, list) or len(payload) != 2:
        raise ValueError("Expected two GloFAS API grid-point responses")
    rows = []
    for requested, point, response in zip(("upstream_west", "downstream_east"),
                                          ((71.895, 34.0418766), (72.03, 34.0246542)), payload):
        if response.get("daily_units", {}).get("river_discharge") != "m³/s":
            raise ValueError("Unexpected GloFAS discharge units")
        dates = response["daily"]["time"]
        values = response["daily"]["river_discharge"]
        if dates != [f"2025-08-{day:02d}" for day in range(15, 23)] or len(values) != len(dates):
            raise ValueError("Missing requested GloFAS dates")
        for date, value in zip(dates, values):
            if value is None or float(value) < 0:
                raise ValueError("Invalid GloFAS discharge")
            rows.append({"boundary_candidate": requested, "requested_lon": point[0],
                         "requested_lat": point[1], "returned_lon": response["longitude"],
                         "returned_lat": response["latitude"], "date_utc": date,
                         "modeled_discharge_m3_s": value})
    csv_file = OUT / "glofas_modeled_daily_context.csv"
    with csv_file.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    inventory = {
        "checked_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "event_window_utc": ["2025-08-16T00:00:00Z", "2025-08-22T00:00:00Z"],
        "sources": [
            {"name": "FFD Nowshera bulletin observations", "url": "https://ffd.pmd.gov.pk/bulletins/archive?year=2025&page=2",
             "method": "reported station discharge; six 06:00 PST observations", "classification": "observed_daily_snapshots",
             "coordinates": "station location not verified", "temporal_resolution": "one bulletin value per day, 16-21 August 2025",
             "units": "thousand cusecs; converted m3/s", "vertical_datum": None,
             "download_status": "cached in Module 1/2", "usable_as_upstream_boundary": False},
            {"name": "FFD detailed archive request", "url": "https://ffd.pmd.gov.pk/contact-us",
             "method": "agency request for discharge, stage, station datum and rating information",
             "classification": "potential_observation", "coordinates": "to be requested", "temporal_resolution": "unknown",
             "units": "to be confirmed", "vertical_datum": None, "download_status": "not obtained",
             "usable_as_upstream_boundary": False},
            {"name": "WAPDA river flow data", "url": "https://wapda.gov.pk/river-flow-data/",
             "method": "agency river monitoring/public portal", "classification": "potential_observation",
             "coordinates": "specific Kabul station not verified", "temporal_resolution": "historical 2025 series not found publicly",
             "units": "site dependent", "vertical_datum": None, "download_status": "no usable August 2025 series obtained",
             "usable_as_upstream_boundary": False},
            {"name": "Copernicus EWDS GloFAS historical", "url": "https://ewds.climate.copernicus.eu/datasets/cems-glofas-historical?tab=overview",
             "method": "LISFLOOD hydrological simulation forced by ERA5; gridded discharge",
             "classification": "modeled", "coordinates": "0.05-degree grid, location selection required",
             "temporal_resolution": "daily, 2025 covered by dataset", "units": "m3/s", "vertical_datum": None,
             "download_status": "catalog inspected; direct EWDS authenticated extract not obtained",
             "usable_as_upstream_boundary": False},
            {"name": "Open-Meteo GloFAS daily API", "url": requests.Request("GET", API, params=QUERY).prepare().url,
             "method": "API-selected nearest GloFAS discharge grid point", "classification": "modeled",
             "coordinates": [{"requested_lon": 71.895, "requested_lat": 34.0418766,
                              "returned_lon": payload[0]["longitude"], "returned_lat": payload[0]["latitude"]},
                             {"requested_lon": 72.03, "requested_lat": 34.0246542,
                              "returned_lon": payload[1]["longitude"], "returned_lat": payload[1]["latitude"]}],
             "temporal_resolution": "daily, 15-22 August 2025 UTC", "units": "m3/s", "vertical_datum": None,
             "download_status": "downloaded and cached", "raw_sha256": hashlib.sha256(raw_file.read_bytes()).hexdigest(),
             "usable_as_upstream_boundary": False,
             "reason": "5 km grid selection and daily values do not resolve river section or event timing; no downstream stage"},
            {"name": "GloFAS water levels", "url": "https://confluence.ecmwf.int/spaces/CEMS/pages/315563119/6+FAQ+in+GloFAS",
             "method": "not a GloFAS output", "classification": "unavailable", "coordinates": None,
             "temporal_resolution": None, "units": None, "vertical_datum": None,
             "download_status": "not available", "usable_as_upstream_boundary": False},
        ],
        "observed_stage_with_datum": "missing", "rating_curve": "missing",
        "continuous_upstream_discharge": "missing", "downstream_stage": "missing",
        "decision": "No scientifically defensible historical or exploratory river-flood run with present boundaries",
        "modeled_csv": str(csv_file.relative_to(ROOT)).replace("\\", "/"),
        "raw_file": str(raw_file.relative_to(ROOT)).replace("\\", "/"),
    }
    (OUT / "hydraulic_source_inventory.json").write_text(json.dumps(inventory, indent=2) + "\n", encoding="utf-8")
    print(f"PASS cached {len(rows)} modeled daily records; BLOCKED continuous inflow and downstream stage")


if __name__ == "__main__":
    main()
