"""Record FFD observed daily Kabul flows and Open-Meteo modeled discharge."""
from __future__ import annotations

import argparse
import csv
import hashlib
import re

import requests
from pypdf import PdfReader

from common import DATA, ROOT, now_utc, write_json

FFD_IDS = {"2025-08-16": 194, "2025-08-17": 198, "2025-08-18": 202,
           "2025-08-19": 206, "2025-08-20": 210, "2025-08-21": 214}
FFD_BASE = "https://ffd.pmd.gov.pk/bulletins/archive"
OPEN_METEO = "https://flood-api.open-meteo.com/v1/flood"
THOUSAND_CUSEC_TO_CMS = 28.316846592


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true")
    args = parser.parse_args()
    folder = ROOT / "data" / "reference" / "ffd_2025"
    folder.mkdir(parents=True, exist_ok=True)
    observed = []
    for date, bulletin_id in FFD_IDS.items():
        url = f"{FFD_BASE}/{bulletin_id}/download"
        path = folder / f"{bulletin_id}.pdf"
        if args.refresh or not path.exists() or path.stat().st_size == 0:
            response = requests.get(url, timeout=90)
            response.raise_for_status()
            path.write_bytes(response.content)
        text = "\n".join(page.extract_text() or "" for page in PdfReader(path).pages)
        match = re.search(r"KABUL\s+Nowshera\s+-\s+(\d+(?:\.\d+)?)\s+(\d+(?:\.\d+)?)", text)
        if not match:
            raise ValueError(f"Cannot extract Nowshera observation from {url}")
        inflow, outflow = map(float, match.groups())
        observed.append({"date_pst": date, "time_pst": "06:00", "station": "Nowshera",
                         "river": "Kabul", "observed_inflow_thousand_cusecs": inflow,
                         "observed_outflow_thousand_cusecs": outflow,
                         "observed_inflow_m3_s": round(inflow * THOUSAND_CUSEC_TO_CMS, 2),
                         "source_url": url, "pdf_sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
    DATA.mkdir(parents=True, exist_ok=True)
    with (DATA / "ffd_nowshera_observations.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(observed[0]))
        writer.writeheader()
        writer.writerows(observed)
    params = {"latitude": 34.03, "longitude": 71.96, "daily": "river_discharge",
              "start_date": "2025-08-16", "end_date": "2025-08-21"}
    response = requests.get(OPEN_METEO, params=params, timeout=40)
    response.raise_for_status()
    modeled = response.json()
    write_json(DATA / "river_data.json", {
        "checked_utc": now_utc(), "ffd_observations": {
            "archive": "https://ffd.pmd.gov.pk/bulletins/archive?year=2025&page=2",
            "station": "Kabul River at Nowshera", "dates": list(FFD_IDS),
            "time": "06:00 Pakistan Standard Time", "units_original": "thousands of cusecs",
            "csv": "ffd_nowshera_observations.csv", "count": len(observed),
            "limitation": "Daily observations only; exact gauge coordinates, stage, rating curve and downstream stage not provided."},
        "open_meteo_glofas": {"query_url": response.url, "kind": "modeled daily river discharge",
                               "response": modeled},
        "warning": "Discharge cannot be used as a water-level boundary without a rating curve or hydraulic conversion."})
    for row in observed:
        print(row["date_pst"], row["observed_inflow_thousand_cusecs"], "thousand cusecs observed")
    print("Open-Meteo modeled days:", len(modeled.get("daily", {}).get("time", [])))


if __name__ == "__main__":
    main()
