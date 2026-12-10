"""Download the day-ahead forecasts of load, wind and solar for DE-LU.

Source: Bundesnetzagentur | SMARD.de, CC BY 4.0, chart-data API. SMARD
republishes the forecasts the transmission system operators send to ENTSO-E
on the day before delivery.

Run:
    python src/fetch_fundamentals.py
"""

import json
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

BASE = "https://www.smard.de/app/chart_data/{f}/DE-LU/"
# SMARD filter ids of the forecast series (MW, hourly means).
SERIES = {"load_fc_mw": 411, "wind_onshore_fc_mw": 123, "wind_offshore_fc_mw": 3791, "solar_fc_mw": 125}
OUT = Path(__file__).parent.parent / "data" / "smard_forecasts_DE-LU.csv"
START, END = pd.Timestamp("2018-12-24", tz="UTC"), pd.Timestamp("2026-01-02", tz="UTC")


def _get_json(url: str, retries: int = 5) -> dict:
    for attempt in range(retries):
        out = subprocess.run(["curl", "-s", "-f", "-m", "60", url], capture_output=True)
        if out.returncode == 0:
            return json.loads(out.stdout)
        time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"could not download {url}")


def fetch_series(filter_id: int) -> pd.Series:
    """SMARD serves each series in weekly files; fetch the weeks that overlap 2019 to 2025."""
    base = BASE.format(f=filter_id)
    weeks = [t for t in _get_json(base + "index_hour.json")["timestamps"]
             if START.timestamp() * 1000 - 7 * 86_400_000 <= t <= END.timestamp() * 1000]
    urls = [f"{base}{filter_id}_DE-LU_hour_{t}.json" for t in weeks]
    with ThreadPoolExecutor(max_workers=4) as pool:
        points = [p for payload in pool.map(_get_json, urls) for p in payload["series"]]
    s = pd.Series({pd.Timestamp(t, unit="ms", tz="UTC"): v for t, v in points}, dtype=float)
    return s[(s.index >= START) & (s.index < END)].sort_index()


def main() -> None:
    df = pd.DataFrame({name: fetch_series(fid) for name, fid in SERIES.items()})
    df.index.name = "time_utc"
    df.to_csv(OUT)
    print(f"{len(df)} hours, {df.index[0]} to {df.index[-1]}")
    print("missing values per series:\n" + df.isna().sum().to_string())


if __name__ == "__main__":
    main()
