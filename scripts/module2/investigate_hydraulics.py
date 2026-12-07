"""Inventory measured, modeled, and missing hydraulic boundary information."""
from __future__ import annotations

import argparse
import csv
import shutil

from common import PROCESSED, ROOT, now_utc, read_json, write_json


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    source_csv = ROOT / "data" / "module1" / "ffd_nowshera_observations.csv"
    with source_csv.open(encoding="utf-8", newline="") as stream:
        observations = list(csv.DictReader(stream))
    if len(observations) != 6 or any(row["station"] != "Nowshera" or row["river"] != "Kabul" for row in observations):
        raise ValueError("Expected six verified FFD Kabul/Nowshera daily observations from Module 1")
    PROCESSED.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source_csv, PROCESSED / "ffd_nowshera_daily_observed_discharge_20250816_20250821.csv")
    river = read_json(ROOT / "data" / "module1" / "river_data.json")
    domain = read_json(PROCESSED / "domain_metadata.json")
    modeled = river["open_meteo_glofas"]
    inventory = {
        "checked_utc": now_utc(), "event": "August 2025 Kabul River flood near Nowshera",
        "measured_discharge": {"status": "available_daily_snapshots_only", "station_label": "Kabul River at Nowshera",
            "gauge_coordinates": "not verified from bulletin", "times": [f"{row['date_pst']} 06:00 PST" for row in observations],
            "units_original": "thousands of cubic feet per second (thousand cusecs)", "units_converted": "m³/s",
            "local_csv": "data/processed/module2/ffd_nowshera_daily_observed_discharge_20250816_20250821.csv",
            "source_archive": river["ffd_observations"]["archive"],
            "individual_bulletin_urls": [row["source_url"] for row in observations],
            "scope_warning": "Six daily 06:00 measurements do not establish the flood peak or continuous upstream inflow."},
        "modeled_discharge": {"status": "available_for_context_only", "source": "Open-Meteo GloFAS",
            "query_url": modeled["query_url"], "returned_grid_point": {
                "latitude": modeled["response"]["latitude"], "longitude": modeled["response"]["longitude"]},
            "units": modeled["response"]["daily_units"]["river_discharge"],
            "warning": "Modeled daily discharge is not an observed stage, gauge hydrograph, or validated local boundary."},
        "additional_sources_investigated": [
            {"name": "FFD live river portal and historic bulletin archive", "url": "https://ffd.pmd.gov.pk/",
             "finding": "Public bulletins provide daily discharge; portal advertises live data, but no authenticated August 2025 stage/time-series export was obtained."},
            {"name": "FFD data request contact", "url": "https://ffd.pmd.gov.pk/contact-us",
             "finding": "Official route to request gauge location, hourly/subhourly 2025 discharge and stage, station datum and rating-curve records."},
            {"name": "Federal Flood Commission daily situation reports", "url": "https://ffc.gov.pk/",
             "finding": "Search-indexed August 2025 reports describe Nowshera and Warsak daily flow, but direct historic PDF URLs returned HTTP 404 during this run; no local FFC record was accepted."},
            {"name": "FFC proposed hydrological stations document", "url": "https://ffc.gov.pk/wp-content/uploads/2024/06/January_2024_Final.pdf",
             "finding": "An indexed table lists a proposed 'Kabul river at Nowshera' station near 71.98056°E, 34.00694°N; operating status, relation to the FFD bulletin gauge, datum and 2025 record are unverified. It is not used as a model boundary."},
        ],
        "map_derived_boundary_candidates": domain["boundary_candidates_epsg4326"],
        "required_for_river_simulation": {
            "upstream_discharge_hydrograph": {"status": "missing", "detail": "Continuous, time-stamped observed or defensibly reconstructed inflow at an upstream model boundary."},
            "downstream_water_level_hydrograph": {"status": "missing", "detail": "Water level with vertical datum at or transferable to the downstream boundary."},
            "gauge_coordinates_and_datum": {"status": "unverified", "detail": "FFD bulletin labels Nowshera but does not georeference the gauge or give stage datum."},
            "stage_discharge_rating_curve": {"status": "missing", "detail": "Cannot convert discharge to level by assumption."},
            "lateral_inflows_and_rainfall": {"status": "not_prepared", "detail": "Tributary/canal inputs and spatial rainfall require Module 3 investigation."},
            "channel_bathymetry_and_structures": {"status": "missing", "detail": "DSM does not supply bed levels or bridge/levee hydraulics."},
        },
        "potential_next_actions": [
            "Request time-resolved Kabul River discharge and stage, station coordinates, datum and rating curve from FFD/PMD and relevant irrigation/water agencies.",
            "Confirm any upstream Warsak or local tributary measurements and their travel time to the proposed west edge.",
            "If records remain unavailable, evaluate a documented hydraulic reconstruction with independent calibration data and explicit uncertainty; do not label it an observed hydrograph.",
            "Use GloFAS only as a modeled sensitivity input after comparison with observed daily FFD values.",
        ],
        "readiness": "Hydraulic boundary inputs incomplete; not ready for a defensible historical SFINCS run."
    }
    write_json(PROCESSED / "hydraulic_boundary_inventory.json", inventory)
    print(f"Hydraulic inventory: {len(observations)} observed daily snapshots; continuous inflow and downstream stage missing")


if __name__ == "__main__":
    main()
